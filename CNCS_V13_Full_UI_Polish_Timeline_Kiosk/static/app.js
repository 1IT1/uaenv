let __audioCtx = null;
let __soundEnabled = (localStorage.getItem('cncs_sound') || document.body?.dataset?.soundDefault || 'on') !== 'off';
let __lastAlertCount = null;
let __lastEmergency = null;
let __lastSimulationEnabled = null;
let __mapRegistry = {};

function ensureAudio() {
  if (!__audioCtx) __audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  if (__audioCtx.state === 'suspended') __audioCtx.resume();
  return __audioCtx;
}
function tone(freq=880, duration=0.15, type='sine', gainValue=0.03, when=0) {
  if (!__soundEnabled) return;
  const ctx = ensureAudio();
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type; osc.frequency.value = freq;
  gain.gain.value = gainValue;
  osc.connect(gain); gain.connect(ctx.destination);
  osc.start(ctx.currentTime + when);
  gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + when + duration);
  osc.stop(ctx.currentTime + when + duration);
}
function playWarningSequence() { tone(720,0.12,'square',0.04); tone(980,0.18,'square',0.04,0.17); }
function playEmergencyTone() { tone(420,0.22,'sawtooth',0.05); tone(320,0.25,'sawtooth',0.05,0.24); tone(420,0.32,'sawtooth',0.05,0.52); }
function playSimulationTone(name='combat') {
  if (name === 'engine') { tone(240,0.28,'triangle',0.04); tone(180,0.24,'triangle',0.04,0.26); return; }
  if (name === 'jam') { tone(840,0.1,'square',0.03); tone(660,0.12,'square',0.03,0.14); tone(540,0.14,'square',0.03,0.3); return; }
  if (name === 'boarding') { tone(560,0.18,'sawtooth',0.04); tone(700,0.18,'sawtooth',0.04,0.2); return; }
  tone(680,0.14,'sawtooth',0.04); tone(880,0.16,'sawtooth',0.04,0.16); tone(1080,0.18,'sawtooth',0.04,0.34);
}

function initSoundSystem() {
  const btn = document.getElementById('soundToggle');
  const audioTag = document.getElementById('audioStateTag');
  const sync = () => {
    if (btn) btn.textContent = __soundEnabled ? '🔊 Sound ON' : '🔇 Sound OFF';
    if (audioTag) audioTag.textContent = __soundEnabled ? 'ON' : 'OFF';
  };
  sync();
  if (btn) {
    btn.addEventListener('click', () => {
      __soundEnabled = !__soundEnabled;
      localStorage.setItem('cncs_sound', __soundEnabled ? 'on' : 'off');
      sync();
      if (__soundEnabled) tone(660,0.1,'triangle',0.03);
    });
  }
  document.body.addEventListener('click', () => { if (__soundEnabled) ensureAudio(); }, { once:true });
}

function getThreatColor(threat) {
  if (threat === 'critical' || threat === 'HIGH') return '#ff6288';
  if (threat === 'warning' || threat === 'MEDIUM') return '#ffd56e';
  return '#68ffaf';
}

function startTacticalMap(canvasId, opts={}) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  const state = {
    canvas,
    ctx: canvas.getContext('2d'),
    contacts: JSON.parse(canvas.dataset.contacts || '[]'),
    range: Number(canvas.dataset.range || 6),
    advanced: !!opts.advanced,
    cinematic: !!opts.cinematic,
    heavy: !!opts.heavy,
    sweep: 0,
    stars: Array.from({length: 30}, (_,i) => ({ x: (i*37)%100 / 100, y: (i*19)%100 / 100, a: 0.15 + (i%5)*0.06 }))
  };
  state.contacts = state.contacts.map((c, i) => ({ ...c, phase: i * 0.9, heading: c.heading || c.bearing || 0 }));
  __mapRegistry[canvasId] = state;
  requestAnimationFrame(() => drawTacticalMap(canvasId));
}

function updateTacticalMap(canvasId, contacts, range) {
  const map = __mapRegistry[canvasId];
  if (!map) return;
  map.contacts = (contacts || []).map((c, i) => ({ ...c, phase: i * 0.9, heading: c.heading || c.bearing || 0 }));
  if (range) map.range = Number(range);
}

