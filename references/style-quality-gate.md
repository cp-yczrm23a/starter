# Style quality gate (HARD RULES, read before ANY styled video or still)

Set by the owner on 8 Dec after reviewing the first full set. These beat every style recipe. Claude must run this gate EVERY time it builds, previews or renders a style for a user, and must never skip a line "because it is a small change". If a rule cannot be met, say so BEFORE building and offer 2 to 3 choices.

## A. Before building (every time)
1. Read the style's recipe in `.claude/skills/edit-video/styles.md`, its "House notes" line, and `references/video-standards.md`.
2. Read the transcript first. Work out what the person is actually saying in each 3 to 5 second stretch.
3. Ask ONCE: "Do you have screenshots or screen recordings for the important parts (a website, an app, a post, a result)? Send them and I'll use them. If not, I'll draw clean mock-ups that match what you say." (default: draw mock-ups). Never use unrelated stock props.
4. Propose the pop-up plan (storyboard) in plain words, one line per pop-up with the exact words it lands on. Wait for approval. Every pop-up must be about what the person says at that moment. A bar code, chart, brand or object that is not in the transcript is forbidden. If the style needs a pop-up and nothing in the speech suits it, use a text-only or number card instead.
5. Fonts: use ONLY the files in `tools/fonts/` (see "Fonts"). Never use a system font. Never say "font missing".

## B. Captions (every style, every shape)
1. **2 to 3 words at a time, one line, at most 50% of the frame width.**
2. **Height.** Never on the face or neck. Track the face: put the caption box on the chest, a clear gap (at least 40 px at 1080 wide) under the chin, and never lower than the platform UI zone.
   - 9:16: box centre at about 79% down the frame (y about 1520 of 1920): a clear gap of at least 70 px under the chin (the chin is at about 73%), and the bottom of the box at least 300 px above the bottom edge (TikTok and Reels buttons live there). The old 1475 position sat on the neck: never use it. If the chest is higher or lower, follow the chest but keep the 70 px gap under the chin and the 300 px above the bottom.
   - **Face tile (small box of me) and platform safe zone:** the default is the corner exactly as in the owner's reference (bottom-right, 24 px margins). Before building any style that has a face tile, ask ONE question: "Is this for TikTok?" (1 = yes, 2 = no, default 2). If yes, lift the tile on 9:16 only so its bottom edge is 300 px above the bottom (not higher: higher looked wrong and too far from the bottom), and move the other content up so nothing overlaps it. Captions and pop-ups on 9:16 always keep their own margins (top 250, bottom 300).
   - 4:3 and 16:9: never on the body. Centred on the frame under the chin, or centred in the empty side area near the bottom (about 10% above the bottom edge). Tile styles keep it on the tile.
3. **Equal padding.** Inside any caption box, left padding = right padding and top padding = bottom padding, measured from the text's real ink (not the font box). Check by measurement, not by eye. Box width = text width + 2 x padding; never stretched past the text.
4. **Contrast.** Text against its box at least 7:1; box against what is behind it must be visible (never white box on white wall, never yellow text on white or on a cream page). The caption must stay readable over clothes of ANY colour: always give captions a box (solid, frosted or dark) unless the style is plain-text with a heavy shadow AND it passes a check on the actual frame. Pick the box colour from the frame behind it (light wall: dark box; dark wall: light or frosted box).
5. **Centred.** The caption is horizontally centred on the person or the frame, equal space left and right.

6. **One box colour per style, in every shape.** The caption box colour (and text colour) belongs to the STYLE and is identical in 9:16, 4:3 and 16:9. If the box blends into the frame behind it, add a light outline (3 px); NEVER swap the colour for that shape. Clean Studio and Newsroom use a black box in all three shapes. Check by sampling the box fill in all three stills.
7. **Never repeat words.** If a pop-up, card, ticker, widget, cover line or checklist on screen already shows the same words as the caption, the caption disappears for that moment (no caption box at all). Also never let two pop-ups show the same words (for example a card AND a ticker both saying "Comment ANIMATION").
8. **Match the preview.** The frames you render must look like the style's image in `.claude/skills/edit-video/previews/` (same background, same layout, same kind of pop-up). The blue silhouette in those previews is only a placeholder: NEVER resize, crop, squash or reposition the real person to fit it. The person keeps her natural size and framing from her own footage (centred, whole head and shoulders as filmed); only the background, graphics and pop-ups are matched to the preview. Open that preview and compare before showing. If the render looks different from the preview, fix the render, never the preview.

