# Product Requirements Document (PRD): vox.ai

**Document Status:** Approved for Seed Round Pitch
**Project:** "The Post-Physical Entry Paradigm"
**Event:** AIML Club Anti-Hackathon (July 18)
**Objective:** To completely eradicate the physical keyboard by forcing users to dictate text letter-by-letter through an unnecessarily heavy multi-model AI pipeline.

---

## 1. Executive Summary

**vox.ai** is an enterprise-grade desktop overlay that replaces physical typing with acoustic character dictation. Instead of pressing the "A" key, a user must speak the phrase *"Press A."* The system then routes this audio through a local 600-million parameter neural network to transcribe the audio, and subsequently passes that text to an 8-billion parameter Large Language Model just to determine which physical key to inject into the operating system.

It transforms a 0.1-second physical action into a grueling, 3-to-4-second computational marathon. If the product saves time, we have failed.

## 2. Problem Statement & "The Paradigm Shift"

**The Problem:** Traditional keyboards are dangerously efficient. They do not require a graphics card, they do not heat up the room, and they map physical force directly to electrical signals with zero latency. This archaic workflow deprives the user of utilizing bleeding-edge edge-compute LLMs.
**The Solution:** vox.ai introduces the **Stateful Acoustic Locking Paradigm**. We disconnect the user's hands from the machine entirely. By forcing every single character through gigabytes of neural weights, we ensure maximum hardware utilization and a 10,000% decrease in typing speed.

## 3. System Architecture & Tech Stack

The architecture is deliberately decoupled, heavily containerized, and bloated to ensure the codebase spans multiple microservices.

| Layer | Technology | Purpose (The Hackathon Justification) |
| --- | --- | --- |
| **Frontend UI** | Electron, React, Tailwind | Renders an aesthetic, frameless, transparent overlay. Absolutely zero UI buttons; entirely voice-controlled. |
| **Audio Ingestion** | Python, `PyAudio` | Captures 16kHz mono audio continuously. Calculates RMS amplitude in real-time to monitor decibel (dB) levels. |
| **Acoustic Transducer** | NVIDIA Parakeet TDT 0.6B (int8), consumed via a `transcribe-rs` subprocess wrapper (Python NeMo as fallback) | A 600M parameter Token-and-Duration Transducer running locally. Verified at ~5x real-time on this exact CPU-only laptop. |
| **Semantic Gateway** | Google Gemma (via Ollama), primary — Fireworks AI API, secondary fallback if configured | An LLM utilized solely to determine if *"Press the ampersand"* means the `&` key. Replaces a simple hash map with billion-parameter reasoning. Ollama does the heavy lifting every time by design; Fireworks is opportunistic, never a demo dependency. |
| **Native Execution** | `PyAutoGUI` | The OS-native injection driver that physically types the key into the active window. |
| **The Bootstrapper** | `PyInstaller`, Tkinter (`vox_deploy.exe`) | A single Windows executable that hijacks the command line to aggressively install CPU-only PyTorch wheels and model checkpoints upon first run. Fully functional live install — anyone can run it and it works. (No CUDA — demo hardware is CPU-only. Pre-run on the demo laptop before the event purely to skip the download wait.) |

## 4. Core User Journey & State Machine

The application operates on a strict state-machine flow. The user is locked out of the core execution loop until they clear the wake-word gateway.

### State 1: The Boot sequence

* **Action:** User double-clicks `vox_deploy.exe`.
* **Result:** A corporate loading bar appears. The system silently downloads gigabytes of PyTorch tensors and LLM weights to the user's C: drive. The installer is fully functional live; on the demo laptop it's run once ahead of the event purely to skip the download wait.
* **Transition:** Once downloaded, the invisible Electron overlay boots in the background. If the app was launched manually rather than via autostart, the separate Settings window (see below) also opens by default.

### State 1.5: The Settings Space (manual launch only)

* **Action:** User double-clicks the app icon directly (not an autostart boot).
* **Result:** A second, ordinary window opens — the "Enterprise Control Center" — for configuring startup-on-boot, the wake phrase, STT/LLM model selection, and the Ollama/Fireworks routing toggle.
* **Note:** On autostart (system boot), this window stays hidden and only the tray icon + overlay logic run. It reopens any time via tray right-click → Settings.

### State 2: Dormant (Always-On Listening)

* **Action:** The user speaks naturally. The system buffers and discards audio.
* **Trigger:** The user says the exact phrase: *"Hello Vox."*
* **Transition:** The frameless overlay fades in, glowing neon green. The banner reads: **TYPEWRITER MODE: ENGAGED**. The microphone is now hot.

### State 3: Lexical Processing & Execution

* **Action:** The user says *"Press [Character/Symbol]"*.
* **Backend Flow:**
1. PyAudio calculates the peak decibel level.
2. NVIDIA Parakeet transcribes the audio to string.
3. The Semantic Gateway (Gemma/Fireworks) maps the string to a JSON target: `{"key": "!"}`.
4. `PyAutoGUI` injects the key into the user's focused text field.


* **UI Feedback:** The overlay flashes a subtle visual confirmation of the target acquired.

### State 4: Deactivation

* **Trigger:** The user says *"Bye Vox."*
* **Transition:** The overlay turns harsh red, displays **TYPEWRITER MODE: DISENGAGED**, and fades out. The system returns to the Dormant state.

## 5. The "Frustration Multiplier" (Core Feature)

To punish users who become annoyed at the systemic latency, the application includes a real-time RMS amplitude decibel tracker. The louder the user speaks, the more times the key is pressed.

| Acoustic State | Decibel Threshold | Execution Multiplier | Resulting Behavior |
| --- | --- | --- | --- |
| **Normal Voice** | < 75.0 dB | 1x | The key is pressed once. |
| **Elevated Voice** | ≥ 75.0 dB | 3x | *"Press A"* -> Types `aaa` |
| **Scream Velocity** | ≥ 90.0 dB | 10x | *"PRESS A!"* -> Types `aaaaaaaaaa` |

## 6. Success Metrics & Release Criteria

For this product to be considered ready for pitch, it must pass the following "Anti-Utility" benchmarks:

* **Metric 1:** The user must be unable to type a 5-letter word in under 10 seconds.
* **Metric 2:** The background Python service must consume a minimum of 4GB of RAM (preferably 8GB+) while idling due to the loaded neural networks.
* **Metric 3:** The user interface must look breathtakingly modern, creating a jarring juxtaposition with the absolutely horrific backend experience.
* **Metric 4:** If the system is capable of interpreting normal, fluid sentences (e.g., *"Type 'hello world'"*), it fails. It must strictly enforce the single-character, letter-by-letter paradigm.

---