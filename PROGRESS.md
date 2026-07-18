I can't write files in this mode, but here's a ready-to-save `progress.md` capturing the tasks remaining, based on the agreed plan. Copy it into your repo (e.g. `docs/progress.md` or repo root).

```markdown
# vox.ai — Progress / Tasks Remaining

Status legend: [ ] todo · [~] in progress · [x] done
Locked decisions: STT = spike-first (Rust transcribe-rs → NeMo fallback) · Scope = full P1–P5 · Wake word = Vosk keyword spotting + manual toggle fallback

## Priority 0 — STT spike (do first, ~30–45 min)
- [ ] Prepare 16kHz mono test WAV ("press the letter a")
- [ ] Scaffold `/stt-bridge` Rust crate on `transcribe-rs`; load int8 parakeet-tdt-0.6b-v3; WAV stdin → `{"text":"..."}` stdout
- [ ] `cargo build --release`; time end-to-end transcription on CPU
- [ ] Decision gate: adopt Rust path (a) OR fall back to NeMo path (b); record which won

## Priority 1 — Core loop
- [ ] `/backend/requirements.txt` + venv
- [ ] `audio.py` — PyAudio 16kHz mono → thread-safe queue + utterance segmentation
- [ ] `stt.py` — `transcribe(wav_bytes) -> str` behind spike winner
- [ ] `resolver.py` — hardcoded a–z/0–9 dict; route only symbols to LLM; enforce single-char (Metric 4)
- [ ] `gateway.py` — Ollama `gemma:2b` primary (verbatim prompt); Fireworks secondary (built, never called live)
- [ ] `injector.py` — `pyautogui.press()`, never steal focus
- [ ] `ws_server.py` — websockets on `:8080`, broadcast event frames
- [ ] `main.py` — orchestrator + DORMANT/ENGAGED/PROCESSING state machine
- [ ] Verify: "press a" → `a`, "press the exclamation point" → `!` land in Notepad

## Priority 2 — Frustration multiplier
- [ ] RMS→dB per chunk, track peak
- [ ] Thresholds: <75dB→1×, ≥75dB→3×, ≥90dB→10× (SCREAM_VELOCITY_THRESHOLD_DB)
- [ ] Injector repeats key ×multiplier; emit `telemetry` frames
- [ ] Verify: "PRESS A!" → `aaaaaaaaaa`

## Priority 3 — Overlay UI
- [ ] `/frontend` Electron + React + Tailwind scaffold
- [ ] Overlay BrowserWindow: frame:false, transparent:true, alwaysOnTop:true, hasShadow:false — **showInactive() only**
- [ ] Pill 320×80, bottom-center; glass material per design.md
- [ ] States from WS: DORMANT (invisible) / ENGAGED / EXECUTION flash / DISENGAGED
- [ ] `useWebSocket` hook on :8080; waveform reacts to dB
- [ ] Verify: overlay shows without stealing focus; flashes on `typed`
- [ ] (Cut option) solid color swaps instead of cubic-bezier/waveform choreography

## Priority 4 — Wake word (Vosk + manual fallback)
- [ ] `/backend/wakeword.py` — Vosk small model (~50MB), always-on, local
- [ ] Watch transcript for "hello vox" → ENGAGED, "bye vox" → DORMANT
- [ ] Ensure Parakeet stays asleep during DORMANT
- [ ] Manual global hotkey / tray-click toggle (safety net)
- [ ] Verify: both phrase and manual toggle switch states

## Priority 5 — Settings window ("Enterprise Control Center")
- [ ] Second ordinary focusable BrowserWindow + custom dark title bar
- [ ] Show on manual launch; hide on autostart (startup flag); reopen via tray
- [ ] Section A telemetry: VOCAL ENERGY / ACTIVE MULTIPLIER / TENSOR LOSS (fake); color shifts at 75/90 dB
- [ ] Section B routing toggles (Ollama default / Fireworks + API-key input); start-on-boot; model/wake-phrase config
- [ ] Section C "Stochastic Execution Log" — green-on-black, prints `log` frames
- [ ] Verify: toggles change gateway; panels update live

## Bootstrapper — vox_deploy.exe (any time before demo)
- [ ] `/bootstrapper/deploy.py` Tkinter dark loading bar
- [ ] Install CPU-only PyTorch wheels + model checkpoints + `ollama pull gemma:2b` (**no CUDA**)
- [ ] Auto-boot backend + launch Electron UI; PyInstaller package
- [ ] Pre-run once on demo laptop to warm caches

## End-to-end dress rehearsal
- [ ] hello vox → dictate "Hi!" → PRESS A! (10×) → bye vox
- [ ] Confirm Metrics: 1 (5-letter word >10s), 3 (polished UI), 4 (rejects full sentences)

## Doc inconsistencies to resolve
- [ ] LLM size: use gemma:2b (prd summary says 8B — ignore)
- [ ] Audio ownership: Python owns PyAudio capture (not Electron→Python per topology diagram)
```