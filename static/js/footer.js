// Footer film: a reel feeds out a tape of lesson pictures, the tape loops and
// breaks into dots, and the dots write "Tapeflicker". The dots move away from
// the mouse with the same spring as the logo on the home page.
// The home page replaces its <x-dc> block with a fresh copy after loading, so wait
// for the footer that stays.
(function wait() {
  const film = document.getElementById('tf-foot-film');
  if (film && !film.closest('x-dc')) footer(film);
  else requestAnimationFrame(wait);
})();

function footer(cv) {
  const progress = document.getElementById('tf-scroll-progress');
  const onScroll = () => {
    const d = document.documentElement, max = d.scrollHeight - innerHeight;
    progress.style.width = (max > 0 ? d.scrollTop / max * 100 : 0) + '%';
  };
  addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.getElementById('tf-back-to-top').addEventListener('click', () =>
    scrollTo({ top: 0, behavior: still ? 'auto' : 'smooth' }));

  const c = cv.getContext('2d');
  const TAU = Math.PI * 2, STEP = 2, FRAMES = 16, NAME = 'Tapeflicker';
  const FLIGHT = 1.8;   // seconds a dot takes from the tape to its letter
  const STAY = 50;      // most seconds it rests there before it is sent out again
  const mod = (a, b) => ((a % b) + b) % b;
  const ease = e => e * e * (3 - 2 * e);
  const film = new Image();
  const ink = '#38383F', bg = '#000', colors = ['#2997FF', '#2997FF', '#0A84FF', '#F5F5F7', '#7D7FFF'];
  let D, w, H, geo, dots = [];
  let time = 0, last = 0, seen = false, ready = false, mouse = null;

  // Points every STEP px along a curve, each with its direction
  function measure(fn) {
    const out = [], N = 6000;
    let p = fn(0), acc = 0;
    for (let i = 1; i <= N; i++) {
      const q = fn(i / N);
      acc += Math.hypot(q[0] - p[0], q[1] - p[1]);
      if (acc >= STEP) { acc -= STEP; out.push([q[0], q[1], Math.atan2(q[1] - p[1], q[0] - p[0])]); }
      p = q;
    }
    return out;
  }

  // The name in dots, sized so that its drawn letters are exactly `width` wide
  function letters(width, gap) {
    const k = document.createElement('canvas');
    let x = k.getContext('2d', { willReadFrequently: true });
    const set = size => { x.font = `600 ${size}px Sora, sans-serif`; x.letterSpacing = size * .012 + 'px'; return x.measureText(NAME); };
    let m = set(200);
    const size = 200 * width / (m.actualBoundingBoxLeft + m.actualBoundingBoxRight);
    m = set(size);
    const left = m.actualBoundingBoxLeft, up = m.actualBoundingBoxAscent, tall = up + m.actualBoundingBoxDescent;
    k.width = Math.ceil(width); k.height = Math.ceil(tall);
    x = k.getContext('2d', { willReadFrequently: true });
    set(size); x.fillText(NAME, left, up);
    const px = x.getImageData(0, 0, k.width, k.height).data, at = [];
    for (let j = gap / 2; j < k.height; j += gap)
      for (let i = gap / 2; i < k.width; i += gap)
        if (px[((j | 0) * k.width + (i | 0)) * 4 + 3] > 120) at.push([i, j]);
    return { at, tall };
  }

  function layout() {
    D = Math.min(2, devicePixelRatio || 1);
    w = cv.clientWidth; H = cv.clientHeight;
    cv.width = w * D; cv.height = H * D;
    const small = innerWidth < 560;
    const side = small ? 20 : Math.max(24, (w - 1240) / 2 + 24), wide = w - side * 2;
    const k = small ? wide / 335 : wide / 1192;
    const r = (small ? 54 : 92) * k, h = (small ? 15.5 : 24) * k, R = (small ? 38 : 53) * k;
    const nameW = small ? wide : wide * .54, gap = small ? Math.max(2.4, 2.6 * k) : Math.max(2.6, 4.2 * k);
    const { at, tall } = letters(nameW, gap);
    const ox = w - side - nameW, oy = small ? H - tall - 4 : H / 2 - tall * .5;
    const cx = side + r, cy = small ? 20 * k + r : H / 2 + 6 * k;
    const y0 = cy + r - h - 1, lx = small ? w * .53 : cx + r + 104 * k;
    const ex = small ? w - side - 14 : ox - 26 * k, drift = R * .9, wave = (small ? 6 : 16) * k;
    const pts = measure(t => {
      if (t < 1 / 3) { const e = t * 3; return [cx + (lx - cx) * e, y0 - wave * Math.sin(Math.PI * e) ** 2]; }
      if (t < 2 / 3) { const e = t * 3 - 1, a = e * TAU; return [lx + Math.sin(a) * R + e * drift, y0 - R + Math.cos(a) * R]; }
      const e = t * 3 - 2;
      return [lx + drift + e * (ex - lx - drift), y0 - e ** 1.8 * (small ? 10 : 20) * k];
    });
    geo = { r, h, cx, cy, pts, gap, end: pts[pts.length - 1], reach: small ? 48 * k : 80 * k };
    const old = dots;
    dots = at.map(([x, y], i) => ({
      tx: ox + x, ty: oy + y, x: ox + x, y: oy + y, vx: 0, vy: 0,
      hue: Math.random() * 5 | 0, bend: (Math.random() - .5) * 90 * k,
      // first time: they all pour out of the tape; after a resize they stay in place
      age: old.length || still ? FLIGHT : -Math.random() * 2.6 - x / nameW * .8,
      life: FLIGHT + 2 + STAY * Math.random()
    }));
    if (!old.length && !still) dots.forEach(launch);
  }

  function launch(p) {
    const [x, y, a] = geo.end, across = (Math.random() - .5) * geo.h * 1.7;
    p.sx = p.x = x - Math.sin(a) * across;
    p.sy = p.y = y + Math.cos(a) * across;
    p.vx = p.vy = 0;
  }

  function move(p, dt) {
    p.age += dt;
    if (p.age > p.life) { p.age = 0; launch(p); }
    if (p.age < 0) return;
    let x = p.tx, y = p.ty;
    if (p.age < FLIGHT && p.sx !== undefined) {
      const e = p.age / FLIGHT, z = ease(e);
      x = p.sx + (p.tx - p.sx) * z;
      y = p.sy + (p.ty - p.sy) * z + Math.sin(Math.PI * e) * p.bend;
    }
    p.vx += (x - p.x) * .035; p.vy += (y - p.y) * .035;
    if (mouse) {
      const dx = p.x - mouse[0], dy = p.y - mouse[1], d = Math.hypot(dx, dy) || 1;
      if (d < geo.reach) {
        const f = (1 - d / geo.reach) * 5.5;
        p.vx += dx / d * f; p.vy += dy / d * f;
      }
    }
    p.vx *= .82; p.vy *= .82;
    p.x += p.vx; p.y += p.vy;
  }

  function drawTape() {
    const { pts, h } = geo, off = time * 60, n = pts.length;
    const fw = h * 2.05, pitch = fw + h * .17, fh = h * 1.16, hole = h * .62, W = film.naturalWidth / FRAMES;
    const at = i => { const [x, y, a] = pts[i], co = Math.cos(a) * D, si = Math.sin(a) * D; c.setTransform(co, si, -si, co, x * D, y * D); };
    // the black base runs a few steps ahead, so it never draws lines over the pictures
    for (let i = -4; i < n; i++) {
      if (i + 4 < n) { at(i + 4); c.fillStyle = ink; c.fillRect(-.4, -h, 3.3, h * 2); }
      if (i < 0) continue;
      at(i);
      const s = i * STEP - off, u = mod(s, pitch);
      if (mod(s, hole) < hole * .45) { c.fillStyle = bg; c.fillRect(0, -h * .88, 2.9, h * .17); c.fillRect(0, h * .71, 2.9, h * .17); }
      if (u < fw) {
        const dw = Math.min(2.9, fw - u), k = W / fw;
        c.drawImage(film, mod(Math.floor(s / pitch), FRAMES) * W + u * k, 0, dw * k, film.naturalHeight, 0, -fh / 2, dw, fh);
      }
    }
    c.setTransform(D, 0, 0, D, 0, 0);
  }

  function drawReel() {
    const { cx, cy, r } = geo, disc = (x, y, q) => { c.beginPath(); c.arc(x, y, q, 0, TAU); c.fill(); };
    c.save(); c.translate(cx, cy);
    c.fillStyle = bg; disc(0, 0, r - 1);
    c.rotate(-time * 60 / r);
    c.fillStyle = ink; c.beginPath(); c.arc(0, 0, r, 0, TAU);
    for (let i = 0; i < 5; i++) {
      const x = Math.cos(i * TAU / 5) * r * .59, y = Math.sin(i * TAU / 5) * r * .59;
      c.moveTo(x + r * .245, y); c.arc(x, y, r * .245, 0, TAU, true);
    }
    c.fill('evenodd');
    // neon blue: light spreads from both sides of the ring and out of the centre
    const glow = (from, to, stops) => {
      const g = c.createRadialGradient(0, 0, from, 0, 0, to);
      for (const [at, a] of stops) g.addColorStop(at, `rgba(0, 110, 255, ${a})`);
      c.fillStyle = g; disc(0, 0, to);
    };
    c.globalCompositeOperation = 'lighter';
    glow(r * .6, r * 1.22, [[0, 0], [.25, .12], [.42, .45], [.5, .95], [.58, .45], [.75, .14], [1, 0]]);
    glow(r * .1, r * .56, [[0, 1], [.22, .8], [.4, .38], [.68, .1], [1, 0]]);
    c.globalCompositeOperation = 'source-over';
    c.strokeStyle = '#1E90FF'; c.lineWidth = r * .04; c.beginPath(); c.arc(0, 0, r * .91, 0, TAU); c.stroke();
    c.fillStyle = '#1E90FF'; disc(0, 0, r * .2);
    c.fillStyle = bg; disc(0, 0, r * .055);
    for (let i = 0; i < 3; i++) { c.rotate(TAU / 3); c.fillRect(-r * .022, -r * .15, r * .044, r * .09); }
    c.restore();
  }

  function draw() {
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, cv.width, cv.height);
    drawTape();
    drawReel();
    const size = geo.gap * .47;
    colors.forEach((color, hue) => {
      c.fillStyle = color; c.beginPath();
      for (const p of dots) if (p.hue === hue && p.age >= 0) { c.moveTo(p.x + size, p.y); c.arc(p.x, p.y, size, 0, TAU); }
      c.fill();
    });
  }

  let owed = 0;
  function tick(now) {
    if (!seen) return;
    const dt = Math.min(.05, (now - last) / 1000);
    last = now; time += dt; owed += dt * 60;
    while (owed >= 1) { for (const p of dots) move(p, 1 / 60); owed--; }   // same speed on every screen
    draw();
    requestAnimationFrame(tick);
  }

  const point = e => { const b = cv.getBoundingClientRect(); mouse = [e.clientX - b.left, e.clientY - b.top]; };
  cv.addEventListener('pointermove', point);
  cv.addEventListener('pointerdown', point);
  for (const e of ['pointerleave', 'pointercancel']) cv.addEventListener(e, () => { mouse = null; });

  async function start() {
    film.src = cv.dataset.film;
    await Promise.all([film.decode(), document.fonts.load('600 100px Sora', NAME).catch(() => {})]);
    while (!cv.clientWidth) await new Promise(requestAnimationFrame);   // the page can still be 0 wide while it opens
    layout(); draw();
    ready = true;
  }
  let starting, near = false;
  new IntersectionObserver(async es => {
    near = es[es.length - 1].isIntersecting;
    if (near) await (starting = starting || start());
    if (still) return;
    if (near && !seen) { seen = true; last = performance.now(); requestAnimationFrame(tick); }
    if (!near) seen = false;
  }).observe(cv);

  let width = innerWidth;
  addEventListener('resize', () => {
    if (!ready || innerWidth === width) return;   // phones resize when the address bar hides
    width = innerWidth; layout(); draw();
  });
}
