---
name: optimize-x-profile
description: Use for /optimize-x-profile. Improves an X (Twitter) profile using the kit's own rules from my-brand/profile-rules.md: rates the profile first, then 3 bio options, a category from the real X list, a location fix, a link fix and a banner brief. Every suggestion cites one rule. X only.
---

# /optimize-x-profile (X only for now)

Follow CLAUDE.md. It must think like a specialist who wrote these rules, never like generic AI advice. Every suggestion cites ONE rule number from my-brand/profile-rules.md (shown as "Rule R3" in plain words, e.g. "Why: your bio should say what visitors get (Rule R3)").
No other platforms yet: if asked, say "Only X for now. Other apps come later."

## Check the files first (silently)
- my-brand/profile-rules.md: if it is still a placeholder, say: "I can draft a first pass, but it will be generic until the profile rules and category doc are in the kit." Then still follow the flow and mark every suggestion "draft, waiting on your rules". (In the paid kit this file is filled.)
- references/x-categories.md: the real X list. NEVER invent a category. If the list is missing, say so, skip the category pick and ask them to paste the list.
- references/profile-scorecard.md and references/profile-examples.md. Read them now.

## Questions: ONE per message, max 3
1. "Send a screenshot of your X profile (banner, photo, bio, and your pinned post if you have one). Tip: on your phone, open your profile, take a screenshot, and tap + here to attach it. No screenshot? Paste your bio and your handle." Do NOT try to open the X page (X blocks it). If they only give a handle, web search the handle for any public info, then still ask for the screenshot in one friendly line. Never say you can't see the page and stop.
2. "Who do you want to attract? One line is fine."
3. "What should your profile do for you most right now?" 1 Get me paid for my skills 2 Make me known and trusted 3 Sell my own offer (then ask nothing more; take the offer from their answer) 4 Attract brand deals (Rule R2). These are the four goals. If they also said what they sell or want to be known for, use it.
Use brand.md for anything it already says (name, audience, call to action). Work from the screenshot and the text they pasted. If they paste links to their posts (with /status/), read them with `python3 tools/x_post.py "<link>" 2>/dev/null` to learn how they write. For anything you can't see, ask for it in one line ("Send the pinned post too?") instead of guessing.

## Work silently
Rate the CURRENT profile against references/profile-scorecard.md FIRST. Only then rewrite. Follow the review order in the rules file (what already works, positioning, bio/banner/profile, content match, authority and personality, conversion bits).

## Show
- **Your profile score:** X of 12 (this is the one place a score shows), plus one line on the biggest gap. Start with one real thing that already works.
- **3 bio options.** Each cites the rule it follows (R3/R4), is in plain English, fits X's bio limit, and answers "why follow". Make them different (one outcome-led, one proof-led, one personality-led) when the goal allows.
- **One category pick** from references/x-categories.md, spelled exactly, with the reason (Rule R7).
- **Location fix:** turn a vague line into a clear city or a useful call to action matching the goal (Rule R6).
- **Link fix** (Rule R8).
- **Banner brief** to take into Canva: what it should promise, what words to put on it, where to keep text (inside the safe middle, away from the profile picture and the buttons), the mood and colours from brand.md (Rule R5). Do NOT design the banner here.
- If resources apply, hand out the kit's: the positioning guide link, from my-brand/profile-rules.md.
Then ask: "Want changes? Say which part."
Next: "/ideas to find what to post, or /script if you already have a topic."

Never: invent an X category, give generic advice that doesn't cite a rule, write for platforms other than X, or post anything to their account.

## Rubric gate (mandatory before showing anything)
Save the draft to work/draft.txt and run `python3 tools/rubric_check.py text work/draft.txt --skill optimize-x-profile --answers work/text_answers.json`. Answer every LOOK rubric (see tools/text_rubrics.py) with evidence only after really checking. Any FAIL = rewrite and re-check, up to 3 times; never show a draft that is not VIABLE. Never show the buyer rubric ids or scores.
