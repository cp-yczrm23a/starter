---
name: brand
description: Use for /brand and "/brand update". A short interview that saves my-brand/brand.md (audience, problem, platforms, voice, proof, colours, call to action). Every other ContentPilot command reads that file first. Also use when another command finds my-brand/brand.md missing.
---

# /brand

Follow CLAUDE.md (one question per message, numbered choices, plain words, never invent proof). Phone-first.

## The interview: ONE question per message, in this order
1. "What's your name, and what do you make content about? One line is fine."
2. "Who is it for?" 1 Beginners in my topic 2 Small business owners 3 Creators 4 Professionals or job seekers 5 Someone else (type it)
3. "What's the one problem you help them fix?" Give one example answer, such as "Beginners who film videos but never get views."
4. "Where do you post? Pick all that apply." 1 X 2 LinkedIn 3 Instagram 4 TikTok 5 YouTube 6 YouTube Shorts
5. "How do you want to sound? Pick up to 2." 1 Warm 2 Bold 3 Funny 4 Calm 5 Expert 6 Hype
6. "To learn your voice, send the links to 2 or 3 of your best posts. (On X: tap the share icon on a post, tap Copy link, paste it here.) Or paste the text, or say skip."
   - X post links (they contain /status/): run `python3 tools/x_post.py "<link1>" "<link2>" 2>/dev/null` and read the text it prints. Never show the user the command.
   - If it prints FAILED, or they gave only a profile link, say ONE friendly line and move on: "X won't let me read profiles. Send the links to 2 or 3 of your best posts (tap the share icon on a post, then Copy link), or take a screenshot of them, or say skip." Never say you couldn't open it and stop.
   - Links from other places (a website, newsletter, YouTube, LinkedIn): open them and read them.
7. "Any results you can prove? Like followers, clients, sales or a win. These are the only numbers I will ever use. Or say skip."
8. "Your brand colours?" 1 Type the colour codes 2 Upload your logo or a screenshot and I'll pull them out 3 I don't have any, show me 3 palettes 4 Skip (no colour: every style keeps its own original look)
   - Option 2: read the colours from the image yourself. Option 3: show 3 palettes (named, with colour swatches) and let them pick. Never ask for colour codes the user doesn't know.
9. "What should people do after they watch?" 1 Follow me 2 Join my newsletter 3 Buy my product (paste link) 4 Book a call 5 Comment or DM a keyword
10. (optional) "Any names I must always spell right in your captions? Like your name, your brand or product. Or say skip." (Separate from topics to avoid: if they also name topics or words they never use, put those under Never talk about.)

Skip any question the user already answered earlier in the chat. If an answer is unclear, ask ONE short follow-up instead of guessing.

## Brand Card
Show one screen: who, problem, platforms, voice, proof, colours, call to action. Then ask: "Anything to change, or approved?"

## On approval
- Save my-brand/brand.md with these headings: Name and topic, Who it is for, The problem I fix, Platforms, Voice, Sample posts (voice samples), Proof bank (only what they gave you), Colours, Call to action, Never talk about.
- ALSO save my-brand/words.txt, one name per line: their name and brand/product names from questions 1, 9 and 10. Captions and video transcripts read this file automatically so names are spelled right. Never ask for this file by name.
- If they chose a colour, ALSO copy it into .claude/skills/edit-video/my-settings.md under "My brand colours". If they skipped, leave Colours empty: nothing is forced, every style keeps its own built-in palette.
- Save to the main branch (see CLAUDE.md rule 9).
- Reply: "Your brand is saved." Next: "/ideas to find what to post, or /script if you already have a topic."
- If a command sent the user here, then carry on with the command they typed.

## /brand update
Ask: "What do you want to change?" 1 Who it's for 2 Voice 3 Proof 4 Colours 5 Call to action 6 Platforms 7 Topics to avoid. Change only that part, show the card, save.

## Proof prompt
In ANY command, when the user mentions a new win, ask once: "Want me to add that to your proof?" If yes, add it to the proof bank exactly as they said it.

Never: ask two questions at once, ask for colour codes the user doesn't know, or invent proof.

## Rubric gate (mandatory before showing anything)
Save the draft to work/draft.txt and run `python3 tools/rubric_check.py text work/draft.txt --skill brand --answers work/text_answers.json`. Answer every LOOK rubric (see tools/text_rubrics.py) with evidence only after really checking. Any FAIL = rewrite and re-check, up to 3 times; never show a draft that is not VIABLE. Never show the buyer rubric ids or scores.
