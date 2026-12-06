# Carousels (read for any carousel)

The slide maker is `tools/carousel.py` (engine in `tools/carousel_engine/`). The design rules it enforces are in `references/carousel-design-rules.md` and the slide-by-slide formats are in `references/carousel-formats.md`. Read BOTH before writing. They come from a tested open-source carousel skill and from what breakdowns of viral carousels show: a cover that names a result or a tension (not a topic), a slide 2 that works as a second cover, one idea per slide, a recap slide, and one ask at the end.

## Steps
1. **Pick the format** from carousel-formats.md that fits the topic and the goal (saves: step-by-step, framework, listicle; sends: myth vs fact, relatable list; trust: case study, only with the user's real results). Never invent results, numbers or stories; real proof only (brand.md proof bank, or [FILL]).
2. **Write 10 covers**, pick the strongest (8 words or fewer, a result or a tension, specific). Slide 2 must make sense on its own.
3. **Write the spec** (`spec.json`, schema in carousel-design-rules.md): theme + slides (cover, step, myth, stat, list, text, tweet, photo, screenshot, beforeafter, cta). Mark the one to three key words per slide with `*word*`. Every slide gets an `alt` line.
4. **Ask for a picture BEFORE the look sheet** (one question): "Do you have a picture of yourself for the carousel? Best is a clear one, head and shoulders, good light, looking at the camera. Attach it with +, or say no." With a photo the sheet shows 8 looks, without it 5. Photo looks: 6 Star (you cut out on your brand colour, headline behind you: the viral creator cover), 7 Portrait (your photo on top, headline on a card), 8 Full photo (your photo fills the cover). The tool places the photo itself: it finds the face, leaves head room, keeps every word off the face, and the photo becomes the small avatar on every slide. If it says PHOTO FAIL or LINT FAIL about the photo (too small, face not found, headline would touch the face), tell the user in one plain line and ask for a better photo, or offer looks 1 to 5. Never place a photo by hand.
5. **Show the look sheet:** `python3 tools/carousel.py spec.json output/carousel-<date> --sheet --accent <brand colour> --name "<name>" --handle "<@handle>" [--photo <photo>] [--avatar <logo>]` and send `looks.jpg`. Ask ONE question: "Which look? 1 Paper 2 Night 3 Bold 4 Notes 5 Cards (6 Star 7 Portrait 8 Full photo if they gave a photo)". It shows THEIR carousel in all five.
6. **Logo (only if no photo):** "Want your logo on it? Attach it with + or say no." It becomes the small avatar. A letter disc looks unfinished, so ask once.
7. **Render:** `python3 tools/carousel.py spec.json output/carousel-<date> --look N ...`. It prints `LINT OK` or `LINT FAIL` with the problem (text under the size floor, too many words, text over a face, a number with no source, missing alt text). On LINT FAIL YOU fix the slide (split it or shorten it, never shrink the type) and run again. Never show slides while it says LINT FAIL.
8. **Look yourself** at the contact sheet and the cover as the profile grid shows it (`cover-grid.png`): does the cover stop you? Does slide 2 work alone? Is every slide one idea? Then show the pictures (send the files). Offer one change round.

## The small label above the headline (kicker)
Optional. Use it only when it adds something real the headline does not say: a count ("5 STEPS"), a who ("FOR NEW CREATORS"), a tag ("MYTH"). Never a generic word like CONTENT, POST or TIPS. If you have nothing real, leave it empty and nothing is shown.

## Rules that never bend
- The user's brand colour is the accent. No brand colour: use the look's own accent, no question.
- Text is never shrunk below the floor: split the slide instead.
- Never show a carousel as a plan or description. Always the real pictures.
- Never post it. Drafts only.

## What strong carousels do with the words (seen on carousels that performed)
- Short lines: about 3 points per slide at most, each a dozen words or fewer. Cut every filler and transition word.
- Retention loops: leave a slide deliberately unfinished so the next swipe closes it (the answer sits one or two slides later).
- Speak to the feeling the reader secretly has ("it's 11pm and you still have nothing to post"), not to the topic.
- Contrast slides (before vs after, time vs cost, myth vs fact) are the easiest to grasp at a glance.
- Write like a person talking to one friend, not a textbook chopped into slides.
- Photo-led covers (the creator's own face, one big headline, one accent) outperform pure text covers in this niche.

## How the photo looks stay good for ANY user (the checks that run before anything is shown)
1. **Photo check:** size (800 px or more on the short side), a face or head found, only one person (Star needs a solo photo), not too close (face under 62% of the card).
2. **Background:** the tool measures how busy the photo's background is. If you did not choose, a busy one is blurred and toned down automatically and you are told in one line. Always offer the choice when the photo is busy: `--bg original` / `--bg blur` / `--bg colour` (you cut out onto the brand colour). Look 6 Star always uses the colour background and needs a clean cutout.
3. **Cutout gate:** the person is cut out with the strictest edge setting, edge colours are replaced with the person's own colours (no old-wall fringe), tiny specks and holes are removed, eyes/teeth/nails inside the person are protected. Then it measures leftover wall, ragged edge and extra people. If it fails, the cover is NOT made: tell the user plainly and offer look 7 or 8 (or `--bg blur`), or a better photo.
4. **Text placement:** the headline is fitted to the space (never shrunk below the floor), sits above the head (Star), below the chin (Full) or on its own card (Portrait). If it would touch the face the tool refuses; shorten the headline or use another look.
5. **Then YOU look:** open the cover at full size and zoom on the hair and shoulders. Stains, halos, holes, a cut-off hand or a letter hidden behind the head = fix or switch look before showing. The tool also deletes any cover that failed its checks, so a bad one can never be shown by accident.
6. Rhythm: the inner slides alternate dark/paper with brand-colour slides so the swipe never feels flat.
