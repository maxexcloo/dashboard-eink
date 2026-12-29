"""Lint the scripts inside templates and pages."""

import re
import subprocess
import sys
import tempfile
from pathlib import Path


def only_scripts(page):
    """The page's scripts with everything around them blanked out, so a finding's line number is the page's own."""
    parts = re.split(r"<script[^>]*>(.*?)</script>", page, flags=re.DOTALL)
    return "".join(part if i % 2 else "\n" * part.count("\n") for i, part in enumerate(parts))


def main():
    with tempfile.TemporaryDirectory() as scripts:
        for page in [Path("shared.liquid"), Path("gallery/index.html"), *Path("recipes").glob("*/src/full.liquid")]:
            target = Path(scripts, page).with_suffix(".mjs")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(only_scripts(page.read_text()))
        config = Path(".oxlintrc.json").resolve()
        sys.exit(subprocess.run(["oxlint", "--config", config, "--deny-warnings", "."], cwd=scripts, check=False).returncode)


if __name__ == "__main__":
    main()