9. **Measured, not eyeballed (code-checked by `tools/visual_qa.py`, section I).** (a) Measure the chin y in each frame; fail any frame where a caption box overlaps the face or sits less than 70 px (9:16) or 40 px (4:3, 16:9) below the chin. (b) The highlighted word is drawn inside the same pill in a colour that passes 7:1, and every word of the caption is visible: check each caption frame (a caption with its highlighted word missing is a fail). (c) Titles and cards are a short phrase she actually says at that moment, the point of the sentence, never a fragment cut mid-phrase, never invented text ("MY PROCESS"). (d) Caption box hugs the words: padding at most max(48 px, 1.2 x text height) each side; in 4:3 and 16:9 never wider than 50% of the frame, never a bar across the bottom; 9:16 never wider than 80%.

## C. The person
## C0. Person size (HARD RULE, beats every style recipe)
1. **Measure, do not eyeball.** Person height = top of her hair to the bottom edge of the frame, from the cutout mask. In 4:3 and 16:9 it must be at least 85% of the frame height (never below 80%; she asked for the body slightly smaller than before, 14 Dec). In 9:16 keep her at the natural framing from her footage (never smaller, never lower than filmed).
2. A vertical source never gets shrunk to fit a wide frame. Scale her so rule 1 holds (a 1080x1920 source in 1920x1080 is about 1.0x, so crop the empty wall above the head; do not scale down). Never stretch or squash. If shoulders run off the sides, crop them; do not shrink.
3. Placement in 4:3 and 16:9: no graphic on screen = centred, equal space left and right. With a graphic she sits in a clean column (face centre at 30-35% or 65-70% of the width, equal margin to the nearest edge) and the graphic uses the other side. Never touching an edge sideways, never in a corner.
4. Her face and neck are never covered by a caption, card, pop-up or big word. At least 40 px (at 1080 high) between chin and any caption box. A caption goes in ONE of two places: centred below the chin, or centred in the empty side zone about 10% above the bottom edge.
5. A big word (Big Word, Word Pop, Magazine Cover, Studio Pop) sits behind the head or directly beside it, in the same vertical band as her head, at most one head-height from her hair. In 4:3 and 16:9 it goes in the side zone at head height. It never floats far above her.
6. No empty areas: split the frame into a 6x6 grid; at most 40% of cells may be plain background (no person, text, card or graphic). Over 40%: add the style's own pop-up, widget or title, or change the layout. Check every storyboard still and every rendered frame.
7. Tile styles (App World, Bento Grid, Inside the Post, Podcast Clip, Tutorial Split, Pink Frame, Sticky Diary, Ink Notebook): the tile is at least 85% of the frame height in 4:3/16:9 and at least 60% of the width in 9:16; crop the empty wall above her head inside the tile.

1. Always centred horizontally with equal space either side when nothing is on screen. When a graphic is on screen in 4:3 or 16:9 she sits in a clean column with equal margins left and right of the person block, never touching an edge.
2. Cards that carry the person (Tutorial Split, Pink Frame, Sticky Diary, Podcast Clip): the person is centred inside the card (equal left and right gap, head not cut, same gap above head on every shape).
3. Pop-ups, words and cards must NEVER collide with the head or face. The only exception is a word that is designed to sit BEHIND the person (Studio Pop, Magazine Cover); even then the face stays clear.
4. No split lines, bars or panels in the background unless the style is a split screen.

## D. Cutout (premium standard, check every cutout before showing)
1. Zoom to 200% on hair, ears, neck, shoulders and hands over the NEW background colour. There must be: no old wall colour in hair gaps, no halo, no jagged edge, no missing shoulder or neck, no lost lipstick or eye whites.
2. Check three backgrounds: white, black, and the style's own colour.
3. Check one frame with hands moving and one with a head turn.
4. If any check fails: fix first (higher cutout level, clear hair holes), show only after it passes. If it cannot pass, say so and offer: keep the real background with a gradient/blur overlay instead.

