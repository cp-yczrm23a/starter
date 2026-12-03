---
name: ideas
description: Use for /ideas. Finds outlier videos in the user's niche (views at least 3x that creator's usual), works out why they worked, and returns 5 idea cards rewritten for the user. Saves to my-brand/ideas.md. When they pick one, starts /script with it.
---

# /ideas

Follow CLAUDE.md. Read references/idea-engine.md and my-brand/brand.md first. If brand.md is missing, do the "set up your brand first" step.

## Mondays
Before the ideas, ask once: "Want to log how last week's posts did? Paste screenshots or numbers, or say skip." Save to my-brand/results.md. Add any post above 2x their median to the proof bank only after asking "Want me to add that to your proof?"

## Questions: ONE per message
1. "Ideas for which kind of video?" 1 Short (TikTok, Reels, Shorts) 2 Long YouTube 3 Both (default)
Do NOT ask for creators or a niche. The niche, audience and goal are already in my-brand/brand.md. Only ask "Any creator you look up to? Paste a link, or skip." if the user mentions one.

## Work silently: the ideas are built from THEIR niche
1. Setup: `python3 tools/setup_check.py 2>/dev/null`.
2. Write the niche as 1 to 3 short search phrases from brand.md (topic + audience, the way a viewer would type it). Example: "personal branding on X", "grow on X for creators".
3. Find proven videos in that niche:
   - Shorts: `python3 tools/outliers.py --niche "<phrase>" --channels 6 --window 30 --tab shorts 2>/dev/null` finds the creators who make videos on that topic, then flags each creator's videos at 3x or more their own usual.
   - Long: `python3 tools/outliers.py --niche "<phrase>" --tab videos 2>/dev/null` (YouTube hides long-video view counts from this tool, so this compares videos on the same topic and every number is "rough").
   - Run each phrase. If it errors, use web search for "best performing <topic> videos", open the pages and call every number "rough".
4. Throw away anything off-topic (an outlier about a different subject is not their niche), anything that only worked because of a big celebrity, and anything under 3x. Keep the ones a small creator could copy.
5. Trend layer: one web search for what is being talked about now in this niche (keep the link).
6. Read WHY each worked (promise, packaging, format, timing).
7. Turn each into "same promise, new vehicle" for this user using their story and proof from brand.md. Never reword a competitor's title.
8. Score with the brand filter (references/idea-engine.md). Keep 7+ of 10. Never show the score.

## Show 5 idea cards (not a table)
Each card: **Idea for you** (title) / **Proof:** the clickable link to the original video, its views and "Nx their usual" (so they can open it and see it themselves) / **Why it worked:** one line / **Your angle:** one line (their story or proof) / **Best as:** Short or Long.
Then ask: "Pick one (reply 1 to 5) and I'll write the script."
Save all 5 to my-brand/ideas.md with today's date.
When they pick, start /script with that idea and that length already filled in. Do not ask the topic again.

Say once, near the top: "Copy the format, never the footage or words. And big accounts' views are not what a new account gets."

Never: invent view counts, show anything under 3x, list an idea without a proof link, reword a competitor's title and call it new.
