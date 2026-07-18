## 1. The Frameless Electron Frontend (The Vibe)

This is what the judges will actually see. It's built to look incredibly aesthetic and minimal, hiding the absolute chaos running underneath.

**Tech Stack:** Electron, React, Tailwind CSS.

* **The Invisible Window:** We configure the main Electron window with `frame: false` and `transparent: true`. It sits invisibly over whatever app the user is using.
* **No Focus Stealing:** The overlay is shown with Electron's `showInactive()` instead of `show()`, so it never receives OS keyboard focus. The target text field stays focused the entire time, so `PyAutoGUI` injection always lands where the user was actually typing, not into the overlay itself.
* **Settings Space (separate window):** A second, ordinary (non-transparent, non-overlay) window — the "Enterprise Control Center" from `design.md` — holds startup behavior, wake-phrase config, model selection, and the LLM routing toggle. Launching the app manually (double-clicking the icon) shows this window by default; an internal startup flag suppresses it only for the autostart-on-boot case, so it doesn't pop up uninvited every time Windows boots.
* **State Machine (Typewriter Mode):**
* **Dormant:** The app lives in the Windows System Tray. A lightweight, dedicated wake-word engine (e.g. openWakeWord/Porcupine) listens continuously for "hello vox" — the heavy Parakeet model stays asleep until triggered. **Fallback:** if a custom "hello vox"/"bye vox" wake model isn't trained/tuned in time, a tray-icon click or global hotkey manually toggles Engaged/Dormant instead.
* **Engaged:** When the user says "hello vox", a sleek, glowing overlay slides into view displaying: `TYPEWRITER MODE: ENGAGED`. A pulsing waveform animation starts.
* **Disengaged:** Saying "bye vox" turns the overlay red, displays `TYPEWRITER MODE: DISENGAGED`, and fades it out.


* **WebSocket Client:** The UI connects to a local Python WebSocket server. When it receives a JSON payload like `{"event": "typed", "key": "&"}`, it flashes a subtle visual confirmation on the overlay.

## 2. The Python Backend (The Heavy Lifter)

This runs completely headless in the background. It handles the acoustic ingestion and the native keystroke injection.

**Tech Stack:** Python, PyAudio, PyAutoGUI, WebSockets.

* **Acoustic Ingestion:** We use PyAudio to capture 16kHz microphone chunks full-time.
* **Speech-to-Text Pipeline:** We load an int8-quantized `parakeet-tdt-0.6b-v3` checkpoint, verified to run at ~5x real-time on this CPU-only laptop. Loading it in Rust via the `transcribe-rs` crate rather than raw PyTorch is most of why it's fast on CPU. Two ways to pull that performance into our Python backend: **(a) recommended** — a small Rust CLI wrapper around `transcribe-rs` that the Python backend calls via `subprocess` per utterance (WAV in, JSON text out) — lowest risk since it's the literal proven artifact; **(b) fallback** — load `nvidia/parakeet-tdt-0.6b-v2`/`v3` directly in Python via NVIDIA NeMo's ASR toolkit, same model family, no subprocess, but heavier install and unverified CPU speed relative to the Rust path. Verify which path is feasible in the first 30 minutes of the build.
* **Keystroke Execution:** Once the LLM figures out what key to press, we use PyAutoGUI to physically inject the keystroke into the operating system.

## 3. The Semantic Routing Gateway (The LLM Brain)

This is where we use an LLM just to figure out punctuation and symbols. It ensures 100% accuracy while absolutely maximizing the compute overhead.

**Tech Stack:** Ollama (Gemma) for local edge-compute, Fireworks AI for cloud routing.

* **The Prompt:** Whenever Parakeet transcribes a command, we send it to the LLM with this strict system prompt: *"You are an Enterprise Hardware Mapping AI. The user spoke the following command: '{transcribed_text}'. Identify the exact single character or symbol they want to press. Return ONLY a raw JSON object in this exact format: `{"key": "?"}`. Do not hallucinate."*
* **The Factory Pattern:** Ollama is the primary path, always used first — it forces the laptop to do the heavy semantic lifting for every keystroke, which is the entire point. Fireworks AI is a secondary fallback only, used opportunistically if a key is configured and the network is available; the settings toggle exists in the UI, but the demo never depends on Fireworks being reachable.



## 4. The Enterprise Bootstrapper (The Trojan Horse)

We can't just hand the judges a Python script and ask them to run `pip install`. We package the deployment process into a single Windows executable.

**Tech Stack:** PyInstaller, Tkinter.

* **The Payload:** You hand over a single file: `vox_deploy.exe`.
* **The Process:** Double-clicking it opens a dark-mode, corporate loading bar. In the background, it hijacks their command line to install dependencies and pull down the model checkpoints. (No CUDA — demo hardware is CPU-only, so a GPU toolkit install would just waste build time without adding anything, even as a joke.)
* **The Launch:** Once everything is downloaded, the bootstrapper automatically boots the Python backend server and launches the frameless Electron UI.
* **Demo note:** The installer is fully functional — anyone can run it live and it genuinely installs and boots the whole app. On the demo laptop specifically, it's run once ahead of the event purely to skip sitting through the multi-gigabyte download; the pitch shows the single `.exe` as proof it's installable.

This architecture is the perfect balance, you know? It looks like a million-dollar polished product on the surface, but underneath, it is the most beautifully over-engineered, computationally expensive way to type a single letter. It's guaranteed to completely baffle the judges.