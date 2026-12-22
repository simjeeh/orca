#!/usr/bin/python3
"""tailscale_serve: keeps one tailnet-only TCP forward in `tailscale serve`, changing it only when it differs."""
import json

from ansible.module_utils.basic import AnsibleModule

DOCUMENTATION = r"""
module: tailscale_serve
short_description: Keep a tailnet-only TCP forward in tailscale serve
description:
  - Reads C(tailscale serve status --json) and adds, replaces or removes one raw TCP forwarder, like
    C(tailscale serve --bg --tcp=PORT tcp://TARGET). Other serve entries are left alone. C(--bg) keeps it across reboots.
options:
  port: {type: int, required: true, description: Port on the device's tailnet address.}
  target: {type: str, description: "Local host:port to forward to, e.g. 127.0.0.1:11434. Needed for state=present."}
  state: {type: str, default: present, choices: [present, absent]}
"""


def current_forward(config, port):
    """The TCPForward target for port in a `serve status --json` config, or None."""
    handler = ((config or {}).get("TCP") or {}).get(str(port)) or {}
    return handler.get("TCPForward") or None


def decide(current, target, state):
    """'add', 'replace', 'remove' or None (nothing to do)."""
    if state == "present":
        if current == target:
            return None
        return "replace" if current else "add"
    return "remove" if current else None


def main():
    m = AnsibleModule(argument_spec={"port": {"type": "int", "required": True},
                                     "target": {"type": "str"},
                                     "state": {"type": "str", "default": "present", "choices": ["present", "absent"]}},
                      required_if=[("state", "present", ("target",))], supports_check_mode=True)
    ts = m.get_bin_path("tailscale", required=True)
    port, target, state = m.params["port"], m.params["target"], m.params["state"]

    rc, out, err = m.run_command([ts, "serve", "status", "--json"])
    if rc != 0:
        m.fail_json(msg="tailscale serve status failed: %s" % (err or out).strip())
    try:
        config = json.loads(out) if out.strip() else {}
    except ValueError:
        m.fail_json(msg="could not read tailscale serve status --json", output=out[:500])

    current = current_forward(config, port)
    action = decide(current, target, state)
    if action and not m.check_mode:
        steps = []
        if action in ("replace", "remove"):
            steps.append([ts, "serve", "--tcp=%d" % port, "off"])
        if action in ("add", "replace"):
            steps.append([ts, "serve", "--bg", "--tcp=%d" % port, "tcp://%s" % target])
        for cmd in steps:
            rc, out, err = m.run_command(cmd)
            if rc != 0:
                m.fail_json(msg="%s failed: %s" % (" ".join(cmd[1:]), (err or out).strip()))

    after = target if state == "present" else None
    m.exit_json(changed=bool(action), action=action, port=port, before=current, after=after,
                diff={"before": "tcp:%d -> %s\n" % (port, current or "nothing"),
                      "after": "tcp:%d -> %s\n" % (port, after or "nothing")})


if __name__ == "__main__":
    main()
