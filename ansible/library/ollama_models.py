#!/usr/bin/python3
"""ollama_models: makes the models in an Ollama container match a list, pulling or removing only the difference."""
import time

from ansible.module_utils.basic import AnsibleModule

DOCUMENTATION = r"""
module: ollama_models
short_description: Keep the models in an Ollama container equal to a list
description:
  - Runs `podman exec <container> ollama ...` as the user running the task.
  - Pulls missing models and, with prune, removes models that are not in the list.
options:
  container: {type: str, default: ollama-ollama, description: Name of the running Ollama container.}
  models: {type: list, elements: str, required: true, description: "Model names, for example gemma4:e4b."}
  prune: {type: bool, default: true, description: Remove models that are not in the list.}
  wait: {type: int, default: 120, description: Seconds to wait for Ollama to answer (ignored in check mode).}
"""


def normalize(name):
    """'llama3' and 'llama3:latest' are the same model; a registry path may contain colons before the tag."""
    name = name.strip()
    return name if ":" in name.rsplit("/", 1)[-1] else name + ":latest"


def parse_list(text):
    """Model names from `ollama list` output: first column, header row skipped."""
    names = []
    for line in text.splitlines():
        parts = line.split()
        if parts and parts[0] != "NAME":
            names.append(normalize(parts[0]))
    return names


def decide(current, want, prune=True):
    """(to_pull, to_remove) so that `current` becomes `want`. Order of `want` is kept."""
    wanted = list(dict.fromkeys(normalize(m) for m in want))
    have = set(current)
    to_pull = [m for m in wanted if m not in have]
    to_remove = sorted(have - set(wanted)) if prune else []
    return to_pull, to_remove


def main():
    m = AnsibleModule(
        argument_spec={
            "container": {"type": "str", "default": "ollama-ollama"},
            "models": {"type": "list", "elements": "str", "required": True},
            "prune": {"type": "bool", "default": True},
            "wait": {"type": "int", "default": 120},
        },
        supports_check_mode=True,
    )
    podman = m.get_bin_path("podman", required=True)
    container = m.params["container"]

    def ollama(*args):
        return m.run_command([podman, "exec", container, "ollama"] + list(args))

    deadline = time.time() + (0 if m.check_mode else m.params["wait"])
    while True:
        rc, out, err = ollama("list")
        if rc == 0 or time.time() >= deadline:
            break
        time.sleep(2)
    if rc != 0 and not m.check_mode:
        m.fail_json(msg="ollama did not answer in %ss: %s" % (m.params["wait"], err.strip()))
    if rc != 0:
        m.warn("ollama is not running, so check mode assumes it has no models yet")
        out = ""

    current = parse_list(out)
    to_pull, to_remove = decide(current, m.params["models"], m.params["prune"])
    changed = bool(to_pull or to_remove)

    if changed and not m.check_mode:
        for model in to_remove:
            rc, _, err = ollama("rm", model)
            if rc != 0:
                m.fail_json(msg="ollama rm %s failed: %s" % (model, err.strip()))
        for model in to_pull:
            rc, _, err = ollama("pull", model)
            if rc != 0:
                m.fail_json(msg="ollama pull %s failed: %s" % (model, err.strip()))

    after = sorted((set(current) - set(to_remove)) | set(to_pull))
    m.exit_json(
        changed=changed, pulled=to_pull, removed=to_remove,
        diff={"before": {"models": sorted(current)}, "after": {"models": after}},
    )


if __name__ == "__main__":
    main()
