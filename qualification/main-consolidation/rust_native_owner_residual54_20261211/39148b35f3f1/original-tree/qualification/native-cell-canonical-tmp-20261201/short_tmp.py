"""Provide a short canonical private root without changing product path rules."""
import os
from pathlib import Path
import shutil
import stat
import tempfile


def inspect_root(path):
    path = Path(path)
    value = path.lstat()
    if not stat.S_ISDIR(value.st_mode) or path.resolve(strict=True) != path:
        raise ValueError("temporary root must be a canonical directory")
    if value.st_uid != os.geteuid():
        raise ValueError("temporary root is not owned by this process user")
    if stat.S_IMODE(value.st_mode) != 0o700:
        raise ValueError("temporary root permissions must be exactly 0700")
    if len(os.fsencode(path)) > 32:
        raise ValueError("temporary root exceeds the explicit 32-byte path budget")
    return dict(path=str(path), uid=value.st_uid, mode=oct(stat.S_IMODE(value.st_mode)),
                device=value.st_dev, inode=value.st_ino, path_bytes=len(os.fsencode(path)))


class OwnedTempRoot:
    def __init__(self, parent=None):
        # Resolve the known platform alias first, then reject noncanonical
        # caller-supplied parents rather than silently trusting a symlink.
        parent = Path("/tmp").resolve(strict=True) if parent is None else Path(parent)
        if parent.resolve(strict=True) != parent or not parent.is_dir():
            raise ValueError("temporary parent must be canonical")
        mode = parent.stat().st_mode
        if mode & stat.S_IWOTH and not mode & stat.S_ISVTX:
            raise ValueError("shared writable temporary parent must have the sticky bit")
        self.path = Path(tempfile.mkdtemp(prefix="hc-", dir=parent))
        try:
            self.created = inspect_root(self.path)
        except BaseException:
            self.path.rmdir()
            raise
        self.parent = dict(path=str(parent), canonical=True, mode=oct(stat.S_IMODE(mode)))
        self.previous = {}
        self.cleaned = False
        self.cleanup_error = None

    def __enter__(self):
        self.previous = {name: os.environ.get(name) for name in ("TMPDIR", "TMP", "TEMP")}
        for name in self.previous:
            os.environ[name] = str(self.path)
        return self

    def cleanup(self):
        current = inspect_root(self.path)
        if current != self.created:
            raise ValueError("owned temporary root changed; refusing cleanup")
        if not shutil.rmtree.avoids_symlink_attacks:
            raise RuntimeError("owned cleanup requires descriptor-safe rmtree")
        descriptor = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            root = os.fstat(descriptor)
            if (root.st_dev, root.st_ino, root.st_uid, stat.S_IMODE(root.st_mode)) != (
                self.created["device"], self.created["inode"], self.created["uid"], 0o700
            ):
                raise ValueError("owned temporary root changed; refusing cleanup")

            def walk_error(error):
                raise error

            # Repair only owner directory permissions after the original run.
            # Descriptor traversal skips symlinks; regular files, including
            # hard links to external files, require no permission changes.
            for _, _, _, directory in os.fwalk(
                ".", dir_fd=descriptor, follow_symlinks=False, onerror=walk_error
            ):
                value = os.fstat(directory)
                if value.st_uid != self.created["uid"] or value.st_dev != self.created["device"]:
                    raise ValueError("temporary descendant is not on the owned filesystem")
                mode = stat.S_IMODE(value.st_mode)
                writable = mode | stat.S_IWUSR | stat.S_IXUSR
                if writable != mode:
                    os.fchmod(directory, writable)
        finally:
            os.close(descriptor)
        if inspect_root(self.path) != self.created:
            raise ValueError("owned temporary root changed; refusing cleanup")
        shutil.rmtree(self.path)
        self.cleaned = True

    def __exit__(self, *exception):
        for name, value in self.previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        try:
            self.cleanup()
        except Exception as error:
            self.cleanup_error = repr(error)
            if exception[0] is None:
                raise
