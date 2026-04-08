# Usage Guide

## Main Window Overview

```
┌─────────────────────────────────────────────────────────────────┐
│  [⏺ Start Recording]  [████░░░░]  Mic: [MacBook Pro Mic ▼]      │
│  Lang: [Auto ▼]  Ready (mlx-whisper ✓)            ⚙ Settings   │
├─────────────────────────────────────────────────────────────────┤
│  LIVE TRANSCRIPT                                                 │
│  [00:00 → 00:05] Hello, this is a test recording.               │
│  [00:05 → 00:12] The transcription appears in real time.        │
│                                                                  │
├╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌┤
│  AI SUMMARY  Model: [qwen3.5-122b ▼]  [✨ Generate Summary]     │
│  ## Key Topics                                                   │
│  ...                                                             │
├─────────────────────────────────────────────────────────────────┤
│                           [Clear All]  [💾 Save to Obsidian]    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Recording a Session

### 1. Select your microphone

Use the **Mic:** dropdown in the top bar to choose your input device. The dropdown lists all available input devices by index and name. Changing the selection takes effect immediately — no need to open Settings.

> **Tip:** If you are unsure which device to use, open **Settings → Test Microphone** to record 3 seconds and play it back.

### 2. Set the language (optional)

Use the **Lang:** dropdown to force the transcription language:

| Option | Behaviour |
|---|---|
| **Auto** | Whisper detects the language automatically |
| **Czech** | Forces Czech (`cs`) — prevents misclassification on short utterances |
| **English** | Forces English (`en`) |

If you are recording in Czech, it is recommended to select **Czech** explicitly to avoid auto-detect errors.

### 3. Start recording

Click **⏺ Start Recording**. The button turns blue and shows **⏹ Stop Recording**. A timer appears in the top-right corner.

The VU meter (gradient bar next to the record button) should show activity when you speak. If it stays flat, check your microphone selection and permissions.

### 4. Speak

Transcription happens in the background as you talk. Every 20 seconds (configurable in Settings) a new audio segment is written to disk and queued for Whisper. Transcribed text appears in the **LIVE TRANSCRIPT** pane with `[start → end]` timestamps.

### 5. Stop recording

Click **⏹ Stop Recording**. The remaining audio is flushed and transcribed. The status bar shows "Transcribing remaining audio…" then "Done — ready to summarise or save."

---

## Generating a Summary

1. Once recording is done and transcription is complete, click **✨ Generate Summary**
2. The selected LLM model processes the full transcript
3. The summary appears in the **AI SUMMARY** pane as structured Markdown

The model list is fetched from the configured LLM endpoint on startup. Use the **Model:** dropdown to switch models.

Summary behaviour is controlled by three settings:
- **Summary Language** — the output language (English or Czech)
- **Auto-translate transcript to English** — if enabled, Whisper translates before transcribing
- **Summary System Prompt** — the full prompt template (editable in Settings)

---

## Saving to Obsidian

Click **💾 Save to Obsidian** to write Markdown files to your vault:

- `<vault>/Transcripts/<timestamp>.md` — the full timestamped transcript
- `<vault>/Summaries/<timestamp>.md` — the AI summary

Both paths are configurable in Settings. Files are only written if content exists.

---

## Clearing the Session

Click **Clear All** (with recording stopped) to wipe the transcript and summary panes. A confirmation dialog appears before clearing.

---

## Audio Files

Every recording session generates WAV segment files in the **Audio Save Directory** (default: `recordings/` inside the project folder). Files are named:

```
2024-11-15_14-30-22_seg000.wav
2024-11-15_14-30-22_seg001.wav
...
```

These are kept after the session for re-transcription or archiving. Delete them manually to free disk space.

---

## Microphone Test

Open **Settings → Test Microphone** to:
1. Select a specific device
2. Record 3 seconds
3. Check the RMS level (> 50 means usable signal)
4. Play back to verify audio quality

This is particularly useful to confirm the correct device is selected and macOS permissions are granted before a real recording session.
