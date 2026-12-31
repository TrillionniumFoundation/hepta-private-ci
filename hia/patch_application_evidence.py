"""Retain natural application fixtures without following or extracting their links."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tarfile

import qualification_custody as custody


def open_directory(root):
    root = Path(root)
    custody.require(root.is_absolute() and ".." not in root.parts, "work root must be canonical")
    descriptor = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in root.parts[1:]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def inventory(root, archive=None):
    descriptor = open_directory(root)
    try:
        entries = {}

        def walk(directory, parent):
            for name in sorted(os.listdir(directory)):
                relative = (parent / name).as_posix()
                before = os.stat(name, dir_fd=directory, follow_symlinks=False)
                row = {"mode": stat.S_IMODE(before.st_mode)}
                info = tarfile.TarInfo(relative)
                info.mode = row["mode"]
                if stat.S_ISLNK(before.st_mode):
                    target = os.readlink(name, dir_fd=directory)
                    raw = os.fsencode(target)
                    row.update(kind="symlink", target=target, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
                    info.type, info.linkname = tarfile.SYMTYPE, target
                    if archive is not None:
                        archive.addfile(info)
                elif stat.S_ISDIR(before.st_mode):
                    child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
                    try:
                        observed = os.fstat(child)
                        custody.require((observed.st_dev, observed.st_ino) == (before.st_dev, before.st_ino),
                                        "work directory changed before capture")
                        row.update(kind="directory", bytes=0)
                        info.type = tarfile.DIRTYPE
                        if archive is not None:
                            archive.addfile(info)
                        walk(child, parent / name)
                    finally:
                        os.close(child)
                else:
                    custody.require(stat.S_ISREG(before.st_mode), "unsupported work evidence object")
                    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
                    with os.fdopen(fd, "rb") as stream:
                        opened = os.fstat(stream.fileno())
                        custody.require((opened.st_dev, opened.st_ino, opened.st_mode, opened.st_size) ==
                                        (before.st_dev, before.st_ino, before.st_mode, before.st_size),
                                        "work file changed before capture")
                        digest = hashlib.sha256()
                        class Reader:
                            def read(self, size):
                                raw = stream.read(size)
                                digest.update(raw)
                                return raw
                        reader = Reader()
                        if archive is None:
                            while reader.read(1024 * 1024):
                                pass
                        else:
                            info.size = before.st_size
                            archive.addfile(info, reader)
                        after = os.fstat(stream.fileno())
                        custody.require((opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) ==
                                        (after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                                        "work file changed during capture")
                        row.update(kind="file", bytes=before.st_size, sha256=digest.hexdigest())
                after = os.stat(name, dir_fd=directory, follow_symlinks=False)
                custody.require((before.st_dev, before.st_ino, before.st_mode, before.st_size,
                                 before.st_mtime_ns, before.st_ctime_ns) ==
                                (after.st_dev, after.st_ino, after.st_mode, after.st_size,
                                 after.st_mtime_ns, after.st_ctime_ns), "work entry changed during capture")
                entries[relative] = row
        walk(descriptor, PurePosixPath())
        custody.require(entries, "application work evidence is empty")
        return dict(sorted(entries.items()))
    finally:
        os.close(descriptor)


def verify(archive, entries):
    observed = set()
    options = {"fileobj": archive} if hasattr(archive, "read") else {"name": archive}
    with tarfile.open(mode="r|gz", **options) as bundle:
        for member in bundle:
            name = member.name
            relative = PurePosixPath(name)
            custody.require(not relative.is_absolute() and ".." not in relative.parts
                            and relative.as_posix() == name and name in entries and name not in observed,
                            "unexpected or duplicate application evidence member")
            row = entries[name]
            custody.require(member.mode == row["mode"], "application evidence mode differs")
            if row["kind"] == "file":
                custody.require(member.isfile() and member.size == row["bytes"], "application file size/type differs")
                with bundle.extractfile(member) as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                custody.require(digest == row["sha256"], "application evidence bytes differ")
            elif row["kind"] == "symlink":
                raw = os.fsencode(member.linkname)
                custody.require(member.issym() and member.size == 0 and member.linkname == row["target"]
                                and len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                                "application natural link differs")
            else:
                custody.require(row["kind"] == "directory" and member.isdir()
                                and member.size == row["bytes"] == 0,
                                "application directory differs")
            observed.add(name)
    custody.require(observed == set(entries), "application evidence archive is incomplete")


def freeze(root, archive, manifest, record):
    root, archive, manifest = Path(root), Path(archive), Path(manifest)
    custody.require(all(path.is_absolute() and not path.is_relative_to(root)
                        and path.parent.resolve(strict=True) == path.parent for path in (archive, manifest)),
                    "application evidence archive must be outside its work directory")
    custody.require(archive.parent == manifest.parent and archive != manifest,
                    "application archive and inventory need distinct names in one evidence directory")
    before = inventory(root)
    parent = open_directory(archive.parent)
    def check_parent():
        current = open_directory(archive.parent)
        try:
            first, last = os.fstat(parent), os.fstat(current)
            custody.require((first.st_dev, first.st_ino) == (last.st_dev, last.st_ino),
                            "application output directory changed")
        finally:
            os.close(current)
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    try:
        with os.fdopen(os.open(archive.name, flags, 0o666, dir_fd=parent), "w+b") as output:
            with tarfile.open(fileobj=output, mode="w:gz", compresslevel=1) as bundle:
                captured = inventory(root, bundle)
            output.flush()
            os.fsync(output.fileno())
            custody.require(before == captured == inventory(root), "application evidence census changed")
            output.seek(0)
            verify(output, before)
            output.seek(0)
            archived = {"path": str(archive), "bytes": os.fstat(output.fileno()).st_size,
                        "sha256": hashlib.file_digest(output, "sha256").hexdigest(),
                        "mode": stat.S_IMODE(os.fstat(output.fileno()).st_mode)}
        check_parent()
        raw = (json.dumps(before, indent=2) + "\n").encode()
        with os.fdopen(os.open(manifest.name, flags, 0o666, dir_fd=parent), "w+b") as output:
            output.write(raw)
            output.flush()
            os.fsync(output.fileno())
            output.seek(0)
            custody.require(output.read() == raw, "application inventory readback differs")
            indexed = {"path": str(manifest), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                       "mode": stat.S_IMODE(os.fstat(output.fileno()).st_mode)}
        os.fsync(parent)
        check_parent()
        custody.require(record(archive) == archived and record(manifest) == indexed,
                        "application output identity differs from anchored files")
        check_parent()
        return {"root": str(root), "archive": archived, "inventory": indexed,
                "members": len(before), "all_members_read_back": True, "links_followed": False}
    finally:
        os.close(parent)