function drawTacticalMap(canvasId) {
  const map = __mapRegistry[canvasId];
  if (!map) return;
  const { canvas, ctx } = map;
  const w = canvas.width, h = canvas.height, cx = w/2, cy = h/2, r = Math.min(w,h) * 0.42;
  const now = performance.now() / 1000;

  ctx.clearRect(0,0,w,h);
  const bg = ctx.createLinearGradient(0,0,0,h);
  bg.addColorStop(0, '#06111a');
  bg.addColorStop(1, '#031019');
  ctx.fillStyle = bg;
  ctx.fillRect(0,0,w,h);

  if (map.cinematic) {
    map.stars.forEach(s => {
      ctx.fillStyle = `rgba(120,220,255,${s.a + Math.sin(now + s.x*8)*0.06})`;
      ctx.fillRect(s.x*w, s.y*h, 1.5, 1.5);
    });
  }

  ctx.save();
  ctx.strokeStyle = 'rgba(60,232,255,.08)';
  for (let x=20; x<w; x+=48) { ctx.beginPath(); ctx.moveTo(x,16); ctx.lineTo(x,h-16); ctx.stroke(); }
  for (let y=20; y<h; y+=48) { ctx.beginPath(); ctx.moveTo(16,y); ctx.lineTo(w-16,y); ctx.stroke(); }
  ctx.restore();

  const bgGrad = ctx.createRadialGradient(cx, cy, r*0.08, cx, cy, r*1.18);
  bgGrad.addColorStop(0, 'rgba(18,42,56,.38)');
  bgGrad.addColorStop(1, 'rgba(3,9,14,0)');
  ctx.fillStyle = bgGrad;
  ctx.fillRect(0,0,w,h);

  ctx.strokeStyle = 'rgba(60,232,255,.14)';
  for (let i=1; i<=5; i++) {
    ctx.beginPath();
    ctx.arc(cx, cy, r*i/5, 0, Math.PI*2);
    ctx.stroke();
  }
  if (map.heavy) {
    ctx.strokeStyle = 'rgba(123,216,255,.12)';
    ctx.beginPath();
    ctx.arc(cx, cy, r*1.04, -Math.PI*0.18, Math.PI*0.18);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(cx, cy, r*1.04, Math.PI*0.82, Math.PI*1.18);
    ctx.stroke();
  }
  for (let i=0; i<12; i++) {
    const a = (Math.PI*2/12)*i;
    ctx.beginPath();
    ctx.moveTo(cx,cy);
    ctx.lineTo(cx+Math.cos(a)*r, cy+Math.sin(a)*r);
    ctx.stroke();
  }
  ctx.strokeStyle='rgba(60,232,255,.28)';
  ctx.lineWidth=1.25;
  ctx.strokeRect(18,18,w-36,h-36);

  if (map.heavy) {
    ctx.strokeStyle='rgba(123,216,255,.38)';
    ctx.lineWidth=2;
    [[28,28,54,28],[28,28,28,54],[w-28,28,w-54,28],[w-28,28,w-28,54],[28,h-28,54,h-28],[28,h-28,28,h-54],[w-28,h-28,w-54,h-28],[w-28,h-28,w-28,h-54]].forEach(l=>{ctx.beginPath();ctx.moveTo(l[0],l[1]);ctx.lineTo(l[2],l[3]);ctx.stroke();});
    ctx.fillStyle='rgba(223,252,255,.8)';
    ctx.font='12px Orbitron';
    ctx.fillText('TACTICAL GRID', 34, h-34);
    ctx.fillText('CNCS / COMMAND PLOT', w-220, h-34);
  }

  ctx.font='12px Orbitron';
  ctx.fillStyle='rgba(223,252,255,.84)';
  ctx.fillText('N', cx-5, cy-r-14); ctx.fillText('E', cx+r+10, cy+5); ctx.fillText('S', cx-5, cy+r+24); ctx.fillText('W', cx-r-18, cy+5);

  map.sweep += map.advanced ? 0.021 : 0.014;
  const coneAngle = map.advanced ? 0.54 : 0.30;
  const sweepGrad = ctx.createRadialGradient(cx, cy, 0, cx, cy, r);
  sweepGrad.addColorStop(0, 'rgba(60,232,255,.22)');
  sweepGrad.addColorStop(0.4, 'rgba(60,232,255,.12)');
  sweepGrad.addColorStop(1, 'rgba(60,232,255,0)');
  ctx.save();
  ctx.translate(cx,cy);
  ctx.rotate(map.sweep);
  ctx.fillStyle = sweepGrad;
  ctx.beginPath();
  ctx.moveTo(0,0);
  ctx.arc(0,0,r,-coneAngle/2, coneAngle/2);
  ctx.closePath();
  ctx.fill();
  ctx.strokeStyle='rgba(120,245,255,.85)';
  ctx.lineWidth=2.6;
  ctx.beginPath(); ctx.moveTo(0,0); ctx.lineTo(r,0); ctx.stroke();
  ctx.restore();

  ctx.font='11px Inter';
  ctx.fillStyle='rgba(137,162,183,.72)';
  for (let i=1; i<=4; i++) ctx.fillText(`${Math.round((map.range/4)*i)}nm`, cx+8, cy-(r*i/4)-4);

  map.contacts.forEach((c, idx) => {
    const orbit = (Math.sin(now*0.45 + c.phase) * 0.07);
    const dist = Math.max(0.12, Math.min(map.range, Number(c.distance_nm || 1) + orbit));
    const angle = ((Number(c.bearing || 0) - 90) * Math.PI/180) + Math.sin(now*0.35 + idx) * 0.015;
    const rr = (dist / map.range) * r;
    const x = cx + Math.cos(angle)*rr;
    const y = cy + Math.sin(angle)*rr;
    const color = getThreatColor(c.threat);
    const heading = ((Number(c.heading || c.bearing || 0)-90) * Math.PI/180);

    ctx.strokeStyle = color + '66';
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x - Math.cos(heading)*26, y - Math.sin(heading)*26);
    ctx.stroke();

    if (map.advanced) {
      ctx.strokeStyle = color + '35';
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(x, y);
      ctx.stroke();
    }

    ctx.strokeStyle = color + '55';
    ctx.lineWidth = 1.1;
    ctx.beginPath();
    ctx.arc(x, y, 11 + 3*Math.sin(now*4 + idx), 0, Math.PI*2);
    ctx.stroke();

    const pulse = 1 + 0.22*Math.sin(now*5 + idx);
    ctx.shadowBlur = 18; ctx.shadowColor = color;
    ctx.fillStyle = color;
    ctx.beginPath(); ctx.arc(x, y, 4.5*pulse, 0, Math.PI*2); ctx.fill();
    ctx.shadowBlur = 0;

    if (map.advanced) {
      ctx.fillStyle = 'rgba(223,252,255,.94)';
      ctx.font = '11px Orbitron';
      const boxW = map.heavy ? 118 : 0;
      if (map.heavy) {
        ctx.fillStyle = 'rgba(4,12,18,.72)';
        ctx.strokeStyle = color + '55';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.roundRect(x+8, y-18, boxW, 42, 10);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = 'rgba(223,252,255,.94)';
      }
      ctx.fillText(c.id, x+14, y-4);
      ctx.font = '10px Inter';
      ctx.fillStyle='rgba(223,252,255,.76)';
      ctx.fillText(`${c.type} · ${dist.toFixed(1)}nm`, x+14, y+9);
      ctx.fillText(`${c.speed_kt || 0}kt · ${Number(c.bearing || 0)}°`, x+14, y+21);
    }
  });

  if (map.cinematic) {
    ctx.fillStyle = 'rgba(223,252,255,.42)';
    ctx.font = '11px Orbitron';
    ctx.fillText('CNCS TACTICAL RENDER', 28, 36);
    ctx.fillText(`TRACKS ${map.contacts.length.toString().padStart(2,'0')}`, w-150, 36);
    if (map.heavy) {
      ctx.fillText(`RANGE ${map.range} NM`, w-150, 54);
      ctx.fillText('SECTOR LOCK ACTIVE', 28, 54);
      ctx.strokeStyle='rgba(255,98,136,.18)';
      ctx.lineWidth=1;
      ctx.beginPath();
      ctx.arc(cx, cy, r*0.74, -0.34, 0.34);
      ctx.stroke();
    }
  }

  requestAnimationFrame(() => drawTacticalMap(canvasId));
}

