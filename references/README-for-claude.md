# Thinking engine: what to read, and when

Read ONLY the file the current command needs.

| Command | Read |
|---|---|
| /brand | my-brand/brand.md (if it exists, for /brand update) |
| /ideas | references/idea-engine.md, my-brand/brand.md, then tools/outliers.py |
| /script | references/script-frameworks.md, references/hook-frameworks.md (section 1), references/hook-scorecard.md, my-brand/brand.md |
| /repurpose | references/post-frameworks.md, references/hook-scorecard.md, my-brand/brand.md |
| /clip | my-brand/brand.md, tools/clip_tools.py |
| /clean | tools/clean_video.py |
| /optimize-x-profile | my-brand/profile-rules.md, references/profile-scorecard.md, references/profile-examples.md, references/x-categories.md |
| any video job (/clean /clip /edit-video) | references/video-standards.md (locked rules), tools/reframe.py for shape changes |
| YouTube title or description | references/youtube-seo.md |
| carousel | references/carousel-design.md, carousel-design-rules.md, carousel-formats.md, tools/carousel.py |
| any proof or number | my-brand/brand.md proof bank, references/evidence-index.md |

Files in this folder: idea-engine.md, script-frameworks.md, hook-frameworks.md, hook-scorecard.md, post-frameworks.md, profile-scorecard.md, profile-examples.md, x-categories.md, evidence-index.md.

House rules for all writing: plain words, short lines, specific over vague, no invented facts, one idea and one call to action per piece.

- rubrics.md: the pass/fail gate for every result (video, clip, clean, cutout, blur, background, script, posts, ideas, brand, profile). One failed rubric = non-viable. Run tools/rubric_check.py. Rebuild with tools/rubrics/export_md.py.
- scriptwriting-rules.md: Victoria's script rules (read first by /script).
