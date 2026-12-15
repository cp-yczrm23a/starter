---
name: clip
description: Use for /clip. Finds up to 3 self-contained 20 to 60 second moments in a video and renders them as Shorts (9:16 tall and/or 4:3 box), face centred, with captions under the chin and a short text hook on the first frame. Drafts only; never posts.
---

# /clip

Follow CLAUDE.md and references/video-standards.md (sections B, E and F are the law here). Read my-brand/brand.md first (colours for the hook text, platforms). Max 3 clips. Never invent a "viral score". Never cut mid-word (the tool snaps to word edges). Never cover the face.

## Setup (silent, once per session)
`python3 tools/setup_check.py 2>work/err.log` (if it prints a line, tell the user that one sentence).

## Questions: ONE per message
1. Ask which video to use (never reuse the last edit silently): 1 My last edited video (name and length; ONLY offer if one was made in this chat) (default) 2 The original 3 Another video. For another video ask: "Send the video. Tap the + button and attach it from your phone (best), or paste a Google Drive link." Never offer "the one I just edited" when none was edited. If they attach a file, use it. If they paste a Drive link, try `python3 tools/get_video.py "<link>" work/ 2>work/err.log`; if it fails, do NOT explain networks or tools, just say: "Drive blocked me from downloading that. Easiest fix: tap + and attach the video here." (Add the network sentence from CLAUDE.md once if they say attaching is too big.)
2. "What size?" 1 9:16 tall for TikTok, Reels and Shorts (default) 2 4:3 box for feeds 3 Both
3. Captions (default 1). FIRST look at 3 frames from different moments (view them). If words are already burned into the picture in time with the speech (for example the video came from /edit-video), it has captions: say nothing, keep them, never add a second set. Otherwise ask: "Captions on your clips?" 1 Yes (default) 2 No. If Yes, do the caption check below BEFORE any render.

## Work silently
1. `python3 tools/transcribe.py <video> work/t.json 2>work/err.log` (reuse an existing work/t.json for the same video).
2. Read the WHOLE transcript yourself first. You pick the moments, not a formula. `python3 tools/clip_tools.py candidates work/t.json work/cands.json 2>work/err.log` only lists windows that start at a sentence start and end on a stop, as a help.
3. Choose up to 3 clips. A clip must pass the **stranger test**: read only its text, as if a stranger saw it with no other video. If they would need to know something said earlier, it fails. Every clip needs ALL of these:
   - **Starts clean:** opens on the claim, the question or the story's first line. Never on "so", "and", "but", "this", "that", "it", "as I said", or anything that points back at earlier talk. If the best idea only works with earlier context, start the clip where that context is first said.
   - **One complete idea:** a beginning, a middle and an end. The end is a finished thought: the answer, the result or the lesson. Never stop mid-point and never run into the next topic.
   - **Length 20 to 60 seconds.** Aim for 30 to 45. Shorter than 20 has no room for a point. Over 60 loses viewers (people leave early, so a tight clip wins). Never pad with silence or a second idea to reach a length.
   - **Strong first 3 seconds** and no "um" or "so" start.
   - Different from the others: no two clips may overlap or make the same point.
   Prefer, in this order: a story with a turn, a mistake plus what to do instead, a bold claim plus proof, a how-to in 3 steps.
   If fewer than 3 qualify, show fewer. If none qualify, say so in one line and offer: 1 Shorter clips of 10 to 15 seconds (default) 2 Run /clean first 3 Send another video. Never end a turn with only a refusal.
4. Write for each: a short text hook for the first frame (max 8 words, from what they actually say), and ONE sentence on why the moment is strong. Hook text must not promise anything the clip doesn't deliver.
5. Make a still for the board: `python3 tools/clip_tools.py still <video> <start+1> work/clipN.jpg`.

## Colour (only if brand.md has a brand colour)
Ask once, before the caption check: "Use your brand colour (<its name from brand.md>) for the highlight and hook text, or the normal pink look?" 1 My brand colour (default) 2 The normal look. If they have no brand colour, say nothing and use the built-in pink. Pass the brand colour as `--accent`; with option 2 or no brand colour, leave `--accent` off.

## Caption check (only when adding captions): approve BEFORE rendering
After choosing the clips, make the preview on a real frame of the first clip: `python3 tools/clip_tools.py preview <video> <start> <end> <916|43> work/prev --transcript work/t.json --accent <the chosen colour; leave it off to use the built-in pink> 2>work/err.log` and show `work/prev_sheet.jpg` (left to right = 1 Clean pill: white on dark box, 2 Bold highlight: the spoken word in your colour, 3 Light pill: dark on white box). Ask: "Which caption look? Reply 1, 2 or 3, or tell me what you want different." and ALWAYS add this line under the picture: "Look right? Tell me if it covers your mouth, sits too high or low, is too small, or the colour is wrong, and I'll fix it." If the preview tool prints NO_SAFE_CAPTION, do not show captions on the face: offer "1 Leave captions off 2 Very bottom, small 3 Different shape". When they pick a number, change and show ONLY that look. Captions are 2 to 3 words at a time, one line, 50% of the width at most, big, never shrunk to fit. Change colour, weight or box on request and show a new preview. Do NOT render until they approve one. Captions are always one line, centred, never wider than half the frame, below the chin. Render with `--cap-style N`.

## Clip board
For each clip show: the still, the time range (m:ss to m:ss), the first line they say, and the one-sentence reason. Then ask: "Which ones? Reply 1, 2, 3 or all (default all)."

## Render only the chosen ones
For each clip and size: `python3 tools/clip_tools.py render <video> <start> <end> <916|43> output/clips-<date>/clip<N>-<size>.mp4 --transcript work/t.json --hook "<hook>" --accent <the chosen colour; leave it off to use the built-in pink> [--cap-style 1|2|3, only if captions were approved; with no captions add --no-captions] 2>work/err.log`
It centres the face when reframing (pushing in gently, up to 1.4x, if the face is too low for captions), puts captions under the chin inside the safe zone, and adds the hook on the first 2.5 seconds. If it prints HOOK_SKIPPED the shape has no air above the head (usually 4:3 on a close-up): the clip is made without hook text; tell the user in one line after the result, never place text on the head. Each clip takes a few minutes on long or 4K files: say so once.
If the tool prints NO_AUDIO say: "This video has no sound, so I can't clip or caption it. Send one with sound?" If it prints NO_SAFE_CAPTION (exit 3) offer: 1 Captions at the top (default) 2 No captions 3 Send a video with more space under the chin. If it prints HOOK_SKIPPED tell the buyer in one line and offer the hook as the first caption. If a command fails read work/err.log, fix or retry, never show the error.

RUBRIC GATE (mandatory): check every finished clip against the clip rubrics K01 to K20 in references/rubrics.md (section C), recording each answer with evidence in work/clip_answers.json; any failure = fix and re-render, never reply.

Gate before you reply: look at frames from the start, middle and end of EACH finished clip (face fully visible, nothing on the mouth, captions readable and 2 to 3 words, hook not on the face, nothing cut off, sound present). Fix and re-render silently if anything fails.

## Reply
"Your clips are ready." plus the files.
Next: "/repurpose to write the posts."
