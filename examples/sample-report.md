# AI Design Slop Audit

- Path: `tests/fixtures/sloppy`
- Files scanned: 4 (.css 1, .html 1, .js 1, .jsx 1)
- Indicators checked: 35 | Tool: slop_audit.py v1.2.0
- Filters: min-severity=low, min-confidence=low

## Summary

**Indicators tripped: 35 / 35** | Findings: 96 | Slop score: 85/100 (0 = clean)

| ID | Indicator | Group | Severity | Status | Findings | Files | Top confidence |
| --- | --- | --- | --- | --- | ---: | ---: | --- |
| SLOP-01 | Tags / pills (heuristic) | Typography | medium | TRIPPED | 1 | 1 | low |
| SLOP-02 | Pills above the headline | Layout & containers | high | TRIPPED | 2 | 2 | high |
| SLOP-03 | Excessive italics | Typography | low | TRIPPED | 3 | 1 | low |
| SLOP-04 | One italic word in the headline | Typography | high | TRIPPED | 2 | 2 | high |
| SLOP-05 | Instrument Serif | Typography | high | TRIPPED | 2 | 2 | high |
| SLOP-06 | Negative letter-spacing | Typography | medium | TRIPPED | 2 | 2 | high |
| SLOP-07 | Over-the-top detailed UI (heuristic) | Layout & containers | medium | TRIPPED | 2 | 1 | high |
| SLOP-08 | Overusing dividers (heuristic) | Layout & containers | low | TRIPPED | 4 | 2 | low |
| SLOP-09 | Lots of color shades and opacities (heuristic) | Color & effects | low | TRIPPED | 2 | 2 | medium |
| SLOP-10 | Containers with borders / everything in a card (heuristic) | Layout & containers | medium | TRIPPED | 6 | 2 | low |
| SLOP-11 | Overly detailed diagrams (heuristic) | Layout & containers | low | TRIPPED | 1 | 1 | low |
| SLOP-12 | Verbose, redundant text (heuristic) | Copy | low | TRIPPED | 2 | 1 | low |
| SLOP-13 | Code breadcrumbs | Layout & containers | medium | TRIPPED | 1 | 1 | medium |
| SLOP-14 | Section numbering | Layout & containers | medium | TRIPPED | 4 | 2 | high |
| SLOP-15 | Overused eyebrows | Layout & containers | high | TRIPPED | 4 | 2 | high |
| SLOP-16 | Dithering | Color & effects | low | TRIPPED | 2 | 2 | high |
| SLOP-17 | ASCII images | Iconography & decoration | medium | TRIPPED | 1 | 1 | medium |
| SLOP-18 | Squircles (heuristic) | Layout & containers | low | TRIPPED | 4 | 1 | high |
| SLOP-19 | Excessive mono fonts | Typography | medium | TRIPPED | 5 | 2 | high |
| SLOP-20 | ALL CAPS subtitles | Typography | medium | TRIPPED | 4 | 2 | medium |
| SLOP-21 | Gradient backgrounds | Color & effects | medium | TRIPPED | 2 | 1 | high |
| SLOP-22 | Periods in titles | Typography | low | TRIPPED | 3 | 2 | high |
| SLOP-23 | Arrows on every button | Iconography & decoration | medium | TRIPPED | 4 | 2 | medium |
| SLOP-24 | Little dots between words (·) | Iconography & decoration | medium | TRIPPED | 4 | 2 | medium |
| SLOP-25 | Cream backgrounds | Color & effects | medium | TRIPPED | 4 | 2 | high |
| SLOP-26 | Sparkle icons | Iconography & decoration | high | TRIPPED | 4 | 2 | high |
| SLOP-27 | The word "quiet" | Copy | medium | TRIPPED | 1 | 1 | high |
| SLOP-28 | Pulsing green dots | Iconography & decoration | high | TRIPPED | 3 | 2 | high |
| SLOP-29 | Blurry glows behind the hero | Color & effects | high | TRIPPED | 2 | 2 | high |
| SLOP-30 | Colored left borders | Color & effects | high | TRIPPED | 2 | 2 | high |
| SLOP-31 | Three icon cards in a row (heuristic) | Layout & containers | medium | TRIPPED | 2 | 2 | medium |
| SLOP-32 | The word "real" | Copy | medium | TRIPPED | 1 | 1 | medium |
| SLOP-33 | Made-up stats | Copy | medium | TRIPPED | 1 | 1 | medium |
| SLOP-34 | Two-word sentences | Copy | low | TRIPPED | 5 | 2 | medium |
| SLOP-35 | Sections fading in on scroll | Motion | high | TRIPPED | 4 | 4 | high |

