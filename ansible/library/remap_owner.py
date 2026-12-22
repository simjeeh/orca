#!/usr/bin/python3
"""remap_owner: re-owns every file under a path by mapping uid/gid ranges, e.g. from one rootless user's ids to another's."""
import os

from ansible.module_utils.basic import AnsibleModule

DOCUMENTATION = r"""
module: remap_owner
short_description: Re-own a directory tree by mapping uid and gid ranges
description:
  - Walks the tree under path, without following symlinks, and maps each entry's uid and gid with the same ranges.
  - Ids outside every range are left alone, so a second run changes nothing. Check mode reports what would change.
options:
  path: {type: path, required: true, description: Directory to walk; it is included itself.}
  maps:
    type: list
    elements: dict
    required: true
    description: "Ranges as {from, to, count}: ids from .. from+count-1 become to .. to+count-1."
"""


def normalize(maps):
    """Integers, and every source and target range disjoint from every other (otherwise a re-run could move ids again)."""
    out = []
    for m in maps:
        try:
            n = {k: int(m[k]) for k in ("from", "to", "count")}
        except (KeyError, TypeError, ValueError):
            raise ValueError("each map needs integer from, to and count: %r" % (m,))
        if n["from"] < 0 or n["to"] < 0 or n["count"] < 1:
            raise ValueError("from and to must be >= 0 and count >= 1: %r" % (m,))
        out.append(n)
    spans = [(m["from"], m["from"] + m["count"]) for m in out] + [(m["to"], m["to"] + m["count"]) for m in out]
    for i, a in enumerate(spans):
        for b in spans[i + 1:]:
            if a[0] < b[1] and b[0] < a[1]:
                raise ValueError("id ranges overlap: %d-%d and %d-%d" % (a[0], a[1] - 1, b[0], b[1] - 1))
    return out


def remap_id(value, maps):
    for m in maps:
        if m["from"] <= value < m["from"] + m["count"]:
            return value - m["from"] + m["to"]
    return value


def plan(entries, maps):
    """entries: (path, uid, gid). Returns (path, uid, gid, new_uid, new_gid) for the ones that change."""
    changes = []
    for path, uid, gid in entries:
        nu, ng = remap_id(uid, maps), remap_id(gid, maps)
        if (nu, ng) != (uid, gid):
            changes.append((path, uid, gid, nu, ng))
    return changes


def summarize(changes):
    """'old_uid:old_gid -> new_uid:new_gid' -> count."""
    counts = {}
    for _, uid, gid, nu, ng in changes:
        key = "%d:%d -> %d:%d" % (uid, gid, nu, ng)
        counts[key] = counts.get(key, 0) + 1
    return counts


def walk(top):
    st = os.lstat(top)
    yield top, st.st_uid, st.st_gid
    for root, dirs, files in os.walk(top, followlinks=False):
        for name in dirs + files:
            p = os.path.join(root, name)
            st = os.lstat(p)
            yield p, st.st_uid, st.st_gid


def main():
    m = AnsibleModule(argument_spec={"path": {"type": "path", "required": True},
                                     "maps": {"type": "list", "elements": "dict", "required": True}},
                      supports_check_mode=True)
    path = m.params["path"]
    if not os.path.isdir(path):
        m.fail_json(msg="%s is not a directory" % path)
    try:
        maps = normalize(m.params["maps"])
    except ValueError as e:
        m.fail_json(msg=str(e))
    entries = list(walk(path))
    changes = plan(entries, maps)
    if changes and not m.check_mode:
        for p, _, _, nu, ng in changes:
            os.lchown(p, nu, ng)
    summary = summarize(changes)
    verb = "would change" if m.check_mode else "changed"
    msg = "%d of %d entries %s owner%s" % (len(changes), len(entries), verb,
                                          (": " + ", ".join("%s (%d)" % kv for kv in sorted(summary.items()))) if summary else "")
    m.exit_json(changed=bool(changes), msg=msg, changed_count=len(changes), total=len(entries), summary=summary,
                diff={"before": "%d entries with old owners\n" % len(changes), "after": msg + "\n"})


if __name__ == "__main__":
    main()
