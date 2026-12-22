import unittest

import helpers

f = helpers.load("filter_plugins/podman_apps.py", "podman_apps_filters")


class FilterTests(unittest.TestCase):
    def test_data_dirs(self):
        self.assertEqual(
            f.data_dirs("/mnt/podman/x", ["models", "web"]),
            ["/mnt/podman/x", "/mnt/podman/x/.data", "/mnt/podman/x/.data/models", "/mnt/podman/x/.data/web"],
        )

    def test_data_dirs_with_no_subdirs(self):
        self.assertEqual(f.data_dirs("/r", []), ["/r", "/r/.data"])

    def test_under(self):
        self.assertEqual(f.under("/home/u", [".config", ".config/a"]), ["/home/u/.config", "/home/u/.config/a"])

    def test_rejects_escape_and_absolute(self):
        for bad in ("../etc", "/etc", "a/../../b", ""):
            with self.subTest(bad), self.assertRaises(Exception):
                f.under("/home/u", [bad])


class SecretFilterTests(unittest.TestCase):
    WANTED = [{"name": "a", "prompt": "A"}, {"name": "b", "prompt": "B"}]

    def test_missing_secrets(self):
        self.assertEqual(f.missing_secrets(self.WANTED, ["a", ""]), [{"name": "b", "prompt": "B"}])
        self.assertEqual(f.missing_secrets(self.WANTED, ["a", "b"]), [])
        self.assertEqual(f.missing_secrets(self.WANTED, []), self.WANTED)

    def test_empty_answers_names_only(self):
        reg = {"results": [
            {"item": {"name": "a"}, "user_input": "s3cret"},
            {"item": {"name": "b"}, "user_input": "  "},
            {"item": {"name": "c"}, "user_input": b""},
            {"item": {"name": "d"}, "skipped": True},
        ]}
        self.assertEqual(f.empty_answers(reg), ["b", "c"])

    def test_empty_answers_no_loop(self):
        self.assertEqual(f.empty_answers({"results": [], "skipped": True}), [])
        self.assertEqual(f.empty_answers(None), [])


if __name__ == "__main__":
    unittest.main()
