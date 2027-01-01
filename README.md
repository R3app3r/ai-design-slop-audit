# AI Design Slop Audit

Finds the design habits that make a website look AI-made, and says what to do instead.

- **Checks your code for 35 signs:** glowing gradients, pills above headlines, sparkle icons, filler copy, made-up numbers. Each finding has the file, the line and a fix.
- **Costs next to nothing to run:** one Python file that needs no AI, no packages and no internet connection.
- **Fits how you work:** a skill for AI agents, a command, a GitHub Action or a pre-commit hook. It reads HTML, CSS, Tailwind, React, Vue, Svelte, Astro, PHP and more.

![The same page before, with 23 signs found and a score of 69, and after the redesign, with a score of 0](examples/preview.png)

Both pages are in [`examples/preview`](examples/preview/), and the scores come from the script itself.

## Try it

You need Python 3.9 or newer.

```bash
git clone https://github.com/R3app3r/ai-design-slop-audit
python ai-design-slop-audit/scripts/slop_audit.py path/to/project
```

Or with an AI agent, for example Claude Code:

```bash
git clone https://github.com/R3app3r/ai-design-slop-audit ~/.claude/skills/ai-design-slop-audit
```

Then ask: "Audit this project for AI design slop." The agent runs the script, sorts out false alarms and fixes the lines you agree with. For other agents, clone it into their skills folder.

It is also a Claude Code plugin: `/plugin marketplace add R3app3r/ai-design-slop-audit`, then `/plugin install ai-design-slop-audit@ai-design-slop-audit`.

## What a finding looks like

```text
### SLOP-06: Negative letter-spacing
- Avoid: Do not tighten tracking on headings or big numerals.
- Do instead: Use letter-spacing: 0 or slightly positive tracking; never tighten display type.
- styles.css:11 [high] negative letter-spacing
  h1, h2 { letter-spacing: -0.04em; }
```

Only clear matches count towards the score, which goes from 0 (clean) to 100. Weaker ones are listed for you to look at.

![Close-ups of the hero, buttons, numbers and features, before and after, with the signs found and the fix](examples/details.png)

## Useful options

| Option | What it does |
| --- | --- |
| `--format compact` | one line per finding, about half the length |
| `--format json` or `sarif` | for scripts, or for GitHub code scanning |
| `-o report.md` | writes the report to a file |
| `--fail-on 6` | exit code 1 when 6 or more signs are found, for CI |
| `--ignore SLOP-12` | leaves out a rule, or a path such as `"legacy/**"` |
| `--baseline FILE` | reports only what is new since you saved a baseline |

A `.slop-audit.json` file tells it about your brand colours and fonts, so they are not reported. All options, the GitHub Action, pre-commit, the config file and working over SSH: [GUIDE.md](GUIDE.md).

## Good to know

- It reads code and does not open your site, so it misses some things and sometimes flags things that are fine. Treat each finding as a reason to look.
- It is not a design review or an accessibility check.
- The word checks are for English text.
- Minified files and files over 1.5 MB are skipped, and the report does not say so.

The full list of signs, with what to avoid and what to do instead: [references/slop-indicators.md](references/slop-indicators.md). You can also paste it into a design tool as rules. To report a false alarm or add a rule: [CONTRIBUTING.md](CONTRIBUTING.md). Changes: [CHANGELOG.md](CHANGELOG.md).

## Author

Marton Rozsas, marton.rozsas@gmail.com. Feedback and issue reports are welcome.

## License

MIT, see [LICENSE](LICENSE).