## E. Pop-ups and mock-ups (premium, never basic)
1. Premium means: real depth (soft layered shadow), consistent corner radii, real type hierarchy (small label, big value), a visible accent, tidy alignment, and motion that eases (spring in, no linear slides).
2. App and post mock-ups look like the real thing: a real X action row: reply, repost, like (a real heart), views (bar-chart icon) each with a count, then bookmark and share with no count; never an invented icon, real avatar circle, name, handle and verified tick, real timestamps format. Not generic grey boxes.
3. In 4:3 and 16:9 the empty side space is for pop-ups that illustrate what is being said at that moment (a comment card, a reply, a DM, a checklist, a step). Never a vanity number ("380 likes", "Trending") that nobody said. A pop-up never sits on top of the caption. Reserve the caption zone first, then place pop-ups above it.
4. Pop-up frequency: about one every 3 to 5 seconds, each landing on its own word, calm talking head in between.
5. Never decorate with lines through text (the red margin line of a notebook, a strike through a card). Titles never cross a ruled line, margin or fold.
6. Handwriting and curved text must be drawn from a real font on a smooth path, never jagged. If a curve cannot be smooth, use straight text.

## F. Colour
1. Each style has a palette in its House notes. Use ONLY that palette plus the person's own brand colour (if she chose it). No random colours. Check contrast of every text on every fill.
2. Gradients are smooth (no banding) and follow the style's reference (see House notes).

## G. Fonts (always installed, nothing to do)
All fonts the styles need are in `tools/fonts/` (Inter, Instrument Serif regular and italic, Playfair Display, Poppins, Montserrat, Bricolage Grotesque, Caveat, JetBrains Mono). They ship with the kit: nothing is installed on the user's computer, and nothing is downloaded. Load them from that folder with a `@font-face` (in Remotion, `staticFile`/`FontFace` with the file path; in Pillow, the `.ttf` path). Never use Arial, Georgia, Impact, Helvetica or default fonts. Never tell the user a font is "not on the system".

## H. Final self-check (do it on real frames, then show)
Run through ALL of these on the frames in all three shapes (9:16, 4:3, 16:9) and tick them silently. Fix, then re-check, before showing:
- [ ] Caption: 2 to 3 words, within 50% width, equal padding, readable contrast, at chest height, not on face/neck, above UI zone
- [ ] Caption box colour is the same in all three shapes (sample all three)
- [ ] No repeated words: caption gone when a pop-up says the same thing; no two pop-ups say the same thing
- [ ] Looks like the style's image in `previews/`
- [ ] Face tile shows head and a little neck only
- [ ] Person centred (equal left and right), no pop-up touching head
- [ ] Every pop-up matches the words at that second; no unrelated props
- [ ] Mock-ups look real; nothing basic; no line through text; no stray split lines
- [ ] Palette from House notes; every text passes contrast
- [ ] Cutout passes the 200% hair, neck and shoulder check on 3 backgrounds
- [ ] Fonts from `tools/fonts/` only
- [ ] Person height MEASURED: 9:16 natural, 4:3 and 16:9 at least 90%. Value written down for each shape (never say "natural size" without the number)
- [ ] No caption on the chin or mouth; highlighted word visible; titles are real phrases she says; no empty or stray boxes; empty grid cells at most 40%
- [ ] Unconfirmed words appear in captions only, never in a title, big word, card or thumbnail
- [ ] `tools/visual_qa.py` printed PASS on every still and every sampled render frame
- [ ] Style name shown on every still
Then say in one plain line what was checked. Never say "tested" for something that was only read.

