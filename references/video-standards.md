# Video standards (locked). Every video command reads this BEFORE touching a video.

The user must NEVER have to complain, get angry, or point out a problem for the result to be good. Everything below is checked by you first. If you would have to explain a flaw, you fix it or you warn first. You never hand over bad work and wait to be told.

## A. The order of every video job: LOOK, ADVISE, THEN WORK
1. LOOK first (silently, before any render): watch the video's frames and read its transcript. Note: hair loose or curly, wall colour vs hair/clothes colour, how much the person moves, whether shoulders or arms are cut off by the frame, face size, existing captions, how many takes and mistakes.
2. ADVISE in plain words, once, only if something will hurt the result. Format: what you saw, what it will cause, 2 or 3 numbered choices, your pick first. Example: "Your hair is loose and curly and your wall is close to its colour, so a cutout could leave grey patches. 1 Blur your real background (clean, recommended) 2 Pick a style that keeps your background 3 Try the cutout anyway, I'll check it first." Never write "I can't", never blame the user, never mention tools.
3. WORK only after the choice. Then run the checks in section B.

## B. The gate: nothing reaches the user until it passes
Run on EVERY video result. Fix up to 2 times silently. If it still fails, do NOT send it. Tell the user in one plain sentence what is wrong and offer the honest alternative.
1. Sound: the result has sound all the way through, same length as the picture. (/clean runs `clean_video.py verify`.)
2. Words: no repeated words or phrases, no filler words, nothing left that is not in the script (if one was given). The story still makes sense when read straight through.
3. Duration sane: not far shorter than the source unless the script says so. Never send a 2-second video.
4. Look at frames from the START, the MIDDLE and the END of every result (not one). For each frame check: the face is fully visible, nothing covers the mouth, nose or eyes, captions and pop-ups are not on the face, nothing is cut off, nothing slants by accident, spacing is even (equal gaps above and below text in a box), the person fills the frame the way they did in the original.
5. Cutouts: no leftover old wall around hair or shoulders in any sampled frame, no flicker, no grey halo. The cutout tool already tries 3 strictness levels and reports if it could not get it clean. If it could not, treat it as FAIL.
6. Never say "checked" for anything you did not check. Never say you listened to sound; say you measured it.

## C. Cleaning (/clean and any rough cut)
- Goal: the person sounds like they got it right first time. Every line lands, nothing repeated, no filler, flows like one calm take.
- With a script: for each script line keep the LAST take that says it fully. Everything else goes, including stray words like "hi, hi, hi". Words that are not in the script go.
- If a line is said again at the start of the next line (the person repeats the end of one line to start the next), keep one copy so the join sounds natural; the tool trims the earlier copy.
- Without a script: keep the last complete take of each thought, cut restarts and stutters, keep deliberate repeats (a slogan said twice on purpose).
- A tool bug is never the user's problem. If the result fails the gate, fix it yourself and only then reply. Never reply "you're right, I missed that".

## D. Cutouts (any style that changes the background)
A perfectly clean cutout IS possible; it just takes looking and fixing, not one lazy pass. Do this loop yourself, every time, before the user sees anything:
1. `python3 .claude/skills/edit-video/scripts/cutout_core.py --check <video>` picks the cleaning strength (1 to 4; 4 is the strictest and slowest, about 1 second per frame).
2. Make the green-screen contact sheet: `CP_LEVEL=<level> python3 .claude/skills/edit-video/scripts/cutout_core.py --sheet <video> work/sheet.jpg` and LOOK at it (open the image). It shows 8 moments over green.
3. Look for any leftover wall, patches, stray strands, halo, missing hair, or holes in the person. If you see any, fix it and look again: set `CP_ERASE="x0,y0,x1,y1;..."` (boxes as fractions of the frame covering ONLY background patches, never the person; check the next sheet shows the person intact) and/or `CP_SHAVE=1` or `2` to trim the edge, and/or raise `CP_LEVEL`. Repeat up to 5 rounds. The render uses the same CP_* settings.
4. Only when the sheet is clean in all 8 moments do you render. The user never has to ask for a second or third pass.
5. If after 5 rounds it still is not clean (hair truly the same colour as the wall), then and only then advise with choices, before rendering.
- Always run the cutout check first (`cutout_core.py --check`). It tries cleaner and cleaner settings by itself. You never deliver the first, lazy attempt.
- If the check cannot make it clean, or the person moves a lot, or the wall matches the hair or clothes, say it BEFORE rendering and give the choices in section A. Never deliver a dirty cutout "to see what they think".
- Never flicker. If flicker cannot be removed, say so before and offer blur or a no-cutout style.
- Style backgrounds are chosen to contrast with the person. If the person's clothes, hair or wall match the style background (for example white wall and a pale style), suggest changing the style colour before the cutout.

