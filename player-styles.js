(function (root) {
  "use strict";

  const WIDTH = 1920;
  const HEIGHT = 1080;
  const FONT = "'Microsoft YaHei','Noto Sans CJK SC',sans-serif";
  let configurations = {};

  function setConfig(config) {
    configurations = config;
  }

  function supports(theme) {
    return Object.prototype.hasOwnProperty.call(configurations, theme);
  }

  function rgba(hex, alpha) {
    const values = hex.slice(1).match(/../g).map(part => parseInt(part, 16));
    return `rgba(${values.join(",")},${alpha})`;
  }

  function rounded(ctx, x, y, width, height, radius) {
    ctx.beginPath();
    ctx.roundRect(x, y, width, height, radius);
  }

  function ellipsis(ctx, value, width) {
    let text = String(value || "").replace(/[\r\n]+/g, " ");
    if (ctx.measureText(text).width <= width) return text;
    const characters = Array.from(text);
    while (characters.length && ctx.measureText(characters.join("") + "…").width > width) characters.pop();
    return characters.join("") + "…";
  }

  function wrap(ctx, value, width, maxLines) {
    const characters = Array.from(String(value || "").replace(/\r/g, ""));
    const lines = [];
    let current = "";
    for (let index = 0; index < characters.length; index++) {
      const character = characters[index];
      if (character !== "\n" && ctx.measureText(current + character).width <= width) {
        current += character;
        continue;
      }
      if (lines.length === maxLines - 1) {
        lines.push(ellipsis(ctx, current + characters.slice(index).join(""), width));
        return lines;
      }
      lines.push(current);
      current = character === "\n" ? "" : character;
    }
    if (current || !lines.length) lines.push(current);
    return lines;
  }

  function text(ctx, value, x, y, size, color, width, align = "left", weight = 400) {
    ctx.font = `${weight} ${size}px ${FONT}`;
    ctx.fillStyle = color;
    ctx.textBaseline = "top";
    ctx.textAlign = align;
    ctx.fillText(ellipsis(ctx, value, width), x, y);
  }

  function timeLabel(seconds) {
    const value = Math.max(0, Math.floor(seconds));
    const hours = Math.floor(value / 3600);
    const minutes = Math.floor(value / 60) % 60;
    const clock = `${String(minutes).padStart(2, "0")}:${String(value % 60).padStart(2, "0")}`;
    return hours ? `${String(hours).padStart(2, "0")}:${clock}` : clock;
  }

  function background(ctx, project, config) {
    const sampled = project.hydrogenBackgroundColors;
    const useSample = ["glass-player", "floating-player"].includes(project.theme) &&
      Array.isArray(sampled) && sampled.length === 3;
    const colors = useSample ? sampled : config.background;
    const gradient = ctx.createLinearGradient(0, 0, WIDTH, HEIGHT);
    colors.forEach((color, index) => gradient.addColorStop(index / 2, color));
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);

    const glow = ctx.createRadialGradient(330, 300, 20, 330, 300, 970);
    glow.addColorStop(0, rgba(config.accent, .14));
    glow.addColorStop(1, rgba(config.accent, 0));
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);

    if (project.theme === "glass-player") {
      rounded(ctx, 54, 104, 1812, 922, 40);
      ctx.fillStyle = "rgba(12,24,31,.48)";
      ctx.fill();
      ctx.strokeStyle = "rgba(236,255,248,.14)";
      ctx.lineWidth = 1;
      ctx.stroke();
      rounded(ctx, 850, 154, 966, 732, 30);
      const panel = ctx.createLinearGradient(850, 154, 1816, 886);
      panel.addColorStop(0, "rgba(235,255,248,.085)");
      panel.addColorStop(1, "rgba(235,255,248,.018)");
      ctx.fillStyle = panel;
      ctx.fill();
    }
    if (project.theme === "floating-player") {
      const halo = ctx.createRadialGradient(960, 500, 80, 960, 500, 880);
      halo.addColorStop(0, "rgba(235,197,192,.13)");
      halo.addColorStop(1, "rgba(235,197,192,0)");
      ctx.fillStyle = halo;
      ctx.fillRect(0, 0, WIDTH, HEIGHT);
    }
    if (project.theme === "cassette-player") {
      ctx.strokeStyle = "rgba(247,222,176,.025)";
      ctx.lineWidth = 1;
      for (let y = 0; y < HEIGHT; y += 6) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(WIDTH, y);
        ctx.stroke();
      }
      ctx.strokeStyle = rgba(config.accent, .22);
      ctx.beginPath();
      ctx.moveTo(1060, 160);
      ctx.lineTo(1060, 934);
      ctx.stroke();
    }
  }

  function cinemaShade(ctx) {
    let gradient = ctx.createLinearGradient(0, 0, 0, 300);
    gradient.addColorStop(0, "rgba(4,8,14,.73)");
    gradient.addColorStop(1, "rgba(4,8,14,0)");
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, WIDTH, 300);
    gradient = ctx.createLinearGradient(0, 570, 0, HEIGHT);
    gradient.addColorStop(0, "rgba(3,7,13,0)");
    gradient.addColorStop(.5, "rgba(3,7,13,.55)");
    gradient.addColorStop(1, "rgba(3,7,13,.94)");
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 570, WIDTH, HEIGHT - 570);
  }

  function cover(ctx, project, config, opts) {
    const frame = config.cover;
    if (!["cinema-player","stage-player"].includes(project.theme)) {
      ctx.save();
      ctx.shadowColor = "rgba(0,0,0,.42)";
      ctx.shadowBlur = project.theme === "floating-player" ? 58 : 36;
      ctx.shadowOffsetY = project.theme === "floating-player" ? 24 : 16;
      rounded(ctx, frame.x, frame.y, frame.width, frame.height, frame.radius);
      ctx.fillStyle = "#111b25";
      ctx.fill();
      ctx.restore();
    }
    ctx.save();
    rounded(ctx, frame.x, frame.y, frame.width, frame.height, frame.radius);
    ctx.clip();
    opts.drawVisual(frame.x, frame.y, frame.width, frame.height);
    ctx.restore();
    if (["cinema-player","stage-player"].includes(project.theme)) {
      cinemaShade(ctx);
      return;
    }
    rounded(ctx, frame.x + .5, frame.y + .5, frame.width - 1, frame.height - 1, frame.radius);
    ctx.strokeStyle = rgba(config.ink, .28);
    ctx.lineWidth = 1;
    ctx.stroke();
  }

  function songInfo(ctx, project, config, opts) {
    const info = config.info;
    const x = info.align === "center" ? info.x + info.width / 2 : info.x;
    if (["cinema-player","stage-player"].includes(project.theme)) ctx.globalAlpha = Math.max(0, Math.min(1, 7 - opts.seconds));
    const title = project.theme === "floating-player" && project.artist
      ? `${project.title || "未命名歌曲"}  ·  ${project.artist}` : project.title || "未命名歌曲";
    text(ctx, title, x, info.y, info.size, config.ink, info.width, info.align, 600);
    const subtitle = [project.artist || "未填写主播", project.album].filter(Boolean).join("  ·  ");
    if (project.theme === "floating-player") {
      // A landscape card leaves one compact metadata row above the picture.
      ctx.globalAlpha = 1;
      return;
    }
    text(ctx, subtitle, x, info.y + info.size + 16, Math.round(info.size * .55), config.muted, info.width, info.align);
    ctx.globalAlpha = 1;
  }

  function ease(value) {
    return 1 - Math.pow(1 - Math.max(0, Math.min(1, value)), 3);
  }

  function lyricRows(config, project, opts) {
    const box = config.lyrics;
    let selected = -1;
    for (let index = 0; index < opts.lines.length; index++) {
      if (opts.parseTime(opts.lines[index].time) > opts.seconds) break;
      selected = index;
    }
    if (selected < 0) return [];
    const entered = ease((opts.seconds - opts.parseTime(opts.lines[selected].time)) / .3);
    if (box.rows === 1) {
      return [{ line: opts.lines[selected], top: box.y + 32 + 24 * (1 - entered),
        size: box.size, alpha: entered, active: true }];
    }
    const center = project.lyricDisplay === "scroll" && selected > 0 ? selected - 1 + entered : selected;
    const rows = [];
    for (let index = Math.max(0, Math.floor(center) - 3); index < Math.min(opts.lines.length, Math.ceil(center) + 4); index++) {
      const active = index === selected;
      const distance = Math.abs(index - center);
      const top = box.y + box.height / 2 - box.size * .65 + (index - center) * box.lineHeight;
      if (top + box.lineHeight <= box.y || top >= box.y + box.height) continue;
      rows.push({ line: opts.lines[index], top, size: active ? box.size : Math.round(box.size * .82),
        alpha: active ? 1 : Math.max(.18, .5 - distance * .1), active });
    }
    return rows;
  }

  function lyrics(ctx, project, config, opts) {
    const box = config.lyrics;
    ctx.save();
    ctx.beginPath();
    ctx.rect(box.x, box.y, box.width, box.height);
    ctx.clip();
    for (const row of lyricRows(config, project, opts)) {
      let align = box.align, width = box.width, x = align === "center" ? box.x + width / 2 : box.x;
      let content = row.line.text || "（空白歌词）", ink = config.ink;
      if (project.theme === "duet-player") {
        const tag = /^(A|B|合)[：:]\s*/i.exec(content);
        const role = tag ? tag[1].toUpperCase() : opts.lines.indexOf(row.line)%2 ? "B" : "A";
        if (tag) content = content.slice(tag[0].length);
        align = "center";
        width = box.width * .53;
        x = box.x + box.width * ({A:.27,B:.73,"合":.5}[role]);
        ink = {A:"#ffc2df",B:"#9be7ff","合":"#fff5be"}[role];
      }
      ctx.globalAlpha = row.alpha;
      ctx.textAlign = align;
      ctx.textBaseline = "top";
      let size = row.size;
      ctx.font = `${row.active ? 600 : 400} ${size}px ${FONT}`;
      ctx.fillStyle = row.active ? ink : config.muted;
      let lines = box.rows === 1 ? wrap(ctx, content, width - 8, 2) : [ellipsis(ctx, content, width - 8)];
      if (box.rows === 1 && lines.length > 1) {
        const textHeight = 2.4 + (row.line.translation ? .55 : 0);
        size = Math.min(size, Math.floor((box.height - 48) / textHeight));
        ctx.font = `${row.active ? 600 : 400} ${size}px ${FONT}`;
        lines = wrap(ctx, content, width - 8, 2);
      }
      const effect = project.lyricEffect;
      if (row.active && effect === "highlight") ctx.fillStyle = config.accent;
      if (!row.active || effect !== "reveal") {
        lines.forEach((line, index) => ctx.fillText(line, x, row.top + index * size * 1.2));
      }
      if (row.active && (effect === "sweep" || effect === "reveal")) {
        const next = opts.lines[opts.lines.indexOf(row.line) + 1];
        const start = opts.parseTime(row.line.time);
        const end = next ? opts.parseTime(next.time) : opts.duration;
        const progress = Math.max(0, Math.min(1, (opts.seconds - start) / Math.max(.01, end - start)));
        const widths = lines.map(line => ctx.measureText(line).width);
        let remaining = progress * widths.reduce((total, width) => total + width, 0);
        lines.forEach((line, index) => {
          const width = widths[index];
          const left = align === "center" ? x - width / 2 : x;
          ctx.save();
          ctx.beginPath();
          ctx.rect(left, box.y, Math.max(0, Math.min(width, remaining)), box.height);
          ctx.clip();
          ctx.fillStyle = config.accent;
          ctx.fillText(line, x, row.top + index * size * 1.2);
          ctx.restore();
          remaining -= width;
        });
      }
      if (row.line.translation) {
        const top = row.top + lines.length * size * 1.2 + 16;
        text(ctx, row.line.translation, x, top, Math.round(size * .55),
          row.active ? config.accent : config.muted, width - 8, align);
      }
    }
    ctx.restore();
  }

  function progress(ctx, config, opts) {
    const rail = config.progress;
    const amount = Math.max(0, Math.min(1, opts.seconds / Math.max(.001, opts.duration)));
    text(ctx, timeLabel(opts.seconds), rail.x, rail.y - 33, 19, config.muted, 120);
    text(ctx, timeLabel(opts.duration), rail.x + rail.width, rail.y - 33, 19, config.muted, 120, "right");
    rounded(ctx, rail.x, rail.y, rail.width, 4, 2);
    ctx.fillStyle = rgba(config.ink, .17);
    ctx.fill();
    if (amount > 0) {
      rounded(ctx, rail.x, rail.y, Math.max(4, rail.width * amount), 4, 2);
      ctx.fillStyle = config.accent;
      ctx.fill();
      ctx.beginPath();
      ctx.arc(rail.x + rail.width * amount, rail.y + 2, 5, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  function reel(ctx, x, y, seconds, accent) {
    ctx.save();
    ctx.translate(x, y);
    ctx.fillStyle = "#171c1a";
    ctx.beginPath();
    ctx.arc(0, 0, 102, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "#566052";
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.rotate(seconds * Math.PI / 4);
    for (let tooth = 0; tooth < 6; tooth++) {
      const angle = tooth * Math.PI / 3;
      ctx.save();
      ctx.rotate(angle);
      rounded(ctx, 25, -10, 49, 20, 6);
      ctx.fillStyle = "#9b9981";
      ctx.fill();
      ctx.restore();
    }
    ctx.beginPath();
    ctx.arc(0, 0, 24, 0, Math.PI * 2);
    ctx.fillStyle = accent;
    ctx.fill();
    ctx.beginPath();
    ctx.arc(0, 0, 11, 0, Math.PI * 2);
    ctx.fillStyle = "#202722";
    ctx.fill();
    ctx.restore();
  }

  function cassette(ctx, config, opts) {
    const box = config.motion;
    ctx.save();
    ctx.shadowColor = "rgba(0,0,0,.42)";
    ctx.shadowBlur = 36;
    ctx.shadowOffsetY = 20;
    const shell = ctx.createLinearGradient(box.x, box.y, box.x, box.y + box.height);
    shell.addColorStop(0, "#b9b29b");
    shell.addColorStop(.08, "#92927d");
    shell.addColorStop(1, "#6b7360");
    rounded(ctx, box.x, box.y, box.width, box.height, 38);
    ctx.fillStyle = shell;
    ctx.fill();
    ctx.restore();
    rounded(ctx, 118, 228, 864, 564, 28);
    ctx.strokeStyle = "#d3c9ad";
    ctx.lineWidth = 2;
    ctx.stroke();
    rounded(ctx, 140, 246, 820, 444, 20);
    ctx.fillStyle = "#d9cfad";
    ctx.fill();
    ctx.fillStyle = "#ad6549";
    ctx.fillRect(142, 446, 816, 28);
    ctx.fillStyle = "#766b50";
    ctx.fillRect(142, 478, 816, 12);
    rounded(ctx, 202, 490, 644, 170, 84);
    ctx.fillStyle = "#444e40";
    ctx.fill();
    reel(ctx, 350, 575, opts.seconds, config.accent);
    reel(ctx, 700, 575, opts.seconds, config.accent);
    rounded(ctx, 495, 545, 60, 54, 5);
    ctx.fillStyle = "#151e18";
    ctx.fill();
    text(ctx, String(Math.floor(opts.seconds)).padStart(4, "0"), 525, 561, 18, "#bfc4a2", 56, "center", 600);
    ctx.beginPath();
    ctx.moveTo(316, 732);
    ctx.lineTo(784, 732);
    ctx.lineTo(838, 790);
    ctx.lineTo(262, 790);
    ctx.closePath();
    ctx.fillStyle = "#4a5345";
    ctx.fill();
    for (const x of [144, 956]) {
      for (const y of [254, 766]) {
        ctx.fillStyle = "#a8ab94";
        ctx.beginPath();
        ctx.arc(x, y, 10, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "#4a5445";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(x - 5, y);
        ctx.lineTo(x + 5, y);
        ctx.stroke();
      }
    }
  }

  function spectrum(ctx, config, opts) {
    const box = config.cover;
    const cx = box.x + box.width / 2;
    const cy = box.y + box.height / 2;
    const radius = box.width / 2 + 24;
    ctx.save();
    const halo = ctx.createRadialGradient(cx, cy, radius - 20, cx, cy, radius + 75);
    halo.addColorStop(0, rgba(config.accent, .10));
    halo.addColorStop(1, rgba(config.accent, 0));
    ctx.fillStyle = halo;
    ctx.beginPath();
    ctx.arc(cx, cy, radius + 75, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = rgba(config.accent, .27);
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(cx, cy, radius - 8, 0, Math.PI * 2);
    ctx.stroke();
    ctx.lineCap = "round";
    ctx.lineWidth = 6;
    for (let bin = 0; bin < 48; bin++) {
      const angle = bin / 48 * Math.PI * 2 - Math.PI / 2;
      const level = Math.max(0, Math.min(1, Number(opts.spectrum?.[bin]) || 0));
      const length = 6 + 58 * level;
      ctx.strokeStyle = rgba(config.accent, .35 + level * .65);
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(angle) * radius, cy + Math.sin(angle) * radius);
      ctx.lineTo(cx + Math.cos(angle) * (radius + length), cy + Math.sin(angle) * (radius + length));
      ctx.stroke();
    }
    ctx.restore();
  }

  function draw(ctx, project, opts) {
    const config = configurations[project.theme];
    if (!config) return;
    ctx.save();
    ctx.globalAlpha = 1;
    ctx.filter = "none";
    ctx.textAlign = "left";
    ctx.textBaseline = "top";
    background(ctx, project, config);
    const group = (key, painter) => root.SongcutLayout.drawGroup(ctx, project, key, painter);
    if (project.theme === "cassette-player") group("motion", () => cassette(ctx, config, opts));
    if (project.theme === "waveform-player") group("motion", () => spectrum(ctx, config, opts));
    group("cover", () => cover(ctx, project, config, opts));
    group("info", () => songInfo(ctx, project, config, opts));
    group("lyrics", () => lyrics(ctx, project, config, opts.demoLyrics || opts));
    group("progress", () => progress(ctx, config, opts));
    ctx.restore();
  }

  const api = { setConfig, supports, draw, lyrics };
  root.SongcutPlayerStyles = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
