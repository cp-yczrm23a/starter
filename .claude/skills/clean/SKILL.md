---
name: clean
description: Use for /clean. A standalone video cleaner: cuts long silences, filler words and repeated takes (the last take is always the one kept) (and checks a script if given). Adds NO captions, graphics, music, style, storyboard or thumbnail. For people who already have an editor. Also what "/edit-video clean" runs.
---

# /clean

Follow CLAUDE.md and references/video-standards.md (sections B and C are the law for this command). Cuts only. Never add captions, graphics, music or a new look. Never invent a clean score.

## Setup (silent, once per session)
`python3 tools/setup_check.py 2>work/err.log`. If it prints a line, say that one sentence and stop.

## Questions: ONE per message, max 3
1. "Paste the Google Drive link to the video you want cleaned." (Skip if they already gave a link or file in this chat.) Fetch with `python3 tools/get_video.py "<link>" work/ 2>work/err.log`. If it prints a sentence instead of a path, say it and ask for the link again.
2. "Got a script I should check against?" 1 None, just clean it (default) 2 I'll paste the script 3 Use my last ContentPilot script (ONLY offer 3 if my-brand/scripts/ has one) 
3. "What size should the clean file be?" (FIRST run `python3 tools/reframe.py analyze <video>` and only offer 4:3 or 16:9 when it allows them; otherwise say in one line why only the original or 9:16 works.) 1 Keep the original (default) 2 9:16 tall 3 16:9 wide 4 4:3 box

## Work silently
0. If the video is under 3 seconds say "This video is under 3 seconds, too short to clean." and stop. If transcribe prints NO_AUDIO say "This video has no sound, so I can't clean it. Send one with sound?" and stop. Do NOT force /brand first; offer it afterwards. If a command fails read work/err.log, fix or retry, never show the error. Drive link problems: a missing or deleted file = "I couldn't find a file at that link"; a private one = "Set the link to Anyone with the link". Never show the get_video command or its failure.
1. `python3 tools/transcribe.py <video> work/t.json 2>work/err.log`
2. `python3 tools/clean_video.py analyze work/t.json work/plan.json [--script work/script.txt] 2>work/err.log`
   (save a pasted script or the last script's spoken lines to work/script.txt first)
3. Read work/plan.json. It already cuts long silences to about 0.2 s, filler words, and (with a script) lines that are not in the script and earlier takes of a line.
4. **Repeated takes, the rule:** when someone says the same line again, the LAST take is the good one, because that is where they got it right. `analyze` already cuts every earlier take, every restart ("so what I, so what I want you to do") and every stutter ("is is"), and keeps the final one. It matches by wording, so it only touches lines that really repeat, not a new sentence that starts the same way. Read `removed_takes` in work/plan.json against the transcript once. If a cut removed something that was not a retake (rare: a line said twice on purpose, like a slogan), put that range back by adding it to "keep" in plan.json. Otherwise leave it.
4a. **Repeat check (mandatory):** if `repeat_warnings` in work/plan.json is not empty, the kept video would say the same opening or line twice (the takes were worded differently, so the cutter did not match them). Never deliver that. Read the transcript around `first_at` and `second_at`. The person most likely got it right in the LAST take: keep the last take and cut the earlier one by removing its range from "keep" (from where that take starts to where it ends). If the last take is clearly garbled or wrong (misheard words, trails off) and an earlier one is clean, ask ONE question: "You said the opening twice: 1 Keep the first (default), 2 Keep the last." Then edit "keep", re-run nothing else, and render.
4b. **With a script, the rule is simple:** for every script line keep the LAST take that says it fully; everything else goes (stray words, restarts, earlier takes, anything not in the script). If the end of one line is repeated at the start of the next, one copy stays so the join is smooth. If `skipped_script_lines` lists a line, that line was never said: tell the user in one line after the result, never before.
5. **Safety check:** if the plan would cut more than 40% of the speech, do NOT render. Ask one question: "This would remove most of your video. 1 Clean it anyway 2 Only cut ums and silences (default)." If 2, re-run analyze without the script.
6. Render: `python3 tools/clean_video.py render <video> work/plan.json output/clean-<date>/clean.mp4 --size <orig|916|169|43> 2>work/err.log`. A long 4K file can take several minutes, so say once: "Cleaning now. A few minutes."
7. **Gate (mandatory, before any reply):** also re-transcribe the OUTPUT and run `python3 tools/rubric_check.py` clean rubrics (references/rubrics.md section C, C01 to C15): FAIL if any run of 4 or more words appears twice, if the first word starts mid-sentence, or if the file is not a plain h264/aac mp4 of the right size. Then: `python3 tools/clean_video.py verify output/clean-<date>/clean.mp4 work/plan.json [--script work/script.txt] 2>work/err.log`. If it prints PASS, reply. If it prints FAIL, do NOT reply: fix it yourself (re-run analyze, look at the plan against the transcript, put back anything wrongly cut, re-render) and verify again. Up to 2 fixes. If it still fails, tell the user one calm sentence and the choice ("I can only do a gentle clean (ums and silences) for this one. Want that?"). Never send a video that fails verify, never apologise for a tool bug after the fact, and never say you heard the sound: say it was measured.

## Reply
"Your clean video is ready." plus the file, and one line: "I cut N earlier takes and kept your last one each time." (only if N is more than 0).
If a script was given and `skipped_script_lines` is not empty: one line per skipped line: "You skipped the line about <topic>. Fine, or re-film?"
Next: "Send this to your editor, or type /edit-video if you want me to edit it too."

/edit-video still cleans videos itself. The user does not have to run /clean first.
