"""Exercise what an upload sends to Kuroshiro."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import upload

SETTINGS = {
    "name": "Rooms",
    "strategy": "polling",
    "polling_url": "{{ url }}/api\n",
    "polling_verb": "post",
    "polling_headers": "Authorization=Bearer {{ token }}\nContent-Type=application/json",
    "polling_body": '{"list": "{{ list }}"}',
    "custom_fields": [
        {"keyname": "style", "name": "Style", "field_type": "select", "multiple": True, "options": [{"Line": "line"}], "default": "line"},
        {"keyname": "token", "name": "Token", "field_type": "password", "optional": True, "placeholder": "abc"},
    ],
}


class ChangesTests(unittest.TestCase):
    def test_polling_recipe(self):
        changes = upload.changes(SETTINGS, "template", "run")
        self.assertEqual(
            changes["dataSources"],
            [
                {
                    "name": "source",
                    "transformJs": "run",
                    "mode": "fetch",
                    "method": "POST",
                    "url": "{{ url }}/api",
                    "headers": {"Authorization": "Bearer {{ token }}", "Content-Type": "application/json"},
                    "body": {"list": "{{ list }}"},
                }
            ],
        )
        style, token = changes["fields"]
        self.assertEqual(style["options"], [{"label": "Line", "value": "line"}])
        self.assertEqual((style["attributes"], style["required"], style["order"]), ({"multiple": True}, True, 1))
        self.assertEqual((token["attributes"], token["required"], token["order"]), ({"placeholder": "abc"}, False, 2))
        self.assertNotIn("defaultValue", token)
        self.assertIsNone(changes["frameworkVersion"])
        self.assertEqual(changes["templates"], [{"size": "full", "liquidMarkup": "template"}])

    def test_static_recipe_has_no_data_source(self):
        self.assertEqual(upload.changes({"name": "Haiku", "strategy": "static", "custom_fields": []}, "")["dataSources"], [])

    def test_refuses_unknown_settings(self):
        with self.assertRaisesRegex(SystemExit, "dark_mode"):
            upload.changes({**SETTINGS, "dark_mode": "yes"}, "")


class UpdateTests(unittest.TestCase):
    def update(self, plugins):
        calls = []

        def call(api, path, update=None):
            calls.append((path, update))
            return plugins if path == "/plugins" else {"dataSources": [{"id": "source-id", "name": "source"}]}

        with patch.object(upload, "read", return_value=("Rooms", upload.changes(SETTINGS, "template"))):
            upload.update("api", "rooms.zip", call=call)
        return calls

    def test_updates_the_installed_plugin_in_place(self):
        path, sent = self.update([{"id": "a", "name": "Rooms"}, {"id": "b", "name": "Fuel"}])[-1]
        self.assertEqual(path, "/plugins/a")
        self.assertEqual(sent["dataSources"][0]["id"], "source-id")
        self.assertNotIn("fieldValues", sent)

    def test_stops_unless_exactly_one_is_installed(self):
        for plugins in [], [{"id": "a", "name": "Rooms"}, {"id": "b", "name": "Rooms"}]:
            with self.assertRaisesRegex(SystemExit, "not one"):
                self.update(plugins)


if __name__ == "__main__":
    unittest.main()
