"""Source snapshots and independently attempted complete-prefix preservation."""
import hashlib
import json
from pathlib import Path
import zipfile
from checked_io import report_error, write_bytes, write_json as write


def record(path):
    data = Path(path).read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def checked_manifest(root, filename, expected):
    root = Path(root).resolve()
    raw = (root/filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("The approved manifest identity differs")
    files = json.loads(raw)["files"]
    for name, wanted in files.items():
        path = root/name
        if path.is_symlink() or not path.resolve().is_relative_to(root) or record(path) != wanted:
            raise ValueError("A frozen source/original member differs: "+name)
    return files


def copy_members(root, target, files, manifest_name):
    target.mkdir(parents=True, exist_ok=False)
    for name in [*files, manifest_name]:
        source, destination = root/name, target/name
        destination.parent.mkdir(parents=True, exist_ok=True)
        write_bytes(destination, source.read_bytes())
    return target


def preserve(root, archive, cap):
    root, archive, errors = Path(root), Path(archive), []
    paths, files, archive_info, member_count = [], {}, None, None
    try:
        paths = [p for p in sorted(root.rglob("*")) if p.is_file()]
    except BaseException as error:
        report_error(errors, "prefix_inventory", error)
    for path in paths:
        name = str(path.relative_to(root))
        try:
            files[name] = record(path)
        except BaseException as error:
            report_error(errors, "prefix_hash:"+name, error)
    try:
        write(root/"FILE_MANIFEST.json", {"files": files, "inventory_errors": list(errors)})
    except BaseException as error:
        report_error(errors, "prefix_manifest_write", error)
    # A failed manifest write never suppresses an independent ZIP attempt.
    manifest_path = root/"FILE_MANIFEST.json"
    try:
        if manifest_path.exists() and manifest_path not in paths:
            paths.append(manifest_path)
    except BaseException as error:
        report_error(errors, "prefix_manifest_stat", error)
    try:
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output:
            for path in paths:
                try:
                    output.write(path, str(path.relative_to(root)))
                except BaseException as error:
                    report_error(errors, "archive_member:"+str(path.relative_to(root)), error)
    except BaseException as error:
        report_error(errors, "archive_open_or_close", error)
    try:
        archive_info = record(archive)
        with zipfile.ZipFile(archive) as check:
            member_count = len(check.namelist())
            if check.testzip() is not None:
                raise OSError("The output-prefix archive CRC differs")
            if set(check.namelist()) != set(files) | {"FILE_MANIFEST.json"}:
                raise OSError("The output-prefix archive membership is incomplete")
            for name, expected in files.items():
                raw = check.read(name)
                if {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != expected:
                    raise OSError("The archived original differs: "+name)
            if check.read("FILE_MANIFEST.json") != manifest_path.read_bytes():
                raise OSError("The archived prefix manifest differs")
    except BaseException as error:
        report_error(errors, "archive_verification", error)
    return {"archive": str(archive), "archive_record": archive_info,
        "payload_files": len(files), "manifest_members": member_count,
        "within_fixed_cap": archive_info is not None and archive_info["bytes"] <= cap,
        "preservation_passed": not errors, "errors": errors,
        "partial_files_are_retained": True}