function renderSimulationContacts(contacts) {
  const table = document.getElementById('contactTable');
  if (!table) return;
  let html = '<tr><th>ID</th><th>Type</th><th>Bearing</th><th>Distance</th><th>Threat</th></tr>';
  (contacts || []).forEach(c => {
    html += `<tr><td>${c.id}</td><td>${c.type}</td><td>${c.bearing}°</td><td>${c.distance_nm} nm</td><td>${String(c.threat).toUpperCase()}</td></tr>`;
  });
  table.innerHTML = html;
}

function renderSimulationAlerts(alerts) {
  const list = document.getElementById('simAlertList');
  if (!list) return;
  list.innerHTML = (alerts || []).slice(0,6).map(a => `
    <div class="alert-card ${a.severity}">
      <div><div class="small">${a.source}</div><div>${a.message}</div></div>
      <span class="tag">${String(a.severity).toUpperCase()}</span>
    </div>`).join('');
}

function reflectSimulationState(data) {
  const sim = data.simulation || {enabled:false, label:'Standby', message:''};
  const badge = document.getElementById('simStateBadge'); if (badge) badge.textContent = sim.enabled ? 'ON' : 'OFF';
  const simLabel = document.getElementById('simLabel'); if (simLabel) simLabel.textContent = sim.label;
  const simLabel2 = document.getElementById('simLabelInline'); if (simLabel2) simLabel2.textContent = sim.label;
  const title = document.getElementById('simStateTitle'); if (title) title.textContent = sim.label;
  const msg = document.getElementById('simMessage'); if (msg) msg.textContent = sim.message || '';
  const msg2 = document.getElementById('simStateMessage'); if (msg2) msg2.textContent = sim.message || '';
  const threat = document.getElementById('simThreat'); if (threat) threat.textContent = data.summary.threat_level;
  const mission = document.getElementById('simMission'); if (mission) mission.textContent = data.summary.mission_mode;
  const sys = document.getElementById('simSystemState'); if (sys) sys.textContent = data.summary.system_state;
  const a = document.getElementById('simAlerts'); if (a) a.textContent = data.summary.alerts;
  document.querySelectorAll('[data-scenario-card]').forEach(card => card.classList.toggle('active', card.dataset.scenarioCard === sim.scenario && sim.enabled));
}

