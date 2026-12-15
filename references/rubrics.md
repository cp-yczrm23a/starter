# Rubrics: the pass/fail gate for every result (read before ANY video, clip, script or post)

**One failed rubric = NON-VIABLE.** A result that fails any rubric is never shown or sent. Fix it and run the gate again (up to 3 times). If it still fails, tell the buyer in one plain sentence and give 2 or 3 choices. The buyer never sees rubric ids, scores or tool words.

## How the gate works
- **AUTO** rubrics are measured by code from the real file (`tools/rubric_check.py`, `tools/visual_qa.py`). A check that cannot be proven (no layout file, no transcript) FAILS.
- **LOOK** rubrics need you to look at real frames (or read the real text) and write the answer with evidence into the answers file. A missing answer, an empty note or `"pass": false` fails. Never answer without looking.
- Every render writes a layout file for each sampled frame (every 0.5 s) with `tools/cplayout.py`, so captions, cards and pop-ups can be measured.
- The final render is re-transcribed and checked, not just the plan.

## Commands
```
python3 tools/rubric_check.py video <out.mp4> --style "<Style>" --shape 9:16 --source <original.mp4> --transcript work/t.json --output-transcript work/out_t.json --layouts work/layouts_916 --answers work/answers_916.json --storyboard-layouts work/sb_layouts_916 --masks work/masks_916 [--small-copy <name-small.mp4>] [--brand "#hex,#hex"]
python3 tools/rubric_check.py video <out.mp4> --kind clean|clip|cutout|blur|background --shape 9:16 --source <original.mp4> --answers work/answers.json
python3 tools/rubric_check.py text <draft.txt> --skill script|repurpose|ideas|brand|optimize-x-profile --answers work/text_answers.json
python3 tools/rubric_check.py list "<Style>"
```
Answers file: `{"U07": {"pass": true, "evidence": "0:00 first word 'So' starts the sentence"}, "_unconfirmed_words": [], "_colours": "brand", "_storyboard_approved": {"shown": true, "approved": true}, "_graphic_words": [{"word": "EASY", "shown_at": 4.1, "said_at": 4.0}], "_measured": {"9:16": {"person_height": 0.62, "face_height": 0.27, "caption_width": 0.41, "caption_contrast": 9.3}}}`

Every styled video is checked in all 3 shapes it was made in. **Per style and shape: 67 universal + 11 to 14 style rubrics = 78 to 81 rubrics** (the minimum is 50).

