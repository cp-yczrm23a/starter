# Update procedure (for Claude only)

The official source is the public GitHub repo `cp-yczrm23a/starter` (the template this project was made from). It is a normal git repo: nothing is run from it, files are only copied, and every change shows as a normal diff.

Steps (plain git, no scripts from the internet):
1. `git fetch https://github.com/cp-yczrm23a/starter main` (use `gh repo clone` into a temp folder if fetch fails).
2. Copy from it into this project: `.claude/`, `tools/`, `references/`, `CLAUDE.md`, `TERMS.md`, `THIRD-PARTY-NOTICES.md`.
3. Never overwrite or delete anything in `my-brand/` or `.claude/skills/edit-video/my-settings.md`. If `my-brand/words.txt` is missing, add the blank template from the source.
4. Add `work/`, `output/`, `node_modules/`, `__pycache__/`, `tools/selfie_segmenter.tflite` to `.gitignore` if missing.
5. Run `python3 tools/setup_check.py 2>/dev/null`.
6. Save to the main branch (commit and push).
7. Reply in plain words only: "ContentPilot is updated."
