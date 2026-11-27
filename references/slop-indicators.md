# AI design slop — negative reference

Purpose: paste into design and coding tools as avoid-these rules. Do not ship UI that matches these signals. IDs are stable (SLOP-01…SLOP-35).

---

## Typography

### SLOP-01 — Tags / pills
Avoid: Do not wrap labels, categories, statuses, or attributes in pill or chip components.
Detect: `rounded-full` or `border-radius: 9999px` on short text; stacks of `span`/`button` chips with `border` + tight padding (`px-1`–`px-3`, `py-px`–`py-1.5`); badge classes (`.badge`, `.chip`, `.tag`, `.pill`, `.lbl`); `text-transform: uppercase` on chip text.
Do instead: Put attributes in plain sentence-case text. Use at most one badge style, and only when the value is operational (e.g. a status).

### SLOP-03 — Excessive italics
Avoid: Do not italicize body copy, blurbs, or pull-quotes as decoration.
Detect: `font-style: italic`, `class` containing `italic`, or `<em>`/`<i>` on paragraphs, cards, or multi-sentence blocks. Several italic passages on one page is a fail.
Do instead: Use regular weight for body text. Reserve italics for a short genuine quotation or a title of a work.

### SLOP-04 — One italic word in the headline
Avoid: Do not italicize a single word or phrase inside a heading for emphasis.
Detect: `<h1>`–`<h6>` containing `<em>`, `<i>`, or a child with `font-style: italic` / class `italic`.
Do instead: Set the whole heading in one style. Emphasize with weight or by rewriting the line.

### SLOP-05 — Instrument Serif
Avoid: Do not use Instrument Serif, or a lookalike display serif, as the hero or heading face.
Detect: `font-family` containing `Instrument Serif` or `Instrument Sans`; Google Fonts or `@font-face` loading those families.
Do instead: Pick one body face and one heading face that fit the brand. Do not default to the current AI-trend serif.

### SLOP-06 — Negative letter-spacing
Avoid: Do not tighten tracking on headings or big numerals.
Detect: `letter-spacing` < 0 (`-0.025em`, `-0.05em`, `-1px`); Tailwind `tracking-tight` / `tracking-tighter` when those tokens map to negative values (confirm computed CSS; some themes override them to positive).
Do instead: Use `letter-spacing: 0` or a slight positive tracking on caps. Never tighten display type.

### SLOP-19 — Excessive mono fonts
Avoid: Do not set UI copy, headings, or labels in a monospace font.
Detect: `font-family` with `ui-monospace`, `SFMono`, `Menlo`, `Consolas`, `Courier`, `monospace`; utility `font-mono` on anything other than a code sample.
Do instead: Use a proportional sans or serif for interface text. Limit mono to actual code or tabular identifiers.

### SLOP-20 — ALL CAPS subtitles
Avoid: Do not set subtitles, section labels, or supporting lines in all caps.
Detect: `text-transform: uppercase` on `h2`–`h6`, `.subtitle`, eyebrows, or captions; or the source text itself written in capitals. Wide tracking (`letter-spacing: 0.1em`–`0.2em`, `tracking-widest`) plus uppercase is a strong signal.
Do instead: Use sentence case. If a tiny badge must be caps, keep it under a few characters and do not use caps for subtitles.

### SLOP-22 — Periods in titles
Avoid: Do not end headings or display titles with a period.
Detect: `<h1>`–`<h6>`, `title`, or a heading-styled tagline whose trimmed text ends in `.` (ignore `?` and `!`).
Do instead: Write titles as labels, not sentences. If a supporting line needs a period, it is not a title — set it as body text.

---

## Layout & containers

### SLOP-02 — Pills above the headline
Avoid: Do not place a pill, chip, or badge immediately above the page or section headline.
Detect: A `rounded-full` / chip / badge element as the first child above an `h1`/`h2` in a hero or section header (often `inline-flex` + `border` + small type).
Do instead: Start with the heading. If the action or label is needed, put it in the intro paragraph or in the primary button row.

### SLOP-07 — Over-the-top detailed UI
Avoid: Do not decorate the page with miniature fake interfaces (device frames, mock toolbars, nested cards, chips, and status dots).
Detect: Hero or marketing sections containing mock device frames, nested `.card` clusters, fake dropdowns, simulated toolbars, or many interactive-looking controls that are not the actual product UI.
Do instead: Show one real screenshot, or one simple product surface. Leave detail for the working app.

