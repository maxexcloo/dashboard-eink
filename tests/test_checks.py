"""Exercise the repository's own checks."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from check_recipes import problems
from check_scripts import only_scripts


class RecipeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for slug in "coffee", "fuel":
            (self.root / "recipes" / slug / "src").mkdir(parents=True)
            (self.root / "recipes" / slug / "src/settings.yml").write_text(f"id: {slug}\n")
        (self.root / "README.md").write_text("(x/releases/download/recipes/coffee.zip) (x/releases/download/recipes/fuel.zip)")
        (self.root / "gallery/earlier").mkdir(parents=True)
        self.earlier({})

    def earlier(self, recipes):
        (self.root / "gallery/earlier/index.json").write_text(json.dumps({"recipes": recipes, "ideas": []}))

    def test_clean(self):
        self.assertEqual(problems(self.root), [])

    def test_reports_every_problem(self):
        (self.root / "recipes/coffee/src/shared.liquid").symlink_to("missing")
        (self.root / "recipes/fuel/src/settings.yml").write_text("id: coffee\n")
        (self.root / "README.md").write_text("")
        self.assertEqual([problem.split()[0] for problem in problems(self.root)], ["Broken", "Duplicate", "README"])

    def test_reports_earlier_designs_that_are_built(self):
        fields = "  - keyname: {}\n    name: Name\n    options:\n      - A Design: {}\n    default: line\n"
        settings = "id: fuel\ncustom_fields:\n" + fields.format("style", "slot-machine") + fields.format("grade", "ulp")
        (self.root / "recipes/fuel/src/settings.yml").write_text(settings)
        kept = [["Pump", "draft-pump"], ["Grade", "draft-ulp"], ["Original Pixel", "original"]]
        self.earlier({"coffee": [["Slot Machine", "draft-slot-machine"]], "fuel": kept})
        self.assertEqual(problems(self.root), [])
        self.earlier({"fuel": [*kept, ["Slot Machine", "draft-slot-machine"]]})
        self.assertEqual(problems(self.root), [f"Built design in {self.root / 'gallery/earlier/index.json'}: fuel draft-slot-machine"])

    def test_reports_earlier_designs_of_unknown_recipes(self):
        self.earlier({"tea": [["Original Pixel", "original"]]})
        self.assertEqual(problems(self.root), [f"Unknown recipe in {self.root / 'gallery/earlier/index.json'}: tea"])


class ScriptTests(unittest.TestCase):
    def test_keeps_line_numbers(self):
        self.assertEqual(only_scripts("<p>\n</p>\n<script>\na();\n</script>\n<p>"), "\n\n\na();\n\n")


if __name__ == "__main__":
    unittest.main()
