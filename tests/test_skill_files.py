"""Every skill is listed, documented, and can be uploaded to the Claude app."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS = sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir())
CTA = "Email [hello@kith.contact]"
# The Claude app refuses an upload with any other key.
UPLOADABLE = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
# Claude Code only: it uses argument-hint, which the Claude app refuses.
CLAUDE_CODE_ONLY = {"warm-follow-up"}


class SkillFiles(unittest.TestCase):
    def test_every_skill_is_in_the_catalog_and_the_readme(self):
        listed = {s["name"]: s["path"] for s in json.loads((ROOT / "index.json").read_text())["skills"]}
        self.assertEqual(listed, {p.name: f"skills/{p.name}" for p in SKILLS})
        readme = (ROOT / "README.md").read_text()
        for p in SKILLS:
            self.assertIn(f"(skills/{p.name}/SKILL.md)", readme)

    def test_front_matter(self):
        for p in SKILLS:
            with self.subTest(p.name):
                head = re.match(r"---\n(.*?)\n---\n", (p / "SKILL.md").read_text(), re.S)[1]
                keys = dict(line.split(": ", 1) for line in head.splitlines())
                self.assertEqual(keys["name"], p.name)
                self.assertLessEqual(len(keys["description"]), 1024)
                if p.name not in CLAUDE_CODE_ONLY:
                    self.assertLessEqual(set(keys), UPLOADABLE)

    def test_readmes_open_and_close_on_the_call_to_action(self):
        for p in SKILLS:
            self.assertEqual((p / "README.md").read_text().count(CTA), 2, p.name)

    def test_every_reference_named_exists(self):
        for p in SKILLS:
            for name in re.findall(r"`(references/[\w-]+\.md)`", (p / "SKILL.md").read_text()):
                self.assertTrue((p / name).exists(), f"{p.name}: {name}")


if __name__ == "__main__":
    unittest.main()
