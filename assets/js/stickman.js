/**
 * StickmanAnimator — side-profile 2D stickman animation engine
 * Draws a smooth looping stickman on an HTML5 Canvas for each RehabAI exercise.
 */

(function (global) {

  // ─── Colour Palette ──────────────────────────────────────────────────────────
  const PALETTE = {
    bg:       "rgba(15, 23, 42, 0)",   // transparent — card bg shows through
    grid:     "rgba(125, 211, 252, 0.06)",
    bone:     "rgba(125, 211, 252, 0.85)",
    boneGlow: "rgba(125, 211, 252, 0.18)",
    joint:    "#ffffff",
    jointRim: "#7dd3fc",
    head:     "#dbeafe",
    accent:   "#22c55e",
    label:    "rgba(255,255,255,0.55)",
  };

  // ─── Joint layout (side-profile, canvas 260×320) ─────────────────────────────
  // Each joint is { x, y } in canvas pixels (origin = top-left).
  // All keyframes live in a [0..1] parametric unit then get scaled by drawJoints.

  // Normalised skeleton definition  (x: 0-1, y: 0-1 within view)
  function mk(x, y) { return { x, y }; }

  // ─── Exercise Keyframe Library ───────────────────────────────────────────────
  // Each exercise has two (or more) keyframe states; the animator lerps between them.
  //
  // Joints: head, neck, ls (left shoulder), le (left elbow), lw (left wrist),
  //         rs, re, rw, hip, lk (left knee), la (left ankle), rk, ra
  //
  // Side-profile: "left" side is the visible limb in front, "right" is behind.
  // We only draw one pair of arms/legs for clarity; the hidden side is offset.

  const EXERCISES = {

    // ── Assisted Squat ──────────────────────────────────────────────────────
    squat: {
      label: "Assisted Squat",
      fps: 60,
      cycleDuration: 2200,       // ms for one full up-down cycle
      keyframes: [
        // standing upright
        {
          t: 0,
          head: mk(0.50, 0.08),
          neck: mk(0.50, 0.18),
          ls:   mk(0.38, 0.26), le: mk(0.32, 0.38), lw: mk(0.34, 0.50),
          rs:   mk(0.62, 0.26), re: mk(0.68, 0.38), rw: mk(0.66, 0.50),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
        // deep squat
        {
          t: 1,
          head: mk(0.50, 0.22),
          neck: mk(0.50, 0.31),
          ls:   mk(0.36, 0.37), le: mk(0.26, 0.44), lw: mk(0.22, 0.54),
          rs:   mk(0.64, 0.37), re: mk(0.74, 0.44), rw: mk(0.78, 0.54),
          hip:  mk(0.50, 0.64),
          lk:   mk(0.34, 0.78), la: mk(0.36, 0.92),
          rk:   mk(0.66, 0.78), ra: mk(0.64, 0.92),
        },
      ],
    },

    // ── Straight Leg Raise ───────────────────────────────────────────────────
    leg_raise: {
      label: "Straight Leg Raise",
      cycleDuration: 2600,
      keyframes: [
        {
          t: 0,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.38, 0.26), le: mk(0.30, 0.38), lw: mk(0.28, 0.50),
          rs:   mk(0.62, 0.26), re: mk(0.70, 0.38), rw: mk(0.72, 0.50),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
        {
          t: 1,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.38, 0.26), le: mk(0.30, 0.38), lw: mk(0.28, 0.50),
          rs:   mk(0.62, 0.26), re: mk(0.70, 0.38), rw: mk(0.72, 0.50),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.28, 0.56), la: mk(0.22, 0.60), // raised leg forward
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
      ],
    },

    // ── Controlled Step-Up ───────────────────────────────────────────────────
    step_up: {
      label: "Controlled Step-Up",
      cycleDuration: 2400,
      keyframes: [
        {
          t: 0,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.40, 0.26), le: mk(0.35, 0.38), lw: mk(0.36, 0.48),
          rs:   mk(0.60, 0.26), re: mk(0.65, 0.38), rw: mk(0.64, 0.48),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
        {
          t: 1,
          head: mk(0.50, 0.06), neck: mk(0.50, 0.16),
          ls:   mk(0.40, 0.24), le: mk(0.35, 0.36), lw: mk(0.36, 0.46),
          rs:   mk(0.60, 0.24), re: mk(0.65, 0.36), rw: mk(0.64, 0.46),
          hip:  mk(0.50, 0.48),
          lk:   mk(0.37, 0.62), la: mk(0.37, 0.80), // raised step
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
      ],
    },

    // ── Forward Arm Raise ────────────────────────────────────────────────────
    arm_raise: {
      label: "Forward Arm Raise",
      cycleDuration: 2000,
      keyframes: [
        {
          t: 0,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.38, 0.26), le: mk(0.32, 0.40), lw: mk(0.30, 0.52),
          rs:   mk(0.62, 0.26), re: mk(0.68, 0.40), rw: mk(0.70, 0.52),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
        {
          t: 1,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.38, 0.26), le: mk(0.24, 0.20), lw: mk(0.16, 0.16), // arm raised
          rs:   mk(0.62, 0.26), re: mk(0.68, 0.40), rw: mk(0.70, 0.52),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
      ],
    },

    // ── Wall Push-Up ─────────────────────────────────────────────────────────
    wall_pushup: {
      label: "Wall Push-Up",
      cycleDuration: 2200,
      keyframes: [
        {
          t: 0,
          head: mk(0.46, 0.10), neck: mk(0.48, 0.20),
          ls:   mk(0.40, 0.28), le: mk(0.28, 0.26), lw: mk(0.18, 0.26),
          rs:   mk(0.56, 0.28), re: mk(0.44, 0.26), rw: mk(0.34, 0.26),
          hip:  mk(0.56, 0.52),
          lk:   mk(0.52, 0.72), la: mk(0.50, 0.92),
          rk:   mk(0.62, 0.72), ra: mk(0.64, 0.92),
        },
        {
          t: 1,
          head: mk(0.38, 0.12), neck: mk(0.40, 0.22),
          ls:   mk(0.40, 0.28), le: mk(0.22, 0.34), lw: mk(0.12, 0.34),
          rs:   mk(0.56, 0.28), re: mk(0.38, 0.34), rw: mk(0.28, 0.34),
          hip:  mk(0.56, 0.52),
          lk:   mk(0.52, 0.72), la: mk(0.50, 0.92),
          rk:   mk(0.62, 0.72), ra: mk(0.64, 0.92),
        },
      ],
    },

    // ── Side Arm Raise (Shoulder Abduction) ──────────────────────────────────
    shoulder_abduction: {
      label: "Side Arm Raise",
      cycleDuration: 2200,
      keyframes: [
        {
          t: 0,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.38, 0.26), le: mk(0.32, 0.40), lw: mk(0.30, 0.52),
          rs:   mk(0.62, 0.26), re: mk(0.68, 0.40), rw: mk(0.70, 0.52),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
        {
          t: 1,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.38, 0.26), le: mk(0.22, 0.30), lw: mk(0.12, 0.34),
          rs:   mk(0.62, 0.26), re: mk(0.78, 0.30), rw: mk(0.88, 0.34),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
      ],
    },

    // ── Posture Correction Hold ───────────────────────────────────────────────
    posture_hold: {
      label: "Posture Hold",
      cycleDuration: 3000,
      keyframes: [
        {
          t: 0,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.40, 0.26), le: mk(0.34, 0.39), lw: mk(0.33, 0.51),
          rs:   mk(0.60, 0.26), re: mk(0.66, 0.39), rw: mk(0.67, 0.51),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
        {
          t: 1, // slight sway/breath
          head: mk(0.50, 0.07), neck: mk(0.50, 0.17),
          ls:   mk(0.40, 0.25), le: mk(0.34, 0.38), lw: mk(0.33, 0.50),
          rs:   mk(0.60, 0.25), re: mk(0.66, 0.38), rw: mk(0.67, 0.50),
          hip:  mk(0.50, 0.51),
          lk:   mk(0.45, 0.71), la: mk(0.43, 0.91),
          rk:   mk(0.55, 0.71), ra: mk(0.57, 0.91),
        },
      ],
    },

    // ── Hip Hinge Drill ──────────────────────────────────────────────────────
    hip_hinge: {
      label: "Hip Hinge Drill",
      cycleDuration: 2400,
      keyframes: [
        {
          t: 0,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.40, 0.26), le: mk(0.34, 0.38), lw: mk(0.33, 0.50),
          rs:   mk(0.60, 0.26), re: mk(0.66, 0.38), rw: mk(0.67, 0.50),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
        {
          t: 1,  // hinged forward
          head: mk(0.32, 0.36), neck: mk(0.38, 0.44),
          ls:   mk(0.40, 0.50), le: mk(0.40, 0.60), lw: mk(0.38, 0.70),
          rs:   mk(0.56, 0.50), re: mk(0.56, 0.60), rw: mk(0.58, 0.70),
          hip:  mk(0.58, 0.52),
          lk:   mk(0.44, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.58, 0.72), ra: mk(0.59, 0.92),
        },
      ],
    },

    // ── Gentle Mobility Stretch ──────────────────────────────────────────────
    gentle_stretch: {
      label: "Gentle Stretch",
      cycleDuration: 3200,
      keyframes: [
        {
          t: 0,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.40, 0.26), le: mk(0.32, 0.36), lw: mk(0.28, 0.46),
          rs:   mk(0.60, 0.26), re: mk(0.68, 0.36), rw: mk(0.72, 0.46),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
        {
          t: 1,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.38, 0.26), le: mk(0.20, 0.28), lw: mk(0.10, 0.30),
          rs:   mk(0.62, 0.26), re: mk(0.80, 0.28), rw: mk(0.90, 0.30),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
      ],
    },

    // ── Controlled Range of Motion ───────────────────────────────────────────
    range_of_motion: {
      label: "Range of Motion",
      cycleDuration: 2800,
      keyframes: [
        {
          t: 0,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.40, 0.26), le: mk(0.34, 0.38), lw: mk(0.33, 0.50),
          rs:   mk(0.60, 0.26), re: mk(0.66, 0.38), rw: mk(0.67, 0.50),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.45, 0.72), la: mk(0.43, 0.92),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
        {
          t: 1,
          head: mk(0.50, 0.08), neck: mk(0.50, 0.18),
          ls:   mk(0.38, 0.26), le: mk(0.22, 0.22), lw: mk(0.14, 0.18),
          rs:   mk(0.62, 0.26), re: mk(0.66, 0.38), rw: mk(0.67, 0.50),
          hip:  mk(0.50, 0.52),
          lk:   mk(0.38, 0.62), la: mk(0.34, 0.80),
          rk:   mk(0.55, 0.72), ra: mk(0.57, 0.92),
        },
      ],
    },

    // ── Supported Weight Shift ───────────────────────────────────────────────
    weight_shift: {
      label: "Supported Weight Shift",
      cycleDuration: 2400,
      keyframes: [
        {
          t: 0,
          head: mk(0.46, 0.08), neck: mk(0.46, 0.18),
          ls:   mk(0.36, 0.26), le: mk(0.30, 0.38), lw: mk(0.28, 0.50),
          rs:   mk(0.58, 0.26), re: mk(0.64, 0.38), rw: mk(0.66, 0.50),
          hip:  mk(0.46, 0.52),
          lk:   mk(0.40, 0.72), la: mk(0.38, 0.92),
          rk:   mk(0.52, 0.72), ra: mk(0.54, 0.92),
        },
        {
          t: 1,
          head: mk(0.54, 0.08), neck: mk(0.54, 0.18),
          ls:   mk(0.44, 0.26), le: mk(0.38, 0.38), lw: mk(0.36, 0.50),
          rs:   mk(0.66, 0.26), re: mk(0.72, 0.38), rw: mk(0.74, 0.50),
          hip:  mk(0.54, 0.52),
          lk:   mk(0.48, 0.72), la: mk(0.46, 0.92),
          rk:   mk(0.60, 0.72), ra: mk(0.62, 0.92),
        },
      ],
    },

  };

  // ─── Interpolation ───────────────────────────────────────────────────────────
  function lerp(a, b, t) { return a + (b - a) * t; }

  function lerpJoints(kf0, kf1, t) {
    const result = {};
    Object.keys(kf0).forEach(k => {
      if (k === "t") return;
      result[k] = {
        x: lerp(kf0[k].x, kf1[k].x, t),
        y: lerp(kf0[k].y, kf1[k].y, t),
      };
    });
    return result;
  }

  // Smooth ease-in-out
  function easeInOut(t) {
    return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
  }

  // ─── Renderer ────────────────────────────────────────────────────────────────
  function renderFrame(ctx, W, H, joints) {
    ctx.clearRect(0, 0, W, H);

    // Subtle grid
    ctx.strokeStyle = PALETTE.grid;
    ctx.lineWidth = 1;
    for (let x = 0; x < W; x += 32) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
    for (let y = 0; y < H; y += 32) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }

    // Floor line
    const floorY = H * 0.94;
    const grad = ctx.createLinearGradient(0, floorY, W, floorY);
    grad.addColorStop(0, "transparent");
    grad.addColorStop(0.3, "rgba(125,211,252,0.3)");
    grad.addColorStop(0.7, "rgba(125,211,252,0.3)");
    grad.addColorStop(1, "transparent");
    ctx.strokeStyle = grad;
    ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(0, floorY); ctx.lineTo(W, floorY); ctx.stroke();

    function px(j) {
      return { x: joints[j].x * W, y: joints[j].y * H };
    }

    function bone(j1, j2, width = 5) {
      const a = px(j1), b = px(j2);
      // glow
      ctx.shadowColor = PALETTE.boneGlow;
      ctx.shadowBlur = 16;
      ctx.strokeStyle = PALETTE.bone;
      ctx.lineWidth = width;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
      ctx.shadowBlur = 0;
    }

    function dot(j, r, fill = PALETTE.joint) {
      const p = px(j);
      ctx.shadowColor = PALETTE.jointRim;
      ctx.shadowBlur = 10;
      ctx.beginPath();
      ctx.arc(p.x, p.y, r, 0, Math.PI * 2);
      ctx.fillStyle = fill;
      ctx.fill();
      ctx.strokeStyle = PALETTE.jointRim;
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.shadowBlur = 0;
    }

    // ── Bones ──
    // Torso
    bone("neck", "hip", 6);
    // Arms
    bone("ls", "le", 4);
    bone("le", "lw", 4);
    bone("rs", "re", 3);
    bone("re", "rw", 3);
    // Shoulder bar
    bone("ls", "rs", 4);
    // Neck to shoulders
    bone("neck", "ls", 4);
    bone("neck", "rs", 4);
    // Legs
    bone("hip", "lk", 5);
    bone("lk", "la", 5);
    bone("hip", "rk", 4);
    bone("rk", "ra", 4);

    // ── Joints ──
    dot("la", 5);
    dot("ra", 4);
    dot("lk", 6);
    dot("rk", 5);
    dot("hip", 7);
    dot("lw", 4);
    dot("rw", 3);
    dot("le", 5);
    dot("re", 4);
    dot("ls", 6);
    dot("rs", 5);
    dot("neck", 5);

    // Head (circle)
    const h = px("head");
    ctx.shadowColor = PALETTE.boneGlow;
    ctx.shadowBlur = 14;
    ctx.beginPath();
    ctx.arc(h.x, h.y, 14, 0, Math.PI * 2);
    ctx.fillStyle = PALETTE.head;
    ctx.fill();
    ctx.strokeStyle = PALETTE.jointRim;
    ctx.lineWidth = 2.5;
    ctx.stroke();
    ctx.shadowBlur = 0;
  }

  // ─── Animator Class ──────────────────────────────────────────────────────────
  class StickmanAnimator {
    constructor(canvasId) {
      this.canvas = document.getElementById(canvasId);
      this.ctx = this.canvas ? this.canvas.getContext("2d") : null;
      this.rafId = null;
      this.exercise = null;
      this.startTime = null;
    }

    play(exerciseId) {
      if (!this.canvas || !this.ctx) return;
      this.stop();

      const ex = EXERCISES[exerciseId] || EXERCISES["posture_hold"];
      this.exercise = ex;
      this.startTime = performance.now();

      const W = this.canvas.width;
      const H = this.canvas.height;
      const ctx = this.ctx;

      const loop = (now) => {
        const elapsed = (now - this.startTime) % ex.cycleDuration;
        const raw = elapsed / ex.cycleDuration; // 0..1

        // Ping-pong: 0→1→0 using triangle wave
        const raw2 = raw < 0.5 ? raw * 2 : (1 - raw) * 2;
        const t = easeInOut(raw2);

        const kf = ex.keyframes;
        const joints = lerpJoints(kf[0], kf[1], t);

        renderFrame(ctx, W, H, joints);
        this.rafId = requestAnimationFrame(loop);
      };

      this.rafId = requestAnimationFrame(loop);
    }

    stop() {
      if (this.rafId) {
        cancelAnimationFrame(this.rafId);
        this.rafId = null;
      }
    }
  }

  global.StickmanAnimator = StickmanAnimator;
  global.STICKMAN_EXERCISES = EXERCISES;

})(window);
