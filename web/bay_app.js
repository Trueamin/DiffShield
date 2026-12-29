(function () {
  'use strict';

  let rep = null;
  let mat = [];
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

  function toast(msg) {
    const el = $('toast'); el.textContent = msg; el.classList.add('show');
    clearTimeout(toast._tm); toast._tm = setTimeout(() => el.classList.remove('show'), 2500);
  }

  function switchView(name) {
    document.querySelectorAll('.tab').forEach(b => b.classList.toggle('active', b.dataset.view === name));
    document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
    if (!rep) return;
    if (name === 'waves') {
      window.DSPlane.drawWaves($('cvWaves'), rep.waveforms);
      window.DSPlane.drawHarmonics($('cvHarm'), rep.peak.dominant_spectrum, rep.config);
    }
    if (name === 'bus') window.DSPlane.drawBusbar($('cvBus'), rep.busbar_87b);
  }

  function renderReport(r, hist) {
    rep = r;
    const pk = r.peak;
    const dom = pk.phases.reduce((a, b) => (b.i_diff_pu > a.i_diff_pu ? b : a), pk.phases[0]);
    const vc = $('verdictChip');
    vc.textContent = r.headline;
    vc.className = 'verdict-chip ' + (r.headline.includes('TRIP') ? 'TRIP' : (r.headline.includes('BLOCK') ? 'BLOCK' : ''));

    $('kId').textContent = `${dom.i_diff_pu.toFixed(2)} pu`;
    $('kThr').textContent = `thr ${dom.threshold_pu.toFixed(2)} pu`;
    $('kIb').textContent = `${dom.i_bias_pu.toFixed(2)} pu`;
    $('kVg').textContent = r.config.setting_vector_group;
    $('kH2').textContent = `${dom.h2_pct.toFixed(1)}%`;
    $('kH2Thr').textContent = `blk ≥${r.config.h2_block_pct}%`;
    $('kH5').textContent = `${dom.h5_pct.toFixed(1)}%`;
    $('kA24').textContent = `ANSI 24: ${pk.ansi_24.state}`;
    $('k87q').textContent = `${pk.ansi_87q.i_diff_pu.toFixed(2)} pu`;
    $('k87qS').textContent = pk.ansi_87q.trip ? 'TRIP!' : 'restrained';
    $('k64').textContent = `${pk.ansi_64ref.i_diff_pu.toFixed(2)} pu`;
    $('k64S').textContent = pk.ansi_64ref.trip ? 'TRIP!' : 'restrained';

    $('locusMeta').textContent = `${r.title} · ${r.elapsed_ms} ms`;
    window.DSPlane.drawDualSlope($('cvSlope'), r);
    $('phaseCards').innerHTML = pk.phases.map(p => (
      `<div style="margin-bottom:5px;padding:6px 8px;background:#050a08;border:1px solid ${p.trip ? '#f43f5e' : (p.h2_blocked || p.h5_blocked ? '#f59e0b' : '#10b981')};">` +
      `<b>PH-${p.phase}:</b> Id=${p.i_diff_pu} Ib=${p.i_bias_pu} → <b style="color:${p.trip ? '#f43f5e' : (p.h2_blocked || p.h5_blocked ? '#f59e0b' : '#10b981')};">${esc(p.reason)}</b></div>`
    )).join('');

    $('harmSub').textContent = `THD=${pk.dominant_spectrum.thd_pct}% · H2=${dom.h2_pct}% · H5=${dom.h5_pct}%`;
    window.DSPlane.drawWaves($('cvWaves'), r.waveforms);
    window.DSPlane.drawHarmonics($('cvHarm'), pk.dominant_spectrum, r.config);

    $('matGrp').textContent = r.config.setting_vector_group;
    $('matBox').innerHTML = r.transformer.matrix_display.flat().map(x => `<div>${esc(x)}</div>`).join('');
    const mm = r.vector_mismatch_demo;
    $('mismatchBox').innerHTML =
      `<div><b style="color:#f43f5e;">Wrong Ynyn0 setting on Dyn11:</b> I_d = <b>${mm.wrong_ynyn0_idiff_pu} pu</b> (${mm.wrong_ynyn0_trip ? 'FALSE TRIP!' : 'ok'})</div>` +
      `<div><b style="color:#10b981;">Correct Dyn11 matrix applied:</b> I_d = <b>${mm.correct_dyn11_idiff_pu} pu</b> (${mm.correct_dyn11_trip ? 'trip' : 'STABLE'})</div>`;

    $('box87q').innerHTML = `<div>I_diff: <b>${pk.ansi_87q.i_diff_pu} pu</b></div><div>Threshold: ${pk.ansi_87q.threshold_pu} pu</div><div>Status: <b style="color:${pk.ansi_87q.trip ? '#f43f5e' : '#10b981'};">${pk.ansi_87q.trip ? 'TRIP' : 'RESTRAINED'}</b></div>`;
    $('box64ref').innerHTML = `<div>I_diff: <b>${pk.ansi_64ref.i_diff_pu} pu</b></div><div>Pickup: ${pk.ansi_64ref.pickup_pu} pu</div><div>Status: <b style="color:${pk.ansi_64ref.trip ? '#f43f5e' : '#10b981'};">${pk.ansi_64ref.trip ? 'TRIP' : 'RESTRAINED'}</b></div>`;
    $('box24').innerHTML = `<div>V/f ratio: <b>${pk.ansi_24.vf_pu} pu</b></div><div>Alarm / Trip: ${pk.ansi_24.alarm_pu} / ${pk.ansi_24.trip_pu}</div><div>State: <b style="color:${pk.ansi_24.state === 'TRIP' ? '#f43f5e' : '#10b981'};">${pk.ansi_24.state}</b></div>`;

    $('busVerdict').textContent = r.busbar_87b.verdict;
    window.DSPlane.drawBusbar($('cvBus'), r.busbar_87b);

    if (hist) {
      $('histBody').innerHTML = hist.map(h => `<tr><td style="color:#84a89a;">${esc(h.id)}</td><td>${esc(h.scenario)}</td><td>${h.i_bias_pu.toFixed(2)}</td><td>${h.i_diff_pu.toFixed(2)}</td><td>${esc(h.headline)}</td></tr>`).join('');
    }
  }

  async function evaluateCurrent() {
    const body = {
      scenario: $('scenarioSel').value,
      k1_slope: Number($('sK1').value),
      k2_slope: Number($('sK2').value),
      h2_block_pct: Number($('sH2').value),
      h5_block_pct: Number($('sH5').value),
      setting_vector_group: $('sVg').value,
      use_slope2: $('cSlope2').checked,
      use_harmonic_restraint: $('cHarm').checked,
      cross_block: $('cCross').checked,
    };
    const res = await fetch('/api/evaluate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (res.ok) { const d = await res.json(); renderReport(d.report, d.history); toast(`Verdict: ${d.report.headline}`); }
  }

  function init() {
    document.querySelectorAll('.tab').forEach(b => b.addEventListener('click', () => switchView(b.dataset.view)));
    ['sK1', 'sK2', 'sH2', 'sH5'].forEach(id => $(id).addEventListener('input', () => {
      $('vK1').textContent = `${Math.round(Number($('sK1').value) * 100)}%`;
      $('vK2').textContent = `${Math.round(Number($('sK2').value) * 100)}%`;
      $('vH2').textContent = `${$('sH2').value}%`;
      $('vH5').textContent = `${$('sH5').value}%`;
    }));
    $('applyBtn').onclick = evaluateCurrent;
    $('scenarioSel').addEventListener('change', evaluateCurrent);
    $('sBusK').addEventListener('input', () => { $('vBusK').textContent = Number($('sBusK').value).toFixed(2); });
    $('runBusBtn').onclick = async () => {
      const res = await fetch('/api/busbar', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario: $('busSel').value, slope_k: Number($('sBusK').value), check_zone_en: $('cBusCz').checked }),
      });
      if (res.ok) {
        const bb = await res.json();
        rep.busbar_87b = bb; $('busVerdict').textContent = bb.verdict;
        window.DSPlane.drawBusbar($('cvBus'), bb); toast(`87B: ${bb.verdict}`);
      }
    };

    fetch('/api/bootstrap').then(r => r.json()).then(d => {
      mat = d.matrix || [];
      $('scenarioSel').innerHTML = (d.scenarios || []).map(s => `<option value="${esc(s.key)}">${esc(s.title)}</option>`).join('');
      $('scenarioSel').value = d.report.scenario_key;
      $('matBody').innerHTML = mat.map(m => (
        `<tr data-sk="${esc(m.key)}"><td style="color:#38bdf8;font-weight:700;">${esc(m.key)}</td><td>${m.i_bias_pu.toFixed(2)}</td><td>${m.i_diff_pu.toFixed(2)}</td>` +
        `<td>${m.h2_pct.toFixed(1)}%</td><td>${m.h5_pct.toFixed(1)}%</td><td>${m.trip_87t ? 'YES' : 'NO'}</td><td>${m.trip_87q ? 'YES' : 'NO'}</td>` +
        `<td>${m.trip_64ref ? 'YES' : 'NO'}</td><td>${esc(m.ansi_24)}</td>` +
        `<td><span class="pill ${m.headline.includes('TRIP') ? 'TRIP' : (m.headline.includes('BLOCK') ? 'BLOCK' : 'STABLE')}">${esc(m.headline)}</span></td></tr>`
      )).join('');
      $('matBody').querySelectorAll('tr').forEach(tr => {
        tr.onclick = () => { $('scenarioSel').value = tr.dataset.sk; $('sVg').value = tr.dataset.sk === 'ct_ratio_tap_mismatch' ? 'Ynyn0' : 'Dyn11'; evaluateCurrent(); switchView('slope'); };
      });
      renderReport(d.report, d.history);
    }).catch(() => {});
  }

  document.addEventListener('DOMContentLoaded', init);
})();
