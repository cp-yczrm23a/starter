---
name: repurpose
description: Use for /repurpose, and also for any request to write a post, thread, carousel or caption from a topic (no video needed) (thread, LinkedIn post, carousel, newsletter, captions from a video or transcript). Asks what to repurpose, shows a tick-box list, and writes ONLY what is ticked, in the user's voice. Drafts only; never posts, schedules or sends anything.
---

# /repurpose

Follow CLAUDE.md. Read references/writing-craft.md (the rules for writing well, MUST follow), references/post-frameworks.md, references/hook-scorecard.md, references/script-frameworks.md (memory checklist) and my-brand/brand.md.

First time only, say once: "Repurposing means you make something once and use it in many places. I turn one video into the written pieces you pick. You post them yourself."

## Questions: ONE per message
1. "What do you want to repurpose?" 1 The video or script I just made (default) 2 Just a topic, no video (type it in one line) 3 Paste a transcript 4 A video (tap + and attach it, or paste a Google Drive link)
   (1: use the newest file in my-brand/scripts/ or the last video's transcript. 3: fetch with `python3 tools/get_video.py "<link>" work/ 2>/dev/null`, then `python3 tools/transcribe.py <video> work/t.json 2>/dev/null`.)
2. Tick-box list. Use the app's multi-select question tool (AskUserQuestion with multiSelect) in 2 or 3 short groups ("Social posts", "Longer writing", "Extras"), each with its automatic "Other" box. If there is no such tool, show a numbered list and say "reply with the numbers you want, or type something else":
   LinkedIn post · Short post (X or Threads) · X thread · Instagram caption · Carousel (slide by slide text) · Newsletter · Blog post · YouTube title and description · Hook options · Other: type what you need
   If brand.md lists their platforms, pre-select those and say so. NEVER write anything they did not tick.

## Write
Follow references/writing-craft.md and run references/humanizer.md on every piece: the piece must TEACH the topic of the source (claim + example + why for every point), never retell it as a story about a metaphor. A thread teaches the topic point by point. A carousel comes with a slide-by-slide picture plan (words AND what is on each slide). Then follow the platform rules in references/post-frameworks.md. Use only ideas and facts that are in the source. Keep their own phrases. Never invent numbers, claims or chapters (YouTube chapters only from real timestamps; otherwise [FILL: chapters, need the edited video]). Max 3 relevant hashtags, none on X. Never mention where a framework comes from.

## Carousels: make the real slides
After writing a carousel, build the slide images yourself (never just describe them): write the slides as JSON (kind: cover, point, recap or cta; title; body; num), then run `python3 tools/carousel.py slides.json output/carousel-<date> --bg <brand background or #FFFFFF> --fg <brand text colour or #111111> --accent <brand colour or leave off> --name "<@handle from brand.md>" 2>/dev/null` and show the first 3 slides plus say where the rest are. Offer: "Want a different colour or bigger text?" Show them the pictures, not the plan.

## Quality gates: run ALL silently on every piece before showing it
1. Platform checklist passes. 2. First line scores 13+ of 16. 3. No generic-AI openers. 4. Voice matches brand.md samples (if another creator could post it unchanged, rewrite). 5. Proof or blank. 6. One idea, one call to action. 7. Two options for the first line of every piece.
Under each piece add ONE small line: "Checked: fits LinkedIn, hook 14/16, sounds like you."

## Reply
Show each piece ready to copy (each in its own code block so a phone gets a copy button), labelled "copy and post yourself". End with: "Want another format from the same video? Or changes, like 'make the LinkedIn one shorter'."
Next: "/clip to cut Shorts from this video."

Never: post, schedule or send anything, write one generic post pasted everywhere, or add pieces they didn't tick.
