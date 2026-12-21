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


class FilterModule:
    def filters(self):
        return {"under": under, "data_dirs": data_dirs}
