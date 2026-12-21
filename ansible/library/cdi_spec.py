#!/usr/bin/python3
"""cdi_spec: keeps the NVIDIA CDI spec equal to what `nvidia-ctk cdi generate` produces now, so it can't go stale after a driver update."""
import os
import tempfile

from ansible.module_utils.basic import AnsibleModule

DOCUMENTATION = r"""
module: cdi_spec
short_description: Keep the NVIDIA CDI spec current
description:
  - Generates the spec to a temporary file, compares it with the installed one, and replaces it only if it differs.
  - Fails with a clear message when the driver is not loaded (for example before the first reboot).
options:
  path: {type: path, default: /etc/cdi/nvidia.yaml, description: Where the spec is installed.}
"""


def read_text(path):
    """Contents of path, or '' if it does not exist."""
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except FileNotFoundError:
        return ""


def differs(existing, generated):
    return existing != generated


def main():
    m = AnsibleModule(argument_spec={"path": {"type": "path", "default": "/etc/cdi/nvidia.yaml"}},
                      supports_check_mode=True)
    path = m.params["path"]
    ctk = m.get_bin_path("nvidia-ctk", required=True)

    fd, tmp = tempfile.mkstemp(suffix=".yaml")   # the extension tells nvidia-ctk which format to write
    os.close(fd)
    try:
        rc, _, err = m.run_command([ctk, "cdi", "generate", "--output=" + tmp])
        if rc != 0:
            m.fail_json(msg="nvidia-ctk cdi generate failed. Is the NVIDIA driver loaded? "
                            "After installing akmod-nvidia, reboot and run again.", stderr=err.strip())
        generated, existing = read_text(tmp), read_text(path)
        changed = differs(existing, generated)
        if changed and not m.check_mode:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            os.chmod(tmp, 0o644)
            m.atomic_move(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    m.exit_json(changed=changed, path=path, diff={"before": existing, "after": generated})


if __name__ == "__main__":
    main()