> Static analysis only. **Confidence** says how reliable a finding is: `high` = a direct, specific signature (font name, library, exact pattern); `medium` = strong pattern that can have legitimate uses; `low` = weak signal to review by hand. Indicators marked *heuristic* (verbose text, over-detailed UI or diagrams, card overuse, palette size, dividers, radii, icon grids) can never be proven by code alone.

## Findings

### SLOP-01: Tags / pills
MEDIUM | 1 finding(s) in 1 file(s) | top confidence: low | heuristic: review manually

- **Avoid:** Do not wrap labels, categories or statuses in pill/chip/badge components.
- **Do instead:** Use plain sentence-case text; keep one badge style only where the value is operational (e.g. status).

- `styles.css:22` [low] badge/pill/chip/tag component styles
  `.pill { border-radius: 9999px; padding: 2px 10px; }`

### SLOP-02: Pills above the headline
HIGH | 2 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not place a pill, chip or badge directly above the page or section headline.
- **Do instead:** Start with the heading; put any needed action or label in the intro paragraph or button row.

- `components/FeatureGrid.jsx:12` [high] pill/badge/chip element directly above an h1/h2
  `<span className="rounded-full border px-3 py-1 text-xs">Beta</span>`
- `index.html:14` [high] pill/badge/chip element directly above an h1/h2
  `<span class="inline-flex items-center rounded-full border px-3 py-1 text-xs uppercase tracking-widest">New · Now in beta</span>`

### SLOP-03: Excessive italics
LOW | 3 finding(s) in 1 file(s) | top confidence: low

- **Avoid:** Do not italicize body copy, blurbs or pull-quotes as decoration.
- **Do instead:** Use regular weight; reserve italics for a genuine quotation or a title of a work.

- `index.html:58` [low] italic utility (x3 in file)
  `<div class="border-l-4 border-indigo-500 pl-4 italic">Our customers say it feels magical.</div>`
- `index.html:59` [low] italic utility (x3 in file)
  `<p class="italic">One more italic line.</p>`
- `index.html:60` [low] italic utility (x3 in file)
  `<p class="italic">Another italic line.</p>`

### SLOP-04: One italic word in the headline
HIGH | 2 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not italicize a single word or phrase inside a heading for emphasis.
- **Do instead:** Set the whole heading in one style; emphasize with weight or rewrite the line.

- `index.html:15` [high] emphasis tag (<em>/<i>) inside a heading
  `<h1 class="text-6xl tracking-tighter">Build software that feels <em>quiet</em>.</h1>`
- `styles.css:12` [medium] CSS italicizes <em>/<i> inside headings
  `h1 em { font-style: italic; }`

### SLOP-05: Instrument Serif
HIGH | 2 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not use Instrument Serif (or a lookalike trend serif) as the heading face.
- **Do instead:** Pick a body and a heading face that fit the brand instead of the current AI default.

- `index.html:6` [high] Instrument Serif font referenced
  `<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif&display=swap" rel="stylesheet">`
- `styles.css:9` [high] Instrument Serif font referenced
  `font-family: "Instrument Serif", Georgia, serif;`

### SLOP-06: Negative letter-spacing
MEDIUM | 2 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not tighten tracking on headings or big numerals.
- **Do instead:** Use letter-spacing: 0 or slightly positive tracking; never tighten display type.

- `styles.css:11` [high] negative letter-spacing
  `h1, h2 { letter-spacing: -0.04em; }`
- `index.html:15` [medium] tracking-tight/tighter (negative in default Tailwind; verify the theme)
  `<h1 class="text-6xl tracking-tighter">Build software that feels <em>quiet</em>.</h1>`

### SLOP-07: Over-the-top detailed UI
MEDIUM | 2 finding(s) in 1 file(s) | top confidence: high | heuristic: review manually

- **Avoid:** Do not decorate pages with miniature fake interfaces (device frames, mock toolbars, nested cards, status dots).
- **Do instead:** Show one real screenshot or one simple product surface; keep detail for the working app.

- `index.html:25` [high] macOS-style window dots (red/yellow/green) used to fake an app window
  `<span class="dot" style="background:#ff5f56"></span><span class="dot" style="background:#ffbd2e"></span><span class="dot" style="background:#27c93f"></span>`
