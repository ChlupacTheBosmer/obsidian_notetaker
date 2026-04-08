# Troubleshooting

## The app records silence / transcript is empty

**Most likely cause:** Wrong input device selected.

1. Open **Settings → Test Microphone** and record 3 seconds
2. Check the RMS value shown after recording — it should be > 50 for a usable signal
3. Try each device in the **Mic:** dropdown until you find the one that picks up your voice
4. Confirm macOS microphone permission: **System Settings → Privacy & Security → Microphone**

The debug log (terminal output) will show:
```
[14:32:01.123] Opening audio stream: sr=16000, device=2
[14:32:01.456] Audio stream started OK
[14:32:11.789] Audio: 50 callbacks, RMS=1842, level=0.31
```
If `RMS=0` every time, the device is not capturing audio.

---

## The level meter stays flat

The VU meter in the main window only animates when the audio stream is active (i.e. while recording). During the mic test, it shows live levels from the test stream.

If the meter is flat during recording:
- The device is capturing silence (see above)
- Or you are using "System Default" which may point to a non-microphone input

---

## "Loading Whisper…" stays on the status bar forever

The Whisper model is downloading on first launch (~800 MB). Check your internet connection and wait. If it has been more than 10 minutes, check the terminal for errors — a proxy or firewall may be blocking Hugging Face.

If the model is already downloaded but the status never changes, look for errors in the terminal output:
```
[ERROR] transcribe_file: ...
```

---

## Transcription produces wrong language / misidentifies Czech as English

Set the **Lang:** dropdown to **Czech** (or your spoken language) explicitly. Whisper's auto-detect can mis-classify short utterances, especially for Czech which shares phonetics with German/Slovak.

If you want the transcript in English regardless of the spoken language, enable **Auto-translate transcript to English** in Settings.

---

## The summary contains quotes in Czech / the wrong language

1. Set **Summary Language** in Settings to **English**
2. If the prompt has been customised, make sure it includes `{language}` and instructs the model to use that language
3. Click **Reset to Default Prompt** to restore the built-in prompt which enforces language and prohibits verbatim quotes

---

## LLM models dropdown is empty

The app fetches the model list from the API at startup. Check:
- **LLM Base URL** is correct and reachable
- **LLM API Key** is valid
- Your network allows outbound HTTPS to the endpoint

After fixing, click **Save Settings** — this triggers a fresh model fetch.

---

## "Cannot open microphone" error dialog

macOS rejected the audio stream. Possible causes:
- No microphone permission granted → **System Settings → Privacy → Microphone**
- Wrong device index (device unplugged since the dropdown was populated)
- Sample rate not supported by the selected device (rare)

---

## PyQt6 import error / app fails to start

Run `setup.sh` again — a dependency may not have been installed. Check the output for errors:
```bash
bash setup.sh
```

If PyQt6 fails to install on Apple Silicon, try:
```bash
source .venv/bin/activate
pip install PyQt6 --no-cache-dir
```

---

## `Voice Transcriber.command` does nothing when double-clicked

1. Right-click → Open (required on first launch for unsigned scripts)
2. If Terminal opens but closes immediately, there is an error — run `bash launch.sh` from Terminal to see it
3. If the `.command` file is missing, run `bash setup.sh` again to regenerate it

---

## Disk fills up with WAV files

WAV segments accumulate in the **Audio Save Directory** (default: `recordings/`). Each 20-second segment at 16 kHz is approximately 640 KB. A 1-hour session produces ~180 files (~115 MB). Delete them manually or change the save directory to a scratch location.

---

## Viewing the debug log

All debug output goes to stdout (the terminal that launched the app). Timestamps and prefixes like `[ERROR]`, `[MISSING]`, `STATUS →` make it easy to scan. Run `bash launch.sh` in a terminal to see the full log in real time.
