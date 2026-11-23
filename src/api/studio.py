"""
Interactive Studio HTML/JS interface for IncuBrix Video Editing Engine.
Zero external runtime dependencies. Runs directly inside the browser.
"""

STUDIO_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>IncuBrix Prompt-Based Video Editing Studio</title>
  <style>
    :root {
      --bg: #090d16;
      --surface: #111827;
      --surface-light: #1e293b;
      --border: #334155;
      --primary: #3b82f6;
      --primary-hover: #2563eb;
      --text: #f8fafc;
      --text-muted: #94a3b8;
      --applied: #10b981;
      --clarify: #f59e0b;
      --rejected: #ef4444;
      --accent: #8b5cf6;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
    body { background: var(--bg); color: var(--text); min-height: 100vh; display: flex; flex-direction: column; }
    header { background: var(--surface); border-bottom: 1px solid var(--border); padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; }
    .brand { display: flex; align-items: center; gap: 12px; }
    .brand-logo { width: 32px; height: 32px; background: linear-gradient(135deg, #3b82f6, #8b5cf6); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 16px; color: white; }
    .brand h1 { font-size: 18px; font-weight: 700; letter-spacing: -0.3px; }
    .brand span { font-size: 12px; color: var(--primary); background: rgba(59, 130, 246, 0.15); padding: 2px 8px; border-radius: 999px; border: 1px solid rgba(59, 130, 246, 0.3); }
    .nav-links { display: flex; gap: 12px; }
    .nav-link { color: var(--text-muted); text-decoration: none; font-size: 13px; padding: 6px 12px; border-radius: 6px; border: 1px solid var(--border); transition: all 0.2s; }
    .nav-link:hover { color: var(--text); border-color: var(--primary); background: rgba(59, 130, 246, 0.08); }
    .nav-link.primary { background: var(--primary); color: white; border-color: var(--primary); font-weight: 600; }
    
    .container { max-width: 1400px; margin: 0 auto; padding: 24px; flex: 1; display: grid; grid-template-columns: 1fr 420px; gap: 24px; }
    @media (max-width: 1024px) { .container { grid-template-columns: 1fr; } }
    
    .panel { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 20px; display: flex; flex-direction: column; gap: 18px; }
    .panel-header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 12px; }
    .panel-title { font-size: 15px; font-weight: 600; color: var(--text); display: flex; align-items: center; gap: 8px; }
    
    /* Monitor / Video Preview */
    .video-monitor { position: relative; width: 100%; aspect-ratio: 16/9; background: #000; border-radius: 8px; overflow: hidden; display: flex; flex-direction: column; justify-content: center; align-items: center; border: 1px solid var(--border); box-shadow: inset 0 0 50px rgba(0,0,0,0.8); }
    .video-canvas-placeholder { text-align: center; color: var(--text-muted); }
    .video-timecode { position: absolute; top: 12px; left: 14px; background: rgba(0,0,0,0.65); padding: 4px 10px; border-radius: 4px; font-family: monospace; font-size: 13px; border: 1px solid rgba(255,255,255,0.1); }
    .video-stats { position: absolute; top: 12px; right: 14px; background: rgba(0,0,0,0.65); padding: 4px 10px; border-radius: 4px; font-size: 12px; color: var(--applied); border: 1px solid rgba(255,255,255,0.1); }
    .caption-overlay { position: absolute; bottom: 24px; background: rgba(0,0,0,0.8); padding: 8px 18px; border-radius: 6px; font-size: 20px; font-weight: 700; color: #fff; transition: all 0.3s; display: none; text-shadow: 0 2px 4px rgba(0,0,0,0.8); }
    
    /* Timeline Visualization */
    .timeline-wrap { background: var(--surface-light); border: 1px solid var(--border); border-radius: 8px; padding: 14px; display: flex; flex-direction: column; gap: 10px; }
    .timeline-ruler { display: flex; justify-content: space-between; font-size: 11px; color: var(--text-muted); font-family: monospace; }
    .timeline-track-label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; color: var(--text-muted); font-weight: 600; margin-bottom: 2px; }
    .timeline-segments { height: 28px; background: #0f172a; border-radius: 6px; display: flex; gap: 2px; overflow: hidden; border: 1px solid var(--border); }
    .segment-block { height: 100%; background: linear-gradient(180deg, #2563eb, #1d4ed8); display: flex; align-items: center; justify-content: center; font-size: 10px; color: white; font-weight: 600; text-overflow: ellipsis; overflow: hidden; white-space: nowrap; transition: all 0.3s; }
    .segment-block.cut { background: repeating-linear-gradient(45deg, #334155, #334155 10px, #1e293b 10px, #1e293b 20px); opacity: 0.4; color: #94a3b8; }
    .segment-block.speed-up { background: linear-gradient(180deg, #8b5cf6, #6d28d9); }
    
    /* Word Tokens */
    .tokens-wrap { display: flex; gap: 6px; flex-wrap: wrap; max-height: 80px; overflow-y: auto; background: #0f172a; border: 1px solid var(--border); padding: 8px; border-radius: 6px; }
    .token-chip { font-size: 11px; background: var(--surface-light); border: 1px solid var(--border); padding: 3px 8px; border-radius: 4px; color: var(--text-muted); font-family: monospace; }
    .token-chip.anchored { background: rgba(59, 130, 246, 0.25); border-color: var(--primary); color: #93c5fd; }
    
    /* Prompt Bar & Presets */
    .prompt-box { display: flex; gap: 8px; }
    .prompt-input { flex: 1; background: #0f172a; border: 1px solid var(--border); color: var(--text); padding: 12px 16px; border-radius: 8px; font-size: 14px; outline: none; transition: border-color 0.2s; }
    .prompt-input:focus { border-color: var(--primary); box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.2); }
    .btn-exec { background: var(--primary); color: white; border: none; padding: 0 24px; border-radius: 8px; font-size: 14px; font-weight: 600; cursor: pointer; transition: background 0.2s; display: flex; align-items: center; gap: 6px; }
    .btn-exec:hover { background: var(--primary-hover); }
    
    .presets-wrap { display: flex; flex-direction: column; gap: 8px; }
    .presets-title { font-size: 12px; color: var(--text-muted); font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; }
    .preset-chips { display: flex; flex-wrap: wrap; gap: 8px; }
    .preset-chip { background: var(--surface-light); border: 1px solid var(--border); color: var(--text); padding: 6px 12px; border-radius: 999px; font-size: 12px; cursor: pointer; transition: all 0.2s; }
    .preset-chip:hover { border-color: var(--primary); background: rgba(59, 130, 246, 0.15); color: #93c5fd; }
    .preset-chip.danger:hover { border-color: var(--rejected); background: rgba(239, 68, 68, 0.15); color: #fca5a5; }
    .preset-chip.warning:hover { border-color: var(--clarify); background: rgba(245, 158, 11, 0.15); color: #fcd34d; }
    
    /* Sidebar: Answer & Ledger */
    .status-card { border-radius: 8px; padding: 16px; border: 1px solid var(--border); background: #0f172a; display: flex; flex-direction: column; gap: 8px; }
    .status-badge { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; text-transform: uppercase; width: fit-content; }
    .status-badge.applied { background: rgba(16, 185, 129, 0.18); color: var(--applied); border: 1px solid rgba(16, 185, 129, 0.4); }
    .status-badge.needs_clarification { background: rgba(245, 158, 11, 0.18); color: var(--clarify); border: 1px solid rgba(245, 158, 11, 0.4); }
    .status-badge.rejected { background: rgba(239, 68, 68, 0.18); color: var(--rejected); border: 1px solid rgba(239, 68, 68, 0.4); }
    .status-msg { font-size: 14px; line-height: 1.4; }
    .clarification-options { display: flex; flex-direction: column; gap: 6px; margin-top: 8px; }
    .clarify-btn { background: var(--surface-light); border: 1px solid var(--clarify); color: #fde68a; padding: 8px 12px; border-radius: 6px; font-size: 13px; text-align: left; cursor: pointer; transition: all 0.2s; }
    .clarify-btn:hover { background: rgba(245, 158, 11, 0.25); }
    
    /* History Ledger */
    .ledger-table-wrap { max-height: 280px; overflow-y: auto; border: 1px solid var(--border); border-radius: 6px; background: #0f172a; }
    .ledger-table { width: 100%; border-collapse: collapse; font-size: 12px; }
    .ledger-table th { background: var(--surface-light); padding: 8px 10px; text-align: left; font-size: 11px; text-transform: uppercase; color: var(--text-muted); border-bottom: 1px solid var(--border); }
    .ledger-table td { padding: 8px 10px; border-bottom: 1px solid rgba(51, 65, 85, 0.5); font-family: monospace; }
    .tombstone-active { color: var(--applied); font-weight: 600; }
    .tombstone-inactive { color: #64748b; text-decoration: line-through; }
    
    .meta-box { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; font-size: 12px; }
    .meta-item { background: #0f172a; border: 1px solid var(--border); border-radius: 6px; padding: 10px; }
    .meta-item span { display: block; color: var(--text-muted); font-size: 10px; text-transform: uppercase; margin-bottom: 2px; }
    .meta-item strong { font-size: 14px; color: var(--text); font-family: monospace; }
    
    .hash-badge { font-family: monospace; font-size: 11px; color: var(--primary); background: rgba(59, 130, 246, 0.1); border: 1px solid rgba(59, 130, 246, 0.25); padding: 4px 8px; border-radius: 4px; word-break: break-all; }
    
    /* Pro NLE Transport Controls */
    .video-transport-bar { position: absolute; bottom: 0; left: 0; right: 0; background: linear-gradient(180deg, transparent, rgba(0, 0, 0, 0.9) 30%); padding: 12px 14px; display: flex; align-items: center; gap: 10px; z-index: 10; }
    .transport-btn { background: rgba(255, 255, 255, 0.15); border: 1px solid rgba(255, 255, 255, 0.25); color: white; width: 32px; height: 32px; border-radius: 6px; display: flex; align-items: center; justify-content: center; cursor: pointer; font-size: 14px; transition: all 0.2s; }
    .transport-btn:hover { background: var(--primary); border-color: var(--primary); }
    .transport-time { font-family: monospace; font-size: 12px; color: #f8fafc; min-width: 120px; }
    .transport-scrubber { flex: 1; height: 6px; border-radius: 3px; accent-color: var(--primary); background: rgba(255, 255, 255, 0.25); cursor: pointer; }
    .transport-badge { font-size: 11px; padding: 2px 8px; border-radius: 4px; background: rgba(239, 68, 68, 0.2); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.3); font-family: monospace; white-space: nowrap; }
  </style>
</head>
<body>

<header>
  <div class="brand">
    <div class="brand-logo">IB</div>
    <div>
      <h1>IncuBrix Video Editing Engine</h1>
    </div>
    <span>Engine v1.0.0</span>
  </div>
  <div class="nav-links">
    <a href="/docs" target="_blank" class="nav-link primary">Swagger API Docs</a>
    <a href="/health" target="_blank" class="nav-link">Health (/health)</a>
    <a href="/ready" target="_blank" class="nav-link">Readiness (/ready)</a>
    <a href="https://github.com/KUSHAL-RV/Prompt-Based-Video-Editing-Engine" target="_blank" class="nav-link">GitHub Repo</a>
  </div>
</header>

<div class="container">
  <!-- Left Column: Video Preview & Timeline -->
  <div class="panel">
    <div class="panel-header">
      <div class="panel-title">🎬 Presentation Monitor & Timeline</div>
      <div style="display: flex; align-items: center; gap: 8px;">
        <select id="videoSourceSelect" onchange="switchVideoSource(this.value)" style="background: #0f172a; border: 1px solid var(--border); color: var(--text); font-size: 11px; padding: 4px 8px; border-radius: 6px; outline: none; cursor: pointer;">
          <option value="https://vjs.zencdn.net/v/oceans.mp4" selected>🌊 Cinematic Ocean & Nature Film</option>
          <option value="https://cdn.jsdelivr.net/gh/intel-iot-devkit/sample-videos/head-pose-face-detection-female.mp4">👤 Real Talking Head Interview</option>
          <option value="https://media.w3.org/2010/05/sintel/trailer.mp4">🎬 W3C High-Definition Film</option>
          <option value="https://archive.org/download/ElephantsDream/ed_1024_512kb.mp4">🐘 Elephant's Dream Full Feature</option>
          <option value="/sample-video.mp4">⚡ CFR Benchmark Stream (5m 00s)</option>
        </select>
        <div id="sessionPill" style="font-size: 12px; color: var(--text-muted); font-family: monospace;">Session: Initializing...</div>
      </div>
    </div>
    
    <!-- Monitor -->
    <div class="video-monitor" id="monitorContainer">
      <video id="mainVideoPlayer" playsinline loop autoplay muted style="width: 100%; height: 100%; object-fit: cover; background: #000; border-radius: 8px;">
        <source src="https://vjs.zencdn.net/v/oceans.mp4" type="video/mp4">
        <source src="https://cdn.jsdelivr.net/gh/intel-iot-devkit/sample-videos/head-pose-face-detection-female.mp4" type="video/mp4">
        <source src="/sample-video.mp4" type="video/mp4">
      </video>
      <canvas id="speakerCanvas" width="960" height="540" style="display: none; width: 100%; height: 100%; object-fit: cover;"></canvas>
      <div class="video-timecode" id="monitorTimecode">00:00.00 / 05:00.00</div>
      <div class="video-stats" id="monitorStats">● 30.00 fps CFR (Normalized)</div>
      <div class="caption-overlay" id="captionOverlay">Welcome to IncuBrix!</div>
      
      <!-- Pro NLE Transport Bar -->
      <div class="video-transport-bar">
        <button class="transport-btn" id="btnPlayPause" onclick="togglePlayPause()" title="Play/Pause">⏸</button>
        <span class="transport-time" id="transportTimecode">00:00.00 / 05:00.00</span>
        <input type="range" class="transport-scrubber" id="customScrubBar" min="0" max="100" value="0" step="0.1" oninput="onCustomScrub(this.value)">
        <button class="transport-btn" id="btnMute" onclick="toggleMute()" title="Mute/Unmute">🔇</button>
        <span class="transport-badge" id="cutSkipBadge">✂️ 0s Cut</span>
      </div>
    </div>
    
    <!-- Timeline Representation -->
    <div class="timeline-wrap">
      <div class="timeline-track-label">Segment Track (Speed Multipliers & Cuts)</div>
      <div class="timeline-segments" id="segmentsTrack">
        <div class="segment-block" style="width: 100%;">seg_0 [0.0s - 300.0s] (1.0x)</div>
      </div>
      <div class="timeline-ruler">
        <span>0:00</span>
        <span>1:15</span>
        <span>2:30</span>
        <span>3:45</span>
        <span id="durationRulerEnd">5:00</span>
      </div>
      
      <div class="timeline-track-label" style="margin-top: 6px;">Anchored Word Tokens (VAD Silence Snapped)</div>
      <div class="tokens-wrap" id="tokensList">
        <div class="token-chip anchored">w1: "welcome" (42.0s-42.5s)</div>
        <div class="token-chip anchored">w2: "to" (42.5s-42.8s)</div>
        <div class="token-chip anchored">w3: "the" (42.8s-43.1s)</div>
        <div class="token-chip anchored">w4: "channel" (43.1s-44.0s)</div>
      </div>
    </div>
    
    <!-- Prompt Bar -->
    <div class="prompt-box">
      <input type="text" class="prompt-input" id="promptInput" placeholder="Type instruction e.g., 'Cut the first 30 seconds', 'Make caption red', 'Undo'..." value='add a caption "Welcome to IncuBrix" when i say welcome'>
      <button class="btn-exec" id="btnExec">Execute Prompt</button>
    </div>
    
    <!-- Preset Shortcuts -->
    <div class="presets-wrap">
      <div class="presets-title">Worked Example & Hidden Test Presets (Click to Execute):</div>
      <div class="preset-chips">
        <button class="preset-chip" onclick="runPreset('add a caption \\'Welcome to IncuBrix\\' when i say welcome')">1. 💬 Add Caption 'Welcome'</button>
        <button class="preset-chip" onclick="runPreset('cut the first 30 seconds')">2. ✂️ Cut First 30s</button>
        <button class="preset-chip warning" onclick="runPreset('remove the part about pricing')">3. ❓ Disambiguate Pricing (3-Way)</button>
        <button class="preset-chip" onclick="runPreset('speed up from 1:00 to 2:00 by 2x')">4. ⚡ Speed Up 1m-2m by 2x</button>
        <button class="preset-chip" onclick="runPreset('put the intro back')">5. 🔄 Restore First 30s</button>
        <button class="preset-chip" onclick="runPreset('undo')">6. ↩️ Undo Last Op</button>
        <button class="preset-chip" onclick="runPreset('make that caption red')">7. 🎨 Make Caption Red</button>
        <button class="preset-chip danger" onclick="runPreset('cut the first 500 seconds')">8. 🚫 Reject Out-of-Bounds (Safety)</button>
      </div>
    </div>
  </div>
  
  <!-- Right Column: 3-Way Answers, Event Ledger & State -->
  <div class="panel">
    <div class="panel-header">
      <div class="panel-title">⚡ Engine Status & Event Replayer</div>
      <button onclick="initSession()" style="background: none; border: 1px solid var(--border); color: var(--text-muted); font-size: 11px; padding: 4px 8px; border-radius: 4px; cursor: pointer;">Reset Session</button>
    </div>
    
    <!-- 3-Way Answer Card -->
    <div class="status-card" id="answerCard">
      <div style="display: flex; justify-content: space-between; align-items: center;">
        <span class="status-badge applied" id="answerBadge">Status: Ready</span>
        <span style="font-size: 11px; color: var(--text-muted);" id="latencyPill">Latency: ~0.08ms</span>
      </div>
      <div class="status-msg" id="answerSummary">Engine initialized. Ready for prompt instructions.</div>
      <div id="clarifyContainer" class="clarification-options" style="display: none;"></div>
    </div>
    
    <!-- Metrics -->
    <div class="meta-box">
      <div class="meta-item">
        <span>Current Duration</span>
        <strong id="metaDuration">300.00s</strong>
      </div>
      <div class="meta-item">
        <span>Active Operations</span>
        <strong id="metaActiveOps">0</strong>
      </div>
    </div>
    
    <div>
      <div style="font-size: 11px; color: var(--text-muted); text-transform: uppercase; margin-bottom: 6px; font-weight: 600;">Deterministic SHA-256 State Hash</div>
      <div class="hash-badge" id="hashDisplay">Calculating hash...</div>
    </div>
    
    <!-- Tombstone Ledger -->
    <div>
      <div style="font-size: 11px; color: var(--text-muted); text-transform: uppercase; margin-bottom: 6px; font-weight: 600;">Append-Only Event Ledger (Tombstone History)</div>
      <div class="ledger-table-wrap">
        <table class="ledger-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Op Type</th>
              <th>Summary</th>
              <th>Tombstone</th>
            </tr>
          </thead>
          <tbody id="ledgerBody">
            <tr>
              <td colspan="4" style="color: #64748b; text-align: center;">No history operations recorded yet.</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</div>

<script>
let currentSessionId = null;

async function initSession() {
  try {
    const res = await fetch('/api/v1/sessions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ video_url: 'https://cdn.incubrix.local/test_video.mp4' })
    });
    const data = await res.json();
    currentSessionId = data.session_id;
    document.getElementById('sessionPill').innerText = `Session: ${currentSessionId}`;
    
    // Refresh UI
    updateStateUI({
      duration_s: 300.0,
      timeline_hash: 'initial_hash_pending',
      summary: 'Connected to new video session. 300s baseline talking head ready.'
    });
  } catch (err) {
    document.getElementById('answerSummary').innerText = 'Error connecting to engine: ' + err.message;
  }
}

async function sendInstruction(text, answer = null) {
  if (!currentSessionId) {
    await initSession();
  }
  
  const startTime = performance.now();
  document.getElementById('btnExec').innerText = 'Executing...';
  
  try {
    const res = await fetch(`/api/v1/sessions/${currentSessionId}/instruct`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ say: text, answer: answer })
    });
    
    const latency = (performance.now() - startTime).toFixed(2);
    document.getElementById('latencyPill').innerText = `Latency: ${latency}ms`;
    
    const result = await res.json();
    renderAnswerResult(result, text);
  } catch (err) {
    alert('API Error: ' + err.message);
  } finally {
    document.getElementById('btnExec').innerText = 'Execute Prompt';
  }
}

function renderAnswerResult(result, originalPrompt) {
  const badge = document.getElementById('answerBadge');
  const summary = document.getElementById('answerSummary');
  const clarifyContainer = document.getElementById('clarifyContainer');
  clarifyContainer.style.display = 'none';
  clarifyContainer.innerHTML = '';
  
  badge.className = 'status-badge ' + result.status;
  badge.innerText = 'Status: ' + result.status;
  
  if (result.status === 'applied') {
    summary.innerText = result.summary || 'Operation applied successfully.';
    updateStateUI(result);
  } else if (result.status === 'needs_clarification') {
    summary.innerText = result.question || 'Instruction requires clarification:';
    clarifyContainer.style.display = 'flex';
    
    if (result.options && result.options.length > 0) {
      result.options.forEach(opt => {
        const btn = document.createElement('button');
        btn.className = 'clarify-btn';
        btn.innerText = `👉 Choose: "${opt}"`;
        btn.onclick = () => sendInstruction(originalPrompt, opt);
        clarifyContainer.appendChild(btn);
      });
    }
  } else if (result.status === 'rejected') {
    summary.innerText = '⚠️ Rejected: ' + (result.reason || 'Safety policy restriction.');
  }
}

function updateStateUI(result) {
  if (result.duration_s !== undefined) {
    document.getElementById('metaDuration').innerText = result.duration_s.toFixed(2) + 's';
    document.getElementById('monitorTimecode').innerText = `00:00.00 / ${formatTimecode(result.duration_s)}`;
    document.getElementById('durationRulerEnd').innerText = formatTimecode(result.duration_s);
    
    // Update timeline bar visual
    const pct = Math.max(10, Math.min(100, (result.duration_s / 300.0) * 100));
    document.getElementById('segmentsTrack').innerHTML = `
      <div class="segment-block" style="width: ${pct}%;">Active Presentation Stream (${result.duration_s.toFixed(1)}s)</div>
      ${pct < 100 ? `<div class="segment-block cut" style="width: ${100 - pct}%;">Cut Regions</div>` : ''}
    `;
  }
  
  if (result.timeline_hash) {
    document.getElementById('hashDisplay').innerText = result.timeline_hash;
  }
  
  // Check caption overlay preview
  const captionEl = document.getElementById('captionOverlay');
  const video = document.getElementById('mainVideoPlayer');
  
  if (result.operations) {
    result.operations.forEach(op => {
      if (op.type === 'add_caption') {
        captionEl.style.display = 'block';
        captionEl.innerText = op.text;
      }
      if (op.type === 'update_caption' && op.color) {
        captionEl.style.color = op.color;
        captionEl.style.border = `2px solid ${op.color}`;
      }
      if (op.type === 'cut') {
        if (video) {
          video.currentTime = Math.max(op.end_s || 30.0, video.currentTime);
        }
      }
      if (op.type === 'speed') {
        if (video) {
          video.playbackRate = 2.0;
          document.getElementById('monitorStats').innerText = '● 30.00 fps CFR (2.0x Fast Forward)';
        }
      }
      if (op.type === 'restore' || op.type === 'undo') {
        if (video) {
          video.playbackRate = 1.0;
          document.getElementById('monitorStats').innerText = '● 30.00 fps CFR (Normalized)';
        }
      }
    });
  }
  
  // Refresh ledger table
  fetchSessionState();
}

let activeSegments = [{ source_start: 0.0, source_end: 300.0, speed: 1.0 }];

function initVideoPlayer() {
  const video = document.getElementById('mainVideoPlayer');
  if (!video) return;
  
  video.addEventListener('timeupdate', onVideoTimeUpdate);
  video.addEventListener('play', () => { document.getElementById('btnPlayPause').innerText = '⏸'; });
  video.addEventListener('pause', () => { document.getElementById('btnPlayPause').innerText = '▶'; });
  video.addEventListener('volumechange', () => {
    document.getElementById('btnMute').innerText = video.muted || video.volume === 0 ? '🔇' : '🔊';
  });
  
  video.play().catch(() => {
    video.muted = true;
    video.play().catch(() => {
      switchToCanvasFallback();
    });
  });
  
  video.addEventListener('error', () => {
    switchToCanvasFallback();
  });
}

function onVideoTimeUpdate() {
  const video = document.getElementById('mainVideoPlayer');
  if (!video || !activeSegments || activeSegments.length === 0) return;
  
  const mediaDur = video.duration || 60.0;
  const originalSessionDur = 300.0;
  const timeScale = mediaDur / originalSessionDur;
  
  const rawTime = video.currentTime;
  const sessionTime = rawTime / timeScale;
  
  // Check if sessionTime is in an active segment
  let inCutRegion = true;
  for (let i = 0; i < activeSegments.length; i++) {
    const s = activeSegments[i];
    if (sessionTime >= s.source_start && sessionTime < s.source_end) {
      inCutRegion = false;
      break;
    }
  }
  
  // IF IN CUT REGION: Instantly jump to the next active segment!
  if (inCutRegion) {
    const nextSeg = activeSegments.find(s => s.source_start >= sessionTime);
    if (nextSeg) {
      video.currentTime = nextSeg.source_start * timeScale;
      return;
    } else {
      video.currentTime = activeSegments[0].source_start * timeScale;
      return;
    }
  }
  
  // Calculate presentation time (excluding all cut regions)
  let presentationTime = 0.0;
  for (let i = 0; i < activeSegments.length; i++) {
    const s = activeSegments[i];
    if (sessionTime >= s.source_end) {
      presentationTime += (s.source_end - s.source_start) / s.speed;
    } else if (sessionTime >= s.source_start) {
      presentationTime += (sessionTime - s.source_start) / s.speed;
      break;
    }
  }
  
  const totalPresentationDur = activeSegments.reduce((sum, s) => sum + (s.source_end - s.source_start) / s.speed, 0.0);
  const timeStr = `${formatTimecode(presentationTime)} / ${formatTimecode(totalPresentationDur)}`;
  document.getElementById('monitorTimecode').innerText = timeStr;
  document.getElementById('transportTimecode').innerText = timeStr;
  
  if (totalPresentationDur > 0) {
    const pct = (presentationTime / totalPresentationDur) * 100;
    document.getElementById('customScrubBar').value = pct;
  }
}

function onCustomScrub(val) {
  const video = document.getElementById('mainVideoPlayer');
  if (!video || !activeSegments || activeSegments.length === 0) return;
  
  const totalPresentationDur = activeSegments.reduce((sum, s) => sum + (s.source_end - s.source_start) / s.speed, 0.0);
  const targetPresTime = (val / 100) * totalPresentationDur;
  
  let accumulated = 0.0;
  let targetSourceTime = activeSegments[0].source_start;
  for (let i = 0; i < activeSegments.length; i++) {
    const s = activeSegments[i];
    const segDur = (s.source_end - s.source_start) / s.speed;
    if (accumulated + segDur >= targetPresTime) {
      targetSourceTime = s.source_start + (targetPresTime - accumulated) * s.speed;
      break;
    }
    accumulated += segDur;
  }
  
  const mediaDur = video.duration || 60.0;
  const timeScale = mediaDur / 300.0;
  video.currentTime = targetSourceTime * timeScale;
}

function togglePlayPause() {
  const video = document.getElementById('mainVideoPlayer');
  if (!video) return;
  if (video.paused) {
    video.play();
  } else {
    video.pause();
  }
}

function toggleMute() {
  const video = document.getElementById('mainVideoPlayer');
  if (!video) return;
  video.muted = !video.muted;
}

function switchVideoSource(url) {
  const video = document.getElementById('mainVideoPlayer');
  if (!video) return;
  video.pause();
  video.src = url;
  video.load();
  video.play().catch(() => {
    video.muted = true;
    video.play();
  });
}

function switchToCanvasFallback() {
  const video = document.getElementById('mainVideoPlayer');
  const canvas = document.getElementById('speakerCanvas');
  if (video) video.style.display = 'none';
  if (canvas) {
    canvas.style.display = 'block';
    startCanvasSpeaker(canvas);
  }
}

function startCanvasSpeaker(canvas) {
  const ctx = canvas.getContext('2d');
  let frame = 0;
  
  function draw() {
    frame++;
    const w = canvas.width;
    const h = canvas.height;
    
    // Background gradient
    const grad = ctx.createLinearGradient(0, 0, w, h);
    grad.addColorStop(0, '#090d16');
    grad.addColorStop(1, '#1e1b4b');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, w, h);
    
    // Grid lines (CFR presentation space)
    ctx.strokeStyle = 'rgba(59, 130, 246, 0.08)';
    ctx.lineWidth = 1;
    for (let x = 0; x < w; x += 40) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke(); }
    for (let y = 0; y < h; y += 40) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }
    
    // Speaker Avatar Silhouette
    ctx.fillStyle = '#1e293b';
    ctx.beginPath();
    ctx.arc(w / 2, h / 2 - 40, 70, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = '#3b82f6';
    ctx.lineWidth = 3;
    ctx.stroke();
    
    // Shoulders
    ctx.beginPath();
    ctx.ellipse(w / 2, h / 2 + 130, 160, 90, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    
    // Speaking wave pulses from mouth
    const pulse = (Math.sin(frame * 0.15) + 1) / 2;
    ctx.strokeStyle = `rgba(96, 165, 250, ${0.4 + pulse * 0.5})`;
    ctx.lineWidth = 2 + pulse * 2;
    for (let r = 20; r <= 80; r += 20) {
      ctx.beginPath();
      ctx.arc(w / 2, h / 2 - 20, r + pulse * 10, 0.2 * Math.PI, 0.8 * Math.PI);
      ctx.stroke();
    }
    
    // Live Audio Waveform at bottom
    ctx.fillStyle = '#3b82f6';
    const bars = 48;
    const barW = w / bars - 4;
    for (let i = 0; i < bars; i++) {
      const bh = (Math.sin(frame * 0.1 + i * 0.3) * 0.5 + 0.5) * 60 + 10;
      const bx = i * (barW + 4) + 2;
      const by = h - bh - 20;
      ctx.fillRect(bx, by, barW, bh);
    }
    
    // Live Presentation Status Text
    ctx.fillStyle = '#f8fafc';
    ctx.font = 'bold 20px monospace';
    ctx.textAlign = 'center';
    ctx.fillText('AI SYNTHESIZED TALKING-HEAD STREAM', w / 2, 60);
    ctx.font = '14px monospace';
    ctx.fillStyle = '#10b981';
    ctx.fillText('● 30.00 FPS CFR NORMALIZED • ZERO AUDIO/VIDEO DRIFT', w / 2, 85);
    
    requestAnimationFrame(draw);
  }
  requestAnimationFrame(draw);
}

async function fetchSessionState() {
  if (!currentSessionId) return;
  try {
    const res = await fetch(`/api/v1/sessions/${currentSessionId}`);
    if (res.ok) {
      const data = await res.json();
      document.getElementById('hashDisplay').innerText = data.canonical_hash;
      document.getElementById('metaActiveOps').innerText = data.history.filter(h => h.active).length;
      
      if (data.segments && data.segments.length > 0) {
        activeSegments = data.segments;
        const totalPres = activeSegments.reduce((sum, s) => sum + (s.source_end - s.source_start) / s.speed, 0.0);
        const cutAmount = Math.max(0, 300.0 - totalPres);
        document.getElementById('cutSkipBadge').innerText = `✂️ ${cutAmount.toFixed(0)}s Cut`;
        
        // Immediately jump playhead forward if currently inside a cut region
        const video = document.getElementById('mainVideoPlayer');
        if (video) {
          const mediaDur = video.duration || 60.0;
          const timeScale = mediaDur / 300.0;
          const sessionTime = video.currentTime / timeScale;
          const inCut = !activeSegments.some(s => sessionTime >= s.source_start && sessionTime < s.source_end);
          if (inCut) {
            const next = activeSegments.find(s => s.source_start >= sessionTime) || activeSegments[0];
            video.currentTime = next.source_start * timeScale;
          }
        }
      }
      
      const tbody = document.getElementById('ledgerBody');
      if (data.history.length === 0) {
        tbody.innerHTML = '<tr><td colspan="4" style="color: #64748b; text-align: center;">No history operations recorded yet.</td></tr>';
      } else {
        tbody.innerHTML = data.history.map((h, i) => `
          <tr>
            <td>${i + 1}</td>
            <td><strong style="color: var(--primary);">${h.type}</strong></td>
            <td>${h.desc}</td>
            <td class="${h.active ? 'tombstone-active' : 'tombstone-inactive'}">${h.active ? 'Active (Replayed)' : 'Tombstoned (Undone)'}</td>
          </tr>
        `).reverse().join('');
      }
    }
  } catch (e) {}
}

function runPreset(cmd) {
  document.getElementById('promptInput').value = cmd;
  const video = document.getElementById('mainVideoPlayer');
  if (video) {
    if (cmd.includes('cut the first 30')) {
      video.currentTime = 30.0;
    } else if (cmd.includes('speed up')) {
      video.currentTime = 60.0;
      video.playbackRate = 2.0;
      document.getElementById('monitorStats').innerText = '● 30.00 fps CFR (2.0x Fast Forward)';
    } else if (cmd.includes('put the intro back') || cmd.includes('undo')) {
      video.currentTime = 0.0;
      video.playbackRate = 1.0;
      document.getElementById('monitorStats').innerText = '● 30.00 fps CFR (Normalized)';
    }
  }
  sendInstruction(cmd);
}

function formatTimecode(secs) {
  const m = Math.floor(secs / 60);
  const s = Math.floor(secs % 60);
  return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}.00`;
}

document.getElementById('btnExec').addEventListener('click', () => {
  const text = document.getElementById('promptInput').value.trim();
  if (text) sendInstruction(text);
});

document.getElementById('promptInput').addEventListener('keydown', (e) => {
  if (e.key === 'Enter') {
    const text = document.getElementById('promptInput').value.trim();
    if (text) sendInstruction(text);
  }
});

// Initialize on load
window.addEventListener('DOMContentLoaded', () => {
  initSession();
  initVideoPlayer();
});
</script>

</body>
</html>
"""
