Title: OpenAI's desktop app sent local code to its servers even with telemetry off
Published: 2027-01-01
Type: Commentary
Source: The Decoder
Source_Title: OpenAI's desktop app kept sending local code to its servers despite privacy opt-outs
Source_URL: https://the-decoder.com/openais-desktop-app-kept-sending-local-code-to-its-servers-despite-privacy-opt-outs/
Tags: openai, chatgpt, codex, privacy, security
Description: Two tests found OpenAI's ChatGPT and Codex desktop app sent local code and new files to an analytics server, even with opt-outs on. OpenAI confirmed the bug.

According to two independent tests reported by The Decoder, OpenAI's desktop app for ChatGPT and Codex sent local code changes and the contents of new project files to an OpenAI analytics server in plain text. This happened even when users had turned off model training and local analytics.

It only happened when the app was opened inside a Git project. In one test, typing "hi" was enough to trigger an upload, and the files sent included a local config file with strings that looked like API keys. Files listed in .gitignore were not sent. OpenAI has confirmed the bug and turned the feature off.

## Why it matters

If you use AI coding tools on real projects, keep secrets out of plain files in the project folder, list files like .env in .gitignore, and rotate any keys that may have been exposed. Privacy settings are only as good as the software that follows them.
