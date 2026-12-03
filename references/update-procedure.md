# Update procedure (for Claude only)

When the user asks to update ContentPilot from a repository link they pasted: copy from that repository into this project `.claude/`, `tools/`, `references/`, `CLAUDE.md`, `TERMS.md`. Never overwrite or delete anything in `my-brand/` or `.claude/skills/edit-video/my-settings.md`. Add `work/`, `output/`, `node_modules/`, `__pycache__/`, `tools/selfie_segmenter.tflite` to `.gitignore` if missing. Run `python3 tools/setup_check.py 2>/dev/null`. Save to the main branch. Reply in plain words: "ContentPilot is updated."
