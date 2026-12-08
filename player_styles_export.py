"""Timed lyrics, cassette rotation and audio-derived spectrum for player styles."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

import player_styles


def _style_label(events, start, end, text, x, y, size, color, alpha=1, **options):
    # libass measures YaHei by Windows line metrics, unlike Canvas/Pillow pixels.
    from direct_video import _label
    _label(events, start, end, text, x, y-size*.26, round(size*1.32), color, alpha, **options)


def video_filter(project, box, duration, fps):
    """Fit the original video directly to its rectangular artwork region."""
    from layout_render import finite
    width, height = box[2], box[3]
    transform = project.get('videoTransform') or {}
    scale = finite(transform.get('scale'), 1, 1, 3)
    x = finite(transform.get('x'), 0, -3, 3)
    y = finite(transform.get('y'), 0, -3, 3)
    scaled_width = f'trunc(max({width}/iw\\,{height}/ih)*iw*{scale:g}+0.5)'
    scaled_height = f'trunc(max({width}/iw\\,{height}/ih)*ih*{scale:g}+0.5)'
    crop_x = f'max(0\\,min(iw-{width}\\,(iw-{width})/2-{x:g}*{width}))'
    crop_y = f'max(0\\,min(ih-{height}\\,(ih-{height})/2-{y:g}*{height}))'
    return (f'tpad=stop_mode=clone:stop_duration={duration:.6f},fps={fps},'
            f'scale=w={scaled_width}:h={scaled_height}:flags=lanczos,setsar=1,'
            f'crop={width}:{height}:{crop_x}:{crop_y},format=rgb24')


def write_ass(project, duration, path, *, only=None):
    from direct_video import ASS_HEADER, _event, _rect, _ass_color
    from renderer import font, format_time, parse_time
    config = player_styles.CONFIG[project['theme']]
    end = max(1, round(duration * 100))
    events = []
    if only != 'lyrics':
        rail = config['progress']
        x, y, width = rail['x'], rail['y'], rail['width']
        _rect(events, 0, end, x, y, width, 3, config['muted'], .3)
        tags = (f'\\an7\\pos({x},{y})\\c{_ass_color(config["accent"])}'
                f'\\fscx0\\t(0,{round(duration*1000)},\\fscx100)\\p1')
        _event(events, 0, end, '{'+tags+'}'+f'm 0 0 l {width} 0 {width} 3 0 3'+'{\\p0}', 3)
        for second in range(math.ceil(duration)):
            start_cs, end_cs = second * 100, min(end, (second + 1) * 100)
            _style_label(events, start_cs, end_cs, format_time(second), x, y-33, 19, config['muted'])
            _style_label(events, start_cs, end_cs, format_time(duration), x+width, y-33,
                   19, config['muted'], alignment=9)
    if only != 'progress':
        lyrics = sorted(project.get('lyrics', []), key=lambda line: parse_time(line.get('time', 0)))
        boundaries = {0, end}
        for line in lyrics:
            stamp = parse_time(line.get('time', 0))
            for frame in range(19):
                point = round((stamp + frame / 60) * 100)
                if 0 < point < end:
                    boundaries.add(point)
        clip = config['lyrics']
        bounds = (clip['x'], clip['y'], clip['x']+clip['width'], clip['y']+clip['height'])
        if not lyrics:
            x = clip['x']+clip['width']/2 if clip['align']=='center' else clip['x']
            _style_label(events, 0, end, '导入歌词后在这里显示', x, clip['y']+clip['height']/2,
                   round(clip['size']*.65), config['muted'], alignment=8 if clip['align']=='center' else 7, clip=bounds)
        from bisect import bisect_right
        stamps = [round(parse_time(line.get("time", 0)) * 100) for line in lyrics]
        ordered = sorted(boundaries)
        for start_cs, end_cs in zip(ordered, ordered[1:]):
            for row in player_styles.lyric_rows(project, lyrics, start_cs/100, parse_time):
                prepared = player_styles.prepare_lyric_row(row, font)
                alignment = 8 if row['align'] == 'center' else 7
                color = row.get('ink',config['ink']) if row['active'] else config['muted']
                effect = project.get('lyricEffect', 'sweep' if project.get('karaoke') else 'plain')
                if row['active'] and effect == 'highlight':
                    color = config['accent']
                if not row['active'] or effect != 'reveal':
                    for index, text in enumerate(prepared['main']):
                        _style_label(events, start_cs, end_cs, text, row['x'],
                               row['y']+index*prepared['lineStep'], prepared['size'], color,
                               row['alpha'], bold=row['active'], alignment=alignment, clip=bounds)
                if row['active'] and effect in ('sweep', 'reveal'):
                    current = bisect_right(stamps, start_cs) - 1
                    begin = stamps[current]
                    finish = stamps[current + 1] if current + 1 < len(stamps) else end
                    widths = [font('sans_bold', prepared['size']).getlength(line) for line in prepared['main']]
                    total = sum(widths)
                    before = 0
                    for index, (line, width) in enumerate(zip(prepared['main'], widths)):
                        left = row['x'] - width / 2 if alignment == 8 else row['x']
                        def reveal(stamp):
                            distance = total * (stamp - begin) / max(1, finish - begin) - before
                            return round(left + min(width, max(0, distance)))
                        if total and width:
                            # Split at each wrapped line boundary so the sweep keeps its speed.
                            first = max(start_cs, round(begin + before / total * (finish - begin)))
                            if first < end_cs:
                                full = min(end_cs, max(first, round(begin + (before + width) / total * (finish - begin))))
                                for a, b in ((first, full), (full, end_cs)):
                                    if b <= a:
                                        continue
                                    _style_label(events, a, b, line, row['x'], row['y'] + index * prepared['lineStep'],
                                                 prepared['size'], config['accent'], row['alpha'], bold=True, alignment=alignment,
                                                 layer=3, clip=(bounds[0], bounds[1], reveal(a), bounds[3]),
                                                 clip_end=(bounds[0], bounds[1], reveal(b), bounds[3]))
                        before += width
                if prepared['translation']:
                    _style_label(events, start_cs, end_cs, prepared['translation'], row['x'],
                           prepared['translationY'], prepared['subSize'], config['accent'] if row['active'] else config['muted'],
                           row['alpha'], alignment=alignment, clip=bounds)
    path = Path(path)
    path.write_text(ASS_HEADER+'\n'.join(events)+'\n', encoding='utf-8')
    return path


def _cassette_events(duration):
    from direct_video import _event, _ass_color
    end = max(1, round(duration*100))
    events = []
    for cx in (350, 700):
        shapes = []
        for index in range(6):
            angle = index * math.pi / 3
            points = []
            for radius, offset in ((25, -.40), (74, -.135), (74, .135), (25, .40)):
                points.append((round(math.cos(angle+offset)*radius, 2), round(math.sin(angle+offset)*radius, 2)))
            shapes.append('m '+' l '.join(f'{x:g} {y:g}' for x, y in points))
        tags = (f'\\an7\\pos({cx},575)\\org({cx},575)\\c{_ass_color("#9b9981")}'
                f'\\frz0\\t(0,{round(duration*1000)},\\frz{-duration*45:.2f})\\p1')
        _event(events, 0, end, '{'+tags+'}'+' '.join(shapes)+'{\\p0}', 1)
    for second in range(math.ceil(duration)):
        _style_label(events, second*100, min(end,(second+1)*100), str(second).zfill(4),
               525, 561, 18, '#bfc4a2', bold=True, alignment=8)
    return events


def _spectrum_shape(levels):
    shapes = []
    for index, level in enumerate(levels):
        angle = index / 48 * math.tau - math.pi / 2
        outer = 230 + 58 * float(level)
        points = [(365 + radius * math.cos(angle + delta), 400 + radius * math.sin(angle + delta))
                  for radius, delta in ((224, -.013), (outer, -.013), (outer, .013), (224, .013))]
        shapes.append('m '+' l '.join(f'{x:.1f} {y:.1f}' for x, y in points))
    return ' '.join(shapes)


def spectrum_levels(samples, previous=None):
    """Map a mono 22.05 kHz audio window to 48 logarithmic frequency bands."""
    import numpy as np
    sample_count = 2048
    values = np.asarray(samples, dtype=np.float32)[-sample_count:]
    if len(values) < sample_count:
        values = np.pad(values, (0, sample_count-len(values)))
    edges = np.geomspace(55, 8800, 49)
    frequencies = np.fft.rfftfreq(sample_count, 1/22050)
    magnitudes = np.abs(np.fft.rfft(values*np.hanning(sample_count))) / (sample_count/2)
    bands = [(max(1, int(np.searchsorted(frequencies, edges[i]))),
              max(2, int(np.searchsorted(frequencies, edges[i+1])))) for i in range(48)]
    levels = np.array([magnitudes[start:max(start+1, stop)].max(initial=0) for start, stop in bands])
    levels = np.clip((20*np.log10(np.maximum(levels, 1e-6))+70)/65, 0, 1)
    return levels if previous is None else .55*np.asarray(previous)+.45*levels


def write_motion(job, ffmpeg, attach_process):
    """Write one bounded vector event per FFT sample, without storing decoded audio."""
    from direct_video import ASS_HEADER, _event, _ass_color
    duration = job['duration']
    path = Path(job['path']) / 'layout-motion.ass'
    if job['project']['theme'] == 'cassette-player':
        path.write_text(ASS_HEADER+'\n'.join(_cassette_events(duration))+'\n', encoding='utf-8')
        return
    from pendant_export import has_audio
    if not has_audio(ffmpeg, job['source']):
        path.write_text(ASS_HEADER, encoding='utf-8')
        return
    import numpy as np
    sample_rate, sample_fps = 22050, 10
    hop = sample_rate // sample_fps
    smooth = np.zeros(48)
    command = [str(ffmpeg), '-v', 'error', '-nostdin', '-i', str(job['source']),
               '-map', '0:a:0?', '-vn', '-t', f'{duration:.6f}', '-ac', '1',
               '-ar', str(sample_rate), '-f', 'f32le', 'pipe:1']
    decoder = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    attach_process(job, decoder)
    try:
        with path.open('w', encoding='utf-8') as stream:
            stream.write(ASS_HEADER)
            for sample_index in range(math.ceil(duration*sample_fps)):
                if job['state'] == 'cancelled':
                    return
                raw = decoder.stdout.read(hop*4)
                values = np.frombuffer(raw, dtype='<f4')
                smooth = spectrum_levels(values, smooth)
                tags = f'\\an7\\pos(0,0)\\c{_ass_color(player_styles.CONFIG["waveform-player"]["accent"])}\\p1'
                events = []
                start = sample_index*10
                _event(events, start, min(round(duration*100), start+10), '{'+tags+'}'+_spectrum_shape(smooth)+'{\\p0}', 1)
                stream.write('\n'.join(events)+'\n')
                job['progress'] = .025 * min(1, (sample_index+1)/(duration*sample_fps))
        code = decoder.wait(timeout=20)
        if code and job['state'] != 'cancelled':
            raise ValueError('无法读取频谱所需的音轨，请检查素材音频是否完整')
    finally:
        if decoder.poll() is None:
            decoder.terminate()
            try:
                decoder.wait(timeout=5)
            except subprocess.TimeoutExpired:
                decoder.kill()
                decoder.wait(timeout=5)
        decoder.stdout.close()


def write_cinema_info(project, duration, path):
    from direct_video import ASS_HEADER
    from renderer import font, fit_text
    config = player_styles.CONFIG[project['theme']]
    info = config['info']
    events = []
    end = min(round(duration * 100), 700)
    _style_label(events, 0, end, fit_text(project.get('title') or '未命名歌曲',
           font('sans_bold', info['size']), info['width']), info['x'], info['y'],
           info['size'], config['ink'], bold=True)
    _style_label(events, 0, end, fit_text(project.get('artist') or '未填写主播',
           font('sans', 24), info['width']), info['x'], info['y']+info['size']+14,
           24, config['muted'])
    events = [line.replace('}', '\\fad(0,1000)}', 1) for line in events]
    Path(path).write_text(ASS_HEADER+'\n'.join(events)+'\n', encoding='utf-8')
