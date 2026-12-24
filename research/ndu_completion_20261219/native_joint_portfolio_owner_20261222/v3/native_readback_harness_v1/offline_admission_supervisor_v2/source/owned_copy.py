"""Exclusive byte copies of frozen harness and named warm cache; never install."""
import hashlib
import json
import lzma
import traceback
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
    destination = identity(target)
    if destination["bytes"] != count or destination["sha256"] != item["sha256"]:
        raise ValueError("DESTINATION_READBACK_MISMATCH")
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
    pin = config["cache_input_manifest"]
    checked(Path(pin["path"]), pin)
    packed = Path(pin["path"]).read_bytes()
    decoder = lzma.LZMADecompressor()
    data = decoder.decompress(packed, max_length=1048577)
    if len(data) > 1048576 or not decoder.eof or decoder.unused_data:
        raise ValueError("CACHE_MANIFEST_DECOMPRESSION_CAP")
    if hashlib.sha256(data).hexdigest() != pin["plaintext_sha256"]:
        raise ValueError("CACHE_MANIFEST_PLAINTEXT_IDENTITY")
    selected = json.loads(data)
    if (selected["failure"] is not None or selected["source_root"] != str(source)
            or selected["native_lock_sha256"] != config["native_lock_sha256"]
            or selected["total_files"] != 2511 or selected["total_bytes"] != 411184266
            or len(selected["files"]) != 2511
            or any(item["kind"] != "file" for item in selected["files"])):
        raise ValueError("FIXED_CACHE_SELECTION_REQUIRED")
    target.mkdir(exist_ok=False)
    for name in ("registry/src", "git/checkouts"):
        (target/name).mkdir(parents=True, exist_ok=False)
    meter, records = dict(bytes=0, files=0), []
    write_json(root/"CACHE_SELECTION.json", dict(manifest=pin, files=2511, bytes=411184266,
        source=str(source), excluded=["registry/src", "git/checkouts"],
        maximum_files=30000, maximum_bytes=2147483648, limits_raised=False))
    current, output = None, None
    journal = (root/"CACHE_PROGRESS.jsonl").open("x")
    def event(value):
        journal.write(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n")
        journal.flush()
        os.fsync(journal.fileno())
    try:
        for current in selected["files"]:
            name = relative(current["relative"])
            if not any(str(name).startswith(prefix + "/") for prefix in selected["prefixes"]):
                raise ValueError("CACHE_FILE_OUTSIDE_FIXED_PREFIX")
            path, output = source/name, target/name
            if stat.S_IMODE(path.stat(follow_symlinks=False).st_mode) != current["mode"]:
                raise ValueError("CACHE_SOURCE_MODE_CHANGED")
            event(dict(status="reserved", relative=str(name), expected_bytes=current["bytes"],
                       completed_meter=meter.copy()))
            item = copy_regular(path, output, guard, meter, current)
            records.append(item)
            event(dict(status="completed", relative=str(name), sha256=item["sha256"],
                       completed_meter=meter.copy()))
        if meter != dict(bytes=411184266, files=2511):
            raise ValueError("CACHE_SELECTION_TOTAL_MISMATCH")
    except Exception as error:
        partial = output.stat().st_size if output is not None and output.exists() else None
        write_json(root/"CACHE_COPY_FAILURE.json", dict(type=type(error).__name__, message=str(error),
            traceback=traceback.format_exc(), current=current, completed_meter=meter.copy(),
            partial_target=None if output is None else str(output), partial_target_bytes=partial))
        raise
    finally:
        journal.flush()
        os.fsync(journal.fileno())
        journal.close()
    write_json(root/"CACHE_COPY.json", dict(meter=meter, files=records, input_manifest=pin,
        root_credentials_and_config_copied=False, network_downloads=0,
        registry_source_copy=False, git_checkout_copy=False, destination_readback=True))
    return meter
