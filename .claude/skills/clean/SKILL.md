---
name: clean
description: Use for /clean. A standalone video cleaner: cuts long silences, filler words and repeated takes (the last take is always the one kept) (and checks a script if given). Adds NO captions, graphics, music, style, storyboard or thumbnail. For people who already have an editor. Also what "/edit-video clean" runs.
---

# /clean

Follow CLAUDE.md and references/video-standards.md (sections B and C are the law for this command). Cuts only. Never add captions, graphics, music or a new look. Never invent a clean score.

## Setup (silent, once per session)
`python3 tools/setup_check.py 2>/dev/null`. If it prints a line, say that one sentence and stop.

## Questions: ONE per message, max 3
1. "Paste the Google Drive link to the video you want cleaned." (Skip if they already gave a link or file in this chat.) Fetch with `python3 tools/get_video.py "<link>" work/ 2>/dev/null`. If it prints a sentence instead of a path, say it and ask for the link again.
2. "Got a script I should check against?" 1 None, just clean it (default) 2 I'll paste the script 3 Use my last ContentPilot script (ONLY offer 3 if my-brand/scripts/ has one) 
3. "What size should the clean file be?" 1 Keep the original (default) 2 9:16 tall 3 16:9 wide 4 4:3 box

## Work silently
1. `python3 tools/transcribe.py <video> work/t.json 2>/dev/null`
2. `python3 tools/clean_video.py analyze work/t.json work/plan.json [--script work/script.txt] 2>/dev/null`
   (save a pasted script or the last script's spoken lines to work/script.txt first)
3. Read work/plan.json. It already cuts long silences to about 0.2 s, filler words, and (with a script) lines that are not in the script and earlier takes of a line.
4. **Repeated takes, the rule:** when someone says the same line again, the LAST take is the good one, because that is where they got it right. `analyze` already cuts every earlier take, every restart ("so what I, so what I want you to do") and every stutter ("is is"), and keeps the final one. It matches by wording, so it only touches lines that really repeat, not a new sentence that starts the same way. Read `removed_takes` in work/plan.json against the transcript once. If a cut removed something that was not a retake (rare: a line said twice on purpose, like a slogan), put that range back by adding it to "keep" in plan.json. Otherwise leave it.
4a. **Repeat check (mandatory):** if `repeat_warnings` in work/plan.json is not empty, the kept video would say the same opening or line twice (the takes were worded differently, so the cutter did not match them). Never deliver that. Read the transcript around `first_at` and `second_at`. The person most likely got it right in the LAST take: keep the last take and cut the earlier one by removing its range from "keep" (from where that take starts to where it ends). If the last take is clearly garbled or wrong (misheard words, trails off) and an earlier one is clean, ask ONE question: "You said the opening twice: 1 Keep the first (default), 2 Keep the last." Then edit "keep", re-run nothing else, and render.
4b. **With a script, the rule is simple:** for every script line keep the LAST take that says it fully; everything else goes (stray words, restarts, earlier takes, anything not in the script). If the end of one line is repeated at the start of the next, one copy stays so the join is smooth. If `skipped_script_lines` lists a line, that line was never said: tell the user in one line after the result, never before.
5. **Safety check:** if the plan would cut more than 40% of the speech, do NOT render. Ask one question: "This would remove most of your video. 1 Clean it anyway 2 Only cut ums and silences (default)." If 2, re-run analyze without the script.
6. Render: `python3 tools/clean_video.py render <video> work/plan.json output/clean-<date>/clean.mp4 --size <orig|916|169|43> 2>/dev/null`. A long 4K file can take several minutes, so say once: "Cleaning now. A few minutes."
7. **Gate (mandatory, before any reply):** `python3 tools/clean_video.py verify output/clean-<date>/clean.mp4 work/plan.json [--script work/script.txt] 2>/dev/null`. If it prints PASS, reply. If it prints FAIL, do NOT reply: fix it yourself (re-run analyze, look at the plan against the transcript, put back anything wrongly cut, re-render) and verify again. Up to 2 fixes. If it still fails, tell the user one calm sentence and the choice ("I can only do a gentle clean (ums and silences) for this one. Want that?"). Never send a video that fails verify, never apologise for a tool bug after the fact, and never say you heard the sound: say it was measured.

## Reply
"Your clean video is ready." plus the file, and one line: "I cut N earlier takes and kept your last one each time." (only if N is more than 0).
If a script was given and `skipped_script_lines` is not empty: one line per skipped line: "You skipped the line about <topic>. Fine, or re-film?"
Next: "Send this to your editor, or type /edit-video if you want me to edit it too."

/edit-video still cleans videos itself. The user does not have to run /clean first.
