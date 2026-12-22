"""Filters for the podman app roles: pure functions that build lists of paths."""
import posixpath

from ansible.errors import AnsibleFilterError


def _check(name):
    if not name or name.startswith("/") or ".." in name.split("/"):
        raise AnsibleFilterError("expected a relative path without '..', got %r" % (name,))
    return name


def under(base, names):
    """Join each name under base: ('/home/x', ['.config']) -> ['/home/x/.config']."""
    return [posixpath.join(base, _check(n)) for n in names]


def data_dirs(root, subdirs):
    """The directories an app needs: its root, its .data folder, and one folder per subdir."""
    data = posixpath.join(root, ".data")
    return [root, data] + under(data, subdirs)


def missing_secrets(wanted, existing_names):
    """The wanted {name, prompt} entries whose name is not among the existing secret names."""
    have = {n.strip() for n in existing_names if n.strip()}
    return [w for w in wanted if w["name"] not in have]


def empty_answers(registered):
    """Names of secrets that were asked for but got an empty answer. Never returns the answers themselves."""
    names = []
    for r in (registered or {}).get("results", []):
        if r.get("skipped"):
            continue
        answer = r.get("user_input", "")
        if isinstance(answer, bytes):
            answer = answer.decode("utf-8", "replace")
        if not str(answer).strip():
            names.append(r["item"]["name"])
    return names


class FilterModule:
    def filters(self):
        return {"under": under, "data_dirs": data_dirs,
                "missing_secrets": missing_secrets, "empty_answers": empty_answers}
