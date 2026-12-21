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


if __name__ == "__main__":
    unittest.main()
