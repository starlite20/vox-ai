### 1. The 1-Click "Enterprise" Installation

* **What they see:** The user double-clicks `vox_deploy.exe`. A sleek, dark-mode loading bar appears with corporate text like *"Initializing Post-Physical Paradigm..."*
* **What they can do:** They sit there and wait.
* **What is actually happening:** Behind the loading bar, their PC is screaming as it downloads CPU-only PyTorch wheels, a 600-million parameter Parakeet transducer, and a 2-billion parameter Google Gemma LLM straight to their C: drive. The installer is fully functional — anyone can run it live and it will genuinely install and boot the app. On the demo laptop specifically, it's run once ahead of the event purely to avoid sitting through the multi-gigabyte download live; the pitch shows the single `.exe` as proof it's installable.

### 2. The Dormant State

* **What they see:** The loading bar finishes and disappears. Nothing happens on screen. However, a sleek little microphone icon appears in their Windows System Tray (down by the clock).
* **What they can do:** They can right-click the tray icon to open the "Settings Space" (a beautiful React/Tailwind window) where they can toggle between the "Local Edge" (Ollama) or "Cloud Native" (Fireworks AI) semantic routing.
* **What is actually happening:** The Python backend is running a continuous background loop, eating up RAM. A small dedicated wake-word model (not the full Parakeet STT) listens to every sound in the room, waiting for the acoustic signature of "hello vox." (Fallback: a manual hotkey/tray toggle if the custom wake model isn't ready in time.)

### 2.5. Opening the Settings Space (manual launch only)

* **What they see:** If the user double-clicks the app icon directly (rather than it autostarting on boot), a second, ordinary window opens alongside the tray icon — the "Enterprise Control Center." Launch the app fresh, get the settings window; autostart on boot, stay hidden in the tray only.
* **What they can do:** Configure start-on-boot, the wake phrase, which STT/LLM models are active, and the Ollama (primary) / Fireworks (fallback) routing toggle.
* **What is actually happening:** This is a completely separate window from the transcription overlay — it never appears during normal dictation, only when the user explicitly opens the app or right-clicks the tray icon.

### 3. Activation: Engaging the Paradigm

* **What they see:** The user speaks the phrase: *"Hello Vox."* Instantly, a gorgeous, frameless, semi-transparent window slides into the center of their screen. It glows with a soft corporate green and displays: **TYPEWRITER MODE: ENGAGED**. A subtle waveform pulses to show the mic is hot.
* **What they can do:** They can now begin dictating their keystrokes.

### 4. The Core Execution Loop (Typing a single word)

This is the heart of the anti-utility pitch. Let's say the user wants to type the word "Hi!" into a notepad document.

* **User Action:** The user says, *"Press H."*
* **The Wait:** The waveform spins. The user waits 1.5 to 3 seconds. The fans on their laptop audibly spin up.
* **The Execution:** A capital 'H' appears in their notepad. The overlay flashes a tiny `[Target Acquired: H]` notification. This works cleanly because the overlay was shown with Electron's `showInactive()` — it never took OS keyboard focus in the first place, so the notepad window stayed focused the whole time and `PyAutoGUI` injects straight into it.
* **User Action:** The user says, *"Press I."*
* **The Wait:** Another 2 seconds of heavy compute.
* **The Execution:** An 'i' appears.
* **User Action:** The user says, *"Press the exclamation point."*
* **The Wait:** The system routes this through the massive Google Gemma LLM to figure out what symbol they meant. 3 seconds pass.
* **The Execution:** A '!' appears.

### 5. Deactivation: Returning to the Physical World

* **What they see:** The user says, *"Bye Vox."* The sleek overlay shifts from green to a harsh red, displays **TYPEWRITER MODE: DISENGAGED**, and cleanly fades out into nothingness.
* **What they can do:** They are now locked out of the microphone until they say "Hello Vox" again. If they try to type on their physical keyboard, they realize they could have typed "Hi!" in 0.4 seconds instead of 12 seconds.

### 6. The Frustration Multiplier (The Secret Feature)

* **What they see:** If the user gets annoyed at the 3-second delay and yells, *"PRESS A!"* loudly into the microphone.
* **What happens:** The audio ingestion service registers the decibel spike, hits the `SCREAM_VELOCITY_THRESHOLD_DB` (over 90 dB), and applies the 10x multiplier. The app types "AAAAAAAAAA" into their document.

It is a perfectly closed loop. It is beautiful, functional, and actively hostile to the user's time and computer hardware.