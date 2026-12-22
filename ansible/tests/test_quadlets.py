import pathlib
import unittest

import helpers

q = helpers.load("lookup_plugins/quadlets.py", "quadlets_lookup")

CONTAINER = """[Unit]
Description=x
[Container]
# https://example.invalid/tags
Image=docker.io/ollama/ollama:0.20.5
ContainerName=a
[Service]
Image=not-this-one
"""


class ParseTests(unittest.TestCase):
    def test_container_image_and_service(self):
        item = q.parse_quadlet("ollama.container", CONTAINER)
        self.assertEqual(item["image"], "docker.io/ollama/ollama:0.20.5")
        self.assertEqual(item["service"], "ollama.service")

    def test_image_outside_container_section_is_ignored(self):
        item = q.parse_quadlet("x.container", "[Service]\nImage=nope\n")
        self.assertEqual(item["image"], "")

    def test_pod_service_has_pod_suffix(self):
        self.assertEqual(q.parse_quadlet("ollama.pod", "[Pod]\n")["service"], "ollama-pod.service")

    def test_pods_start_before_containers(self):
        items = [q.parse_quadlet(n, "") for n in ("b.container", "a.container", "a.pod")]
        self.assertEqual([i["file"] for i in q.order(items)], ["a.pod", "a.container", "b.container"])

    def test_files_come_back_in_start_order(self):
        items = [q.parse_quadlet(n, "") for n in ("b.container", "a.pod", "a.container")]
        self.assertEqual(q.pick(q.order(items), "files"), ["a.pod", "a.container", "b.container"])

    def test_images_are_deduplicated_and_blanks_dropped(self):
        items = [{"image": "a:1"}, {"image": ""}, {"image": "a:1"}, {"image": "b:2"}]
        self.assertEqual(q.pick(items, "images"), ["a:1", "b:2"])


class RepoPolicyTests(unittest.TestCase):
    """Every quadlet in the repo must pin its image to a real tag, so upgrades happen through git."""

    def test_all_images_are_pinned(self):
        files = list((helpers.ROOT / "roles").glob("*/files/quadlets"))
        self.assertTrue(files, "no quadlet directories found")
        for directory in files:
            for item in q.read_dir(str(directory)):
                if item["kind"] != "container":
                    continue
                with self.subTest(item["file"]):
                    tag = item["image"].rsplit(":", 1)[-1] if ":" in item["image"].rsplit("/", 1)[-1] else ""
                    self.assertTrue(tag, "image has no tag")
                    self.assertNotEqual(tag, "latest")

    def test_nothing_is_published_on_the_lan(self):
        """Ports are published on 127.0.0.1 and reach your devices through tailscale serve."""
        for path in (helpers.ROOT / "roles").glob("*/files/quadlets/*"):
            for line in path.read_text().splitlines():
                if line.strip().startswith("PublishPort="):
                    with self.subTest("%s: %s" % (path.name, line.strip())):
                        self.assertTrue(line.split("=", 1)[1].strip().startswith("127.0.0.1:"),
                                        "publish on 127.0.0.1 and list the port in host_vars' *_tailnet_ports")


if __name__ == "__main__":
    unittest.main()
