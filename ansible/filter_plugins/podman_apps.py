"""Filters for the podman app roles: pure functions that build lists of paths."""
import posixpath
from collections.abc import Mapping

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


def owned_data_dirs(root, subdirs, app_uid, subid_start, subid_count=65536):
    """[{path, uid}] for an app's data folders. A subdir is a name (owned by the container's root, which is the app user)
    or {name, uid}: owned by that uid inside the container, i.e. subid_start + uid - 1 on the host."""
    app_uid, subid_start, subid_count = int(app_uid), int(subid_start), int(subid_count)
    data = posixpath.join(root, ".data")
    out = [{"path": root, "uid": app_uid}, {"path": data, "uid": app_uid}]
    for entry in subdirs:
        if isinstance(entry, str):
            name, inner = entry, 0
        elif isinstance(entry, Mapping) and "name" in entry:
            name, inner = entry["name"], int(entry.get("uid", 0))
        else:
            raise AnsibleFilterError("expected a folder name or {name, uid}, got %r" % (entry,))
        if not 0 <= inner <= subid_count:
            raise AnsibleFilterError("uid %d inside the container is outside the app's %d mapped ids" % (inner, subid_count))
        host = app_uid if inner == 0 else subid_start + inner - 1
        out.append({"path": posixpath.join(data, _check(name)), "uid": host})
    return out


def unpinned_images(images, pinned, keep_prefixes=("localhost/podman-pause",)):
    """Names of local images to remove, from `podman images --format json`: tagged, used by no container,
    and none of their names pinned by a quadlet. The pod infra image (localhost/podman-pause) is always kept."""
    pinned = set(pinned)
    out = []
    for image in images or []:
        names = image.get("Names") or []
        if not names or int(image.get("Containers") or 0) > 0:
            continue
        if any(n in pinned or n.startswith(tuple(keep_prefixes)) for n in names):
            continue
        out.extend(names)
    return out


class FilterModule:
    def filters(self):
        return {"under": under, "data_dirs": data_dirs,
                "missing_secrets": missing_secrets, "empty_answers": empty_answers,
                "owned_data_dirs": owned_data_dirs, "unpinned_images": unpinned_images}