### SLOP-08 — Overusing dividers
Avoid: Do not separate every block, step, or list item with a rule.
Detect: Repeated `<hr>`; utility dividers (`h-px`, `divide-y`, `border-t`, `border-b`, `border-t-2`) on each item in a list or step row; decorative vertical rules between short sections.
Do instead: Separate with spacing. Use a single rule only when two major regions would otherwise collide.

### SLOP-10 — Containers with borders / everything in a card
Avoid: Do not put every section, feature, or paragraph inside a bordered or shadowed card.
Detect: High counts of `border` + `border-radius` + `box-shadow` / `shadow-*` wrappers (`rounded-2xl`/`rounded-3xl` + `border` + `shadow-sm`/`shadow-xl`); almost every content block a card.
Do instead: Let the page background carry the content. Card only clickable or truly distinct items, and prefer spacing over a stroke.

### SLOP-11 — Overly detailed diagrams
Avoid: Do not ship ornate, illustration-like diagrams that explain what a short sentence would.
Detect: Decorative SVG flowcharts, exploded schemas, or multi-color process graphics with many nodes, icons, and connectors in a marketing section (ignore a genuine data or architecture diagram the reader must use).
Do instead: Use a short sentence, a simple numbered list, or a plain diagram with a few unlabeled shapes.

### SLOP-13 — Code breadcrumbs
Avoid: Do not style navigation crumbs as a code path (`src / components / Hero`).
Detect: Visible breadcrumb or kicker text joined by `/`, `>`, or `›` that mimics a file path, or a mono-font crumb trail under the header.
Do instead: If you need breadcrumbs, use ordinary page titles separated by a simple chevron. Do not fake a repository path. JSON-LD `BreadcrumbList` with no visible trail is fine.

### SLOP-14 — Section numbering
Avoid: Do not number marketing sections or process steps as `01`, `02`, `03` for decoration.
Detect: Leading zero numerals (`01`, `02`) beside headings; `::before` counters used as display typography; large tabular-nums spans before each step title.
Do instead: Use an `<ol>` if order matters, without styled leading zeros. If order does not matter, do not number.

### SLOP-15 — Overused eyebrows
Avoid: Do not put a small uppercase label above every heading.
Detect: A short `uppercase` / wide-tracking (`tracking-[0.2em]`, `letter-spacing: 0.2em`) `<p>` or `<span>` immediately before an `h1`/`h2`; repeated “eyebrow” / “kicker” / “overline” classes.
Do instead: Let the heading stand alone. Add a kicker only when it carries information the heading does not.

### SLOP-18 — Squircles
Avoid: Do not use squircles or superellipse corners as a default shape.
Detect: `corner-shape: squircle` / `superellipse`; very large `border-radius` on rectangles that are not pills or avatars (e.g. `1.5rem`–`2rem` on every card). Soft rounded rectangles alone are not a fail; the iOS-squircle treatment is.
Do instead: Use a modest, consistent radius (a few pixels to `0.5rem`) or sharp corners. Reserve full rounding for pills and avatars.

### SLOP-31 — Three icon cards in a row
Avoid: Do not build a feature row of three (or four) icon-or-illustration cards.
Detect: A 3- or 4-column grid of equal cards, each with an icon or emoji, a short heading, and a sentence (`grid-cols-3`, `lg:grid-cols-3` / `grid-cols-4` of icon+title+text cards).
Do instead: Write the features as a list, or lead with one feature and a real image. Do not default to the three-up icon grid.

---

## Color & effects

### SLOP-09 — Lots of color shades and opacities
Avoid: Do not build the palette from many tints, shades, and alpha variants of the same hues.
Detect: Long lists of color tokens; many `color / opacity` utilities (`bg-black/5`, `/10`, `/40`, `/60`, `border-white/15`–`/80`); multiple near-identical greens, creams, or greys on one page.
Do instead: Use one brand color, one neutral, one accent, and a small fixed set of opacities (e.g. 10% and 60%).

### SLOP-21 — Gradient backgrounds
Avoid: Do not fill page or hero backgrounds with gradients.
Detect: `linear-gradient`, `radial-gradient`, or `conic-gradient` on `body`, hero, or section backgrounds (`bg-gradient-to-*`, `from-*` / `to-*` / `via-*`). Mask edge-fades and temporary overlay scrims are weaker signals; a branded fill is a fail.
Do instead: Use a flat background color. If depth is needed, use photography or a single solid overlay.