## A. Universal rubrics (every style, every shape)
| ID | Group | Rule | Checked by |
|---|---|---|---|
| U01 | Input | Source video opens and has a picture stream | AUTO: ffprobe reads it |
| U02 | Input | Source is at least 3 seconds long | AUTO: ffprobe duration >= 3 s |
| U03 | Input | Source has audible speech, or the buyer chose a silent edit | AUTO: mean volume above -45 dB on the source |
| U04 | Input | Every brand name, tool name and unusual word is confirmed by the buyer before it appears in any graphic | AUTO: answers file lists confirmed words; none unconfirmed in titles, cards, big words, thumbnails |
| U05 | Input | Language set (English by default, or the language in brand.md) before transcribing | AUTO: transcript language equals the set language |
| U06 | Input | Colours chosen (brand, style's own, or typed) and saved before the storyboard | AUTO: answers file has colours |
| U07 | Cut | The first word starts a sentence, not mid-sentence | LOOK: first transcript word starts at a sentence start |
| U08 | Cut | The last word is complete and the video does not end mid-sentence | LOOK: last words read as a finished sentence |
| U09 | Cut | No run of 4 or more words appears twice in the final transcript | AUTO: re-transcribe the OUTPUT and compare |
| U10 | Cut | No filler words (um, uh, er) left in the final transcript | AUTO: re-transcribe the OUTPUT |
| U11 | Cut | Every join sounds natural: crossfade of 150 ms or less, no click or pop | LOOK: peak jump check at cut points |
| U12 | Cut | Length is sane: not shorter than 40% of the cleaned source and never over the platform limit unless the buyer chose it | AUTO: ffprobe duration vs plan |
| U13 | Audio | Sound runs from the first frame to the last | AUTO: mean volume per second above -50 dB |
| U14 | Audio | Audio length equals picture length within 0.1 s | AUTO: ffprobe stream durations |
| U15 | Audio | Loudness between -19 and -13 LUFS (target -16) | AUTO: ffmpeg ebur128 |
| U16 | Audio | True peak at or below -1.0 dBTP, no clipping | AUTO: ffmpeg ebur128 |
| U17 | Audio | No silent gap longer than 1.5 s inside the video | AUTO: ffmpeg silencedetect at -40 dB |
| U18 | Audio | Music (if chosen) sits at least 14 dB under the voice and fades, never cuts off | LOOK: measured voice vs music level, fade at the end |
| U19 | File | Exact shape: 1080x1920 (9:16), 1440x1080 (4:3) or 1920x1080 (16:9), or the same shape at the source's lower resolution | AUTO: ffprobe width x height |
| U20 | File | Frame rate equals the source frame rate, constant | AUTO: ffprobe r_frame_rate vs avg_frame_rate |
| U21 | File | H.264 video, yuv420p, AAC audio (plays on every phone) | AUTO: ffprobe codec names |
| U22 | File | The file starts playing before it is fully downloaded (moov atom at the front) | AUTO: atom scan |
| U23 | File | No black frames anywhere | AUTO: ffmpeg blackdetect |
| U24 | File | No frozen picture longer than 2 s (a talking head always moves) | AUTO: ffmpeg freezedetect |
| U25 | File | File size under 500 MB, and a small 720p copy exists if the file is over 30 MB | AUTO: stat |
| U26 | File | Plain file name: <style>-<shape>.mp4, lower case, no spaces | AUTO: regex |
| U27 | Person | A face is found in at least 95% of sampled frames (every 0.5 s) | AUTO: YuNet on each sampled frame |
| U28 | Person | Top of the hair is never cropped: at least 2% of the frame height above it | AUTO: YuNet face box |
| U29 | Person | 9:16: face height at least 12% of the frame and at least 90% of her face size in the source (9:16 only) | AUTO: YuNet |
| U30 | Person | 4:3 and 16:9: face height at least 18% of the frame height (she is never a small figure) (4:3, 16:9 only) | AUTO: YuNet |
| U31 | Person | 4:3 and 16:9: top of her head within the top 20% of the frame (she fills at least 80% of the height); tile styles within 22% (4:3, 16:9 only) | AUTO: YuNet |
| U32 | Person | 9:16: face centre between 15% and 85% of the width and head top no lower than 55% of the height (9:16 only) | AUTO: YuNet |
| U33 | Person | Never stretched or squashed: face width/height ratio within 6% of the source | AUTO: YuNet median ratio vs source |
| U34 | Person | Face stays sharp: sharpness at least 60% of the source (not buried in blur or overlays) | AUTO: variance of Laplacian on the face crop |
| U35 | Person | No pop-up, card, caption or big word in front of her face, head, mouth, chin or neck in any sampled frame | AUTO: visual_qa V3 on every sampled frame |
| U36 | Person | With nothing on screen in 4:3 and 16:9 she is centred; with a graphic she sits in a clean column with equal margins (4:3, 16:9 only) | LOOK: visual check on 3 frames |
| U37 | Captions | Each caption shows 2 to 4 spoken words, one line | AUTO: visual_qa V2 |
| U38 | Captions | Caption box never wider than 50% of the frame in 4:3 and 16:9, 80% in 9:16, and never a bar | AUTO: visual_qa V2 |
| U39 | Captions | Box hugs the words (padding at most the larger of 48 px or 1.2 x text height each side) | AUTO: visual_qa V2 |
| U40 | Captions | Caption text contrast at least 7:1 measured from the real pixels | AUTO: visual_qa V1 |
| U41 | Captions | Caption text at least 3.5% of the frame height | AUTO: visual_qa V1 |
| U42 | Captions | Caption sits at least 40 px (4:3, 16:9) or 70 px (9:16) below the chin and never on the mouth | AUTO: visual_qa V3 + chin measurement |
| U43 | Captions | Every word of every caption is visible (highlighted word included) | LOOK: visual check on every caption frame |
| U44 | Captions | Caption words equal the words spoken at that moment (at least 95% match, within 0.3 s) | AUTO: transcript compare |
| U45 | Captions | 9:16 captions stay out of the platform zones: top 250 px, bottom 300 px, right 160 px (9:16 only) | AUTO: visual_qa safe area |
| U46 | Captions | Caption disappears when a pop-up already shows the same words; no two graphics show the same words | LOOK: visual check |
| U47 | Graphics | Every card, bubble, label and title text has contrast of at least 4.5:1 | AUTO: visual_qa V1 |
| U48 | Graphics | Card text at least 2.2% and label text at least 1.8% of the frame height | AUTO: visual_qa V1 |
| U49 | Graphics | No empty box, no stray dot, dash, circle, bar or line that is not in the style card | AUTO: visual_qa V5 |
| U50 | Graphics | Every element sits fully inside a 4% safe margin: nothing clipped by an edge | AUTO: visual_qa V5 |
| U51 | Graphics | Graphics land on the word they illustrate (within 300 ms) | AUTO: timing compare with transcript |
| U52 | Graphics | About one graphic every 3 to 5 seconds, each about what is said at that moment | AUTO: count per 10 s |
| U53 | Graphics | Only the buyer's real numbers: no invented stats, likes, counts or names | LOOK: visual check against transcript |
| U54 | Graphics | Words that were not confirmed never appear in a title, card, big word, label or thumbnail | AUTO: visual_qa V8 |
| U55 | Graphics | Titles and cards are short phrases she actually says, never cut mid-phrase, never invented | LOOK: visual check against transcript |
| U56 | Graphics | Pop-ups behind her are drawn with her cutout on top; nothing in front of her face | AUTO: person mask composite |
| U57 | Layout | No more than 40% of a 6x6 grid is plain empty background | AUTO: visual_qa V6 |
| U58 | Layout | Bars that belong at the bottom (tickers, lower bars) sit at the very bottom edge, under the caption | LOOK: visual check |
| U59 | Layout | Same caption box colour and text colour in all three shapes | LOOK: compare across shapes |
| U60 | Layout | Looks like the style's preview image (background, layout, pop-up kind); the blue silhouette is never copied or resized | LOOK: side-by-side with previews/ |
| U61 | Layout | Polish: soft real shadows, layered glows, one type scale, even radii and spacing, fonts from tools/fonts/ only | LOOK: visual check |
| U62 | Layout | Style name shown on every storyboard still | LOOK: visual |
| U63 | Cutout | No old wall in hair gaps, no halo, no missing shoulder or neck, no lost eye whites, checked at 200% on white, black and the style colour | LOOK: visual on a contact sheet |
| U64 | Cutout | No flicker: person mask changes smoothly between frames | AUTO: mask overlap between frames |
| U65 | Match | The render matches the approved storyboard: captions, pop-ups and person within 2% of the frame height | AUTO: compare layout files |
| U66 | Match | A storyboard page of stills was shown and approved BEFORE this render, and it has not changed since | AUTO: answers file has approval |
| U67 | Delivery | The result message says the real duration and size, the Download tap, and the small copy when the file is over 30 MB | LOOK: message check |
| U68 | Delivery | No tool words, file paths, error text, scores or rubric ids shown to the buyer | LOOK: message check |
| U69 | Delivery | Ends with exactly one 'Next:' line naming the next command | LOOK: message check |
| U71 | Person | Cutouts leave NO REMAINS of the old background: no see-through hole showing old wall, no old-wall rim or halo on the edge, no floating specks | AUTO: remains_report on every sampled frame |
| U72 | Person | The WHOLE person is kept in a cutout: head, hair, shoulders and arms are there, not just a floating face | AUTO: mask area and reach below the chin on every sampled frame |
| U70 | Delivery | Measured values written down for this shape: person height, face height, caption width, contrast | AUTO: scorecard |

## B. Style rubrics (per style, built from the recipe in styles.md)
Every style gets S01 to S12+ rubrics: background and light, signature graphics, captions, caption box colour (code-checked), 4:3 and 16:9 layout, 9:16 layout, palette (code-checked), fonts, match to its preview image, cutout rule, signature element every 5 seconds, no style drift, and every house rule written by the owner. Rebuild them after any change to styles.md with `python3 tools/rubrics/build_style_rubrics.py`. See each style with `python3 tools/rubric_check.py list "<Style>"`.

| Style | Cutout | Tile | Caption box | Style rubrics |
|---|---|---|---|---|
| App World | no | yes | recipe | 13 |
| Bento Grid | no | yes | recipe | 13 |
| Big Word | yes | no | black | 12 |
| Brand Deal | yes | no | recipe | 13 |
| Cinematic | yes | no | recipe | 12 |
| Clean Studio | yes | no | black | 14 |
| Data Desk | yes | no | recipe | 12 |
| Doc Lessons | yes | no | dark | 12 |
| Glass Commands | yes | no | recipe | 13 |
| Glass Widgets | yes | no | recipe | 12 |
| Glow Studio | yes | no | recipe | 12 |
| Golden Window | yes | no | dark | 14 |
| Green Serif | yes | no | recipe | 13 |
| Ink Notebook | no | yes | dark | 12 |
| Inside the Post | no | yes | recipe | 14 |
| Italic Pop | no | no | recipe | 12 |
| Keyframe Serif | yes | no | recipe | 13 |
| Kinetic Type | yes | no | dark | 12 |
| Magazine Cover | yes | no | black | 14 |
| Mono Editorial | yes | no | black | 13 |
| Neon Night | yes | no | dark | 13 |
| Newsroom | yes | no | recipe | 14 |
| Pink Frame | no | yes | recipe | 12 |
| Pink Spotlight | yes | no | dark | 12 |
| Podcast Clip | no | yes | recipe | 13 |
| Projection | yes | no | black | 12 |
| Red-Pen Archive | yes | no | dark | 13 |
| Scrapbook | yes | no | recipe | 13 |
| Shadow Play | yes | no | dark | 12 |
| Signature Pink | no | no | black | 13 |
| Spotlight | yes | no | black | 12 |
| Sticky Diary | no | yes | recipe | 12 |
| Studio Pop | yes | no | dark | 12 |
| Text Thread | yes | no | recipe | 12 |
| Tutorial Split | no | yes | dark | 13 |
| Word Pop | yes | no | recipe | 13 |

## C. Command rubrics (no style)

### /clean  (universal: U01, U02, U03 and 22 more, plus these)
- **C01** Sound is continuous; the video is the same length as its audio
- **C02** Every earlier take is gone and the LAST take of each line is kept (re-transcribed and compared)
- **C03** No filler words and no stutter or restart left
- **C04** Long silences are cut to about 0.2 s; deliberate pauses are kept
- **C05** No more than 40% of the speech was cut, or the buyer chose it
- **C06** With a script: every script line present, nothing extra said; skipped lines were reported after the result
- **C07** Every cut lands between words with a crossfade of 150 ms or less; no click
- **C08** Her face is never cut off or shrunk when a size was chosen; only shapes reframe.py allowed
- **C09** No captions, graphics, music or style were added
- **C10** The result message: file, one line about earlier takes, one 'Next:' line; no tool words
- **C11** Output starts on a complete sentence and ends on a complete sentence
- **C12** The picture is never frozen or black at a cut
- **C13** Output was RE-TRANSCRIBED and read straight through: the story makes sense
- **C14** Bad Drive link handled in plain words (missing file vs private link); no command or error shown
- **C15** A video under 3 seconds or with no sound was stopped with one plain sentence

### /clip  (universal: U01, U02, U03 and 30 more, plus these)
- **K01** Clip is 20 to 60 seconds (aim 30 to 45), or 10 to 15 if the buyer chose shorter clips
- **K02** Starts on the claim, question or first line of the story; never 'so', 'and', 'but', 'this', 'that', 'as I said'
- **K03** One complete idea with a finished end; passes the stranger test with no earlier context
- **K04** Strong first 3 seconds, no um or so at the start
- **K05** No two clips overlap or make the same point; at most 3 clips
- **K06** Cuts land on word edges, never mid-word
- **K07** Face is centred and fully visible in the first, middle and last frames
- **K08** Captions (if on): 2 to 3 words, under the chin with a clear gap, inside the safe zone, readable, not doubled over burned-in captions
- **K09** Hook text (if any): 8 words or fewer, taken from what is said, on the first 2.5 s, never on the head
- **K10** Hook promises nothing the clip does not deliver
- **K11** Sound is present and level; no click at the cut
- **K12** The clip works as a standalone Short with a real ending, not a teaser
- **K13** Brand colour used for highlight/hook only if the buyer chose it
- **K14** The caption preview was approved before rendering
- **K15** HOOK_SKIPPED and NO_SAFE_CAPTION were explained in one line with choices
- **K16** Size is exactly 1080x1920 (9:16) or 1440x1080 (4:3)
- **K17** The video the buyer picked was used (not silently the last edit)
- **K18** Result message: files, one 'Next:' line; no tool words
- **K19** No 'viral score' or invented number anywhere
- **K20** Frames from start, middle and end of EACH clip were looked at

### /edit-video cutout  (universal: U01, U02, U03 and 27 more, plus these)
- **O01** The cutout check was run first and the wait was told before the long render
- **O02** Green-screen contact sheet of 8 moments was looked at and is clean
- **O03** alpha_report: min 0 and max at least 250, a meaningful share transparent
- **O04** Hair close-up on the NEW colour: no old wall in gaps
- **O05** Checked on white, black and a colour; one frame with hands moving and one with a head turn
- **O06** No flicker, no halo, no jagged edge, no lost lipstick or eye whites
- **O07** Transparent preview over a checkerboard was provided and labelled as a preview
- **O08** If the check could not get it clean the buyer got the numbered choices before any render

### /edit-video blur  (universal: U01, U02, U03 and 27 more, plus these)
- **B01** The question was asked once: Light, Medium or Strong
- **B02** Background is a real lens blur with soft highlights, not a flat gaussian
- **B03** The person is sharp on top with a clean edge (hair included)
- **B04** Cutout check and wait message happened first
- **B05** No raw frame file was left on disk

### /edit-video background  (universal: U01, U02, U03 and 27 more, plus these)
- **G01** Only done because the buyer asked for a background change; talking-head video only
- **G02** A real photo was used if the buyer had one; a drawn one is simple (soft gradient and glows), never clip-art
- **G03** Blur level chosen (None/Light/Medium/Strong) and applied
- **G04** One preview frame (two options if a brand colour) was shown and approved before the full render
- **G05** Brand colour added as a soft glow, never a flat painted wall; any name or logo is an exact-spelling overlay

## D. Writing rubrics (/script, /repurpose and /post, /ideas, /brand, /optimize-x-profile)
Common T01 to T07 and T20 to T24 for every writing command, plus the command's own T30+ (measured by code) and T40+ (looked at). See `tools/text_rubrics.py`. Run `python3 tools/rubric_check.py text <draft> --skill <name>`.

