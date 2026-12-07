# Contributing

Thanks for helping. The most useful contributions are false-positive reports and missed tells, each with a short snippet that shows it.

## Report a false positive or a missed tell

Open an issue with the **False positive** template. Give the rule ID, a minimal HTML/CSS/JSX snippet that reproduces it, what you expected and the version (`python scripts/slop_audit.py --version`). Strip anything private from the snippet first.

## Change or add a rule

1. Read "Adding or tuning rules" in the README: rules are the `RULES` list in `scripts/slop_audit.py`, a regex table plus an optional check function.
2. Add a test next to the existing ones in `tests/test_slop_audit.py`. For a false-positive fix, add the false case next to a true one, so the fix cannot silently switch the rule off.
3. If the rule text changes, update its section in `references/slop-indicators.md`.
4. Words belong in the lexicon (`LEXICON` in the script, extendable per project), not in a regex, when a rule judges English copy.
5. Run `python -m unittest discover -s tests -v` and `python .github/scripts/validate_skill.py .`.

Keep it standard-library Python, 3.9 compatible, with no network access.

## Versions and releases

One version lives in `SKILL.md` (`metadata.version`), `scripts/slop_audit.py` (`__version__`), `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` and the top heading of `CHANGELOG.md`. `python .github/scripts/check_versions.py` checks they agree; CI runs it. A maintainer tags `vX.Y.Z` to publish a release.

## Description changes

The `description` in `SKILL.md` decides when an agent loads the skill. If you change it, run the trigger evals in `evals/` (see `evals/README.md`) and put the before and after numbers in the pull request.