## I. Hard visual QA (enforced by code: `tools/visual_qa.py`)
Keep all 36 styles and their signature elements (glows, pop-ups, spotlights, glass cards, big words, stickers, frames, tickers). Upgrade their execution; never strip them. Pop-ups are not captions: they stay, but never cover her face, head, mouth, chin or neck (layer them behind her with her cutout on top, beside her, or in open space).
- **V1 Contrast.** Captions at least 7:1 against what is actually behind them, cards, bubbles, labels, titles and pop-up text at least 4.5:1, measured from rendered pixels (see-through pills and text over her sweater fail even when the colours look fine). Caption text at least 3.5% of frame height, card text 2.2%, labels 1.8%. No weight under 500 for captions. If a palette cannot reach the ratio, darken or lighten the pill, add a solid backing or a 2-4 px shadow or stroke. Known failures to fix: Neon Night, Keyframe Serif, Glass Commands, Spotlight, Magazine Cover 9:16, Big Word and Cinematic 9:16, Word Pop, Brand Deal, Text Thread, Bento Grid, Doc Lessons, Glow Studio, Green Serif, Inside the Post, Podcast Clip, Projection, App World, Ink Notebook, Glass Widgets.
- **V2 Caption size.** 2 to 4 spoken words at a time; box hugs the words; 4:3 and 16:9 at most 50% of the width (aim 30-45%), 9:16 at most 80%. A Newsroom ticker is a style element; the spoken caption is separate and follows this rule. Copy Pink Spotlight's and Signature Pink's compact pill.
- **V3 Face and head are sacred.** Face found on every frame (YuNet). Exclusion zone = face box widened 25% each side, up 55% of the face height (hair), down 70% (chin and neck). Nothing in front of her inside it. The top of her hair is never cropped or covered (at least 2% of the frame height above it). No face found = fail.
- **V4 Creator scale floor (top priority).** 9:16: face height at least 12% of the frame height and at least 90% of her source face size; face centre 15-85% of the width; head top no lower than 55%. 4:3 and 16:9 cutout layouts: head top within the top 20% (she fills at least 80% of the height), face height at least 18%. Tile layouts: see C0.7. Never a corner thumbnail or postage stamp.
- **V5 No empty, stray or clipped boxes.** Every card, bubble, label and box holds real text filling at least 15% of the box. No random dots, dashes, circles, edge bars or tape unless the style card lists that decor by name. Everything inside a 4% safe margin. No invented numbers as facts.
- **V6 No dead space.** At most 40% empty 6x6 cells. Make her bigger first, then use the style's own elements.
- **V7 Polish.** Same styles, real depth: soft shadows (blur 12-40 px, 15-35% opacity), glows as layered radial light, soft volumetric beams (no hard triangles), a shadow cast from her real cutout outline, glass with real backdrop blur plus a 1 px inner highlight and enough opacity for V1, one type scale per style, consistent radii and an 8 px grid, brand fonts.
- **V8 Only confirmed words in graphics.** An unsure word (a tool name heard wrong) never goes in a title, pop-up, card or big word until the buyer confirms it.
- **V9 Storyboard = render.** Same positions within 2% of the frame height. Validate storyboard stills AND render frames every 0.5 s.
- **Layout file.** For every still and sampled frame the renderer writes `work/layout_<n>.json` (shape, person_mask path, creator_layout "cutout" or "tile", unconfirmed_words, allowed_decor, and each element's role, box, text, fg, bg, z "front" or "behind"). Run `python3 tools/visual_qa.py <frame> <layout.json> --source-face-ratio <r>`. Any FAIL = fix and re-run, up to 3 times; never show a failed frame.

## C1. Cutout remains (HARD RULE, added 14 Dec at her request: "no remains, it's a rule")
A cutout must leave NO trace of the old background: no see-through gap showing old wall (between a braid and her neck, under the chin, arm to body, between strands), no light or dark rim along hair, ears, neck and shoulders, no floating specks. `tools/holes.py` (`clean_cutout`) runs on every frame: removes specks, pulls the fringe in, makes wall-coloured fringe transparent, re-colours edge pixels from the solid inside of her, and turns holes into the new background. Every layout file carries `cutout_remains`; rubric U71 fails any video over the limits (holes 0.3% of her area, old-wall rim 6% of hair and skin edge pixels, 2 detached specks; measured on hair and skin edges only because her grey sweatshirt is wall-coloured. Before clean-up the same clip measured 13-14% rim, after 3-5%). Never ship a cutout style without a 200% to 300% look at neck, braid and shoulder edges on the NEW background, on a dark AND a light version.
**Scattered or flyaway hair:** it is harder to cut cleanly and takes longer. Tell the buyer BEFORE rendering (see SKILL.md).

## C2. Word Pop colour fill
The colour that pops behind her in Word Pop fills the WHOLE frame (never half the frame, never a split background).