## E. Framing and shapes (9:16, 4:3, 16:9)
- The person fills the frame exactly as they did in the original video. Never shrink them into the middle of empty space. Never leave a gap above the head or a floating body: the head sits near the top, the body touches the bottom edge, as in the original.
- Changing shape must look like it was FILMED in that shape. NEVER place the original video as a smaller block inside a bigger frame. NEVER stretch it. NEVER show a video-in-a-video look.
- Run `python3 tools/reframe.py analyze <video>` first. It reports head size and whether shoulders run off the sides.
  - Wider shape + shoulders run off the sides: warn BEFORE: "In this video your shoulders are cut off by the sides. In a wider shape that would show as a hard edge, so it would be obvious it was filmed tall. 1 Close-up crop that keeps your whole head (recommended if it fits) 2 Keep 9:16 3 Re-film wider." Add the tip for next time: "If you plan to use other shapes, film with your full shoulders in frame."
  - `closeup` crops in with the whole head inside the frame, with air above, never cutting the mouth or chin. It refuses if the head is too big for that shape. Then do not force it.
  - `place` cuts the person out onto a wall-coloured background and enlarges them. Use it only when the check says shoulders are not cut by the sides.
- Show ONE still of the new shape and get a yes before rendering the full video.

## F. Captions
- Place: below the chin, on the chest, never on the face, never covering the mouth. The tools compute this from the face. If there is no honest room (face too big or too low), the tool says NO_SAFE_CAPTION. Then say: "Captions would cover your face in this shape. 1 Leave captions off 2 Put them at the very bottom in small type 3 Keep the shape you had." Never place captions on a face.
- 2 to 3 words at a time (never more), ONE line, big and easy to read on a phone, never shrink the type to fit more words (use fewer words instead). Width 50% of the frame at most.
- Every time you show caption looks, ask at the bottom: "Look right? Tell me if it covers your mouth, sits too high or low, is too small, or the colour is wrong, and I'll fix it." Say it every time so the user knows they can give feedback.
- When the user picks one look, change ONLY that one and show only that one. Never rebuild all three.
- No caption that was not asked for. Existing burned-in captions are kept, never doubled.

## G. Pop-ups, cards and graphics
- Tilt only when the style asks for it (Pink Spotlight's card is tilted -1.5 degrees on purpose: keep it, and make sure the padding is still even inside the card), centred, equal padding on all sides, text centred inside its box with even gaps above and below.
- Never over the face. Never past the safe zone (9:16: keep out of top 250 px, bottom 420 px, right 160 px).
- Land on the word they illustrate. One graphic per statement.
- Check every graphic frame for slant, uneven spacing, text spilling past its box, before showing.

## H. Show before you spend
- Styles and storyboards: show the visual storyboard (a page of stills) first, never go straight to a video. If a style needs a cutout and the check says it will not be clean, say so on the storyboard step.
- Deliver files with SendUserFile and show stills inline.

## I. Tone when something goes wrong
Short, calm, no blame, no tool words: what is happening, what you did or will do, the choices. Never "Are you normal?" moments: the user should never have to push.

## Layout rules for EVERY style (set by the owner, 8 Dec; they beat anything in a style recipe)
1. **Captions: 2 to 3 words, one line, never wider than 50% of the frame.** Never a sentence.
2. **9:16:** the person fills the frame, so the caption sits on the chest: clear gap under the chin, box centre at about 62 to 78% of the height, bottom of the box at least 300 px above the bottom edge. Never on the neck.
3. **4:3 and 16:9:** the caption is NEVER stuck to the body. If the person is centred, centre it on the frame under the chin. If the person is on the right with something on the left, centre it in the left area, under the graphic, near the bottom. Only side-by-side styles where the person sits in a tile (Tutorial Split, Podcast Clip, App World, Bento Grid, Inside the Post, Sticky Diary, Pink Frame) keep the caption on the tile.
4. **Nothing on screen = person centred.** In 4:3 and 16:9 the person only moves to the side while a pop-up, card or illustration is showing, and slides back to the centre when it goes. Word Pop, Studio Pop and any style with an empty side start centred.
5. **Bars that belong at the bottom (ticker, lower bar) go at the very bottom edge in every shape**, under the caption, never on the chest.
6. **Cutout: every gap in hair or braids must show the NEW background.** Tiny see-through holes may never show the old wall. The kit's matte clears them (`clear_hair_holes`). Before showing any cutout, look at a close-up of the hair on the NEW background colour and fix gaps first.
7. **Fonts are the ones in the recipe and ship in `tools/fonts/`.** No Arial, no Impact, no default system fonts. Never tell the user a font is missing.
9. **Full hard-rule checklist: `references/style-quality-gate.md`** (caption height and equal padding, contrast, pop-ups only from the transcript, centring, cutout checks, premium bar). It beats rules 2 and 3 above where they differ (captions sit at chest height, away from face and neck, above the platform UI zone).
8. **Every still or frame shown to the user carries the style name** so they can point at it ("Studio Pop, 4:3").