- `index.html:24` [medium] mock device/browser/UI frame used as decoration
  `<div class="device-frame mockup">`

### SLOP-08: Overusing dividers
LOW | 4 finding(s) in 2 file(s) | top confidence: low | heuristic: review manually

- **Avoid:** Do not separate every block, step or list item with a rule.
- **Do instead:** Separate with spacing; keep a single rule only where two major regions would collide.

- `index.html:65` [low] <hr> divider (x5 in file)
  `<hr><hr><hr><hr><hr>`
- `styles.css:32` [low] many 1px top/bottom borders (x7 in file)
  `.divider { border-top: 1px solid #ddd; } .r1 { border-bottom: 1px solid #ddd; } .r2 { border-bottom: 1px solid #ddd; }`
- `styles.css:33` [low] many 1px top/bottom borders (x7 in file)
  `.r3 { border-bottom: 1px solid #ddd; } .r4 { border-bottom: 1px solid #ddd; } .r5 { border-bottom: 1px solid #ddd; }`
- `styles.css:34` [low] many 1px top/bottom borders (x7 in file)
  `.r6 { border-top: 1px solid #ddd; }`

### SLOP-09: Lots of color shades and opacities
LOW | 2 finding(s) in 2 file(s) | top confidence: medium | heuristic: review manually

- **Avoid:** Do not build the palette from many tints, shades and alpha variants of the same hues.
- **Do instead:** Use one brand colour, one neutral, one accent and a small fixed set of opacities.

- `index.html:13` [medium] 10 distinct colour/opacity utilities (e.g. bg-black/10, bg-black/5, bg-purple-500/30, bg-white/20)
  `<div class="absolute -top-24 left-1/2 h-96 w-96 rounded-full bg-purple-500/30 blur-3xl"></div>`
- `styles.css:17` [low] 6 distinct alpha values in colours
  `.card { border: 1px solid #e5e7eb; border-radius: 28px; box-shadow: 0 10px 30px rgba(0,0,0,.1); }`

### SLOP-10: Containers with borders / everything in a card
MEDIUM | 6 finding(s) in 2 file(s) | top confidence: low | heuristic: review manually

- **Avoid:** Do not put every section, feature or paragraph in a bordered or shadowed card.
- **Do instead:** Let the page background carry content; card only clickable or truly distinct items and prefer spacing over strokes.

- `index.html:42` [low] bordered+rounded+shadowed/filled container (utility classes); 3 in file
  `<div class="rounded-3xl border border-gray-200 shadow-xl p-6 bg-white">`
- `index.html:45` [low] bordered+rounded+shadowed/filled container (utility classes); 3 in file
  `<div class="rounded-3xl border border-gray-200 shadow-xl p-6 bg-white">`
- `index.html:48` [low] bordered+rounded+shadowed/filled container (utility classes); 3 in file
  `<div class="rounded-3xl border border-gray-200 shadow-xl p-6 bg-white">`
- `styles.css:17` [low] CSS rule combining border + radius + shadow (card style); 3 in file
  `.card { border: 1px solid #e5e7eb; border-radius: 28px; box-shadow: 0 10px 30px rgba(0,0,0,.1); }`
- ... and 2 more (use --format json for the full list)

### SLOP-11: Overly detailed diagrams
LOW | 1 finding(s) in 1 file(s) | top confidence: low | heuristic: review manually

- **Avoid:** Do not ship ornate illustration-like diagrams where a sentence would do.
- **Do instead:** Use a short sentence, a numbered list or a plain diagram with a few shapes.

- `index.html:79` [low] inline SVG with 20 shapes, 5 text labels, 3 connectors: possibly an over-detailed diagram
  `<svg class="diagram" width="600" height="300">`

### SLOP-12: Verbose, redundant text
LOW | 2 finding(s) in 1 file(s) | top confidence: low | heuristic: review manually

- **Avoid:** Do not restate the heading in the paragraph or stack kicker, heading, tagline and body that say the same thing.
- **Do instead:** One heading, one sentence; move long help or FAQ to its own page.

- `index.html:16` [low] AI-style filler phrase (x5 in file)
  `<p class="text-lg">Seamlessly elevate your workflow with a cutting-edge, all-in-one platform and unlock the power of your team.</p>`
