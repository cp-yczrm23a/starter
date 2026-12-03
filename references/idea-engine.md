# Idea engine: find what already works, then make it yours

## Outliers
An outlier is a video with views at least 3x that creator's usual (their median over their last 20 to 30 videos). Always state the window ("last 30 videos"). Under 3x = not an idea. Under 14 days old = say "still climbing". No median available = say "rough".
Tool: `python3 tools/outliers.py --niche "<topic>" --tab shorts|videos` finds the creators in the user's niche and scans them (or pass channel links). Shorts get real per-creator numbers. YouTube hides long-video view counts from this tool, so long-video numbers are "rough". If the tool can't run, use web search and call every number "rough".
Ideas must come from the user's own niche (brand.md), with a link to each proof video so the user can open it and see it.
Short ideas look at Shorts/Reels/TikTok. Long ideas look at YouTube long videos.

## Trend layer
One web search: what is being talked about right now in this niche (tools, news, changes). Keep the link. A trend can raise an idea's rank; it never replaces proof.

## Read WHY it worked (one line each)
Check four things: the promise (what the viewer gets), the packaging (title, first frame, first 3 seconds), the format (screen recording, story, list), the timing (a trend, a season, a launch).

## Same promise, new vehicle
Keep the PROMISE that worked. Change the VEHICLE: a different example, a different format, the user's own story or proof from brand.md. Never reword a competitor's title and call it new.

## Brand filter: score each idea out of 10, keep 7 or more
+2 fits the audience in brand.md · +2 solves their one problem · +2 the user can prove or show it (proof bank) · +1 fits their voice · +1 can be filmed in a day · +1 fits their platforms · +1 has a clear call to action from brand.md.
Never show the score.

## Idea card (show 5, as cards not a table)
- **Idea for you:** (a title)
- **Proof:** link, views, "Nx their usual" (+ "still climbing" or "rough")
- **Why it worked:** one line
- **Your angle:** one line using their story or proof
- **Best as:** Short or Long
Save all 5 to my-brand/ideas.md with today's date.

## Mondays
Ask once: "Want to log how last week's posts did? Paste screenshots or numbers, or say skip." Save to my-brand/results.md. Anything above 2x their median gets added to the proof bank in brand.md (ask first).
