const ProjA = (function(){
  const M = MA;
  function el(n, a, p){ const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; }
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const easeOut = q => 1 - Math.pow(1 - q, 3);
  let uid = 0;

  // The sequence, in ms. Every card uses it.
  const TL = { base:[0,600], arm:[600,780], head:[780,950], hand:[950,1550], line:[1550,1900], still:[1900,2000], lamp:[2000,2150], beam:[2150,2550], url:[2550,2850], hold:[2850,3500], end:3500 };
  const WEIGHT = 6;   // the pen's line width, in the drawing's grid

  const SPECS = {
    '4x5':  { w:1080, h:1350, s:.578, lens:[645,600],  slot:[80,150,680,320],   url:[130,360,92] },
    '16x9': { w:1920, h:1080, s:.512, lens:[1559,465], slot:[120,200,1000,560], url:[170,510,108] },
    '9x16': { w:1080, h:1920, s:.678, lens:[560,860],  slot:[60,250,720,340],   url:[110,460,92] }
  };
  const PAPER = { bg:'#f8f7f4', ink:'#1a1a1a', line:'#1a1a1a', text:'#1a1a1a', lamp:'#ffe9b8', glow:'#f6e7b4', glowA:.85, cone:'#f3dfa0', coneA:.38, slot:'#fbf1d2', slotA:1, font:"Newsreader, Georgia, 'Times New Roman', serif" };
  const THEMES = {
    paper: PAPER,
    lightgray:  Object.assign({}, PAPER, { bg:'#e6e4e0', cone:'#f3dfa0', coneA:.32, slot:'#faf3de', slotA:1 }),   // Projector B's light gray ground
    allblue:    Object.assign({}, PAPER, { ink:'#2f6fb0', line:'#2f6fb0' }),                                        // Projector B's blue treatment: everything the pen draws
    acetate:    Object.assign({}, PAPER, { sheet:'#8db8e8', line:'#2f6fb0' })
  };
  const VB = M.geo.vb;
  const TIP = M.geo.tip;
  const SQ = M.squiggle;
  const S0 = [SQ.start[0] - TIP[0], SQ.start[1] - TIP[1]];
  const AWAY = [1000, 150];

  function hull(pts){ pts = pts.slice().sort((a,b) => a[0]-b[0] || a[1]-b[1]); const cross = (o,a,b) => (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0]); const lo = [], up = []; for (const p of pts){ while (lo.length >= 2 && cross(lo[lo.length-2], lo[lo.length-1], p) <= 0) lo.pop(); lo.push(p); } for (let i = pts.length-1; i >= 0; i--){ const p = pts[i]; while (up.length >= 2 && cross(up[up.length-2], up[up.length-1], p) <= 0) up.pop(); up.push(p); } up.pop(); lo.pop(); return lo.concat(up); }

  function card(host, o){
    const S = SPECS[o.size], T = Object.assign({}, THEMES[o.theme], o.face || {});   // o.face: {font, text} for a sub-identity's face (JC 2026-11-07, The California Walk)
    const svg = el('svg', { viewBox:`0 0 ${S.w} ${S.h}`, role:'img', 'aria-label':o.label }, null);
    host.insertBefore(svg, host.firstChild);
    const defs = el('defs', {}, svg);
    el('rect', { x:0, y:0, width:S.w, height:S.h, fill:T.bg }, svg);

    const s = S.s;
    const mx = S.lens[0] - M.geo.lens.cx * s, my = S.lens[1] - (M.geo.lens.cy - VB[1]) * s;
    const lensX = S.lens[0], lensY = S.lens[1];

    const [sx, sy, sw, sh] = S.slot;
    const beam = el('g', { opacity:0 }, svg);
    beam.style.transformOrigin = `${lensX}px ${lensY}px`;
    beam.style.transformBox = 'view-box';
    beam.style.transform = 'scale(0.02)';
    const hp = hull([[lensX, lensY], [sx, sy], [sx+sw, sy], [sx, sy+sh], [sx+sw, sy+sh]]);
    el('path', { d:'M' + hp.map(p => p.join(' ')).join(' L') + ' Z', fill:T.cone, 'fill-opacity':T.coneA }, beam);
    el('rect', { x:sx, y:sy, width:sw, height:sh, fill:T.slot, 'fill-opacity':T.slotA }, beam);

    let fs = Math.min(S.url[2], Math.floor((sw - 2 * (S.url[0] - sx)) / (0.5 * o.url.length)));
    let url, imgW = 0, imgBase = 0;
    if (T.image){   // a sub-identity's own lettering (its site's logo, cropped), drawn in place of the URL text (JC 2026-11-07)
      imgW = sw - 2 * (S.url[0] - sx); const ih = imgW / T.aspect; imgBase = S.url[1] + ih * .2;
      fs = Math.min(S.url[2], ih * 1.15);
      url = el('image', { href:T.image, x:S.url[0], y:imgBase - ih, width:imgW, height:ih, opacity:1 }, svg);
    } else {
      url = el('text', { x:S.url[0], y:S.url[1] - (S.url[2] - fs) * .35, fill:T.text, 'font-family':T.font, 'font-size':fs, 'letter-spacing':'-0.02em', opacity:1 }, svg);
      url.textContent = o.url;
      if (o.face){   // a face wider than Newsreader: measure (the font is loaded before card() runs) and shrink to the beam
        const max = sw - 2 * (S.url[0] - sx);
        try { const w = url.getComputedTextLength(); if (w > max){ fs = Math.floor(fs * max / w); url.setAttribute('font-size', fs); url.setAttribute('y', S.url[1] - (S.url[2] - fs) * .35); } } catch(e){}
      }
    }
    const under = el('path', { d:'M0 0', fill:'none', stroke:T.line, 'stroke-width':Math.max(3, fs * .055), 'stroke-linecap':'round', 'stroke-linejoin':'round' }, beam);
    function setUnder(tw){
      const by = (T.image ? imgBase - fs * .12 : +url.getAttribute('y')) + fs * .3, amp = fs * .085;
      const [u0, u1] = SQ.u;
      under.setAttribute('d', 'M' + SQ.uv.map(([u, v]) => (S.url[0] + tw * (u - u0) / (u1 - u0)).toFixed(1) + ' ' + (by + (v - SQ.v0) / SQ.amp * amp).toFixed(1)).join(' L'));
    }
    setUnder(T.image ? imgW : fs * .5 * o.url.length);
    const measure = () => { if (T.image) return; try { const w = url.getComputedTextLength(); if (w > 10) setUnder(w); } catch(e){} };
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(measure);

    const g = el('g', { transform:`translate(${mx} ${my}) scale(${s}) translate(0 ${-VB[1]})`, fill:'none', 'stroke-width':WEIGHT, 'stroke-linecap':'round', 'stroke-linejoin':'round' }, svg);
    const glow = el('path', { d:M.geo.glass, fill:T.glow, opacity:0 }, g);
    let sheet = null;
    if (T.sheet){
      sheet = el('g', { opacity:0 }, g);
      sheet.style.transform = 'translate(90px, -70px)';
      el('path', { d:M.geo.glass, fill:T.sheet, 'fill-opacity':.22, stroke:T.line, 'stroke-width':3, transform:'translate(395 662) scale(1.06) rotate(-2) translate(-395 -662)' }, sheet);
    }
    const gid = 'halo' + (++uid);
    const rg = el('radialGradient', { id:gid }, defs);
    el('stop', { offset:'0', 'stop-color':T.lamp, 'stop-opacity':1 }, rg);
    el('stop', { offset:'.45', 'stop-color':T.lamp, 'stop-opacity':.55 }, rg);
    el('stop', { offset:'1', 'stop-color':T.lamp, 'stop-opacity':0 }, rg);
    const lamp = el('g', { opacity:0 }, g);
    el('circle', { cx:M.geo.lens.cx, cy:M.geo.lens.cy, r:M.geo.lens.r*2.2, fill:`url(#${gid})` }, lamp);
    el('circle', { cx:M.geo.lens.cx, cy:M.geo.lens.cy, r:M.geo.lens.r*.8, fill:T.lamp }, lamp);

    const isHand = st => st.g === 'hand' || st.g === 'pen';
    const drawn = [];
    const stroke = (d, len, grp, parent) => { const p = el('path', { d, stroke:T.ink }, parent); const it = { p, len, g:grp, L:len + 30 }; p.setAttribute('stroke-dasharray', `${it.L} ${len + 60}`); p.setAttribute('stroke-dashoffset', 0); drawn.push(it); return it; };
    for (const st of M.strokes) if (!isHand(st)) stroke(st.d, st.len, st.g, g);
    for (const h of M.hidden) stroke(h.d, h.len, 'base', g);
    const hand = el('g', {}, g);
    el('path', { d:M.sil, fill:T.bg }, hand);
    for (const e of M.ext) stroke(e.d, e.len, 'hand', hand);
    for (const st of M.strokes) if (isHand(st)) stroke(st.d, st.len, 'hand', hand);
    const line = el('path', { d:SQ.d, stroke:T.line, 'stroke-width':WEIGHT }, g);
    const LL = SQ.len + 20;
    line.setAttribute('stroke-dasharray', `${LL} ${SQ.len + 60}`);

    const totals = {}, cursor = {};
    for (const d of drawn) if (d.g !== 'hand') totals[d.g] = (totals[d.g] || 0) + d.len;
    for (const d of drawn){
      if (d.g === 'hand') continue;
      const [a, b] = TL[d.g];
      d.dur = Math.max(1, (b - a) * d.len / totals[d.g]);
      d.t0 = a + (cursor[d.g] || 0);
      cursor[d.g] = (cursor[d.g] || 0) + d.dur;
    }

    function handAt(t){
      const [l0, l1] = TL.line;
      if (t >= l1) return [0, 0];
      if (t >= l0){ const q = (t - l0) / (l1 - l0); const p = line.getPointAtLength(q * SQ.len); return [p.x - TIP[0], p.y - TIP[1]]; }
      const [h0, h1] = TL.hand; const q = easeOut(clamp((t - h0) / (h1 - h0), 0, 1));
      return [S0[0] + AWAY[0] * (1 - q), S0[1] + AWAY[1] * (1 - q)];
    }
    const place = (x, y) => hand.setAttribute('transform', `translate(${x.toFixed(1)} ${y.toFixed(1)})`);

    let anims = [];
    function build(){
      anims = [];
      for (const d of drawn) if (d.g !== 'hand') anims.push(d.p.animate([{ strokeDashoffset:d.L }, { strokeDashoffset:0 }], { duration:d.dur, delay:d.t0, fill:'both', easing:'linear' }));
      anims.push(line.animate([{ strokeDashoffset:LL }, { strokeDashoffset:0 }], { duration:TL.line[1] - TL.line[0], delay:TL.line[0], fill:'both', easing:'linear' }));
      if (sheet) anims.push(sheet.animate([{ opacity:0, transform:'translate(90px, -70px)' }, { opacity:1, transform:'translate(0px, 0px)' }], { duration:260, delay:TL.head[1] - 260, fill:'both', easing:'cubic-bezier(.2,.8,.2,1)' }));
      const flick = (peak) => [{ opacity:0, offset:0 }, { opacity:0, offset:.001 }, { opacity:peak*.9, offset:.02 }, { opacity:peak*.25, offset:.4 }, { opacity:peak, offset:.9 }, { opacity:peak, offset:1 }];
      anims.push(lamp.animate(flick(1), { duration:TL.lamp[1] - TL.lamp[0], delay:TL.lamp[0], fill:'both' }));
      anims.push(glow.animate(flick(T.glowA), { duration:TL.lamp[1] - TL.lamp[0], delay:TL.lamp[0], fill:'both' }));
      anims.push(beam.animate([{ opacity:0, transform:'scale(0.02)' }, { opacity:1, transform:'scale(1)' }], { duration:TL.beam[1] - TL.beam[0], delay:TL.beam[0], fill:'both', easing:'cubic-bezier(.2,.7,.2,1)' }));
      anims.push(url.animate([{ opacity:0 }, { opacity:1 }], { duration:TL.url[1] - TL.url[0], delay:TL.url[0], fill:'both' }));
      for (const a of anims) a.pause();    // the shared clock steps them
    }
    function rest(){
      for (const d of drawn) d.p.setAttribute('stroke-dashoffset', 0);
      line.setAttribute('stroke-dashoffset', 0);
      if (sheet){ sheet.setAttribute('opacity', 1); sheet.style.transform = 'translate(0px, 0px)'; }
      lamp.setAttribute('opacity', 1); glow.setAttribute('opacity', T.glowA);
      beam.setAttribute('opacity', 1); beam.style.transform = 'scale(1)';
      url.setAttribute('opacity', 1);
      place(0, 0);
    }
    function seek(t){
      t = clamp(t, 0, TL.end);
      if (!WAAPI){ rest(); return; }
      if (!anims.length) build();
      for (const a of anims) a.currentTime = t;
      place(...handAt(t));
    }
    rest();
    seek(TL.end);
    return { svg, seek, end:TL.end };
  }
  return { card, TL };
})();
