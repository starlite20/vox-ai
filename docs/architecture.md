To bring the Electron frontend and the multi-model Python backend together into a unified system, we deploy a decoupled, event-driven **Micro-Frontend/Local-Compute Architecture**.

The entire system communicates locally via high-speed, asynchronous WebSockets, turning a basic keystroke into a distributed systems pipeline.

---

## System Topology

```
+---------------------------------------------------------------------------------+
|                               WINDOWS USER SUBSYSTEM                             |
+---------------------------------------------------------------------------------+
                                         |
                       [1] Dictates: "Press Exclamation Mark"
                                         v
+------------------------+        [2] Audio Data       +--------------------------+
|  ELECTRON FRONTEND     | ==========================> |  HEADLESS PYTHON BACKEND |
|  (Aesthetic Overlay)   |                             |  (Acoustic Core Engine)  |
+------------------------+                             +--------------------------+
| - Frameless webview    | <========================== | - PyAudio Data Streamer  |
| - Tailwind & React UI  |    [5] UI Event Payload     | - NVIDIA Parakeet STT    |
| - Global key hooks     |    (WS: //localhost:8080)   | - PyAutoGUI OS Injector  |
+------------------------+                             +--------------------------+
                                                                    ||
                                              [3] Raw STT Text      || [4] JSON Key Map
                                              ("Press...")          || ({"key": "!"})
                                                                    v
                                                       +--------------------------+
                                                       | SEMANTIC HYBRID GATEWAY  |
                                                       | (Ollama / Fireworks AI)  |
                                                       +--------------------------+

```

---

## Component Deep Dive

### 1. The Presentation & Visual Orchestration Layer (Electron)

The Electron application acts strictly as an aesthetic, stateful visual shell. It does no heavy data crunching.

* **Window Configuration:** Launched with `frame: false`, `transparent: true`, and `alwaysOnTop: true`. It leverages native OS window compositor features to look like fluid, semi-transparent "glass" sitting over active applications.
* **Non-Activating Display:** The overlay is revealed via `BrowserWindow.showInactive()`, never `.show()`. This means it never takes OS keyboard focus — the last real focused window (the user's actual text field) stays focused the entire time, so key injection always lands in the correct target window instead of the overlay itself.
* **Global Interception Hooks:** Uses a native dependency (`iohook` or `uiohook`) to register system-wide macro triggers.
* **The Settings Window (separate from the overlay):** A second, ordinary, focusable Electron window — not transparent, not overlay-styled — hosting the "Enterprise Control Center" (`design.md` Section 2). Shown by default when the app is launched manually (double-click icon); suppressed on autostart boots via an internal startup flag, reopenable any time from the tray icon.
* **State Manager:** Maintains a local state engine:
* `DORMANT`: Dark ambient gradient pulse.
* `ENGAGED`: Vibrant neon cyan pulse; hot mic active.
* `PROCESSING`: High-velocity loading loop indicating active AI tensor passes.



### 2. The Acoustic Core Engine (Headless Python Process)

A hidden background process written natively in Python to hook directly into system hardware drivers and low-level ML runtimes.

* **Ingestion Pipeline:** Uses `PyAudio` to open an uncompressed 16kHz mono PCM stream. It feeds raw chunk buffers concurrently into a thread-safe memory queue.
* **Wake-Word Gate:** A lightweight, dedicated wake-word model (e.g. openWakeWord/Porcupine) sits in front of the heavy STT pipeline. It's cheap enough to run continuously during `DORMANT` state without loading Parakeet. Only once it fires does the full Parakeet transducer spin up for the `ENGAGED` session. **Fallback path:** a tray-icon click or global hotkey flips `DORMANT`/`ENGAGED` manually if a custom "hello vox"/"bye vox" wake model isn't trained and tuned in time.
* **Telemetry Profiler:** A dedicated mathematical monitoring thread continuously reads chunk data, running a real-time Root-Mean-Square (RMS) formula to calculate current vocal pressure in decibels ($dB$).

### 3. The Local/Cloud Semantic Translation Fabric

This is the "Enterprise AI" intelligence bridge. It completely bypasses linear dictionary maps in favor of probabilistic deep learning inference just to resolve structural punctuation.

* **Acoustic Transducer Block:** Feeds incoming vocal audio arrays into an int8-quantized `parakeet-tdt-0.6b-v3` checkpoint, verified to run at ~5x real-time on this exact CPU-only laptop. Two integration paths:
  - **(a) Recommended — subprocess wrapper:** A minimal Rust CLI linking the `transcribe-rs` crate loads the model once, then the Python backend shells out to it per utterance (WAV bytes in, JSON transcription out via stdout). Lowest risk — it's the literal proven artifact, not a reimplementation.
  - **(b) Fallback — Python-native:** Load `nvidia/parakeet-tdt-0.6b-v2`/`v3` directly via NVIDIA NeMo's ASR toolkit. Same model family, no subprocess boundary, but a heavier install and unverified CPU throughput relative to (a). Use only if compiling the Rust wrapper isn't feasible in the time available.
* **Semantic Extraction Node:** Takes the transcribed text string and passes it down an abstract pipeline wrapper:
* **Edge Strategy (primary, always tried first):** Fires a local loopback POST request to the `Ollama` daemon hosting `gemma:2b`, extracting the exact token. This is the only path the live demo depends on.
* **Cloud-Native Strategy (secondary, opportunistic):** If a Fireworks AI key is configured and the network is reachable, formulates an asynchronous OpenAI-compatible JSON completion block and fires it over TLS to the Fireworks high-throughput API gateway. Never a hard dependency for the demo.



### 4. The Native Keystroke Injection Framework

The low-level execution engine that communicates with the Windows OS API layer.

* **Execution Multiplexing:** Receives the resolved character token along with the telemetry profile's current multiplier weight ($1\times$, $3\times$, or $10\times$).
* **Synthetic Injection:** Uses `PyAutoGUI` to synthesize virtual hardware keyboard interrupts, forcing the target operating system to interpret the text as physical key movements.

---

## The Distributed Event Sequence

To type a single symbol, the application fires a sequential transaction across the local architecture:

```
[User Audio] 
     │
     ▼
[PyAudio Streamer] ──(Raw Chunks)──> [Parakeet STT Model] ──(String Text)──┐
                                                                           │
                                                                           ▼
[OS Key Pressed] <──(PyAutoGUI)── [OS Driver] <──(Parsed Target)── [LLM Node (Gemma)]
     │
     └─(WebSocket Event Payload)──> [Electron Overlay UI] ──> [Flashes "Symbol Typed"]

```

1. **Acoustic Edge Intercept:** The Python pipeline continuously reads the microphone line.
2. **STT Matrix Transformation:** The audio payload is evaluated by Parakeet. It outputs the raw text string: `"press the dollar sign"`.
3. **Semantic Target Resolution:** The text string is packaged into a structural prompt matrix and routed to the active LLM implementation. The LLM handles the structural translation and replies with strict JSON: `{"key": "$"}`.
4. **Hardware Invalidation/Execution:** Python catches the JSON structure, maps it to the virtual driver array, and triggers `pyautogui.press('$')`.
5. **UI Synchronization Telemetry:** Simultaneously, the Python backend broadcasts a structural JSON event frame across the WebSocket server on port `8080`. The Electron client catches the event frame, parses it instantly, pushes the updated decibel metrics to the dashboard UI, and executes the glowing green confirmation animation.