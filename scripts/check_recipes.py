"""Check recipe scripts, symlinks, IDs, README links and earlier designs."""

import json
import re
import subprocess
import sys
from pathlib import Path


def own_styles(settings):
    """The keys of a recipe's own designs."""
    match = re.search(r"^  - keyname: style\n((?:    .*\n)*)", settings, re.MULTILINE)
    return set(re.findall(r"^      - .+: (\S+)$", match[1], re.MULTILINE)) if match else set()


def earlier_problems(root, recipes):
    """Pictures of first drafts are only for designs that are not built; see "Earlier Designs" in STYLE.md."""
    index = root / "gallery/earlier/index.json"
    for slug, designs in json.loads(index.read_text())["recipes"].items():
        if slug not in recipes:
            yield f"Unknown recipe in {index}: {slug}"
            continue
        built = own_styles((root / "recipes" / slug / "src/settings.yml").read_text())
        yield from (f"Built design in {index}: {slug} {key}" for _, key in designs if key.startswith("draft-") and key.removeprefix("draft-") in built)


def problems(root):
    """What is wrong with the recipes' links and IDs and the earlier designs, one line each."""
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
    return [*found, *earlier_problems(root, recipes)]


def main():
    root = Path(".")
    for js in [root / "home-assistant.js", *sorted(root.glob("recipes/*/src/*.js"))]:
        if js.is_file():
            subprocess.run(["node", "--check", str(js)], check=True)
    sys.exit("\n".join(problems(root)) or None)


if __name__ == "__main__":
    main()
