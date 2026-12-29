"""Update installed recipes in Kuroshiro from their built zips, keeping the values filled in."""

import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

# Settings read here or left as they are in Kuroshiro; any other would be lost without a word.
SETTINGS = {
    "custom_fields",
    "framework_version",
    "id",
    "name",
    "no_screen_padding",
    "polling_body",
    "polling_headers",
    "polling_url",
    "polling_verb",
    "refresh_interval",
    "strategy",
}
FIELD = {"default", "description", "field_type", "keyname", "multiple", "name", "optional", "options", "placeholder"}


def known(values, allowed, where):
    if unknown := sorted(set(values) - allowed):
        sys.exit(f"{where} has settings the upload does not support: {', '.join(unknown)}")


def text(value):
    """A YAML value as Kuroshiro's importer writes it."""
    return json.dumps(value) if isinstance(value, bool) else str(value)


def field(custom, order):
    known(custom, FIELD, f"Field {custom['keyname']}")
    result = {
        "keyname": custom["keyname"],
        "fieldType": custom["field_type"],
        "name": custom["name"],
        "required": not custom.get("optional"),
        "order": order,
        "attributes": {key: custom[key] for key in ("multiple", "placeholder") if custom.get(key)},
    }
    if custom.get("description") is not None:
        result["description"] = custom["description"]
    if custom.get("default") is not None:
        result["defaultValue"] = text(custom["default"])
    if "options" in custom:
        result["options"] = [{"label": label, "value": text(value)} for option in custom["options"] for label, value in option.items()]
    return result


def headers(raw):
    """TRMNL's polling_headers: a Key=Value on each line."""
    pairs = (line.strip().partition("=") for line in raw.splitlines() if line.strip())
    return {key.strip(): urllib.parse.unquote(value.strip()) for key, _, value in pairs}


def data_sources(settings, transform):
    source = {"name": "source", "transformJs": transform}
    if settings.get("polling_url"):
        return [
            {
                **source,
                "mode": "fetch",
                "method": settings.get("polling_verb", "get").upper(),
                "url": settings["polling_url"].strip(),
                "headers": headers(settings.get("polling_headers", "")),
                "body": json.loads(settings.get("polling_body", "{}")),
            }
        ]
    return [{**source, "mode": "literal", "literalValue": {}}] if transform else []


def changes(settings, template, transform=None):
    """The recipe as a body for PATCH /plugins/:id, matching what Kuroshiro's importer makes of the zip."""
    known(settings, SETTINGS, settings["name"])
    return {
        "dataSources": data_sources(settings, transform),
        "fields": [field(custom, order) for order, custom in enumerate(settings["custom_fields"], 1)],
        "frameworkVersion": settings.get("framework_version"),
        "templates": [{"size": "full", "liquidMarkup": template}],
    }


def read(path):
    """The name of the recipe in a built zip, and its changes."""
    with zipfile.ZipFile(path) as archive:
        files = {name: archive.read(name).decode() for name in archive.namelist()}
    known(files, {".trmnlp.yml", "src/full.liquid", "src/settings.yml", "src/shared.liquid", "src/transform.js"}, path)
    command = ["yq", "--input-format=yaml", "--output-format=json"]
    settings = json.loads(subprocess.run(command, input=files["src/settings.yml"], stdout=subprocess.PIPE, encoding="utf-8", check=True).stdout)
    template = f"{files['src/shared.liquid'].rstrip()}\n{files['src/full.liquid']}"
    return settings["name"], changes(settings, template, files.get("src/transform.js"))


def body(update):
    return json.dumps(update, ensure_ascii=False, separators=(",", ":")).encode()


def call(api, path, update=None):
    request = urllib.request.Request(api + path)
    if update is not None:
        request = urllib.request.Request(api + path, body(update), {"Content-Type": "application/json"}, method="PATCH")
    try:
        with urllib.request.urlopen(request) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"Kuroshiro answered {error.code}: {error.read().decode(errors='replace')}")


def update(api, path, call=call):
    name, new = read(path)
    installed = [plugin["id"] for plugin in call(api, "/plugins") if plugin["name"] == name]
    if len(installed) != 1:
        sys.exit(f"Kuroshiro has {len(installed)} plugins named {name}, not one")
    # A data source keeps its ID, and with it its fetch history; Kuroshiro matches fields by keyname itself.
    ids = {source["name"]: source["id"] for source in call(api, f"/plugins/{installed[0]}")["dataSources"]}
    for source in new["dataSources"]:
        if source["name"] in ids:
            source["id"] = ids[source["name"]]
    call(api, f"/plugins/{installed[0]}", new)


def main():
    api = os.environ["KUROSHIRO_URL"].rstrip("/") + "/api"
    for recipe in sys.argv[1:]:
        update(api, Path("dist", f"{recipe}.zip"))
        print("Updated", recipe)


if __name__ == "__main__":
    main()
