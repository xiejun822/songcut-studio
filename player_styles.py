"""Pillow layers and lyric positions for the five additional player styles."""

from __future__ import annotations

import base64
import io
import json
import math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter

from hydrogen_theme import wrap_text


WIDTH, HEIGHT = 1920, 1080
CONFIG = json.loads(Path(__file__).with_name("player-styles.json").read_text(encoding="utf-8-sig"))


def supports(theme):
    return theme in CONFIG


def _mix(a, b, amount):
    return tuple(round(x + (y - x) * amount) for x, y in zip(a, b))


def _rgba(value, opacity=1):
    return (*ImageColor.getrgb(value), round(255 * max(0, min(1, opacity))))


def _ease(value):
    return 1 - (1 - max(0, min(1, value))) ** 3


def artwork_image(uri):
    """Decode original artwork pixels before applying a frame-specific crop."""
    if uri and "," in uri:
        try:
            raw = base64.b64decode(uri.split(",", 1)[1], validate=True)
            with Image.open(io.BytesIO(raw)) as source:
                return source.convert("RGBA")
        except (ValueError, OSError):
            pass
    return None


def artwork_from_project(project):
    """Load original pixels so landscape frames retain the full source width."""
    artwork = artwork_image(project.get("coverData", ""))
    if artwork is not None:
        return artwork
    config = CONFIG[project["theme"]]
    colors = [ImageColor.getrgb(value) for value in config["background"]]
    strip = Image.new("RGB", (1, 180))
    for y in range(180):
        strip.putpixel((0, y), _mix(colors[0], colors[1], y / 179))
    image = strip.resize((960, 540), Image.Resampling.BILINEAR).convert("RGBA")
    draw = ImageDraw.Draw(image)
    for radius in (75, 130, 185):
        draw.ellipse((480-radius, 270-radius, 480+radius, 270+radius),
                     outline=_rgba(config["accent"], .35), width=2)
    return image


def media_image(source, box, transform=None):
    """Aspect-fill a rectangular frame using offsets measured in frame units."""
    width, height = round(box["width"]), round(box["height"])
    value = transform or {}
    def finite(key, default):
        try:
            number = float(value.get(key, default))
            return number if math.isfinite(number) else default
        except (TypeError, ValueError):
            return default
    scale = max(1, min(3, finite("scale", 1)))
    factor = max(width / source.width, height / source.height) * scale
    crop_width, crop_height = width / factor, height / factor
    max_x = (source.width / crop_width - 1) / 2
    max_y = (source.height / crop_height - 1) / 2
    x, y = finite("x", 0), finite("y", 0)
    x = min(max_x, max(-max_x, x))
    y = min(max_y, max(-max_y, y))
    left = (source.width - crop_width) / 2 - x * crop_width
    top = (source.height - crop_height) / 2 - y * crop_height
    image = source.crop((left, top, left + crop_width, top + crop_height)).convert("RGBA")
    image = image.resize((width, height), Image.Resampling.LANCZOS)
    radius = min(box.get("radius", 0), width / 2, height / 2)
    if radius:
        mask = Image.new("L", (width, height))
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, width-1, height-1), radius=radius, fill=255)
        image.putalpha(ImageChops.multiply(image.getchannel("A"), mask))
    return image


@lru_cache(maxsize=16)
def _radial(color, center, inner, outer, opacity):
    small = Image.new("RGBA", (384, 216))
    rgb = ImageColor.getrgb(color)
    for y in range(216):
        for x in range(384):
            distance = math.hypot(x*5-center[0], y*5-center[1])
            alpha = opacity * max(0, min(1, (outer-distance) / (outer-inner)))
            small.putpixel((x, y), (*rgb, round(255 * alpha)))
    return small.resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)