### SLOP-25 — Cream backgrounds
Avoid: Do not default the page to a cream, ivory, parchment, or warm off-white canvas.
Detect: Backgrounds in the cream range (e.g. `#FAF7F2`, `#FFF8F0`, `#F5F0E8`, `#F5EFE0`, `#FBF5E6`); token names like `cream`, `ivory`, `parchment`, `paper`, `warm-white` used as the page or section fill.
Do instead: Use white or a cool neutral, unless a warm paper tone is an explicit, documented brand color — and even then, do not apply it to every section.

### SLOP-16 — Dithering
Avoid: Do not use dither, bitmap, or stipple textures as decoration.
Detect: Dither or Bayer patterns; `image-rendering: pixelated` on decorative fills; patterned PNG/SVG noise used as a visible bitmap dither (fine paper grain at very low alpha is not this indicator).
Do instead: Use a flat color. If texture is required, keep it photographic and quiet, not stylized dither.

### SLOP-29 — Blurry glows behind the hero
Avoid: Do not place a blurred colored glow, aura, or orb behind the hero text or image.
Detect: Large blurred shapes behind the hero (`filter: blur(...)`, `box-shadow` with a wide blur and a brand color, radial-gradient “glow” tokens, `drop-shadow` orbs). A frosted glass panel (`backdrop-filter: blur`) over a photo is not this indicator unless a colored glow sits behind it.
Do instead: Sit type on the photograph or on a flat panel. No colored haze.

### SLOP-30 — Colored left borders
Avoid: Do not accent quotes, cards, or callouts with a colored left border.
Detect: `border-left` / `border-l` / `border-l-2` / `border-l-4` in a brand or accent color on a text block, card, or blockquote (`pl-4` + colored `border-l`).
Do instead: Use spacing, typography, or a typographic quotation mark. If a callout needs a frame, use a full, neutral border — or none.

---

## Iconography & decoration

