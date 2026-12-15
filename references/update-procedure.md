# Update procedure

Source: the public GitHub repo `cp-yczrm23a/starter`, the template this project was made from. Files are only compared and copied. Nothing from it is ever run, and every change is a normal diff the user can see.

1. Fetch it (`git fetch https://github.com/cp-yczrm23a/starter main`, or clone to a temp folder) and compare it with this project.
2. Update `.claude/`, `tools/`, `references/`, `CLAUDE.md`, `TERMS.md`, `THIRD-PARTY-NOTICES.md` from it. Add the blank `my-brand/words.txt` only if it is missing.
3. Never overwrite or delete anything in `my-brand/` or `.claude/skills/edit-video/my-settings.md` (it is fine if that file does not exist yet).
4. Add `work/`, `output/`, `node_modules/`, `__pycache__/`, `tools/selfie_segmenter.tflite` to `.gitignore` if missing. Run `python3 tools/setup_check.py 2>/dev/null`. Save to the main branch.
5. Tell the user in plain words, short and friendly, what you did:
   - If something changed: "ContentPilot is updated. Your brand and settings are exactly as you left them." (and what is new, if they ask).
   - If nothing differed: "You are already on the latest version of ContentPilot, so there is nothing to update."
