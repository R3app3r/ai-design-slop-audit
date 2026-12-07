"""Tests for .github/scripts/validate_skill.py. Run: python -m unittest discover -s tests -v"""
import importlib.util
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("validate_skill", os.path.join(ROOT, ".github", "scripts", "validate_skill.py"))
vs = importlib.util.module_from_spec(spec)
sys.modules["validate_skill"] = vs
spec.loader.exec_module(vs)

BODY = "\n# Demo\n\nRun `scripts/run.py`.\n"


def skill(frontmatter, body=BODY, files=("scripts/run.py",)):
    """Build a throwaway skill folder named demo-skill and return (errors, notes)."""
    with tempfile.TemporaryDirectory() as d:
        root = os.path.join(d, "demo-skill")
        os.makedirs(root)
        for f in files:
            os.makedirs(os.path.dirname(os.path.join(root, f)), exist_ok=True)
            open(os.path.join(root, f), "w").close()
        with open(os.path.join(root, "SKILL.md"), "w", encoding="utf-8") as fh:
            fh.write("---\n" + frontmatter.strip("\n") + "\n---\n" + body)
        return vs.validate(root)


GOOD = 'name: demo-skill\ndescription: Does a thing. Use when asked.\nlicense: MIT\nmetadata:\n  author: A B\n  version: "1.0"'


class Validator(unittest.TestCase):
    def test_this_repo_is_valid(self):
        errors, _ = vs.validate(ROOT)
        self.assertEqual(errors, [])

    def test_good_skill(self):
        self.assertEqual(skill(GOOD), ([], []))

    def test_unquoted_colon_fails_and_block_scalar_passes(self):
        errors, _ = skill("name: demo-skill\ndescription: Checks rules (A..B: fonts, pills) and more.")
        self.assertTrue(any("': '" in e for e in errors), errors)
        self.assertEqual(skill("name: demo-skill\ndescription: >-\n  Checks rules (A..B: fonts, pills) and more.")[0], [])
        self.assertEqual(skill('name: demo-skill\ndescription: "Checks rules (A..B: fonts) and more."')[0], [])

    def test_code_keys_are_notes_unknown_keys_errors(self):
        errors, notes = skill(GOOD + "\nmodel: haiku")
        self.assertEqual(errors, [])
        self.assertTrue(any("'model'" in n for n in notes))
        errors, _ = skill(GOOD + "\nauthor: A B")
        self.assertTrue(any("unknown frontmatter key 'author'" in e for e in errors), errors)

    def test_name_and_description_limits(self):
        self.assertTrue(skill(GOOD.replace("name: demo-skill", "name: Demo_Skill"))[0])
        self.assertTrue(skill(GOOD.replace("name: demo-skill", "name: claude-demo"))[0])
        self.assertTrue(skill("name: demo-skill\ndescription: " + "x" * 1025)[0])
        self.assertTrue(skill("name: demo-skill\ndescription: Use <b>bold</b>.")[0])

    def test_missing_paths(self):
        errors, _ = skill(GOOD, BODY + "See `references/missing.md` and [the guide](GUIDE.md).\n")
        self.assertEqual(len(errors), 2, errors)

    def test_cli_exit_codes(self):
        self.assertEqual(vs.main([ROOT, "--quiet"]), 0)
        self.assertEqual(vs.main(["--bogus"]), 2)


if __name__ == "__main__":
    unittest.main()