function initSimulationControls() {
  document.querySelectorAll('.sim-trigger').forEach(btn => {
    btn.addEventListener('click', async () => {
      const scenario = btn.dataset.scenario || 'standby';
      try {
        const endpoint = scenario === 'standby' ? '/simulation/reset' : '/simulation/trigger';
        const body = scenario === 'standby' ? {} : { scenario };
        const res = await fetch(endpoint, { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body) });
        if (!res.ok) return;
        const payload = await res.json();
        const data = payload.status || payload;
        updateDashboardState(data);
        reflectSimulationState(data);
        renderSimulationContacts(data.tactical_map?.contacts || []);
        renderSimulationAlerts(data.alerts || []);
        updateTacticalMap('tacticalMap', data.tactical_map?.contacts || [], data.tactical_map?.range_nm || 6);
        if (scenario === 'standby') tone(520,0.12,'triangle',0.03); else playSimulationTone(scenario);
      } catch (e) { console.warn(e); }
    });
  });
}

function updateDashboardState(data) {
  const clock = document.getElementById('liveClock'); if (clock) clock.textContent = data.timestamp;
  const count = data.summary.alerts || 0;
  const a = document.getElementById('alertCount'); if (a) a.textContent = count;
  const body = document.body;
  body.classList.toggle('emergency-active', !!data.summary.emergency_mode);
  if (__lastAlertCount !== null && count > __lastAlertCount) playWarningSequence();
  __lastAlertCount = count;
  const em = !!data.summary.emergency_mode;
  if (__lastEmergency !== null && em && !__lastEmergency) playEmergencyTone();
  __lastEmergency = em;
  const sim = !!(data.simulation && data.simulation.enabled);
  if (__lastSimulationEnabled !== null && sim && !__lastSimulationEnabled) playSimulationTone(data.simulation.scenario);
  __lastSimulationEnabled = sim;
  const tMap = document.getElementById('tacticalMap');
  if (tMap && data.tactical_map) updateTacticalMap('tacticalMap', data.tactical_map.contacts, data.tactical_map.range_nm);
}