def background(project, artwork=None):
    config = CONFIG[project["theme"]]
    stops = [ImageColor.getrgb(value) for value in config["background"]]
    if project["theme"] in ("glass-player", "floating-player"):
        sampled = project.get("hydrogenBackgroundColors")
        if isinstance(sampled, list) and len(sampled) == 3:
            try:
                stops = [ImageColor.getrgb(value) for value in sampled]
            except ValueError:
                pass
    small = Image.new("RGB", (192, 108))
    for y in range(108):
        for x in range(192):
            t = (x*10*WIDTH + y*10*HEIGHT) / (WIDTH**2 + HEIGHT**2)
            a, b, p = (stops[0], stops[1], t / .5) if t < .5 else (stops[1], stops[2], (t - .5) / .5)
            small.putpixel((x, y), _mix(a, b, p))
    image = small.resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR).convert("RGBA")
    image.alpha_composite(_radial(config["accent"], (330, 300), 20, 970, .14))
    decor = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(decor)
    theme = project["theme"]
    if theme == "glass-player":
        draw.rounded_rectangle((54, 104, 1866, 1026), radius=40,
                               fill=(12, 24, 31, 122), outline=(236, 255, 248, 36), width=1)
        panel = Image.new("RGBA", (966, 732))
        for y in range(732):
            for x in range(966):
                t = (x*966+y*732) / (966**2+732**2)
                panel.putpixel((x,y), (235,255,248,round(255*(.085+(.018-.085)*t))))
        mask = Image.new("L", panel.size)
        ImageDraw.Draw(mask).rounded_rectangle((0,0,965,731), radius=30, fill=255)
        panel.putalpha(ImageChops.multiply(panel.getchannel("A"),mask))
        decor.alpha_composite(panel,(850,154))
    elif theme == "floating-player":
        decor.alpha_composite(_radial("#ebc5c0", (960,500), 80, 880, .13))
    elif theme == "cassette-player":
        for y in range(0, HEIGHT, 6):
            draw.line((0, y, WIDTH, y), fill=(247,222,176,6), width=1)
        draw.line((1060,160,1060,934), fill=_rgba(config["accent"], .22), width=1)
    image.alpha_composite(decor)
    return image


def lyric_rows(project, lyrics, seconds, parse_time):
    box = CONFIG[project["theme"]]["lyrics"]
    selected = -1
    for index, line in enumerate(lyrics):
        if parse_time(line.get("time", 0)) > seconds:
            break
        selected = index
    if selected < 0:
        return []
    elapsed = seconds - parse_time(lyrics[selected].get("time", 0))
    transition = _ease(elapsed / .3)
    single = box["rows"] == 1
    center = selected
    if not single and selected > 0 and project.get("lyricDisplay") == "scroll":
        center = selected - 1 + transition
    focus = box["y"] + 32 if single else box["y"] + box["height"] / 2 - box["size"] * .65
    indices = [selected] if single else range(max(0, selected - 3), min(len(lyrics), selected + 4))
    rows = []
    for index in indices:
        active = index == selected
        distance = abs(index - center)
        top = focus + (24 * (1 - transition) if single else (index - center) * box["lineHeight"])
        if top + box["lineHeight"] <= box["y"] or top >= box["y"] + box["height"]:
            continue
        rows.append({
            "text": lyrics[index].get("text") or "（空白歌词）",
            "translation": lyrics[index].get("translation", ""),
            "x": box["x"] + box["width"] / 2 if box["align"] == "center" else box["x"],
            "y": top, "size": box["size"] if active else round(box["size"] * .82),
            "alpha": transition if single else (1 if active else max(.18, .5 - .1 * distance)),
            "active": active, "align": box["align"], "width": box["width"]-8, "height":box["height"], "maxLines": 2 if single else 1,
        })
        if project["theme"] == "duet-player":
            row = rows[-1]
            text = row["text"]
            role = "B" if index % 2 else "A"
            if len(text) >= 2 and text[0].upper() in ("A", "B", "合") and text[1] in (":", "："):
                role = text[0].upper()
                row["text"] = text[2:].lstrip()
            row["align"] = "center"
            row["width"] = box["width"] * .53 - 8
            row["x"] = box["x"] + box["width"] * {"A":.27,"B":.73,"合":.5}[role]
            row["ink"] = {"A":"#ffc2df","B":"#9be7ff","合":"#fff5be"}[role]
    return rows


def prepare_lyric_row(row, font):
    size = row["size"]
    name = "sans_bold" if row["active"] else "sans"
    main = wrap_text(row["text"], font(name,size).getlength, row["width"], row.get("maxLines", 1))
    if len(main) > 1:
        size = min(size, math.floor((row["height"]-48) / (2.4+(.55 if row.get("translation") else 0))))
        main = wrap_text(row["text"], font(name,size).getlength, row["width"], 2)
    sub_size = round(size * .55)
    translation = wrap_text(row.get("translation", ""), font("sans", sub_size).getlength, row["width"], 1)[0]
    return {**row, "size":size, "main": main, "translation": translation, "subSize": sub_size,
            "lineStep": size * 1.2,
            "translationY": row["y"] + len(main) * size * 1.2 + 16}


def _text(draw, value, x, y, size, color, width, font, *, bold=False, align="left"):
    chosen = font("sans_bold" if bold else "sans", size)
    text = wrap_text(value, chosen.getlength, width, 1)[0]
    draw.text((round(x), round(y)), text, font=chosen, fill=color,
              anchor="mt" if align == "center" else "lt")


