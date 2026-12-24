// Draws the Flick certificate on every <canvas data-certificate="id of its JSON">.
// The film strip is made from the pictures of that course's own lessons.
(() => {
  const src = document.currentScript.dataset;
  const W = 1188, H = 840, TEXT = 590; // TEXT: room on the left of Flick
  const FUN = 'CertLilita, "Nirmala UI", sans-serif', PLAIN = 'CertSora, "Nirmala UI", sans-serif';

  const image = (url) => new Promise((done) => {
    if (!url) return done(null);
    const img = new Image();
    img.crossOrigin = 'anonymous'; // without this the certificate could not be downloaded
    img.onload = () => done(img);
    img.onerror = () => done(null);
    img.src = url;
  });
  const font = (name, url, weight) => new FontFace(name, `url(${url})`, { weight }).load()
    .then((f) => document.fonts.add(f)).catch(() => {});
  const shared = Promise.all([
    image(src.flick), image(src.mark),
    font('CertLilita', src.lilita, '400'), font('CertSora', src.sora, '400'), font('CertSora', src.soraBold, '800'),
  ]);

  function wrap(c, text, width) {
    const lines = [];
    let line = '';
    for (const word of text.split(/\s+/)) {
      const next = line ? `${line} ${word}` : word;
      if (line && c.measureText(next).width > width) { lines.push(line); line = word; } else line = next;
    }
    return [...lines, line];
  }

  // Largest size at which the text fits in `rows` lines. y is the first baseline; returns the last one.
  function fit(c, text, y, size, min, rows, colour) {
    let lines;
    for (; ; size -= 2) {
      c.font = `400 ${size}px ${FUN}`;
      lines = wrap(c, text, TEXT);
      if ((lines.length <= rows && lines.every((l) => c.measureText(l).width <= TEXT)) || size <= min) break;
    }
    if (lines.length > rows) { lines.length = rows; lines[rows - 1] += '…'; }
    c.fillStyle = colour;
    lines.forEach((l, i) => c.fillText(l, 64, y + i * size * 1.08, TEXT));
    return y + (lines.length - 1) * size * 1.08;
  }

  function cover(c, img, x, y, w, h) {
    const k = Math.max(w / img.width, h / img.height), sw = w / k, sh = h / k;
    c.drawImage(img, (img.width - sw) / 2, (img.height - sh) / 2, sw, sh, x, y, w, h);
  }

  function film(c, frames) {
    const MAX = 16, WIDE = 9;
    // Long courses: 16 pictures spread evenly over the course. Short ones: the tape repeats.
    if (frames.length > MAX) frames = Array.from({ length: MAX }, (_, i) => frames[Math.round(i * (frames.length - 1) / (MAX - 1))]);
    const n = frames.length ? Math.max(frames.length, WIDE) : 0;
    c.save();
    c.translate(W / 2, 756); c.rotate(-1.6 * Math.PI / 180); c.translate(-W / 2, -56);
    c.fillStyle = '#17172b'; c.fillRect(-30, 0, W + 60, 112);
    c.fillStyle = '#a9adf7';
    for (let x = -24; x < W + 30; x += 24) { c.fillRect(x, 6, 11, 9); c.fillRect(x, 97, 11, 9); }
    const gap = 7, w = (W - 24 - gap * (n - 1)) / n;
    for (let i = 0; i < n; i++) {
      const f = frames[i % frames.length], x = 12 + i * (w + gap);
      c.save();
      c.beginPath(); c.roundRect(x, 21, w, 70, 3); c.clip();
      if (f.img) cover(c, f.img, x, 21, w, 70);
      else { // no picture: a numbered frame with the lesson's name
        c.fillStyle = ['#0071e3', '#e9691f', '#14854a', '#3a3dbb'][f.no % 4]; c.fillRect(x, 21, w, 70);
        c.fillStyle = '#fff'; c.textAlign = 'center';
        c.font = `400 30px ${FUN}`; c.fillText(f.no, x + w / 2, 56);
        c.font = `400 9px ${PLAIN}`;
        wrap(c, f.title, w - 8).slice(0, 2).forEach((l, k) => c.fillText(l, x + w / 2, 71 + k * 11, w - 8));
      }
      c.restore();
    }
    c.restore();
  }

  async function draw(canvas) {
    const d = JSON.parse(document.getElementById(canvas.dataset.certificate).textContent);
    const [[flick, mark], coverImg, ...pictures] = await Promise.all([shared, image(d.cover), ...d.lessons.map((l) => image(l.picture))]);
    const s = Number(canvas.dataset.scale);
    canvas.width = W * s; canvas.height = H * s;
    const c = canvas.getContext('2d');
    c.scale(s, s); c.imageSmoothingQuality = 'high'; c.textBaseline = 'alphabetic';
    const circle = (x, y, r) => { c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); };

    c.fillStyle = '#5558dd'; c.fillRect(0, 0, W, H);
    c.fillStyle = '#7073e8'; circle(1090, 120, 92); circle(742, 60, 44); circle(1150, 395, 40);
    c.fillStyle = '#3a3dbb'; c.fillRect(0, 588, W, 24);
    c.fillStyle = '#a9adf7'; c.fillRect(0, 610, W, 230);
    c.fillStyle = '#8286e6'; c.beginPath(); c.ellipse(940, 668, 215, 24, 0, 0, 7); c.fill();
    film(c, d.lessons.map((l, i) => ({ img: pictures[i] || coverImg, title: l.title, no: i + 1 })));
    if (flick) { const w = 556 * flick.width / flick.height; c.drawImage(flick, W - 28 - w, 128, w, 556); }

    c.fillStyle = '#fff'; c.beginPath(); c.roundRect(64, 48, 206, 56, 14); c.fill();
    if (mark) c.drawImage(mark, 76, 58, 36 * mark.width / mark.height, 36);
    c.fillStyle = '#23272f'; c.font = `800 21px ${PLAIN}`; c.fillText('Tapeflicker', 126, 84);

    const line = (text, y, size = 20) => { c.fillStyle = '#fff'; c.font = `400 ${size}px ${PLAIN}`; c.fillText(text, 66, y, TEXT); };
    c.fillStyle = '#fff'; c.font = `400 104px ${FUN}`; c.fillText('You did it!', 64, 226);
    line('This certificate of completion belongs to', 288);
    // A long name goes on two smaller lines; it must never be cut short
    c.font = `400 40px ${FUN}`;
    if (c.measureText(d.name).width <= TEXT) fit(c, d.name, 364, 66, 40, 1, '#ffc14d');
    else fit(c, d.name, 340, 40, 20, 2, '#ffc14d');
    const n = d.lessons.length;
    line(n > 1 ? `who finished all ${n} lessons of` : 'who finished', 422);
    const end = fit(c, d.course, 474, 44, 26, 2, '#fff');
    line(`${d.date}    No. ${d.number}`, Math.max(end + 46, 536), 17);
    canvas.dispatchEvent(new Event('drawn'));
  }
  document.querySelectorAll('canvas[data-certificate]').forEach(draw);
})();