### SLOP-17 — ASCII images
Avoid: Do not draw pictures, logos, or heroes with ASCII or box-drawing characters.
Detect: `<pre>` or `<code>` blocks whose content forms a picture; strings of `#`, `/`, `\`, `|`, `_`, `█`, `░`, `└`, `─` arranged as imagery; figlet / ASCII-art comments in the page.
Do instead: Use a real image or SVG, or no image. Mono text is for code.

### SLOP-24 — Little dots between words (·)
Avoid: Do not join words, meta, or labels with a middle dot, bullet, or similar separator.
Detect: ` · `, ` • `, ` ∙ `, `&middot;`, `&bull;`, or `U+00B7` / `U+2022` between short fragments (dates, places, categories, counts). Formal typography in running prose (e.g. a dictionary entry) is not the target.
Do instead: Use a comma, an en dash, a new line, or a plain sentence.

### SLOP-26 — Sparkle icons
Avoid: Do not use sparkle, star-burst, or magic-wand icons as decoration or as an “AI” affordance.
Detect: `✦`, `✧`, `✨`, `🌟`, `⭐`; SVG paths or icon names `sparkle`, `sparkles`, `wand`, `magic`, `stars` (Lucide/Heroicons/Font Awesome) next to headings, buttons, or badges.
Do instead: Use no icon, or a literal icon for the action (search, add, settings).

### SLOP-28 — Pulsing green dots
Avoid: Do not show a pulsing or decorative green status dot.
Detect: A small green circle (`background: green` / success token, `border-radius: 50%`) with `animation` / `@keyframes` opacity or scale (`animate-pulse`, `animate-ping`); “live” or “online” dots used as decoration rather than a real presence indicator.
Do instead: If a status is real, use a static label (“Live”, “Online”). If it is not, omit the dot.

### SLOP-23 — Arrows on every button
Avoid: Do not add an arrow to every button or call-to-action.
Detect: `→`, `⟶`, `➔`, `▶`, or an arrow SVG (`chevron-right`, `arrow-right`) inside most `<button>` or CTA `<a>` elements on a page.
Do instead: Use an arrow only on a genuine “continue” or “next” control. Primary actions should be a verb with no arrow.

---

## Motion

### SLOP-35 — Sections fading in on scroll
Avoid: Do not fade, slide, or stagger sections into view as the user scrolls.
Detect: `IntersectionObserver` toggling `opacity` / `translateY`; libraries or attributes `data-aos`, `aos-`, `framer-motion` while-in-view, `scroll-timeline`, `animation-timeline: view()`; classes `fade-in`, `reveal`, `opacity-0` + `translate-y-*` applied per section.
Do instead: Render sections visible. Motion, if any, should be user-triggered (hover, toggle) or a single functional animation, not an entrance for every block.

---

## Copy

### SLOP-12 — Verbose, redundant text
Avoid: Do not restate the heading in the paragraph, or stack a kicker, heading, tagline, and body that say the same thing.
Detect: Heading and first sentence share most of their wording; a section has an eyebrow + h2 + slogan + paragraph with repeated claims; landing pages that embed a full FAQ or manual already covered by nearby cards.
Do instead: One heading, one sentence. Move long help or FAQ to its own page.

### SLOP-27 — The word “quiet”
Avoid: Do not use “quiet” (or close synonyms used as a vibe word) in UI copy.
Detect: Whole-word matches, case-insensitive, for `quiet`, `quietly`, `quietude`; and vibe uses of `calm`, `silent`, `hushed`, `understated` in headlines or hero lines. Check locale equivalents when the page is not in English.
Do instead: Describe the product in concrete terms. If you mean “less visual noise,” fix the design instead of naming the mood.

### SLOP-32 — The word “real”
Avoid: Do not use “real”, “really”, or “true” as intensifiers or authenticity signals.
Detect: Whole-word matches for `real`, `really`, `truly`, `true`, `genuine`, `authentic` in headlines, CTAs, or marketing sentences (“the real way”, “real results”, “true and tested”). Literal uses (real vs estimated measurements, “real name” fields) are weaker; still prefer a precise word. Check locale equivalents (e.g. “valódi”, “igazi”, “echten”).
Do instead: Delete the intensifier, or name the specific fact.

### SLOP-33 — Made-up stats
Avoid: Do not publish impressive numbers that are unsourced, rounded for effect, or invented.
Detect: Isolated big numerals, percentages, or “N+” counts in heroes or “in numbers” sections with no source, date, or method; stock figures like `99%`, `10x`, `24/7` used as social proof; metrics that cannot be tied to a named dataset.
Do instead: Use only figures you can source. Put the source and the as-of date next to the number. If you cannot verify it, omit it.

### SLOP-34 — Two-word sentences
Avoid: Do not write punchy two-word sentence fragments as body copy.
Detect: Sentences that are exactly two words and end in `.` (optionally `!`), e.g. “Not today.”, “Built different.”, “Stay curious.” Ignore ordinary two-word UI labels that are not punctuated as sentences (button text like “Learn more”).
Do instead: Write a complete sentence, or drop the line and let the heading stand.

---

## Compact checklist

Before shipping, scan for all of these. Fail the review if any are present without a documented exception.

- [ ] SLOP-01 No pill/chip/tag clouds
- [ ] SLOP-02 No pill above the headline
- [ ] SLOP-03 No decorative italics
- [ ] SLOP-04 No single italic word in a heading
- [ ] SLOP-05 No Instrument Serif (or lookalike display serif)
- [ ] SLOP-06 No negative letter-spacing
- [ ] SLOP-07 No miniature fake UI in the hero
- [ ] SLOP-08 No divider on every block
- [ ] SLOP-09 No large tint/shade/alpha palettes
- [ ] SLOP-10 Not everything in a bordered card
- [ ] SLOP-11 No ornamental diagrams
- [ ] SLOP-12 No restated headings or stacked redundant copy
- [ ] SLOP-13 No code-style breadcrumbs
- [ ] SLOP-14 No decorative 01 / 02 / 03 section numbers
- [ ] SLOP-15 No uppercase eyebrow over every heading
- [ ] SLOP-16 No dither or bitmap textures
- [ ] SLOP-17 No ASCII art
- [ ] SLOP-18 No squircles / superellipse corners
- [ ] SLOP-19 No monospace on UI copy
- [ ] SLOP-20 No all-caps subtitles
- [ ] SLOP-21 No gradient page or hero backgrounds
- [ ] SLOP-22 No periods at the end of titles
- [ ] SLOP-23 No arrow on every button
- [ ] SLOP-24 No middle dots (·) between words
- [ ] SLOP-25 No default cream/ivory/parchment canvas
- [ ] SLOP-26 No sparkle icons
- [ ] SLOP-27 No “quiet” (or vibe synonyms) in copy
- [ ] SLOP-28 No pulsing green dots
- [ ] SLOP-29 No blurry glow behind the hero
- [ ] SLOP-30 No colored left borders
- [ ] SLOP-31 No three icon cards in a row
- [ ] SLOP-32 No “real” / “really” / “true” as authenticity filler
- [ ] SLOP-33 No unsourced or invented stats
- [ ] SLOP-34 No two-word sentence fragments
- [ ] SLOP-35 No fade-in-on-scroll section reveals