- `index.html:32` [low] paragraph restates the heading above it (100% word overlap)
  `<h2>Why teams switch to Acme Studio</h2>`

### SLOP-13: Code breadcrumbs
MEDIUM | 1 finding(s) in 1 file(s) | top confidence: medium

- **Avoid:** Do not style nav crumbs or kickers as a code path or terminal prompt.
- **Do instead:** Use ordinary page titles with a simple chevron, or no breadcrumb; do not fake a repository path.

- `index.html:10` [medium] label styled like a code comment, home path or shell prompt
  `<nav class="breadcrumb font-mono text-xs">~/projects/acme/landing</nav>`

### SLOP-14: Section numbering
MEDIUM | 4 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not number marketing sections or steps 01, 02, 03 as decoration.
- **Do instead:** Use a plain <ol> if order matters (no styled zero-padded numerals); otherwise do not number.

- `index.html:36` [high] zero-padded section/step number 01 (3 distinct numbers in file)
  `<div><span class="text-5xl">01</span><h3>Plan</h3></div>`
- `index.html:37` [high] zero-padded section/step number 02 (3 distinct numbers in file)
  `<div><span class="text-5xl">02</span><h3>Build</h3></div>`
- `index.html:38` [high] zero-padded section/step number 03 (3 distinct numbers in file)
  `<div><span class="text-5xl">03</span><h3>Ship</h3></div>`
- `styles.css:36` [medium] zero-padded counters via CSS
  `.steps { list-style: decimal-leading-zero; }`

### SLOP-15: Overused eyebrows
HIGH | 4 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not put a small uppercase label above every heading.
- **Do instead:** Let the heading stand alone; add a kicker only when it carries information the heading lacks.

- `index.html:14` [high] small label directly above a heading: 'New · Now in beta'
  `<span class="inline-flex items-center rounded-full border px-3 py-1 text-xs uppercase tracking-widest">New · Now in beta</span>`
- `index.html:29` [high] small label directly above a heading: 'How it works'
  `<p class="eyebrow">How it works</p>`
- `index.html:31` [high] small label directly above a heading: 'Why teams switch'
  `<p class="text-xs uppercase tracking-[0.2em] text-amber-600">Why teams switch</p>`
- `styles.css:13` [medium] eyebrow/kicker/overline style
  `.eyebrow { text-transform: uppercase; letter-spacing: 0.2em; font-size: 12px; }`

### SLOP-16: Dithering
LOW | 2 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not use dither, bitmap or stipple textures as decoration.
- **Do instead:** Use a flat colour; if texture is needed keep it photographic, not stylized dither.

- `index.html:78` [high] dither reference (class, file name or library)
  `<img src="images/hero-dither.png" alt="" class="dithered">`
- `styles.css:35` [high] dither reference (class, file name or library)
  `.dither { image-rendering: pixelated; background-image: url("dither-pattern.png"); }`

### SLOP-17: ASCII images
MEDIUM | 1 finding(s) in 1 file(s) | top confidence: medium

- **Avoid:** Do not draw pictures, logos or heroes with ASCII or box-drawing characters.
- **Do instead:** Use a real image or SVG, or none; mono text is for code.

- `index.html:70` [medium] ASCII art reference
  `<pre class="ascii-art">`

### SLOP-18: Squircles
LOW | 4 finding(s) in 1 file(s) | top confidence: high | heuristic: review manually

- **Avoid:** Do not use squircle/superellipse corners or oversized radii on every card as a default look.
- **Do instead:** Use a modest, consistent radius (a few px to 0.5rem) or sharp corners; reserve full rounding for pills and avatars.

- `styles.css:21` [high] corner-shape squircle/superellipse
  `.avatar { corner-shape: squircle; border-radius: 30px; }`
- `styles.css:17` [low] large corner radius on many elements (x4 in file)
  `.card { border: 1px solid #e5e7eb; border-radius: 28px; box-shadow: 0 10px 30px rgba(0,0,0,.1); }`
- `styles.css:18` [low] large corner radius on many elements (x4 in file)
  `.panel { border: 1px solid #e5e7eb; border-radius: 28px; box-shadow: 0 10px 30px rgba(0,0,0,.1); }`
- `styles.css:19` [low] large corner radius on many elements (x4 in file)
  `.tile { border: 1px solid #e5e7eb; border-radius: 28px; box-shadow: 0 10px 30px rgba(0,0,0,.1); }`

