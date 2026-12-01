/* Ripe Orb – a squishy, pokeable, voice-reactive blob drawn on canvas.
 *   const orb = new Orb(canvas, { face: true, size: 0.34 });
 *   orb.setMode("idle" | "listening" | "thinking" | "speaking");
 *   orb.setLevel(0..1);   // audio level drives wobble
 *   orb.onPoke = (count) => {};
 */
(function () {
  const TAU = Math.PI * 2;
  const PALETTES = {
    //        core            mid             edge            glow
    idle:      [[236, 255, 190], [185, 244, 92], [46, 170, 120], [185, 244, 92]],
    listening: [[255, 226, 214], [255, 120, 110], [196, 60, 140], [255, 107, 91]],
    thinking:  [[226, 220, 255], [155, 123, 255], [64, 72, 200], [155, 123, 255]],
    speaking:  [[214, 255, 244], [78, 224, 168], [40, 120, 210], [78, 224, 168]],
  };
  const lerp = (a, b, t) => a + (b - a) * t;
  const rgba = (c, a = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`;

  class Orb {
    constructor(canvas, opts = {}) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.opts = Object.assign({ face: true, size: 0.33, interactive: true, points: 72 }, opts);
      this.N = this.opts.points;
      this.off = new Float32Array(this.N);
      this.vel = new Float32Array(this.N);
      this.mode = "idle";
      this.level = 0;
      this.levelTarget = 0;
      this.colors = PALETTES.idle.map((c) => c.slice());
      this.squash = 0; // + = wide, - = tall
      this.squashV = 0;
      this.look = { x: 0, y: 0, tx: 0, ty: 0 };
      this.lastPointer = 0;
      this.blink = 1;
      this.nextBlink = performance.now() + 2000;
      this.squintUntil = 0;
      this.happyUntil = 0;
      this.pokes = 0;
      this.particles = [];
      this.t = Math.random() * 100;
      this.last = performance.now();
      this.onPoke = null;

      this._resize = this._resize.bind(this);
      this._frame = this._frame.bind(this);
      new ResizeObserver(this._resize).observe(canvas);
      this._resize();

      if (this.opts.interactive) {
        canvas.addEventListener("pointerdown", (e) => {
          const r = canvas.getBoundingClientRect();
          this.poke(e.clientX - r.left, e.clientY - r.top);
        });
      }
      window.addEventListener("pointermove", (e) => {
        const r = canvas.getBoundingClientRect();
        if (!r.width) return;
        const dx = (e.clientX - (r.left + r.width / 2)) / (r.width / 2);
        const dy = (e.clientY - (r.top + r.height / 2)) / (r.height / 2);
        this.look.tx = Math.max(-1, Math.min(1, dx));
        this.look.ty = Math.max(-1, Math.min(1, dy));
        this.lastPointer = performance.now();
      }, { passive: true });

      requestAnimationFrame(this._frame);
    }

    setMode(mode) {
      if (!PALETTES[mode] || mode === this.mode) return;
      this.mode = mode;
      this.squashV += 0.05; // little bounce on state change
    }

    setLevel(v) {
      this.levelTarget = Math.max(0, Math.min(1, v || 0));
    }

    poke(px, py) {
      const { cx, cy, R } = this;
      const dx = px - cx, dy = py - cy;
      const d = Math.hypot(dx, dy);
      if (d > R * 1.35) return false;
      const ang = Math.atan2(dy, dx);
      const strength = 0.16 * (0.6 + 0.4 * Math.min(1, d / R));
      for (let i = 0; i < this.N; i++) {
        let delta = Math.abs(((i / this.N) * TAU - ang + TAU * 1.5) % TAU - Math.PI);
        const f = Math.exp(-(delta * delta) / (2 * 0.32 * 0.32));
        this.vel[i] -= strength * f;
      }
      this.squashV += (Math.abs(dx) > Math.abs(dy) ? -1 : 1) * 0.07;
      this.squintUntil = performance.now() + 380;
      this.happyUntil = performance.now() + 1600;
      this.look.tx = Math.cos(ang) * 0.6;
      this.look.ty = Math.sin(ang) * 0.6;
      this.lastPointer = performance.now();
      this._burst(cx + Math.cos(ang) * R * 0.95, cy + Math.sin(ang) * R * 0.95, ang);
      this.pokes++;
      if (navigator.vibrate) navigator.vibrate(10);
      if (this.onPoke) this.onPoke(this.pokes);
      return true;
    }

    _burst(x, y, ang) {
      for (let i = 0; i < 14; i++) {
        const a = ang + (Math.random() - 0.5) * 1.8;
        const s = 1.5 + Math.random() * 3.5;
        this.particles.push({
          x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s,
          life: 1, r: 1.5 + Math.random() * 3, c: this.colors[Math.random() < 0.5 ? 0 : 1].slice(),
        });
      }
    }

    _resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const { clientWidth: w, clientHeight: h } = this.canvas;
      if (!w || !h) return;
      this.w = w; this.h = h; this.dpr = dpr;
      this.canvas.width = Math.round(w * dpr);
      this.canvas.height = Math.round(h * dpr);
    }

    _physics(now) {
      // Fixed-step jelly simulation: springs + neighbour coupling = travelling waves.
      const k = 0.075, damp = 0.86, couple = 0.22;
      const N = this.N, off = this.off, vel = this.vel;
      for (let i = 0; i < N; i++) {
        const l = off[(i - 1 + N) % N], r = off[(i + 1) % N];
        vel[i] += -k * off[i] + couple * ((l + r) / 2 - off[i]);
        vel[i] *= damp;
      }
      for (let i = 0; i < N; i++) off[i] += vel[i];
      this.squashV += -0.08 * this.squash;
      this.squashV *= 0.88;
      this.squash += this.squashV;

      this.level = lerp(this.level, this.levelTarget, this.levelTarget > this.level ? 0.35 : 0.12);

      // Eyes: follow pointer, otherwise wander.
      if (now - this.lastPointer > 3500) {
        this.look.tx = Math.sin(this.t * 0.31) * 0.5;
        this.look.ty = Math.cos(this.t * 0.23) * 0.3;
      }
      if (this.mode === "thinking") {
        this.look.tx = Math.cos(this.t * 2.2) * 0.6;
        this.look.ty = -0.5 + Math.sin(this.t * 2.2) * 0.2;
      }
      this.look.x = lerp(this.look.x, this.look.tx, 0.12);
      this.look.y = lerp(this.look.y, this.look.ty, 0.12);

      // Blinking
      if (now > this.nextBlink) {
        this.blinkStart = now;
        this.nextBlink = now + 2200 + Math.random() * 3500;
      }
      const bt = this.blinkStart ? (now - this.blinkStart) / 160 : 2;
      this.blink = bt < 1 ? Math.abs(1 - bt * 2) : 1;

      // Colour transition
      const target = PALETTES[this.mode];
      for (let j = 0; j < 4; j++)
        for (let c = 0; c < 3; c++) this.colors[j][c] = lerp(this.colors[j][c], target[j][c], 0.06);

      // Particles
      this.particles = this.particles.filter((p) => {
        p.x += p.vx; p.y += p.vy; p.vx *= 0.94; p.vy *= 0.94; p.vy += 0.04; p.life -= 0.025;
        return p.life > 0;
      });
    }

    _frame(now) {
      requestAnimationFrame(this._frame);
      if (!this.w || !this.canvas.offsetParent) return; // hidden – skip work
      const dt = Math.min(50, now - this.last);
      this.last = now;
      this.t += dt / 1000;
      // Step physics at ~60Hz regardless of display rate.
      this._acc = (this._acc || 0) + dt;
      while (this._acc >= 16) { this._physics(now); this._acc -= 16; }
      this._draw(now);
    }

    _shape() {
      const { N, t, mode, level } = this;
      const base = Math.min(this.w, this.h) * this.opts.size;
      const breath = Math.sin(t * 1.6) * 0.015;
      const R = base * (1 + breath + level * 0.16);
      this.cx = this.w / 2;
      this.cy = this.h / 2;
      this.R = base;
      let amp = 1;
      if (mode === "listening") amp = 1.2 + level * 5;
      else if (mode === "speaking") amp = 1.1 + level * 4;
      else if (mode === "thinking") amp = 1.8;
      const sx = 1 + this.squash, sy = 1 - this.squash;
      const pts = [];
      for (let i = 0; i < N; i++) {
        const a = (i / N) * TAU;
        let n =
          Math.sin(a * 3 + t * 1.3) * 0.03 +
          Math.sin(a * 5 - t * 1.9) * 0.018 +
          Math.sin(a * 2 + t * 0.7) * 0.025;
        if (mode === "thinking") n += Math.sin(a * 6 - t * 5) * 0.02;
        const r = R * (1 + n * amp + this.off[i]);
        pts.push([this.cx + Math.cos(a) * r * sx, this.cy + Math.sin(a) * r * sy]);
      }
      return { pts, R };
    }

    _path(ctx, pts) {
      const n = pts.length;
      ctx.beginPath();
      const mid = (p, q) => [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2];
      let m = mid(pts[n - 1], pts[0]);
      ctx.moveTo(m[0], m[1]);
      for (let i = 0; i < n; i++) {
        const p = pts[i], q = pts[(i + 1) % n];
        m = mid(p, q);
        ctx.quadraticCurveTo(p[0], p[1], m[0], m[1]);
      }
      ctx.closePath();
    }

    _draw(now) {
      const ctx = this.ctx;
      const [core, midC, edge, glow] = this.colors;
      ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
      ctx.clearRect(0, 0, this.w, this.h);
      const { pts, R } = this._shape();
      const { cx, cy } = this;

      // Aura
      const auraR = R * (1.9 + this.level * 0.8);
      const aura = ctx.createRadialGradient(cx, cy, R * 0.6, cx, cy, auraR);
      aura.addColorStop(0, rgba(glow, 0.28 + this.level * 0.25));
      aura.addColorStop(1, rgba(glow, 0));
      ctx.fillStyle = aura;
      ctx.fillRect(0, 0, this.w, this.h);

      // Body
      ctx.save();
      ctx.shadowColor = rgba(glow, 0.55);
      ctx.shadowBlur = R * 0.5;
      this._path(ctx, pts);
      const body = ctx.createRadialGradient(cx - R * 0.35, cy - R * 0.4, R * 0.05, cx, cy, R * 1.2);
      body.addColorStop(0, rgba(core));
      body.addColorStop(0.45, rgba(midC));
      body.addColorStop(1, rgba(edge));
      ctx.fillStyle = body;
      ctx.fill();
      ctx.restore();

      // Iridescent sheen (rotating conic gradient, clipped to body)
      ctx.save();
      this._path(ctx, pts);
      ctx.clip();
      if (ctx.createConicGradient) {
        const cg = ctx.createConicGradient(this.t * 0.6, cx, cy);
        cg.addColorStop(0, "rgba(255,255,255,0)");
        cg.addColorStop(0.25, "rgba(155,123,255,0.35)");
        cg.addColorStop(0.5, "rgba(255,255,255,0)");
        cg.addColorStop(0.75, "rgba(78,224,200,0.3)");
        cg.addColorStop(1, "rgba(255,255,255,0)");
        ctx.globalCompositeOperation = "soft-light";
        ctx.fillStyle = cg;
        ctx.fillRect(cx - R * 2, cy - R * 2, R * 4, R * 4);
        ctx.globalCompositeOperation = "source-over";
      }
      // Rim light
      const rim = ctx.createRadialGradient(cx, cy, R * 0.75, cx, cy, R * 1.15);
      rim.addColorStop(0, "rgba(255,255,255,0)");
      rim.addColorStop(1, "rgba(255,255,255,0.22)");
      ctx.fillStyle = rim;
      ctx.fillRect(cx - R * 2, cy - R * 2, R * 4, R * 4);
      // Specular highlight
      const hx = cx - R * 0.38, hy = cy - R * 0.45;
      const hl = ctx.createRadialGradient(hx, hy, 0, hx, hy, R * 0.45);
      hl.addColorStop(0, "rgba(255,255,255,0.75)");
      hl.addColorStop(1, "rgba(255,255,255,0)");
      ctx.fillStyle = hl;
      ctx.beginPath();
      ctx.ellipse(hx, hy, R * 0.42, R * 0.3, -0.6, 0, TAU);
      ctx.fill();
      ctx.restore();

      if (this.opts.face) this._face(ctx, R, now);

      // Particles
      for (const p of this.particles) {
        ctx.fillStyle = rgba(p.c, p.life);
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r * p.life, 0, TAU);
        ctx.fill();
      }
    }

    _face(ctx, R, now) {
      const ink = "rgba(12, 24, 14, 0.88)";
      const lx = this.look.x * R * 0.16;
      const ly = this.look.y * R * 0.12;
      const fx = this.cx + lx + this.squash * 0;
      const fy = this.cy - R * 0.04 + ly;
      const gap = R * 0.27 * (1 + this.squash);
      const squint = now < this.squintUntil;
      ctx.save();
      ctx.fillStyle = ink;
      ctx.strokeStyle = ink;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";

      if (squint) {
        // >  <
        ctx.lineWidth = R * 0.07;
        const s = R * 0.09;
        ctx.beginPath();
        ctx.moveTo(fx - gap - s, fy - s); ctx.lineTo(fx - gap + s * 0.6, fy); ctx.lineTo(fx - gap - s, fy + s);
        ctx.moveTo(fx + gap + s, fy - s); ctx.lineTo(fx + gap - s * 0.6, fy); ctx.lineTo(fx + gap + s, fy + s);
        ctx.stroke();
      } else {
        const ew = R * 0.11;
        const eh = R * 0.17 * Math.max(0.08, this.blink) * (this.mode === "listening" ? 1.12 : 1);
        for (const side of [-1, 1]) {
          const ex = fx + side * gap;
          ctx.beginPath();
          ctx.ellipse(ex, fy, ew, eh, 0, 0, TAU);
          ctx.fill();
          if (this.blink > 0.5) {
            ctx.fillStyle = "rgba(255,255,255,0.9)";
            ctx.beginPath();
            ctx.arc(ex + ew * 0.35, fy - eh * 0.4, ew * 0.32, 0, TAU);
            ctx.fill();
            ctx.fillStyle = ink;
          }
        }
      }

      // Mouth
      const my = fy + R * 0.25;
      if (this.mode === "speaking") {
        const open = R * (0.03 + this.level * 0.14);
        ctx.beginPath();
        ctx.ellipse(fx, my, R * 0.1, open, 0, 0, TAU);
        ctx.fill();
      } else if (this.mode === "thinking") {
        ctx.lineWidth = R * 0.05;
        ctx.beginPath();
        ctx.moveTo(fx - R * 0.06, my); ctx.lineTo(fx + R * 0.06, my);
        ctx.stroke();
      } else {
        const happy = now < this.happyUntil || this.mode === "listening";
        ctx.lineWidth = R * 0.055;
        ctx.beginPath();
        const w = happy ? R * 0.13 : R * 0.08;
        ctx.arc(fx, my - w * 0.6, w, Math.PI * 0.2, Math.PI * 0.8);
        ctx.stroke();
      }
      // Blush
      ctx.fillStyle = "rgba(255, 110, 120, 0.28)";
      for (const side of [-1, 1]) {
        ctx.beginPath();
        ctx.ellipse(fx + side * gap * 1.55, fy + R * 0.16, R * 0.09, R * 0.05, 0, 0, TAU);
        ctx.fill();
      }
      ctx.restore();
    }
  }

  window.Orb = Orb;
})();
