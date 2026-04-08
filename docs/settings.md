# Settings Reference

Open Settings via **⚙ Settings** in the top bar. Changes take effect after clicking **Save Settings**.

---

## Paths

### Obsidian Vault Path
**Key:** `obsidian_vault`
**Default:** `~/Documents`
**Type:** Directory path

Root of your Obsidian vault. Transcripts and summaries are saved into subfolders within this directory. Click **Browse…** to use a folder picker.

### Transcript Subfolder
**Key:** `transcript_subfolder`
**Default:** `Transcripts`
**Type:** String (relative folder name)

Subdirectory under the vault path where transcript Markdown files are saved.

### Summary Subfolder
**Key:** `summary_subfolder`
**Default:** `Summaries`
**Type:** String (relative folder name)

Subdirectory under the vault path where AI summary Markdown files are saved.

### Audio Save Directory
**Key:** `audio_save_dir`
**Default:** `recordings/` (inside project directory)
**Type:** Directory path

Where WAV segment files are stored during and after recording. Files accumulate and must be deleted manually.

---

## Audio

### Input Device
**Key:** `input_device`
**Default:** `-1` (system default)
**Type:** Integer device index

The microphone to record from. `-1` uses the system default input. Use the **Mic:** dropdown in the toolbar to change this without opening Settings. The **Test Microphone** button opens a 3-second record/playback dialog to verify the device.

### Sample Rate
**Key:** `sample_rate`
**Default:** `16000`
**Type:** Integer (Hz)

Audio sample rate. 16000 Hz is optimal for Whisper and matches its internal processing rate. Do not change unless you have a specific reason.

### Segment Duration
**Key:** `segment_duration`
**Default:** `20`
**Type:** Integer (seconds)

How often the audio buffer is flushed and sent to Whisper. Shorter values give faster transcript updates but more overhead. 20 s is a good balance.

---

## Transcription

### Whisper Model (mlx-whisper)
**Key:** `whisper_model_mlx`
**Default:** `mlx-community/whisper-large-v3-turbo`
**Type:** Hugging Face repo ID

The mlx-whisper model to load. Must be an mlx-community quantised model. The default is a fast, high-quality model. `mlx-community/whisper-large-v3` is slightly more accurate but slower.

### Whisper Model (faster-whisper)
**Key:** `whisper_model_fw`
**Default:** `large-v3`
**Type:** Model name string

The faster-whisper model name used on non-Apple-Silicon hardware. Options: `tiny`, `base`, `small`, `medium`, `large-v3`.

### Language (toolbar)
**Key:** `language`
**Default:** `""` (auto-detect)
**Type:** String (`""`, `"cs"`, `"en"`, or any Whisper-supported code)

Forces the transcription language. Empty string = Whisper auto-detects. Also accessible via the **Lang:** dropdown in the toolbar.

### Auto-translate Transcript to English
**Key:** `translate_to_english`
**Default:** `false`
**Type:** Boolean checkbox

When enabled, Whisper's built-in translation is used (`task="translate"`). The transcript will always be in English regardless of the spoken language. This uses Whisper's native translation capability rather than a separate model.

---

## LLM / Summary

### LLM Base URL
**Key:** `llm_base_url`
**Default:** `https://llm.ai.e-infra.cz/v1`
**Type:** URL string

Base URL of the OpenAI-compatible API endpoint. Compatible with any OpenAI API, Azure OpenAI, local Ollama, LM Studio, etc.

### LLM API Key
**Key:** `llm_api_key`
**Default:** pre-set e-INFRA CZ key
**Type:** String

API key for the LLM endpoint. For local endpoints (Ollama, LM Studio), any non-empty string works.

### Summary Language
**Key:** `summary_language`
**Default:** `"en"` (English)
**Type:** String (`"en"` or `"cs"`)

The language the AI summary is written in. Injected into the summary prompt as `{language}`. The transcript language does not need to match — the LLM translates if necessary.

### Summary System Prompt
**Key:** `summary_prompt`
**Default:** `""` (uses built-in default)
**Type:** Multiline string

The full prompt template sent to the LLM. Two placeholders are substituted at runtime:

- `{transcript}` — the full transcript text
- `{language}` — the summary language name (e.g. "English")

Leave empty to use the built-in default. Click **Reset to Default Prompt** to restore it. The built-in prompt produces structured Markdown with Key Topics, Main Points, Action Items, and Notable Details sections, and prohibits verbatim quotes.

---

## Config File

Settings are persisted to `~/.voice_transcriber.json`. You can edit this file directly — it is plain JSON. Missing keys fall back to built-in defaults.

```json
{
  "obsidian_vault": "/Users/yourname/Documents/Obsidian",
  "transcript_subfolder": "Transcripts",
  "summary_language": "en",
  "language": "cs",
  ...
}
```
