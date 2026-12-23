"""Exclusive byte copies of frozen harness and named warm cache; never install."""
import hashlib
import os
from pathlib import Path
import stat
from bounded_process import identity, write_json


def checked(path, pin):
    item = identity(path)
    if item["bytes"] != pin["bytes"] or item["sha256"] != pin["sha256"]:
        raise ValueError("PINNED_SOURCE_CHANGED:" + str(path))
    return item


def relative(name):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("RELATIVE_PATH_REQUIRED")
    return path


def copy_regular(source, target, guard, meter, pin=None):
    guard.check()
    before = source.stat(follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode) or before.st_size > 268435456:
        raise ValueError("REGULAR_BOUNDED_SOURCE_REQUIRED:" + str(source))
    if meter["bytes"] + before.st_size > 2147483648 or meter["files"] >= 30000:
        raise ValueError("COPY_CAP")
    target.parent.mkdir(parents=True, exist_ok=True)
    digest, count = hashlib.sha256(), 0
    with source.open("rb") as src, target.open("xb") as dst:
        while True:
            guard.check()
            block = src.read(1048576)
            if not block:
                break
            count += len(block)
            if count > before.st_size:
                raise ValueError("SOURCE_GREW_DURING_COPY")
            digest.update(block)
            dst.write(block)
        dst.flush()
        os.fsync(dst.fileno())
    after = source.stat(follow_symlinks=False)
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode")
    if any(getattr(before, key) != getattr(after, key) for key in fields) or count != before.st_size:
        raise ValueError("SOURCE_CHANGED_DURING_COPY")
    item = dict(source=str(source), target=str(target), bytes=count, sha256=digest.hexdigest())
    if pin is not None and (count != pin["bytes"] or item["sha256"] != pin["sha256"]):
        raise ValueError("COPY_IDENTITY_MISMATCH")
    os.chmod(target, stat.S_IMODE(before.st_mode) & 0o777)
    meter["bytes"] += count
    meter["files"] += 1
    return item


def copy_harness(config, manifest, prepared, root, guard):
    original, target = Path(config["harness_root"]), root/"harness"
    target.mkdir(exist_ok=False)
    meter, records = dict(bytes=0, files=0), []
    for pin in manifest["files"]:
        name = relative(pin["path"])
        records.append(copy_regular(original/name, target/name, guard, meter, pin))
    for name, pin in (("SOURCE_MANIFEST.json", config["harness_manifest"]),
                      ("prepared_v1/PREPARED.json", config["prepared"])):
        records.append(copy_regular(original/name, target/name, guard, meter, pin))
    for pin in prepared["files"]:
        name = Path("prepared_v1")/relative(pin["path"])
        records.append(copy_regular(original/name, target/name, guard, meter, pin))
    return dict(meter=meter, files=records)


def copy_cache(config, root, guard):
    source, target = Path(config["cache_source"]), root/"cargo_home"
    target.mkdir(exist_ok=False)
    meter, records = dict(bytes=0, files=0), []
    for leaf in ("registry", "git"):
        origin = source/leaf
        if not origin.is_dir() or origin.is_symlink():
            raise ValueError("CACHE_DIRECTORY_MISSING")
        for directory, children, names in os.walk(origin, followlinks=False):
            guard.check()
            children.sort()
            names.sort()
            current = Path(directory)
            destination = target/current.relative_to(source)
            destination.mkdir(parents=True, exist_ok=True)
            for name in children + names:
                path, output = current/name, destination/name
                if path.is_symlink():
                    link = os.readlink(path)
                    if os.path.isabs(link) or not path.resolve().is_relative_to(source.resolve()):
                        raise ValueError("CACHE_SYMLINK_ESCAPES_SOURCE")
                    if meter["files"] >= 30000:
                        raise ValueError("COPY_FILE_CAP")
                    os.symlink(link, output)
                    records.append(dict(source=str(path), target=str(output), symlink=link))
                    meter["files"] += 1
                elif path.is_file():
                    records.append(copy_regular(path, output, guard, meter))
                elif not path.is_dir():
                    raise ValueError("CACHE_SPECIAL_FILE")
    write_json(root/"CACHE_COPY.json", dict(meter=meter, files=records,
        root_credentials_and_config_copied=False, network_downloads=0))
    return meter
