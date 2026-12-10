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

## C. The person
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
- [ ] Style name shown on every still
Then say in one plain line what was checked. Never say "tested" for something that was only read.
