"""quadlets: reads a directory of Podman quadlet files, so the files stay the one source of truth.

The Image= tag in a .container file is what gets pulled; the filenames are what become systemd services.
"""
import os

from ansible.errors import AnsibleLookupError
from ansible.plugins.lookup import LookupBase

DOCUMENTATION = r"""
name: quadlets
short_description: Image names or systemd service names from a directory of quadlet files
description:
  - Reads .network, .volume, .pod, .container and .kube files on the controller.
  - Services come back in start order (networks, volumes, pods, then containers).
options:
  _terms:
    description: One or more directories that hold quadlet files.
    required: true
  want:
    description: What to return.
    type: str
    default: services
    choices: [services, images, files]
"""

# Start order, and the suffix Podman adds to the unit name of each kind.
KIND_ORDER = ["network", "volume", "pod", "container", "kube"]
SUFFIX = {"network": "-network", "volume": "-volume", "pod": "-pod", "container": "", "kube": ""}


def parse_quadlet(filename, text):
    """One quadlet file -> {file, kind, service, image}. image is only read from [Container]."""
    stem, _, kind = filename.rpartition(".")
    image, section = "", ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] in "#;":
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
        elif kind == "container" and section == "Container" and line.startswith("Image="):
            image = line[len("Image="):].strip()
    return {"file": filename, "kind": kind, "service": stem + SUFFIX[kind] + ".service", "image": image}


def order(items):
    """Sort by start order, then by name, so output is stable."""
    return sorted(items, key=lambda i: (KIND_ORDER.index(i["kind"]), i["file"]))


def read_dir(directory):
    items = []
    for name in sorted(os.listdir(directory)):
        if name.rpartition(".")[2] not in KIND_ORDER:
            continue
        with open(os.path.join(directory, name), encoding="utf-8") as handle:
            items.append(parse_quadlet(name, handle.read()))
    return order(items)


def pick(items, want):
    if want == "images":
        return list(dict.fromkeys(i["image"] for i in items if i["image"]))
    if want == "files":
        return [i["file"] for i in items]
    return [i["service"] for i in items]


class LookupModule(LookupBase):
    def run(self, terms, variables=None, **kwargs):
        self.set_options(var_options=variables, direct=kwargs)
        want = self.get_option("want")
        result = []
        for term in terms:
            if not os.path.isdir(term):
                raise AnsibleLookupError("quadlets: %s is not a directory" % term)
            result.extend(pick(read_dir(term), want))
        return result
