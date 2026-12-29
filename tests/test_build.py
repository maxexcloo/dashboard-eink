"""Exercise how recipes are packed and built."""

import base64
import json
import re
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from build import build, pack, shared_styles, with_styles

SHARED = """{% if failed %}<script>skip();</script>{% endif %}
<style>
.a { color: red }
</style>
<script>
hold();
</script>
<script type="module">
draw("<style>°</style>");
</script>
{% template stale %}old{% endtemplate %}
"""
SETTINGS = "custom_fields:\n  - keyname: style\n    name: Style\n    options:\n      - Own: own\n    default: line\n"


class PackTests(unittest.TestCase):
    def test_unpacks_to_the_styles_and_script(self):
        packed = pack(SHARED, minify=lambda code, loader: f"{loader}:{code}")
        code = zlib.decompress(base64.b64decode(re.search(r'atob\("(.+?)"\)', packed)[1]), wbits=-15)
        self.assertEqual(json.loads(code), ["css:.a { color: red }\n", 'js:draw("<style>°</style>");\n'])

    def test_keeps_everything_else(self):
        packed = pack(SHARED, minify=lambda code, loader: code)
        self.assertTrue(packed.startswith("{% if failed %}<script>skip();</script>{% endif %}\n"))
        self.assertIn("<script>\nhold();\n</script>\n", packed)
        self.assertTrue(packed.endswith("</script>\n{% template stale %}old{% endtemplate %}\n"))

    def test_refuses_another_layout(self):
        with self.assertRaises(SystemExit):
            pack("<style>\n</style>\n")


class BuildTests(unittest.TestCase):
    def test_shared_styles_come_first(self):
        styles = shared_styles("| Style | Value | Look |\n| Quiet | `quiet` | White |\n| Dot Matrix | `dot` | Dots |\n")
        self.assertEqual(styles, "      - Quiet: quiet\n      - Dot Matrix: dot\n")
        self.assertIn("    options:\n      - Quiet: quiet\n      - Dot Matrix: dot\n      - Own: own\n", with_styles(SETTINGS, styles))

    def test_refuses_missing_options(self):
        for settings, styles in ("name: X\n", "      - Quiet: quiet\n"), (SETTINGS, ""):
            with self.assertRaises(SystemExit):
                with_styles(settings, styles)

    def test_zip_holds_the_packed_file(self):
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder, "recipe", "src")
            src.mkdir(parents=True)
            (src.parent / ".trmnlp.yml").write_text("{}\n")
            (src / "full.liquid").write_text("full")
            (src / "settings.yml").write_text(SETTINGS)
            (src / "shared.liquid").write_text("readable")
            build(src.parent, Path(folder, "recipe.zip"), "packed", "      - Quiet: quiet\n")
            with zipfile.ZipFile(Path(folder, "recipe.zip")) as archive:
                self.assertEqual(archive.namelist(), [".trmnlp.yml", "src/full.liquid", "src/settings.yml", "src/shared.liquid"])
                self.assertEqual(archive.read("src/shared.liquid"), b"packed")


if __name__ == "__main__":
    unittest.main()
