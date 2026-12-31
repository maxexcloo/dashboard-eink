"""Build an importable zip of every recipe into dist/."""

import base64
import json
import re
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

import upload

# Kuroshiro refuses a larger update; the margin is for the IDs and escapes an upload adds.
LARGEST_UPDATE = 100 * 1024 - 4096

SHARED = re.compile(r"<style>\n(.*?)</style>\n(<script>.*?</script>\n)<script type=\"module\">\n(.*?)</script>\n", re.DOTALL)
UNPACK = """<style class="packed"></style>
{first}<script type="module">
// The styles and script of shared.liquid, minified and compressed by `mise run build`: https://github.com/maxexcloo/dashboard-eink
const packed = Uint8Array.from(atob("{packed}"), (c) => c.charCodeAt(0));
const [css, js] = await new Response(new Blob([packed]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).json();
document.querySelector("style.packed").textContent = css;
document.body.append(Object.assign(document.createElement("script"), {{ type: "module", textContent: js }}));
</script>
"""


def minify(code, loader):
    command = ["esbuild", "--minify", "--charset=utf8", f"--loader={loader}", *(["--format=esm"] if loader == "js" else [])]
    return subprocess.run(command, input=code, stdout=subprocess.PIPE, encoding="utf-8", check=True).stdout.strip()


def pack(shared, minify=minify):
    """shared.liquid with its styles and module script minified and compressed; minifying alone leaves large recipes over the limit."""
    match = SHARED.search(shared)
    if not match:
        sys.exit("shared.liquid needs a <style>, a <script> and a <script type=module>, one straight after the other")
    css, first, js = match.groups()
    code = json.dumps([minify(css, "css"), minify(js, "js")], ensure_ascii=False).encode()
    packed = base64.b64encode(zlib.compress(code, 9, wbits=-15)).decode()
    return shared[: match.start()] + UNPACK.format(first=first, packed=packed) + shared[match.end() :]


def shared_styles(guide):
    """The style options in STYLE.md, which every recipe offers ahead of its own designs."""
    return "".join(f"      - {name}: {value}\n" for name, value in re.findall(r"^\| (.+?) +\| `(.+?)` +\|", guide, re.MULTILINE))


def with_styles(settings, styles):
    settings, found = re.subn(r"(  - keyname: style\n(?:    .*\n)*?    options:\n)", lambda match: match[1] + styles, settings)
    if not (styles and found):
        sys.exit("No style options in STYLE.md or a recipe's settings.yml")
    return settings


def build(recipe, target, shared, styles):
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(recipe / ".trmnlp.yml", ".trmnlp.yml")
        for file in sorted((recipe / "src").iterdir()):
            if file.name == "settings.yml":
                archive.writestr("src/settings.yml", with_styles(file.read_text(), styles))
            elif file.name == "shared.liquid":
                archive.writestr("src/shared.liquid", shared)
            else:
                archive.write(file, f"src/{file.name}")


def main():
    dist = Path("dist")
    dist.mkdir(exist_ok=True)
    for old in dist.glob("*.zip"):
        old.unlink()
    shared = pack(Path("shared.liquid").read_text())
    styles = shared_styles(Path("STYLE.md").read_text())
    sizes = {}
    for recipe in sorted(path for path in Path("recipes").iterdir() if path.is_dir()):
        target = dist / f"{recipe.name}.zip"
        build(recipe, target, shared, styles)
        sizes[recipe.name] = len(upload.body(upload.read(target)[1]))
    largest = max(sizes, key=sizes.get)
    print(f"Built {len(sizes)} recipes; the largest update is {largest}, {sizes[largest]:,} of {LARGEST_UPDATE:,} bytes")
    if sizes[largest] > LARGEST_UPDATE:
        sys.exit(f"Too large to update in Kuroshiro: {', '.join(name for name in sizes if sizes[name] > LARGEST_UPDATE)}")


if __name__ == "__main__":
    main()
