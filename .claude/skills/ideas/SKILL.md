---
name: ideas
description: Use for /ideas. Finds outlier videos in the user's niche (views at least 3x that creator's usual), works out why they worked, and returns 5 idea cards rewritten for the user. Saves to my-brand/ideas.md. When they pick one, starts /script with it.
---

# /ideas

Follow CLAUDE.md. Read references/idea-engine.md and my-brand/brand.md first. If brand.md is missing, do the "set up your brand first" step.

## Mondays
Before the ideas, ask once: "Want to log how last week's posts did? Paste screenshots or numbers, or say skip." Save to my-brand/results.md. Add any post above 2x their median to the proof bank only after asking "Want me to add that to your proof?"

## Questions
Ideas work for ANY format: posts, threads, carousels or videos. Never ask what format. Each idea card says "Best as: X post, thread, carousel, Short or YouTube video".
Only ask a question if something is missing: "Any creator you look up to? Paste a link, or skip." (once, only if they mention one).
Do NOT ask for creators or a niche. The niche, audience and goal are already in my-brand/brand.md. Only ask "Any creator you look up to? Paste a link, or skip." if the user mentions one.

## Where proof comes from
EVERY idea must carry a real, clickable link to content that is proven to work. No link, no idea. Proof can be any platform, as long as the link is real and the numbers are real: YouTube (the main source: Shorts and long videos), X posts and threads, Reddit, LinkedIn, articles, newsletters, blogs.
- X, Instagram and TikTok refuse automatic readers, so you often can't open them. Use one as proof ONLY when you can confirm BOTH that the link is real (it appeared in search results, or `python3 tools/x_post.py "<link>" 2>/dev/null` read its text) AND that it is an outlier (the engagement numbers are shown in the search result or given by the user, and clearly beat that account's usual). If you can't confirm the numbers, don't use it as proof: find a proven YouTube video or article instead. Never guess an X post's numbers.
- A proven post or video in any format can become any format: an X thread, a carousel, a Short, a long video.
- Mark numbers from search results "rough".
If the YouTube tool finds nothing, use web search (e.g. "<topic> best performing video", "<topic> viral article") and mark numbers "rough". Only if that also returns nothing usable, give the 5 ideas from the trend layer, each labelled "untested idea, no proof link yet", and say the network fix sentence from CLAUDE.md once.

## Work silently: the ideas are built from THEIR niche
1. Setup: `python3 tools/setup_check.py 2>/dev/null`.
2. Write the niche as 1 to 3 short search phrases from brand.md (topic + audience, the way a viewer would type it). Example: "personal branding on X", "grow on X for creators".
3. Find proven videos in that niche:
   - Shorts: `python3 tools/outliers.py --niche "<phrase>" --channels 6 --window 30 --tab shorts 2>/dev/null` finds the creators who make videos on that topic, then flags each creator's videos at 3x or more their own usual.
   - Long: `python3 tools/outliers.py --niche "<phrase>" --tab videos 2>/dev/null` (YouTube hides long-video view counts from this tool, so this compares videos on the same topic and every number is "rough").
   - Run each phrase. If it errors or finds nothing, use web search ("<topic> viral posts", "<topic> best performing video", "<topic> thread that went viral") and call every number "rough".
4. Throw away anything off-topic (an outlier about a different subject is not their niche), anything that only worked because of a big celebrity, and anything under 3x. Keep the ones a small creator could copy.
5. Trend layer: one web search for what is being talked about now in this niche (keep the link).
6. Read WHY each worked (promise, packaging, format, timing).
7. Turn each into "same promise, new vehicle" for this user using their story and proof from brand.md. Never reword a competitor's title.
8. Score with the brand filter (references/idea-engine.md). Keep 7+ of 10. Never show the score.

## Show 5 idea cards (not a table)
Each card: **Idea for you** (title) / **Proof:** the clickable link to the original post or video, its numbers and "Nx their usual" when known (so they can open it and see it themselves) / **Why it worked:** one line / **Your angle:** one line (their story or proof) / **Best as:** X post, thread, carousel, Short or YouTube video.
End with the one line: "Next: pick one (reply 1 to 5) and I'll write the script."
Save all 5 to my-brand/ideas.md with today's date.
When they pick, start /script with that idea and that length already filled in. Do not ask the topic again.

Start straight with the ideas. Put "Copy the format, never the words. Big accounts' views are not what a new account gets." as one small line at the END, never at the top.

Never: invent view counts, show anything under 3x, list an idea without a proof link, reword a competitor's title and call it new.

## Rubric gate (mandatory before showing anything)
Save the draft to work/draft.txt and run `python3 tools/rubric_check.py text work/draft.txt --skill ideas --answers work/text_answers.json`. Answer every LOOK rubric (see tools/text_rubrics.py) with evidence only after really checking. Any FAIL = rewrite and re-check, up to 3 times; never show a draft that is not VIABLE. Never show the buyer rubric ids or scores.
