"""Verify every checkout file against the fixed Git object identities."""
from hashlib import sha1, sha256
import os
from pathlib import Path
import stat

EXPECTED_FILES = 4515
EXPECTED_BYTES = 133077868
MAX_FILE_BYTES = 16 << 20

def verify(repo, raw, remaining):
    repo = Path(repo)
    if not raw.endswith(b"\0"):
        raise ValueError("ls-tree output is not complete NUL framing")
    entries = raw[:-1].split(b"\0")
    if len(entries) != EXPECTED_FILES:
        raise ValueError("fixed tree file count differs")
    expected, rows, total = {}, {}, 0
    for record in entries:
        fields, name_bytes = record.split(b"\t", 1)
        mode, kind, object_id = fields.decode("ascii").split(" ")
        name = name_bytes.decode("utf-8")
        parts = name.split("/")
        if (mode not in ("100644", "100755") or kind != "blob"
                or len(object_id) != 40 or any(c not in "0123456789abcdef" for c in object_id)
                or any(p in ("", ".", "..") or p.casefold() == ".git" for p in parts)
                or "\\" in name or name in expected):
            raise ValueError("unsupported or unsafe fixed Git tree member")
        expected[name] = (mode, object_id)
    observed = set()
    for directory, dirs, names in os.walk(repo, followlinks=False):
        if Path(directory) == repo:
            dirs[:] = [name for name in dirs if name != ".git"]
        for name in dirs:
            if (Path(directory) / name).is_symlink():
                raise ValueError("checkout directory is a symlink")
        for name in names:
            observed.add((Path(directory) / name).relative_to(repo).as_posix())
    if observed != set(expected):
        raise ValueError("checkout contains missing or extra regular paths")
    for name in sorted(expected):
        remaining()
        mode, object_id = expected[name]
        path = repo / name
        before = path.lstat()
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_size > MAX_FILE_BYTES
                or bool(before.st_mode & 0o111) != (mode == "100755")):
            raise ValueError("checkout file type, size, link or executable mode differs")
        git_digest = sha1(b"blob " + str(before.st_size).encode() + b"\0")
        digest, count = sha256(), 0
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            opened = os.fstat(fd)
            if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
                raise ValueError("checkout file identity changed before opening")
            while block := os.read(fd, 1 << 20):
                remaining()
                git_digest.update(block)
                digest.update(block)
                count += len(block)
            after = os.fstat(fd)
        finally:
            os.close(fd)
        if (count != before.st_size or git_digest.hexdigest() != object_id
                or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) !=
                   (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)):
            raise ValueError("tracked original bytes differ from fixed Git blob")
        total += count
        rows[name] = {"mode": mode, "git_blob": object_id,
                      "bytes": count, "sha256": digest.hexdigest()}
    if total != EXPECTED_BYTES:
        raise ValueError("fixed tree aggregate byte count differs")
    return {"files": rows, "tracked_files": len(rows), "tracked_bytes": total,
            "unexpected_checkout_paths": 0, "symlinks_or_submodules": 0,
            "method": "Git blob header+file SHA1 and independent retained SHA256"}

def base_sources(rows, expectations):
    result = {}
    for path, wanted in expectations.items():
        actual = rows[path]
        for key in ("bytes", "sha256", "git_blob"):
            if actual[key] != wanted[key]:
                raise ValueError("previously reviewed HIA base source differs")
        result[path] = actual
    return result