### SLOP-19: Excessive mono fonts
MEDIUM | 5 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not set UI copy, headings or labels in a monospace font.
- **Do instead:** Use a proportional face for interface text; keep mono for real code or tabular identifiers.

- `styles.css:29` [high] monospace font on UI text selector 'body, p'
  `body, p { font-family: ui-monospace, Menlo, monospace; }`
- `index.html:10` [medium] font-mono used 7 times in file
  `<nav class="breadcrumb font-mono text-xs">~/projects/acme/landing</nav>`
- `index.html:26` [medium] font-mono used 7 times in file
  `<div class="font-mono text-xs">dashboard</div>`
- `index.html:67` [medium] font-mono used 7 times in file
  `<p class="font-mono">mono one</p><p class="font-mono">mono two</p><p class="font-mono">mono three</p>`
- ... and 1 more (use --format json for the full list)

### SLOP-20: ALL CAPS subtitles
MEDIUM | 4 finding(s) in 2 file(s) | top confidence: medium

- **Avoid:** Do not set subtitles, section labels or supporting lines in all caps.
- **Do instead:** Use sentence case; if a tiny badge must be caps keep it short and never use caps for subtitles.

- `index.html:14` [medium] uppercase + wide tracking utilities
  `<span class="inline-flex items-center rounded-full border px-3 py-1 text-xs uppercase tracking-widest">New · Now in beta</span>`
- `index.html:31` [medium] uppercase + wide tracking utilities
  `<p class="text-xs uppercase tracking-[0.2em] text-amber-600">Why teams switch</p>`
- `styles.css:13` [medium] uppercase with wide letter-spacing on '.eyebrow'
  `.eyebrow { text-transform: uppercase; letter-spacing: 0.2em; font-size: 12px; }`
- `styles.css:14` [medium] uppercase on subtitle/label-like selector '.subtitle'
  `.subtitle { text-transform: uppercase; }`

### SLOP-21: Gradient backgrounds
MEDIUM | 2 finding(s) in 1 file(s) | top confidence: high

- **Avoid:** Do not fill page or hero backgrounds with gradients.
- **Do instead:** Use a flat background colour; for depth use photography or a single solid overlay.

- `styles.css:8` [high] gradient used as a page/section/hero background (body)
  `background-image: radial-gradient(circle at 30% 20%, #6366f1 0%, transparent 50%);`
- `styles.css:15` [high] gradient used as a page/section/hero background (.hero)
  `.hero { background: linear-gradient(135deg, #6366f1, #ec4899); }`

### SLOP-22: Periods in titles
LOW | 3 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not end headings or display titles with a period.
- **Do instead:** Write titles as labels; if a line needs a full stop it is body text, not a title.

- `components/FeatureGrid.jsx:13` [high] h2 ends with a period: 'Everything you need.'
  `<h2>Everything you need.</h2>`
- `index.html:15` [high] h1 ends with a period: 'Build software that feels quiet.'
  `<h1 class="text-6xl tracking-tighter">Build software that feels <em>quiet</em>.</h1>`
- `index.html:5` [medium] <title> ends with a period: 'Acme Studio. Build faster.'
  `<title>Acme Studio. Build faster.</title>`

### SLOP-23: Arrows on every button
MEDIUM | 4 finding(s) in 2 file(s) | top confidence: medium

- **Avoid:** Do not add an arrow to every button or call to action.
- **Do instead:** Use an arrow only on a genuine continue/next control; primary actions are a verb with no arrow.

- `index.html:17` [medium] button/link with an arrow glyph or icon (x3 in file)
  `<a class="btn" href="/start">Get started →</a>`
- `index.html:18` [medium] button/link with an arrow glyph or icon (x3 in file)
  `<button class="btn">Learn more <ArrowRight /></button>`
- `index.html:19` [medium] button/link with an arrow glyph or icon (x3 in file)
  `<a class="btn" href="/pricing">See pricing ↗</a>`
- `styles.css:26` [medium] CSS-generated arrow on a control
  `.btn::after { content: "→"; margin-left: 6px; }`

### SLOP-24: Little dots between words (·)
MEDIUM | 4 finding(s) in 2 file(s) | top confidence: medium

- **Avoid:** Do not join words, meta or labels with a middle dot, bullet or similar separator.
- **Do instead:** Use a comma, an en dash, a new line or a plain sentence.

