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


class OwnedDataDirTests(unittest.TestCase):
    def test_names_belong_to_the_app_user(self):
        self.assertEqual(f.owned_data_dirs("/r", ["models"], 2001, 200000), [
            {"path": "/r", "uid": 2001}, {"path": "/r/.data", "uid": 2001}, {"path": "/r/.data/models", "uid": 2001}])

    def test_container_user_911_maps_into_the_subuid_range(self):
        out = f.owned_data_dirs("/r", [{"name": "config", "uid": 911}, "gluetun"], 2002, 265536)
        self.assertEqual(out[2], {"path": "/r/.data/config", "uid": 266446})
        self.assertEqual(out[3], {"path": "/r/.data/gluetun", "uid": 2002})

    def test_uid_zero_is_the_app_user(self):
        self.assertEqual(f.owned_data_dirs("/r", [{"name": "x", "uid": 0}], 2001, 200000)[2]["uid"], 2001)

    def test_bad_entries_are_rejected(self):
        for bad in ([{"uid": 5}], [{"name": "x", "uid": 70000}], [42], [{"name": "../x"}]):
            with self.subTest(bad), self.assertRaises(Exception):
                f.owned_data_dirs("/r", bad, 2001, 200000)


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


class ImageFilterTests(unittest.TestCase):
    def test_unpinned_images(self):
        images = [
            {"Names": ["docker.io/ollama/ollama:0.40.21"], "Containers": 1},
            {"Names": ["docker.io/ollama/ollama:0.20.5"], "Containers": 0},
            {"Names": ["localhost/podman-pause:5.6.0-1"], "Containers": 0},
            {"Names": None, "Containers": 0},
            {"Names": ["ghcr.io/x/in-use:1"], "Containers": 2},
        ]
        self.assertEqual(f.unpinned_images(images, ["docker.io/ollama/ollama:0.40.21"]), ["docker.io/ollama/ollama:0.20.5"])

    def test_a_pinned_image_stays_even_when_unused(self):
        self.assertEqual(f.unpinned_images([{"Names": ["a/b:1"], "Containers": 0}], ["a/b:1"]), [])
        self.assertEqual(f.unpinned_images(None, []), [])


if __name__ == "__main__":
    unittest.main()
