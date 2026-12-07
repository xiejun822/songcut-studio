"""Contracts shared by player previews, custom layout and offline exports."""
import base64
import io
import math
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

from direct_video import ASS_HEADER
from layout_render import LayoutRenderer, SCHEMA, normalize_layout, transform_layer
from player_styles import CONFIG, lyric_rows, media_image, prepare_lyric_row
from player_styles_export import spectrum_levels, write_motion
from renderer import parse_time


class PlayerStyleTests(unittest.TestCase):
    def test_landscape_media_retains_both_edges_and_pan_zoom(self):
        source = Image.new('RGB', (1600, 900), 'green')
        draw = ImageDraw.Draw(source)
        draw.rectangle((0, 0, 199, 899), fill='red')
        draw.rectangle((1400, 0, 1599, 899), fill='blue')
        frame = media_image(source, CONFIG['floating-player']['cover'])
        self.assertEqual(frame.getpixel((15, 310))[:3], (255, 0, 0))
        self.assertEqual(frame.getpixel((1088, 310))[:3], (0, 0, 255))
        left = media_image(source, CONFIG['floating-player']['cover'], {'scale':3, 'x':2})
        right = media_image(source, CONFIG['floating-player']['cover'], {'scale':3, 'x':-2})
        self.assertEqual(left.getpixel((20, 310))[:3], (255, 0, 0))
        self.assertEqual(right.getpixel((1080, 310))[:3], (0, 0, 255))

    def test_renderers_keep_original_landscape_artwork(self):
        source = Image.new('RGB', (1600, 900), 'green')
        data = io.BytesIO()
        source.save(data, 'PNG')
        project = {'theme':'floating-player', 'lyrics':[],
                   'coverData':'data:image/png;base64,'+base64.b64encode(data.getvalue()).decode()}
        self.assertEqual(LayoutRenderer(project, 3, False).artwork.size, (1600, 900))

    def test_new_layout_groups_can_move_scale_and_hide(self):
        for theme in CONFIG:
            for key in SCHEMA[theme]:
                with self.subTest(theme=theme, key=key):
                    origin = SCHEMA[theme][key]
                    project = {'theme':theme, 'layouts':{theme:{key:{'x':17,'y':23,'scale':.5}}}}
                    transform = normalize_layout(project)[key]
                    image = Image.new('RGBA', (1920,1080))
                    x, y = round(origin['x']+10), round(origin['y']+10)
                    ImageDraw.Draw(image).rectangle((x,y,x+5,y+5),fill='white')
                    moved = transform_layer(image, origin, transform)
                    target_x, target_y = round(origin['x']+22), round(origin['y']+28)
                    self.assertGreater(moved.getpixel((target_x,target_y))[3], 0)
                    transform['visible'] = False
                    self.assertIsNone(transform_layer(image, origin, transform).getbbox())

    def test_lyrics_wait_for_first_timestamp_and_choose_last_duplicate(self):
        lyrics = [{'time':2,'text':'first'},{'time':2,'text':'last'},{'time':4,'text':'next'}]
        for theme in CONFIG:
            project = {'theme':theme, 'lyricDisplay':'scroll'}
            self.assertEqual(lyric_rows(project, lyrics, 1.9, parse_time), [])
            rows = lyric_rows(project, lyrics, 2.3, parse_time)
            self.assertEqual([row['text'] for row in rows if row['active']], ['last'])

    def test_long_single_caption_fits_translation_in_its_box(self):
        from renderer import font
        for theme in ('cinema-player','floating-player'):
            project = {'theme':theme}
            rows = lyric_rows(project, [{'time':0,'text':'很长的中文歌词'*30,'translation':'Translation'}], 1, parse_time)
            row = prepare_lyric_row(rows[0], font)
            box = CONFIG[theme]['lyrics']
            self.assertLessEqual(row['translationY']+row['subSize'], box['y']+box['height'])

    def test_frequency_bands_follow_tone_and_silence(self):
        self.assertTrue(np.all(spectrum_levels(np.zeros(2048)) == 0))
        samples = np.arange(2048)/22050
        low = spectrum_levels(.7*np.sin(2*math.pi*220*samples))
        high = spectrum_levels(.7*np.sin(2*math.pi*3000*samples))
        edges = np.geomspace(55, 8800, 49)
        for frequency, levels in ((220,low),(3000,high)):
            expected = int(np.searchsorted(edges,frequency))-1
            self.assertLessEqual(abs(int(np.argmax(levels))-expected), 1)
            self.assertGreater(float(levels.max()), .8)
        self.assertLess(int(np.argmax(low)), int(np.argmax(high)))
        self.assertLess(float(spectrum_levels(np.zeros(2048),low).max()), float(low.max()))

    def test_video_without_audio_keeps_a_valid_motion_track(self):
        job = {'project':{'theme':'waveform-player'}, 'path':Path('unused'), 'source':Path('silent.mp4'), 'duration':3}
        with patch('pendant_export.has_audio', return_value=False), patch.object(Path,'write_text') as write, patch('subprocess.Popen') as process:
            write_motion(job, 'ffmpeg', lambda *_:None)
        self.assertTrue(write.call_args.args[0].startswith(ASS_HEADER))
        process.assert_not_called()


if __name__ == '__main__':
    unittest.main()