- `index.html:14` [medium] middle-dot/bullet separator between words (x5 in file)
  `<span class="inline-flex items-center rounded-full border px-3 py-1 text-xs uppercase tracking-widest">New · Now in beta</span>`
- `index.html:55` [medium] middle-dot/bullet separator between words (x5 in file)
  `<p>Design · Build · Ship</p>`
- `index.html:56` [medium] middle-dot/bullet separator between words (x5 in file)
  `<p>Plan · Test · Launch</p>`
- `styles.css:27` [medium] CSS-generated dot separator
  `.sep::before { content: "·"; margin: 0 6px; }`

### SLOP-25: Cream backgrounds
MEDIUM | 4 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not default the page to a cream, ivory, parchment or warm off-white canvas.
- **Do instead:** Use white or a cool neutral unless warm paper is an explicit documented brand colour.

- `styles.css:2` [high] cream/ivory/parchment background colour #faf7f2
  `--cream: #faf7f2;`
- `styles.css:3` [high] cream/ivory/parchment background colour #f2ebd9
  `--bg: #f2ebd9;`
- `styles.css:7` [high] cream/ivory/parchment background colour #faf7f2
  `background: #faf7f2;`
- `index.html:9` [medium] cream/ivory/parchment background colour #faf7f2
  `<body class="bg-[#faf7f2] font-serif">`

### SLOP-26: Sparkle icons
HIGH | 4 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not use sparkle, star-burst or magic-wand icons as decoration or as an 'AI' affordance.
- **Do instead:** Use no icon, or a literal icon for the action (search, add, settings).

- `components/FeatureGrid.jsx:1` [high] sparkle icon import
  `import { Sparkles } from "lucide-react";`
- `components/FeatureGrid.jsx:14` [high] sparkle glyph/emoji
  `<Sparkles className="h-4 w-4" /> ✨`
- `styles.css:37` [low] sparkle/twinkle styles
  `.sparkle { animation: twinkle 1s infinite; }`
- `styles.css:38` [low] sparkle/twinkle styles
  `@keyframes twinkle { to { opacity: .2 } }`

### SLOP-27: The word "quiet"
MEDIUM | 1 finding(s) in 1 file(s) | top confidence: high

- **Avoid:** Do not use "quiet" (or vibe synonyms) in UI copy.
- **Do instead:** Describe the product concretely; if you mean less visual noise, fix the design.

- `index.html:15` [high] the word 'quiet'
  `<h1 class="text-6xl tracking-tighter">Build software that feels <em>quiet</em>.</h1>`

### SLOP-28: Pulsing green dots
HIGH | 3 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not show a pulsing or decorative green status dot.
- **Do instead:** If a status is real use a static label ('Live', 'Online'); if not, omit the dot.

- `index.html:20` [high] pulsing green dot (animate-ping/pulse + green + rounded-full)
  `<div class="relative flex h-2 w-2"><span class="animate-ping absolute h-full w-full rounded-full bg-green-400"></span></div>`
- `styles.css:23` [high] pulsing green dot (.status-dot)
  `.status-dot { width: 8px; height: 8px; border-radius: 50%; background: #22c55e; animation: pulse 2s infinite; }`
- `styles.css:24` [low] pulse/ping keyframes (check whether they animate a status dot)
  `@keyframes pulse { 0% { opacity: 1 } 50% { opacity: .4 } 100% { opacity: 1 } }`

### SLOP-29: Blurry glows behind the hero
HIGH | 2 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not place a blurred coloured glow, aura or orb behind hero text or imagery.
- **Do instead:** Set type on the photograph or a flat panel; no coloured haze.

- `index.html:13` [high] absolutely positioned coloured blob with heavy blur (glow behind content)
  `<div class="absolute -top-24 left-1/2 h-96 w-96 rounded-full bg-purple-500/30 blur-3xl"></div>`
- `styles.css:16` [high] large blur(120px) element: glow/aura behind content (.hero-glow)
  `.hero-glow { position: absolute; width: 400px; height: 400px; border-radius: 50%; background: #8b5cf6; filter: blur(120px); }`

### SLOP-30: Colored left borders
HIGH | 2 finding(s) in 2 file(s) | top confidence: high

- **Avoid:** Do not accent quotes, cards or callouts with a coloured left border.
- **Do instead:** Use spacing, typography or a quotation mark; if framed, use a full neutral border or none.

- `styles.css:20` [high] thick solid left border
  `.callout { border-left: 4px solid #6366f1; padding-left: 16px; }`
