"""Check recipe scripts, symlinks, IDs and README links."""

import re
import subprocess
import sys
from pathlib import Path


def problems(root):
    """What is wrong with the recipes' links and IDs, one line each."""
    found = []
    ids = {}
    recipes = sorted(p.name for p in (root / "recipes").iterdir() if p.is_dir())
    for slug in recipes:
        src = root / "recipes" / slug / "src"
        found += [f"Broken symlink: {entry}" for entry in sorted(src.iterdir()) if entry.is_symlink() and not entry.exists()]
        match = re.search(r"^id:\s*(\S+)", (src / "settings.yml").read_text(), re.MULTILINE)
        if not match:
            found.append(f"Missing id in {src / 'settings.yml'}")
        elif match[1] in ids:
            found.append(f"Duplicate recipe id {match[1]}: {ids[match[1]]} and {slug}")
        else:
            ids[match[1]] = slug

    readme = (root / "README.md").read_text()
    linked = sorted(set(re.findall(r"/releases/download/recipes/([^/]+)\.zip\)", readme)))
    if linked != recipes:
        found.append(f"README links {linked} do not match recipes {recipes}")
    return found


def main():
    root = Path(".")
    for js in [root / "home-assistant.js", *sorted(root.glob("recipes/*/src/*.js"))]:
        if js.is_file():
            subprocess.run(["node", "--check", str(js)], check=True)
    sys.exit("\n".join(problems(root)) or None)


if __name__ == "__main__":
    main()
