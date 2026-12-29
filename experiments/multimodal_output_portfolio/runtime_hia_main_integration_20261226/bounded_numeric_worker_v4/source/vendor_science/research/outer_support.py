"""Streaming complete-prefix preservation for this independent GiB-sized profile."""
import hashlib
import json
from pathlib import Path
import zipfile
from checked_io import report_error, write_bytes, write_json as write


def stream_record(stream):
    h=hashlib.sha256();size=0
    while block:=stream.read(1<<20):
        h.update(block);size+=len(block)
    return {"bytes":size,"sha256":h.hexdigest()}

def record(path):
    path=Path(path)
    before=path.stat()
    if path.is_symlink() or not path.is_file() or before.st_nlink!=1:
        raise ValueError("Only ordinary single-link retained files")
    with path.open("rb") as stream:result=stream_record(stream)
    after=path.stat()
    if (result["bytes"]!=before.st_size or
            (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)):
        raise ValueError("Retained file changed while streaming")
    return result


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
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED, allowZip64=True) as output:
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
            names=check.namelist()
            member_count=len(names)
            if len(names)!=len(set(names)):
                raise OSError("Duplicate archive names")
            if set(names) != set(files) | {"FILE_MANIFEST.json"}:
                raise OSError("The output-prefix archive membership is incomplete")
            for name, expected in files.items():
                # ZipExtFile checks CRC at EOF; the same streaming pass checks SHA.
                with check.open(name) as stream:observed=stream_record(stream)
                if observed!=expected:
                    raise OSError("The archived original differs: "+name)
            with check.open("FILE_MANIFEST.json") as stream:
                manifest_observed=stream_record(stream)
            if manifest_observed!=record(manifest_path):
                raise OSError("The archived prefix manifest differs")
    except BaseException as error:
        report_error(errors, "archive_verification", error)
    return {"archive": str(archive), "archive_record": archive_info,
        "payload_files": len(files), "manifest_members": member_count,
        "within_fixed_cap": archive_info is not None and archive_info["bytes"] <= cap,
        "preservation_passed": not errors, "errors": errors,
        "partial_files_are_retained": True,
        "archive_compression":"ZIP_STORED",
        "full_member_sha_and_eof_crc_checked":not errors,
        "archive_verification_does_not_read_entire_large_members_into_memory":True}
