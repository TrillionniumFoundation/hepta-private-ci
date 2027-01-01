"""ECHILD-gated source/input/actual archive; no scientific imports."""
import hashlib
import time
from pathlib import Path
import zipfile
from completion_supervisor import FirstError
from bank_retention_io import TOTAL, SINGLE, FILES, raw, read, put, need, close, clock, inventory


def complete_archive(run, host, deadline):
    started, started_cpu = time.monotonic_ns(), time.process_time_ns()
    entries = []
    for key, prefix in (("source_root", "source"), ("transport_root", "transport"),
                        ("actual_root", "actual")):
        root = Path(run[key])
        for item in inventory(root, deadline):
            path = prefix + "/" + item["path"]
            need(len(path.encode("utf-8")) <= 512, "ARCHIVE_PATH_CAP")
            entries.append(dict(item, path=path, original_path=str(root / item["path"])))
    inputs = Path(run["private_inputs_root"])
    for pin in run["private_inputs"]:
        path = inputs / pin["name"]
        data = read(path, pin["bytes"], deadline)
        need(len(data) == pin["bytes"] and hashlib.sha256(data).hexdigest() == pin["sha256"],
             "ARCHIVE_ORIGINAL_INPUT_PIN")
        entries.append({"path": "inputs/" + pin["name"], "original_path": str(path),
                        "bytes": len(data), "sha256": pin["sha256"]})
    names = [row["path"] for row in entries]
    need(len(entries) < FILES and len(set(names)) == len(names), "ARCHIVE_UNIQUE_MEMBER_CAP")
    body = [{k: row[k] for k in ("path", "bytes", "sha256")} for row in entries]
    manifest = raw({"schema": "hepta.bank-composition.complete-archive.v1",
                    "originals": body, "all_original_source_and_inputs_retained": True,
                    "additional_scientific_calls": 0})
    expanded = sum(row["bytes"] for row in entries) + len(manifest)
    need(len(manifest) <= 2 << 20 and expanded <= TOTAL, "MANIFEST_INCLUSIVE_128_MIB")
    put(host / "ARCHIVE_MANIFEST.json", manifest, 2 << 20, deadline)
    archive = host / "BANK_COMPOSITION_ORIGINALS.zip"
    z, failure = None, FirstError()
    try:
        z = zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED)
        for row in entries:
            clock(deadline)
            data = read(row["original_path"], SINGLE, deadline)
            need(len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"],
                 "ARCHIVE_MEMBER_CHANGED")
            z.writestr(row["path"], data)
        z.writestr("ARCHIVE_MANIFEST.json", manifest)
    except BaseException as error:
        failure.remember("archive_write", error)
    finally:
        close(z, failure, "archive_writer_close")
    if failure.primary is not None:
        raise failure.primary.with_traceback(failure.tb)
    zip_bytes = read(archive, TOTAL, deadline)
    expected = {row["path"]: row for row in body}
    expected["ARCHIVE_MANIFEST.json"] = {"bytes": len(manifest),
                                          "sha256": hashlib.sha256(manifest).hexdigest()}
    z = None
    try:
        z = zipfile.ZipFile(archive, "r")
        infos = z.infolist()
        need(len(infos) == len(expected) <= FILES and
             {info.filename for info in infos} == set(expected), "EXACT_ZIP_MEMBERS")
        for info in infos:
            row = expected[info.filename]
            need(info.file_size == row["bytes"] <= SINGLE and not info.is_dir(),
                 "ZIP_MEMBER_DECLARED_CAP")
            stream, digest, count = None, hashlib.sha256(), 0
            try:
                stream = z.open(info)
                while count <= row["bytes"]:
                    clock(deadline)
                    data = stream.read(min(65536, row["bytes"] + 1 - count))
                    if not data:
                        break
                    digest.update(data)
                    count += len(data)
                need(count == row["bytes"] and digest.hexdigest() == row["sha256"],
                     "ALL_ZIP_CRC_SHA_AND_EXACT_EOF")
            except BaseException as error:
                failure.remember("archive_member_read", error)
            finally:
                close(stream, failure, "archive_member_close")
            if failure.primary is not None:
                raise failure.primary.with_traceback(failure.tb)
    except BaseException as error:
        failure.remember("archive_verify", error)
    finally:
        close(z, failure, "archive_reader_close")
    if failure.primary is not None:
        raise failure.primary.with_traceback(failure.tb)
    clock(deadline)
    return {"archive_path": str(archive), "archive_bytes": len(zip_bytes),
            "archive_sha256": hashlib.sha256(zip_bytes).hexdigest(),
            "members": len(expected), "expanded_bytes_including_manifest": expanded,
            "all_members_crc_and_sha256_verified": True,
            "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
            "full_zip_retained_on_original_host": True,
            "external_transfer_requires_same_version_and_complete_sha256": True,
            "Library_state": "TRANSFER_GAP_UNTIL_SEPARATE_CONFIRMED_DATA_DELIVERY",
            "archive_wall_ns": time.monotonic_ns() - started,
            "archive_cpu_ns": time.process_time_ns() - started_cpu}
