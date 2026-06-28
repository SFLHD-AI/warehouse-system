/* =====================================================================
   ANCHOR OPS — app.js
   UI interactions only (no backend). Sidebar · tabs · modals · drawers ·
   filter chips · toasts · Chart.js dashboards.
   ===================================================================== */
(function () {
  'use strict';
  const $  = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const on = (el, ev, fn) => el && el.addEventListener(ev, fn);

  /* ----------------------------------------------- Mobile sidebar */
  function initSidebar() {
    on($('.menu-btn'), 'click', () => document.body.classList.toggle('rail-open'));
    on($('.scrim'), 'click', () => document.body.classList.remove('rail-open'));
    document.addEventListener('keydown', e => { if (e.key === 'Escape') document.body.classList.remove('rail-open'); });
  }

  /* ----------------------------------------------- Active nav (fallback by filename) */
  function initActiveNav() {
    if ($('.nav-item.active')) return; // server/page already set it
    const file = (location.pathname.split('/').pop() || 'dashboard.html');
    $$('.nav-item').forEach(a => {
      const href = a.getAttribute('href');
      if (href && href === file) a.classList.add('active');
    });
  }

  /* ----------------------------------------------- Tabs */
  function initTabs() {
    $$('[data-tabs]').forEach(group => {
      const btns = $$('button[data-tab]', group);
      btns.forEach(btn => on(btn, 'click', () => {
        const id = btn.dataset.tab;
        btns.forEach(b => b.classList.toggle('active', b === btn));
        const scope = group.dataset.tabsScope ? $(group.dataset.tabsScope) : document;
        $$('.tab-panel', scope).forEach(p => p.classList.toggle('active', p.dataset.panel === id));
      }));
    });
  }

  /* ----------------------------------------------- Segmented controls (visual only) */
  function initSegmented() {
    $$('.segmented').forEach(seg => {
      $$('button', seg).forEach(btn => on(btn, 'click', () => {
        $$('button', seg).forEach(b => b.classList.toggle('active', b === btn));
      }));
    });
  }

  /* ----------------------------------------------- Filter chips (toggle demo) */
  function initChips() {
    $$('.chip[data-toggle]').forEach(chip => on(chip, 'click', () => chip.classList.toggle('active')));
  }

  /* ----------------------------------------------- Modals */
  function openModal(id) { const m = document.getElementById(id); if (m) m.classList.add('open'); }
  function closeModal(m) { m && m.classList.remove('open'); }
  function initModals() {
    $$('[data-modal-open]').forEach(t => on(t, 'click', e => { e.preventDefault(); openModal(t.dataset.modalOpen); }));
    $$('.overlay').forEach(ov => {
      on(ov, 'click', e => { if (e.target === ov) closeModal(ov); });
      $$('[data-close]', ov).forEach(b => on(b, 'click', () => closeModal(ov)));
    });
    document.addEventListener('keydown', e => { if (e.key === 'Escape') $$('.overlay.open').forEach(closeModal); });
  }

  /* ----------------------------------------------- Drawers */
  function initDrawers() {
    $$('[data-drawer-open]').forEach(t => on(t, 'click', e => {
      e.preventDefault();
      const d = document.getElementById(t.dataset.drawerOpen);
      const ov = document.getElementById(t.dataset.drawerOpen + '-ov');
      d && d.classList.add('open'); ov && ov.classList.add('open');
    }));
    const closeAll = () => { $$('.drawer.open').forEach(d => d.classList.remove('open')); $$('.drawer-overlay.open').forEach(o => o.classList.remove('open')); };
    $$('[data-drawer-close]').forEach(b => on(b, 'click', closeAll));
    $$('.drawer [data-close]').forEach(b => on(b, 'click', closeAll));
    $$('.drawer-overlay').forEach(o => on(o, 'click', closeAll));
    document.addEventListener('keydown', e => { if (e.key === 'Escape') closeAll(); });
  }

  /* ----------------------------------------------- Toasts */
  function toast(msg, kind) {
    let host = $('.toast-host');
    if (!host) { host = document.createElement('div'); host.className = 'toast-host'; document.body.appendChild(host); }
    const t = document.createElement('div'); t.className = 'toast ' + (kind || '');
    t.textContent = msg; host.appendChild(t);
    requestAnimationFrame(() => t.classList.add('show'));
    setTimeout(() => { t.classList.remove('show'); setTimeout(() => t.remove(), 250); }, 2600);
  }
  // any element with data-toast="message" fires a toast (demo affordance)
  function initToastTriggers() {
    $$('[data-toast]').forEach(el => on(el, 'click', e => {
      if (el.tagName === 'A' && el.getAttribute('href') === '#') e.preventDefault();
      toast(el.dataset.toast, el.dataset.toastKind);
    }));
  }

  /* ----------------------------------------------- Login (demo) */
  function initLogin() {
    const form = $('#loginForm'); if (!form) return;
    on(form, 'submit', e => { e.preventDefault(); const b = $('button[type=submit]', form); b.textContent = 'Signing in…'; setTimeout(() => location.href = 'dashboard.html', 650); });
  }

  /* ----------------------------------------------- Barcode regenerate (demo) */
  function initBarcode() {
    on($('#regenBarcode'), 'click', () => {
      const code = '8' + Math.floor(100000000000 + Math.random() * 899999999999);
      $$('[data-barcode-value]').forEach(el => el.textContent = code.replace(/(\d{1})(\d{6})(\d{6})/, '$1 $2 $3'));
      $$('.barcode').forEach(b => { b.style.opacity = '.3'; setTimeout(() => b.style.opacity = '1', 180); });
      toast('Barcode regenerated · ' + code, 'ok');
    });
  }

  /* =================================================================
     CHARTS — Chart.js (loaded only on pages that include the CDN)
     ================================================================= */
  const C = {
    ink: '#aeb6c4', faint: '#4d5666', grid: 'rgba(255,255,255,.05)',
    accent: '#5b8def', accent2: '#4574e0', ok: '#46c08a', warn: '#e3a44b',
    danger: '#e3645f', violet: '#9b8cf0', surface: '#161a23'
  };
  function baseOpts(extra) {
    return Object.assign({
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: {
        backgroundColor: '#11141b', borderColor: 'rgba(255,255,255,.1)', borderWidth: 1,
        titleColor: '#e9ecf2', bodyColor: '#aeb6c4', padding: 11, cornerRadius: 9, displayColors: true,
        titleFont: { family: 'Inter', weight: '600', size: 12.5 }, bodyFont: { family: 'Inter', size: 12.5 }
      }},
      scales: {
        x: { grid: { display: false }, border: { display: false }, ticks: { color: C.faint, font: { family: 'Inter', size: 11 } } },
        y: { grid: { color: C.grid }, border: { display: false }, ticks: { color: C.faint, font: { family: 'Inter', size: 11 } } }
      }
    }, extra || {});
  }
  function gradient(ctx, hex, a1, a2) {
    const g = ctx.createLinearGradient(0, 0, 0, 230);
    g.addColorStop(0, hexA(hex, a1)); g.addColorStop(1, hexA(hex, a2)); return g;
  }
  function hexA(hex, a) { const n = parseInt(hex.slice(1), 16); return `rgba(${(n>>16)&255},${(n>>8)&255},${n&255},${a})`; }

  const MONTHS = ['Jul','Aug','Sep','Oct','Nov','Dec','Jan','Feb','Mar','Apr','May','Jun'];

  const builders = {
    dashboard() {
      const r = $('#chartRevenue');
      if (r) {
        const ctx = r.getContext('2d');
        new Chart(ctx, { type: 'line', data: { labels: MONTHS, datasets: [
          { label: 'Sales', data: [182,196,210,238,262,318,288,274,301,330,352,372].map(v=>v*1000), borderColor: C.accent, backgroundColor: gradient(ctx, '#5b8def', .22, 0), borderWidth: 2, fill: true, tension: .38, pointRadius: 0, pointHoverRadius: 5, pointHoverBackgroundColor: C.accent, pointHoverBorderColor: '#fff', pointHoverBorderWidth: 2 },
          { label: 'Profit', data: [41,46,49,57,63,82,71,68,77,86,93,101].map(v=>v*1000), borderColor: C.ok, backgroundColor: 'transparent', borderWidth: 2, fill: false, tension: .38, pointRadius: 0, pointHoverRadius: 5, borderDash: [], pointHoverBackgroundColor: C.ok, pointHoverBorderColor: '#fff', pointHoverBorderWidth: 2 }
        ]}, options: baseOpts({ scales: { x: { grid: { display:false }, border:{display:false}, ticks:{ color:C.faint, font:{family:'Inter',size:11}}}, y: { grid:{color:C.grid}, border:{display:false}, ticks:{ color:C.faint, font:{family:'Inter',size:11}, callback:v=>'$'+(v/1000)+'k' }}}}) });
      }
      const mix = $('#chartMix');
      if (mix) {
        new Chart(mix.getContext('2d'), { type: 'doughnut', data: { labels: ['Sealed Boxes','Sealed Cases','Singles / Slabs','Supplies','Memorabilia'], datasets: [{ data: [44,27,15,9,5], backgroundColor: [C.accent, C.violet, C.ok, C.warn, '#5a6473'], borderColor: C.surface, borderWidth: 3, hoverOffset: 6 }] }, options: baseOpts({ cutout: '68%', scales: {} }) });
      }
    },
    reports() {
      const rev = $('#chartRevByMonth');
      if (rev) {
        const ctx = rev.getContext('2d');
        new Chart(ctx, { type: 'bar', data: { labels: MONTHS, datasets: [{ data: [182,196,210,238,262,318,288,274,301,330,352,372].map(v=>v*1000), backgroundColor: gradient(ctx,'#5b8def',.9,.4), borderRadius: 6, borderSkipped: false, maxBarThickness: 26 }] }, options: baseOpts({ scales: { x:{grid:{display:false},border:{display:false},ticks:{color:C.faint,font:{family:'Inter',size:11}}}, y:{grid:{color:C.grid},border:{display:false},ticks:{color:C.faint,font:{family:'Inter',size:11},callback:v=>'$'+(v/1000)+'k'}}}}) });
      }
      const exp = $('#chartExpenses');
      if (exp) {
        new Chart(exp.getContext('2d'), { type: 'doughnut', data: { labels: ['Cost of Goods','Shipping & Freight','Marketplace Fees','Rent / Storage','Software','Other'], datasets: [{ data: [61,14,9,8,4,4], backgroundColor: [C.accent, C.violet, C.warn, C.ok, '#5a6473', C.danger], borderColor: C.surface, borderWidth: 3, hoverOffset: 6 }] }, options: baseOpts({ cutout: '66%', scales: {} }) });
      }
      const val = $('#chartValuation');
      if (val) {
        const ctx = val.getContext('2d');
        new Chart(ctx, { type: 'line', data: { labels: MONTHS, datasets: [{ data: [512,524,548,560,541,498,532,556,571,588,604,621].map(v=>v*1000), borderColor: C.violet, backgroundColor: gradient(ctx,'#9b8cf0',.2,0), borderWidth: 2, fill: true, tension: .35, pointRadius: 0, pointHoverRadius: 5 }] }, options: baseOpts({ scales: { x:{grid:{display:false},border:{display:false},ticks:{color:C.faint,font:{family:'Inter',size:11}}}, y:{grid:{color:C.grid},border:{display:false},ticks:{color:C.faint,font:{family:'Inter',size:11},callback:v=>'$'+(v/1000)+'k'}}}}) });
      }
    }
  };
  function initCharts() {
    if (typeof Chart === 'undefined') return;
    Chart.defaults.font.family = 'Inter';
    Chart.defaults.color = C.ink;
    const page = document.body.dataset.page;
    if (page && builders[page]) builders[page]();
  }

  /* ----------------------------------------------- Boot */
  document.addEventListener('DOMContentLoaded', () => {
    initSidebar(); initActiveNav(); initTabs(); initSegmented(); initChips();
    initModals(); initDrawers(); initToastTriggers(); initLogin(); initBarcode();
    initCharts();
  });

  window.Anchor = { toast, openModal };
})();