def _cover(project, artwork, use_video):
    config = CONFIG[project["theme"]]
    box = config["cover"]
    image = Image.new("RGBA", (WIDTH, HEIGHT))
    if project["theme"] not in ("cinema-player","stage-player"):
        shadow = Image.new("RGBA", image.size)
        floating = project["theme"] == "floating-player"
        offset = 24 if floating else 16
        ImageDraw.Draw(shadow).rounded_rectangle(
            (box["x"], box["y"]+offset, box["x"]+box["width"], box["y"]+box["height"]+offset),
            radius=box["radius"], fill=(0, 0, 0, 107))
        image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(29 if floating else 18)))
        # The live video is composited underneath this transparent overlay.
        # Clear the shadow in the media aperture so it does not darken that video.
        mask = Image.new("L", (box["width"], box["height"]))
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, box["width"]-1, box["height"]-1), radius=box["radius"], fill=255)
        image.paste((0, 0, 0, 0), (box["x"], box["y"], box["x"]+box["width"], box["y"]+box["height"]), mask)
    if not use_video and artwork is not None:
        transform = project.get("coverTransform")
        image.alpha_composite(media_image(artwork, box, transform), (box["x"], box["y"]))
    if project["theme"] in ("cinema-player","stage-player"):
        shade = Image.new("RGBA", (1, HEIGHT))
        for y in range(HEIGHT):
            if y < 300:
                opacity = .73*(1-y/300)
                rgb = (4,8,14)
            elif y < 570:
                opacity, rgb = 0, (3,7,13)
            else:
                progress = (y-570)/510
                opacity = 1.1*progress if progress < .5 else .55+.78*(progress-.5)
                rgb = (3,7,13)
            shade.putpixel((0, y), (*rgb, round(255 * opacity)))
        image.alpha_composite(shade.resize(image.size))
    else:
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((box["x"], box["y"], box["x"]+box["width"]-1, box["y"]+box["height"]-1),
                               radius=box["radius"], outline=_rgba(config["ink"], .28), width=1)
    return image


def motion_static(project):
    """Cassette shell and reel rims without their rotating spokes."""
    image = Image.new("RGBA", (WIDTH, HEIGHT))
    if project["theme"] == "waveform-player":
        image.alpha_composite(_radial(CONFIG[project["theme"]]["accent"], (365,400),204,299,.1))
        ImageDraw.Draw(image).ellipse((149,184,581,616), outline=_rgba(CONFIG[project["theme"]]["accent"],.27),width=1)
        return image
    if project["theme"] != "cassette-player":
        return image
    shadow = Image.new("RGBA", image.size)
    ImageDraw.Draw(shadow).rounded_rectangle((100,230,1000,830),radius=38,fill=(0,0,0,107))
    image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)))
    shell = Image.new("RGBA", (900,600))
    shell_draw = ImageDraw.Draw(shell)
    stops = [ImageColor.getrgb(value) for value in ("#b9b29b","#92927d","#6b7360")]
    for y in range(600):
        t = y/599
        first,second,amount = (stops[0],stops[1],t/.08) if t < .08 else (stops[1],stops[2],(t-.08)/.92)
        shell_draw.line((0,y,900,y),fill=(*_mix(first,second,amount),255))
    mask = Image.new("L", shell.size)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,899,599),radius=38,fill=255)
    shell.putalpha(mask)
    image.alpha_composite(shell,(100,210))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((118,228,982,792),radius=28,outline="#d3c9ad",width=2)
    draw.rounded_rectangle((140,246,960,690),radius=20,fill="#d9cfad")
    draw.rectangle((142,446,958,474),fill="#ad6549")
    draw.rectangle((142,478,958,490),fill="#766b50")
    draw.rounded_rectangle((202,490,846,660),radius=84,fill="#444e40")
    for cx in (350, 700):
        draw.ellipse((cx-102,473,cx+102,677),fill="#171c1a",outline="#566052",width=3)
        draw.ellipse((cx-24,551,cx+24,599),fill=CONFIG[project["theme"]]["accent"])
        draw.ellipse((cx-11,564,cx+11,586),fill="#202722")
    draw.rounded_rectangle((495,545,555,599),radius=5,fill="#151e18")
    draw.polygon([(316,732),(784,732),(838,790),(262,790)],fill="#4a5345")
    for x in (144,956):
        for y in (254,766):
            draw.ellipse((x-10,y-10,x+10,y+10),fill="#a8ab94")
            draw.line((x-5,y,x+5,y),fill="#4a5445",width=2)
    return image