- `index.html:58` [medium] border-l-2+ accent utility
  `<div class="border-l-4 border-indigo-500 pl-4 italic">Our customers say it feels magical.</div>`

### SLOP-31: Three icon cards in a row
MEDIUM | 2 finding(s) in 2 file(s) | top confidence: medium | heuristic: review manually

- **Avoid:** Do not build a feature row of three (or four) icon-plus-heading-plus-sentence cards.
- **Do instead:** Write the features as a list, or lead with one feature and a real image.

- `index.html:41` [medium] grid of 3 icon + heading + text cards
  `<div class="grid grid-cols-1 md:grid-cols-3 gap-6 features-grid">`
- `components/FeatureGrid.jsx:4` [low] data array of 3 {icon, title, description} items: likely an icon-card row
  `{ icon: "zap", title: "Fast", description: "Ships quickly." },`

### SLOP-32: The word "real"
MEDIUM | 1 finding(s) in 1 file(s) | top confidence: medium

- **Avoid:** Do not use "real", "really" or "truly" as intensifiers or authenticity signals.
- **Do instead:** Delete the intensifier or name the specific fact.

- `index.html:54` [medium] the word 'real'/'really'
  `<p>Real results for real teams. Built different. Stay curious.</p>`

### SLOP-33: Made-up stats
MEDIUM | 1 finding(s) in 1 file(s) | top confidence: medium

- **Avoid:** Do not publish impressive numbers that are unsourced, rounded for effect or invented.
- **Do instead:** Use only figures you can source; put the source and as-of date next to the number, or omit it.

- `index.html:53` [medium] 'Nx' multiplier claim without a nearby source
  `<p>Trusted by 500+ teams. 10x faster builds. 99% uptime. 24/7 support.</p>`

### SLOP-34: Two-word sentences
LOW | 5 finding(s) in 2 file(s) | top confidence: medium

- **Avoid:** Do not write punchy two-word sentence fragments as body copy.
- **Do instead:** Write a complete sentence, or drop the line and let the heading stand.

- `index.html:5` [medium] two-word sentence 'Acme Studio.' (6 in file)
  `<title>Acme Studio. Build faster.</title>`
- `index.html:43` [medium] two-word sentence 'Ships quickly.' (6 in file)
  `<svg width="24" height="24"><path d="M0 0h24v24H0z"/></svg><h3>Fast</h3><p>Ships quickly.</p>`
- `index.html:46` [medium] two-word sentence 'Locked down.' (6 in file)
  `<svg width="24" height="24"><path d="M0 0h24v24H0z"/></svg><h3>Secure</h3><p>Locked down.</p>`
- `index.html:54` [medium] two-word sentence 'Built different.' (6 in file)
  `<p>Real results for real teams. Built different. Stay curious.</p>`
- ... and 1 more (use --format json for the full list)

### SLOP-35: Sections fading in on scroll
HIGH | 4 finding(s) in 4 file(s) | top confidence: high

- **Avoid:** Do not fade, slide or stagger sections into view on scroll.
- **Do instead:** Render sections visible; keep motion user-triggered (hover/toggle) or one functional animation.

- `components/FeatureGrid.jsx:15` [high] scroll-reveal library or prop (AOS, whileInView, ScrollReveal, WOW, ...)
  `<motion.div initial={{ opacity: 0 }} whileInView={{ opacity: 1 }}>Hello there.</motion.div>`
- `index.html:62` [high] scroll-reveal library or prop (AOS, whileInView, ScrollReveal, WOW, ...)
  `<div class="opacity-0 translate-y-8 transition" data-aos="fade-up">Revealed on scroll</div>`
- `scripts/reveal.js:2` [high] IntersectionObserver toggling visibility classes/opacity (scroll reveal)
  `const io = new IntersectionObserver((entries) => {`
- `styles.css:25` [high] CSS class hides content until revealed
  `.reveal { opacity: 0; transform: translateY(24px); transition: all .6s; }`

## Skipped by context

Matches dropped because of where they sit (not counted above):

- SLOP-03: 1 on a quotation or emphasis selector

## How to use this report

1. Start with `high` confidence findings, then `medium`; treat `low` as prompts for review.
2. Confirm each finding in context; suppress true false positives with a `slop-ignore SLOP-NN` comment or `--ignore`.
3. Fix using the **Do instead** line; see `references/slop-indicators.md` for the full rule text.
