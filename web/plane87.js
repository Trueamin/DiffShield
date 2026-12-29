(function (global) {
  'use strict';

  function drawDualSlope(cv, rep) {
    if (!cv || !rep) return;
    const ctx = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    ctx.fillStyle = '#050a08'; ctx.fillRect(0, 0, W, H);
    const padL = 62, padR = 26, padT = 30, padB = 46;
    const pw = W - padL - padR, ph = H - padT - padB;
    const maxB = 8.5, maxD = 8.5;
    const mx = b => padL + (Math.min(maxB, Math.max(0, b)) / maxB) * pw;
    const my = d => padT + ph - (Math.min(maxD, Math.max(0, d)) / maxD) * ph;

    const curve = rep.curve || [];
    if (curve.length) {
      // Shade TRIP region (above curve) crimson tint
      ctx.fillStyle = 'rgba(244, 63, 94, 0.14)';
      ctx.beginPath(); ctx.moveTo(mx(0), my(maxD));
      curve.forEach(p => ctx.lineTo(mx(p.i_bias), my(p.i_thresh)));
      ctx.lineTo(mx(maxB), my(maxD)); ctx.closePath(); ctx.fill();

      // Shade RESTRAINT region (below curve) emerald tint
      ctx.fillStyle = 'rgba(16, 185, 129, 0.12)';
      ctx.beginPath(); ctx.moveTo(mx(0), my(0));
      curve.forEach(p => ctx.lineTo(mx(p.i_bias), my(p.i_thresh)));
      ctx.lineTo(mx(maxB), my(0)); ctx.closePath(); ctx.fill();
    }

    // Grid
    ctx.strokeStyle = '#173026'; ctx.lineWidth = 1;
    for (let v = 0; v <= 8; v++) {
      ctx.beginPath(); ctx.moveTo(mx(v), padT); ctx.lineTo(mx(v), H - padB); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(padL, my(v)); ctx.lineTo(W - padR, my(v)); ctx.stroke();
      ctx.fillStyle = '#84a89a'; ctx.font = '10px monospace'; ctx.textAlign = 'center';
      ctx.fillText(`${v}`, mx(v), H - padB + 16);
      ctx.textAlign = 'right'; ctx.fillText(`${v}`, padL - 10, my(v) + 3);
    }
    ctx.textAlign = 'center'; ctx.fillStyle = '#84a89a'; ctx.fillText('RESTRAINT / BIAS CURRENT I_bias (p.u.)', W / 2, H - 10);

    // Draw curve boundary
    ctx.strokeStyle = '#10b981'; ctx.lineWidth = 3; ctx.beginPath();
    curve.forEach((p, i) => { if (i === 0) ctx.moveTo(mx(p.i_bias), my(p.i_thresh)); else ctx.lineTo(mx(p.i_bias), my(p.i_thresh)); });
    ctx.stroke();

    ctx.fillStyle = 'rgba(244,63,94,0.7)'; ctx.font = 'bold 12px monospace'; ctx.textAlign = 'left';
    ctx.fillText('TRIP REGION (87T)', mx(0.6), my(6.8));
    ctx.fillStyle = 'rgba(16,185,129,0.75)';
    ctx.fillText('RESTRAINT REGION (STABLE)', mx(3.6), my(1.0));

    // Plot dynamic trajectory locus
    const traj = rep.trajectory || [];
    if (traj.length >= 2) {
      ctx.strokeStyle = '#f59e0b'; ctx.lineWidth = 2.6; ctx.beginPath();
      traj.forEach((p, i) => { if (i === 0) ctx.moveTo(mx(p.i_bias_pu), my(p.i_diff_pu)); else ctx.lineTo(mx(p.i_bias_pu), my(p.i_diff_pu)); });
      ctx.stroke();
      traj.forEach((p, i) => {
        ctx.fillStyle = p.trip ? '#f43f5e' : (p.reason.includes('BLOCKED') ? '#f59e0b' : '#10b981');
        ctx.beginPath(); ctx.arc(mx(p.i_bias_pu), my(p.i_diff_pu), i === traj.length - 1 ? 6 : 3.2, 0, Math.PI * 2); ctx.fill();
      });
    }
    const last = traj.reduce((a, b) => (b.i_diff_pu > a.i_diff_pu ? b : a), traj[0] || { i_bias_pu: 0, i_diff_pu: 0 });
    ctx.fillStyle = '#ecf7f2'; ctx.font = 'bold 11px monospace'; ctx.textAlign = 'left';
    ctx.fillText(`PEAK: Ib=${last.i_bias_pu.toFixed(2)} pu, Id=${last.i_diff_pu.toFixed(2)} pu [${rep.headline}]`, padL + 8, 19);
  }

  function drawWaves(cv, wf) {
    if (!cv || !wf) return;
    const ctx = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    ctx.fillStyle = '#050a08'; ctx.fillRect(0, 0, W, H);
    const maxV = Math.max(1.5, ...wf.hv_a.map(Math.abs), ...wf.lv_a.map(Math.abs));
    const padL = 54, padR = 20, padT = 24, padB = 26;
    const pw = W - padL - padR, ph = H - padT - padB;
    const tMax = wf.t_ms[wf.t_ms.length - 1] || 200;
    const mx = t => padL + (t / tMax) * pw;
    const my = v => padT + ph / 2 - (v / (maxV * 1.12)) * (ph / 2);
    ctx.strokeStyle = '#1b362b'; ctx.beginPath(); ctx.moveTo(padL, padT + ph / 2); ctx.lineTo(W - padR, padT + ph / 2); ctx.stroke();
    // Onset vertical marker
    ctx.strokeStyle = '#f59e0b'; ctx.setLineDash([4, 3]);
    ctx.beginPath(); ctx.moveTo(mx(40), padT); ctx.lineTo(mx(40), H - padB); ctx.stroke(); ctx.setLineDash([]);
    [[wf.hv_a, '#38bdf8', 2.2], [wf.lv_a, '#f59e0b', 2.0], [wf.i_neutral, '#f43f5e', 1.8]].forEach(([arr, col, w]) => {
      ctx.strokeStyle = col; ctx.lineWidth = w; ctx.beginPath();
      arr.forEach((v, i) => { if (i === 0) ctx.moveTo(mx(wf.t_ms[i]), my(v)); else ctx.lineTo(mx(wf.t_ms[i]), my(v)); });
      ctx.stroke();
    });
    ctx.fillStyle = '#ecf7f2'; ctx.font = 'bold 10px monospace';
    ctx.fillText('CYAN: HV Phase A (pu)   AMBER: LV Phase A (pu)   CRIMSON: Neutral CT I_N (pu)', padL, 15);
  }

  function drawHarmonics(cv, spec, cfg) {
    if (!cv || !spec) return;
    const ctx = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    ctx.fillStyle = '#050a08'; ctx.fillRect(0, 0, W, H);
    const orders = spec.orders || [];
    const padL = 52, padR = 24, padT = 28, padB = 34;
    const pw = W - padL - padR, ph = H - padT - padB;
    const bw = pw / Math.max(1, orders.length);
    const my = p => padT + ph - (Math.min(100, p) / 100) * ph;
    ctx.strokeStyle = '#f59e0b'; ctx.setLineDash([5, 4]);
    ctx.beginPath(); ctx.moveTo(padL, my(cfg.h2_block_pct)); ctx.lineTo(W - padR, my(cfg.h2_block_pct)); ctx.stroke();
    ctx.strokeStyle = '#a78bfa';
    ctx.beginPath(); ctx.moveTo(padL, my(cfg.h5_block_pct)); ctx.lineTo(W - padR, my(cfg.h5_block_pct)); ctx.stroke();
    ctx.setLineDash([]);
    orders.forEach((o, i) => {
      const bh = (Math.min(100, o.pct_h1) / 100) * ph;
      const col = o.order === 1 ? '#38bdf8' : (o.order === 2 ? '#f59e0b' : (o.order === 5 ? '#a78bfa' : '#10b981'));
      ctx.fillStyle = col + 'cc';
      ctx.fillRect(padL + i * bw + 14, padT + ph - bh, bw - 28, Math.max(3, bh));
      ctx.fillStyle = '#ecf7f2'; ctx.font = '10px monospace'; ctx.textAlign = 'center';
      ctx.fillText(`H${o.order} (${o.pct_h1.toFixed(0)}%)`, padL + i * bw + bw / 2, H - 12);
    });
    ctx.textAlign = 'left'; ctx.fillStyle = '#ecf7f2'; ctx.font = 'bold 10.5px monospace';
    ctx.fillText(`AMBER LINE: H2 Inrush (${cfg.h2_block_pct}%)   VIOLET LINE: H5 Overflux (${cfg.h5_block_pct}%)   THD=${spec.thd_pct}%`, padL, 17);
  }

  function drawBusbar(cv, bb) {
    if (!cv || !bb) return;
    const ctx = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    ctx.fillStyle = '#050a08'; ctx.fillRect(0, 0, W, H);
    const busY = 128;
    ctx.strokeStyle = bb.final_trip ? '#f43f5e' : '#10b981'; ctx.lineWidth = 8;
    ctx.beginPath(); ctx.moveTo(120, busY); ctx.lineTo(W - 120, busY); ctx.stroke();
    const bays = bb.bays || [];
    bays.forEach((b, i) => {
      const x = 220 + i * ((W - 440) / Math.max(1, bays.length - 1));
      ctx.strokeStyle = b.ct_sat ? '#f43f5e' : '#38bdf8'; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(x, busY); ctx.lineTo(x, i < 2 ? 42 : 216); ctx.stroke();
      ctx.fillStyle = '#0f1e18'; ctx.strokeStyle = b.ct_sat ? '#f43f5e' : '#f59e0b'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(x, i < 2 ? 78 : 178, 16, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#ecf7f2'; ctx.font = 'bold 10px monospace'; ctx.textAlign = 'center';
      ctx.fillText(`${b.mag.toFixed(2)}pu`, x, i < 2 ? 82 : 182);
      ctx.fillText(b.id, x, i < 2 ? 28 : 238);
    });
    ctx.fillStyle = bb.final_trip ? '#f43f5e' : '#10b981'; ctx.font = 'bold 13px monospace';
    ctx.fillText(`87B: I_diff=${bb.i_diff_pu} pu  |  I_bias=${bb.i_bias_pu} pu  |  Thr=${bb.z1_threshold_pu} pu  →  ${bb.verdict}`, W / 2, H - 10);
    ctx.textAlign = 'left';
  }

  global.DSPlane = { drawDualSlope, drawWaves, drawHarmonics, drawBusbar };
})(window);