function startPolling() {
  setInterval(async () => {
    try {
      const res = await fetch('/api/status');
      if (!res.ok) return;
      const data = await res.json();
      updateDashboardState(data);
      reflectSimulationState(data);
      renderSimulationContacts(data.tactical_map?.contacts || []);
      renderSimulationAlerts(data.alerts || []);
      const comm = document.getElementById('commBar'); if (comm && data.sections.communications) comm.style.width = `${data.sections.communications.signal}%`;
      const fuel = document.getElementById('fuelBar'); if (fuel && data.sections.engineering) fuel.style.width = `${data.sections.engineering.fuel}%`;
      const water = document.getElementById('waterBar'); if (water && data.sections.engineering) water.style.width = `${data.sections.engineering.fresh_water}%`;
    } catch(e) { console.warn(e); }
  }, 3000);
}


document.addEventListener("DOMContentLoaded", () => {
  initSoundSystem();
  startPolling();
  initSimulationControls();
});


function setKioskBadge(active){
  const a = document.getElementById('kioskStateBadge');
  const b = document.getElementById('timelineKioskBadge');
  if (a) a.textContent = active ? 'KIOSK' : 'WINDOWED';
  if (b) b.textContent = active ? 'LIVE' : 'READY';
  const btn = document.getElementById('kioskToggle');
  const quick = document.getElementById('quickKioskBtn');
  if (btn) btn.textContent = active ? '⛶ Exit Kiosk' : '⛶ Kiosk Mode';
  if (quick) quick.textContent = active ? 'Exit Kiosk Display' : 'Kiosk Display';
}

async function toggleKioskMode(){
  const active = document.body.classList.contains('kiosk-active');
  try {
    if (!active) {
      if (document.documentElement.requestFullscreen) await document.documentElement.requestFullscreen();
      document.body.classList.add('kiosk-active');
      localStorage.setItem('cncs_kiosk','on');
      tone(720,0.08,'triangle',0.03);
    } else {
      if (document.fullscreenElement && document.exitFullscreen) await document.exitFullscreen();
      document.body.classList.remove('kiosk-active');
      localStorage.setItem('cncs_kiosk','off');
      tone(420,0.08,'triangle',0.03);
    }
  } catch(e) {
    document.body.classList.toggle('kiosk-active');
    localStorage.setItem('cncs_kiosk', document.body.classList.contains('kiosk-active') ? 'on' : 'off');
  }
  setKioskBadge(document.body.classList.contains('kiosk-active'));
}

function initKioskMode(){
  const remembered = localStorage.getItem('cncs_kiosk') === 'on';
  if (remembered) document.body.classList.add('kiosk-active');
  setKioskBadge(document.body.classList.contains('kiosk-active'));
  ['kioskToggle','quickKioskBtn','actionToggleKiosk'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('click', toggleKioskMode);
  });
  document.addEventListener('fullscreenchange', () => {
    if (!document.fullscreenElement) {
      document.body.classList.remove('kiosk-active');
      localStorage.setItem('cncs_kiosk','off');
    }
    setKioskBadge(document.body.classList.contains('kiosk-active'));
  });
}

function initCommandEnhancements(){
  const btn = document.getElementById('quickScrollTimeline');
  if (btn) btn.addEventListener('click', () => {
    const target = document.getElementById('commandTimeline');
    if (target) target.scrollIntoView({ behavior:'smooth', block:'start' });
  });
  const timer = document.getElementById('missionTimer');
  if (timer) {
    let secs = 0;
    setInterval(() => {
      secs += 1;
      const h = String(Math.floor(secs/3600)).padStart(2,'0');
      const m = String(Math.floor((secs%3600)/60)).padStart(2,'0');
      const s = String(secs%60).padStart(2,'0');
      timer.textContent = `${h}:${m}:${s}`;
    }, 1000);
  }
}
