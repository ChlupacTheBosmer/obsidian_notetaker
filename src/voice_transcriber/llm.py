"""LLM integration constants: default summary prompt template."""

SUMMARY_PROMPT = """\
You are an expert meeting/conversation assistant.
Given the following voice recording transcript, produce a detailed, well-structured \
Markdown summary. Use these sections (omit empty ones):

## Key Topics
## Main Points and Decisions
## Action Items
## Notable Details

Rules:
- Write the entire summary in {language}. Do not use any other language.
- Paraphrase everything — do NOT reproduce sentences from the transcript verbatim.
- Do not include any original-language quotes or raw transcript text.

---
Transcript:
{transcript}
"""
