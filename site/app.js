/* M6 Crop & Weather Dashboard: static front end reading data/manifest.json */
(() => {
  const EU = ['Austria','Belgium','Bulgaria','Croatia','Cyprus','Czechia','Czech Republic','Denmark','Estonia','Finland','France',
    'Germany','Greece','Hungary','Ireland','Italy','Latvia','Lithuania','Luxembourg','Malta','Netherlands','Poland','Portugal',
    'Romania','Slovakia','Slovenia','Spain','Sweden','EU-27'];
  const NA = ['Morocco','Algeria','Tunisia'];
  const ALIAS = {'United States': ['United States','United States of America','USA'], 'European Union': EU, 'North Africa': NA,
    'South America': ['Argentina','Brazil','Paraguay','Uruguay','Bolivia'], 'Southeast Asia': ['Malaysia','Indonesia']};
  // crop-watch country -> Daily Weather map region
  const WX_REGION = {'United States': 'united_states', 'United States of America': 'united_states', 'Canada': 'canada',
    'Mexico': 'north_america', 'Argentina': 'argentina', 'Brazil': 'brazil', 'Paraguay': 'south_america', 'Uruguay': 'south_america',
    'Bolivia': 'south_america', 'Ukraine': 'ukraine', 'Russia': 'russia_kazakhstan', 'Kazakhstan': 'russia_kazakhstan',
    'Morocco': 'north_africa', 'Algeria': 'north_africa', 'Tunisia': 'north_africa', 'South Africa': 'south_africa',
    'China': 'china', 'India': 'india', 'Australia': 'australia', 'Malaysia': 'southeast_asia', 'Indonesia': 'southeast_asia',
    'United Kingdom': 'europe_black_sea'};
  EU.forEach(c => WX_REGION[c] = 'europe_black_sea');
  const CROP_KEY = {Wheat: 'wheat', Corn: 'corn', Soybeans: 'soybeans', 'Oil palm': 'oil_palm'};
  const CROP_WORD = {wheat: 'Wheat', corn: 'Corn', soybeans: 'Soybeans', oil_palm: 'Oil palm'};
  const TAB_FILTERS = {
    watch: ['crop','country','date'], soil: ['country','date'], weather: ['date','region','window','var'],
    area: ['crop','country'], calendar: ['crop','country'], climate: ['country','kind'],
  };
  const $ = s => document.querySelector(s);
  const main = $('#main');
  let M = null, state = {tab: 'watch', crop: '', country: '', date: '', kind: '', var: '', region: '', window: '15', open: ''}, gallery = [];

  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const names = c => ALIAS[c] || [c];

  function readHash() {
    const p = new URLSearchParams(location.hash.slice(1));
    for (const k of Object.keys(state)) if (p.has(k)) state[k] = p.get(k);
  }
  function writeHash() {
    const p = new URLSearchParams();
    for (const [k, v] of Object.entries(state)) if (v) p.set(k, v);
    history.replaceState(null, '', '#' + p.toString());
  }

  function card(it, tags) {
    const i = gallery.push(it) - 1;
    return `<div class="card" data-i="${i}"><div class="im"><img src="${it.thumb}" alt="${esc(it.title)}" loading="lazy"></div>
      <div class="cap">${esc(it.title)}</div>${tags ? `<div class="tags">${esc(tags)}</div>` : ''}</div>`;
  }
  const grid = (items, tagf) => items.length
    ? `<div class="grid">${items.map(it => card(it, tagf && tagf(it))).join('')}</div>`
    : `<div class="empty">Nothing matches these filters.</div>`;

  function setupDate(dates) {
    const sel = $('#f-date');
    const ds = [...dates].sort().reverse();
    // a date this tab lacks (e.g. a crop-watch date older than the kept weather maps) falls back to the
    // nearest date it has (ties go to the later one); no date at all means the latest
    if (!ds.includes(state.date)) {
      const t = Date.parse(state.date);
      state.date = isNaN(t) ? (ds[0] || '')
        : ds.reduce((b, d) => Math.abs(Date.parse(d) - t) < Math.abs(Date.parse(b) - t) ? d : b, ds[0] || '');
    }
    sel.innerHTML = ds.map(d => `<option value="${d}">${fmtDate(d)}${d === ds[0] ? ' (latest)' : ''}</option>`).join('');
    sel.value = state.date;
  }
  const fmtDate = d => new Date(d + 'T12:00:00Z').toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'});

  /* ---------- tabs ---------- */
  async function renderWatch() {
    setupDate(Object.keys(M.watch));
    const e = M.watch[state.date];
    if (!e) { main.innerHTML = '<div class="empty">No crop watch report yet.</div>'; return; }
    let h = `<div class="bar">${e.pdf ? `<a class="btn" href="${e.pdf}" download>Download PDF report</a>` : ''}
      <span class="note">Soil moisture data date ${fmtDate(state.date)}. Too dry = below 30th percentile, too wet = above 70th (2000-2025).</span></div>`;
    h += '<div class="report" id="rep"></div>';
    main.innerHTML = h;
    const rep = $('#rep');
    if (e.report_html) {
      const r = await fetch(e.report_html, {cache: 'no-cache'});
      rep.innerHTML = await r.text();
    } else {
      rep.innerHTML = '<p>No written report for this date. Maps only.</p>' + grid(e.maps);
    }
    filterReport(rep);
    rep.querySelectorAll('figure a').forEach(a => {
      const img = a.querySelector('img');
      const it = (e.maps || []).find(m => a.getAttribute('href') === m.src);
      if (it) { const i = gallery.push(it) - 1; a.dataset.i = i; a.addEventListener('click', ev => { ev.preventDefault(); openLb(i); }); }
    });
  }

  function filterReport(rep) {
    // group nodes under each h2 into sections
    let cur = null;
    [...rep.children].forEach(n => {
      if (n.tagName === 'H2') cur = n.textContent.trim();
      n.dataset.sec = cur || '';
    });
    const cropWord = CROP_WORD[state.crop];
    const cropSecs = Object.values(CROP_WORD);
    [...rep.children].forEach(n => {
      const s = n.dataset.sec;
      n.hidden = !!(cropWord && cropSecs.includes(s) && s !== cropWord);
    });
    const want = state.country ? names(state.country) : null;
    rep.querySelectorAll('table').forEach(t => {
      const hd = [...t.querySelectorAll('thead th')].map(th => th.textContent.trim());
      const ci = hd.indexOf('Country'), ki = hd.indexOf('Crop'), co = hd.indexOf('Concern');
      t.querySelectorAll('tbody tr').forEach(tr => {
        const td = tr.children;
        let ok = true;
        if (want && ci >= 0) ok = want.some(w => td[ci].textContent.trim() === w);
        if (cropWord && ki >= 0) ok = ok && td[ki].textContent.trim() === cropWord;
        tr.hidden = !ok;
        if (co >= 0) {
          const cell = td[co], c = cell.textContent.trim();
          cell.className = c.startsWith('High') ? 'hi' : c.startsWith('Medium') ? 'md' : '';
          const country = ci >= 0 ? td[ci].textContent.trim() : '';
          const reg = WX_REGION[country];
          const crop = ki >= 0 ? CROP_KEY[td[ki].textContent.trim()] : CROP_KEY[t.dataset.sec];
          if (reg && !cell.querySelector('a')) {
            const p = new URLSearchParams({tab: 'weather', region: reg, window: '15', var: 'precip', date: state.date, open: '1'});
            if (crop) p.set('crop', crop);
            cell.innerHTML = `<a class="wxlink" href="#${p}" title="15-day precipitation, % of normal: ${esc(country)}">${esc(c)} &#8599;</a>`;
          }
        }
      });
    });
  }

  function renderSoil() {
    setupDate(Object.keys(M.soil));
    let items = M.soil[state.date] || [];
    if (state.country) items = items.filter(it => it.region !== 'global' ? it.countries.includes(state.country) : true);
    main.innerHTML = `<p class="note" style="margin-top:0">NOAA CPC daily soil moisture (1.6 m column) ranked against 2000-2025 for the same time of year, over wheat, corn and soybean areas. Brown = too dry, teal = too wet.</p>` + grid(items);
  }

  function renderWeather() {
    const W = M.wx;
    const ds = W ? Object.keys(W.dates).filter(d => W.dates[d].length) : [];
    if (!ds.length) {
      $('#date-wrap').hidden = true;
      main.innerHTML = '<div class="empty">Daily precipitation and temperature maps from the Daily Weather project will appear here once they are published.</div>';
      return;
    }
    setupDate(ds);
    let items = W.dates[state.date] || [];
    items = items.filter(it => String(it.window) === String(state.window || 15)
      && (!state.var || it.var === state.var) && (!state.region || it.region === state.region));
    const order = Object.keys(W.regions);
    const vo = {precip: 0, tmax: 1, tmin: 2};
    items.sort((a, b) => (order.indexOf(a.region) - order.indexOf(b.region)) || (vo[a.var] - vo[b.var]));
    let h = `<p class="note" style="margin-top:0">Station observations (NOAA GHCN-Daily) over crop areas. Precipitation as % of the 1991-2020 normal; Tmax and Tmin as departures from normal in °F. Data through ${fmtDate(state.date)}.</p>`;
    h += grid(items);
    if (W.stations && W.stations.length && !state.var) {
      h += '<h2 class="sec">Weather stations reporting</h2>' + grid(W.stations.filter(s => !state.region || s.title.toLowerCase().startsWith((W.regions[state.region] || '').toLowerCase())));
    }
    main.innerHTML = h;
    if (state.open && items.length) { state.open = ''; openLb(0); }
  }

  function staticFilter(kinds) {
    return M.static.filter(it => kinds.includes(it.kind)
      && (!state.crop || !it.crops.length || it.crops.includes(state.crop))
      && (!state.country || it.country === state.country));
  }
  function byCountry(items) {
    const groups = {};
    items.forEach(it => (groups[it.country] = groups[it.country] || []).push(it));
    const order = Object.keys(groups).sort((a, b) => idx(a) - idx(b));
    return order.length ? order.map(c => `<h2 class="sec">${esc(c)}</h2>` + grid(groups[c], it => it.crops.map(c => CROP_WORD[c]).join(', '))).join('')
      : '<div class="empty">Nothing matches these filters.</div>';
  }
  const idx = c => { const i = M.order.indexOf(c); return i < 0 ? 99 : i; };

  function renderArea() { main.innerHTML = byCountry(staticFilter(['area'])); }
  function renderCalendar() { main.innerHTML = byCountry(staticFilter(['calendar'])); }
  function renderClimate() {
    const k = state.kind ? [state.kind] : ['climograph', 'stations'];
    main.innerHTML = '<p class="note" style="margin-top:0">1991-2020 monthly normals (°F, inches) at the primary weather stations in each crop area, with crop stages from the calendars.</p>' + byCountry(staticFilter(k));
  }

  const R = {watch: renderWatch, soil: renderSoil, weather: renderWeather, area: renderArea, calendar: renderCalendar, climate: renderClimate};

  function render() {
    gallery = [];
    document.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === state.tab));
    const f = TAB_FILTERS[state.tab];
    $('#f-crop').parentElement.hidden = !f.includes('crop');
    $('#f-country').parentElement.hidden = !f.includes('country');
    $('#date-wrap').hidden = !f.includes('date');
    $('#kind-wrap').hidden = !f.includes('kind');
    $('#var-wrap').hidden = !f.includes('var');
    $('#region-wrap').hidden = !f.includes('region');
    $('#window-wrap').hidden = !f.includes('window');
    $('#f-region').value = state.region; $('#f-window').value = state.window || '15';
    $('#f-crop').value = state.crop; $('#f-country').value = state.country; $('#f-kind').value = state.kind; $('#f-var').value = state.var;
    Promise.resolve(R[state.tab]()).then(writeHash);
  }

  /* ---------- lightbox ---------- */
  const lb = $('#lb'), lbImg = lb.querySelector('img'), lbBody = lb.querySelector('.lb-body'); let lbI = 0;
  function openLb(i) { lbI = i; const it = gallery[i]; lbBody.classList.remove('zoom'); lbImg.src = it.src; lb.querySelector('.lb-cap').textContent = it.title; lb.hidden = false; }
  function step(d) { if (gallery.length) openLb((lbI + d + gallery.length) % gallery.length); }
  lb.querySelector('.lb-x').onclick = () => lb.hidden = true;
  lb.querySelector('.lb-prev').onclick = () => step(-1);
  lb.querySelector('.lb-next').onclick = () => step(1);
  lbImg.onclick = () => lbBody.classList.toggle('zoom');
  lb.addEventListener('click', e => { if (e.target === lb) lb.hidden = true; });
  document.addEventListener('keydown', e => {
    if (lb.hidden) return;
    if (e.key === 'Escape') lb.hidden = true; else if (e.key === 'ArrowLeft') step(-1); else if (e.key === 'ArrowRight') step(1);
  });
  main.addEventListener('click', e => { const c = e.target.closest('.card'); if (c) openLb(+c.dataset.i); });

  /* ---------- wiring ---------- */
  const DEFAULTS = {...state};
  window.addEventListener('hashchange', () => { if (!M) return; Object.assign(state, DEFAULTS); readHash(); lb.hidden = true; render(); window.scrollTo(0, 0); });
  document.querySelectorAll('#tabs button').forEach(b => b.onclick = () => { state.tab = b.dataset.tab; render(); });
  [['#f-crop','crop'],['#f-country','country'],['#f-date','date'],['#f-kind','kind'],['#f-var','var'],['#f-region','region'],['#f-window','window']].forEach(([s, k]) =>
    $(s).onchange = e => { state[k] = e.target.value; render(); });

  Promise.all([
    fetch('data/manifest.json', {cache: 'no-cache'}).then(r => r.json()),
    fetch('data/weather.json', {cache: 'no-cache'}).then(r => r.ok ? r.json() : null).catch(() => null),
  ]).then(([m, wx]) => {
    M = m; M.wx = wx;
    $('#updated').textContent = 'Last updated ' + m.updated_utc + (wx ? ' (weather ' + wx.updated_utc + ')' : '');
    $('#f-country').innerHTML = '<option value="">All</option>' + m.order.map(c => `<option>${esc(c)}</option>`).join('');
    $('#f-region').innerHTML = '<option value="">All regions</option>' + (wx ? Object.entries(wx.regions).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join('') : '');
    readHash();
    if (!R[state.tab]) state.tab = 'watch';
    render();
  }).catch(err => { main.innerHTML = `<div class="empty">Could not load the dashboard data (${esc(err)}).</div>`; });
})();