def _motion(project, seconds, spectrum, font):
    image = motion_static(project)
    draw = ImageDraw.Draw(image)
    config = CONFIG[project["theme"]]
    if project["theme"] == "cassette-player":
        for cx in (350, 700):
            for spoke in range(6):
                angle = seconds * math.pi / 4 + spoke * math.pi / 3
                tooth = Image.new("RGBA",(204,204))
                ImageDraw.Draw(tooth).rounded_rectangle((127,92,176,112),radius=6,fill="#9b9981")
                tooth = tooth.rotate(-angle*180/math.pi,resample=Image.Resampling.BICUBIC)
                image.alpha_composite(tooth,(cx-102,473))
        _text(ImageDraw.Draw(image),str(max(0,int(seconds))).zfill(4),525,561,18,"#bfc4a2",56,font,bold=True,align="center")
    elif project["theme"] == "waveform-player":
        levels = spectrum if spectrum is not None else []
        for index in range(48):
            amount = max(0, min(1, float(levels[index]))) if index < len(levels) else 0
            angle = -math.pi / 2 + index * 2 * math.pi / 48
            radius = 224
            outer = radius + 6 + amount * 58
            a = (365 + radius * math.cos(angle), 400 + radius * math.sin(angle))
            b = (365 + outer * math.cos(angle), 400 + outer * math.sin(angle))
            draw.line((*a, *b), fill=_rgba(config["accent"], .35 + .65 * amount), width=6)
            for point in (a,b):
                draw.ellipse((point[0]-3,point[1]-3,point[0]+3,point[1]+3),fill=_rgba(config["accent"],.35+.65*amount))
    return image


def layer(project, key, seconds, duration, artwork, font, parse_time, use_video=False, spectrum=None):
    config = CONFIG[project["theme"]]
    if key == "cover":
        return _cover(project, artwork, use_video)
    if key == "motion":
        return _motion(project, seconds, spectrum, font)
    image = Image.new("RGBA", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    if key == "info":
        box = config["info"]
        x = box["x"] + box["width"] / 2 if box["align"] == "center" else box["x"]
        opacity = 1 if project["theme"] not in ("cinema-player","stage-player") else max(0, min(1, 7 - seconds))
        title = project.get("title") or "未命名歌曲"
        if project["theme"] == "floating-player":
            title += "  ·  " + (project.get("artist") or "未填写主播")
        _text(draw, title, x, box["y"], box["size"],
              _rgba(config["ink"], opacity), box["width"], font, bold=True, align=box["align"])
        if project["theme"] != "floating-player":
            subtitle = project.get("artist") or "未填写主播"
            if project.get("album"):
                subtitle += "  ·  " + project["album"]
            _text(draw, subtitle, x, box["y"]+box["size"]+16, round(box["size"]*.55),
                  _rgba(config["muted"], opacity), box["width"], font, align=box["align"])
    elif key == "lyrics":
        box = config["lyrics"]
        lyrics = sorted(project.get("lyrics", []), key=lambda line: parse_time(line.get("time", 0)))
        if not lyrics:
            _text(draw, "导入歌词后在这里显示", box["x"]+box["width"]/2 if box["align"] == "center" else box["x"],
                  box["y"]+box["height"]/2, round(box["size"]*.65), config["muted"], box["width"], font, align=box["align"])
        for row in lyric_rows(project, lyrics, seconds, parse_time):
            prepared = prepare_lyric_row(row, font)
            color = row.get("ink",config["ink"]) if row["active"] else config["muted"]
            for index, main in enumerate(prepared["main"]):
                _text(draw, main, row["x"], row["y"]+index*prepared["lineStep"], prepared["size"],
                      _rgba(color, row["alpha"]), row["width"], font, bold=row["active"], align=row["align"])
            if prepared["translation"]:
                _text(draw, prepared["translation"], row["x"], prepared["translationY"], prepared["subSize"],
                      _rgba(config["accent"] if row["active"] else config["muted"], row["alpha"]), row["width"], font, align=row["align"])
        clipped = Image.new("RGBA", image.size)
        clipped.paste(image.crop((box["x"], box["y"], box["x"]+box["width"], box["y"]+box["height"])), (box["x"], box["y"]))
        image = clipped
    elif key == "progress":
        box = config["progress"]
        progress = max(0, min(1, seconds / max(duration, .001)))
        draw.rounded_rectangle((box["x"], box["y"], box["x"]+box["width"], box["y"]+4), radius=2,
                               fill=_rgba(config["ink"], .17))
        if progress > 0:
            edge = box["x"]+max(4,box["width"]*progress)
            draw.rounded_rectangle((box["x"], box["y"], edge, box["y"]+4), radius=2, fill=config["accent"])
            draw.ellipse((edge-5,box["y"]-3,edge+5,box["y"]+7),fill=config["accent"])
        def clock(value):
            minute, second = divmod(max(0, int(value)), 60)
            hour, minute = divmod(minute,60)
            return (f"{hour:02d}:" if hour else "")+f"{minute:02d}:{second:02d}"
        _text(draw, clock(seconds), box["x"], box["y"]-33, 19, config["muted"], 200, font)
        value = clock(duration)
        draw.text((box["x"]+box["width"], box["y"]-33), value, font=font("sans", 19), fill=config["muted"], anchor="rt")
    return image
