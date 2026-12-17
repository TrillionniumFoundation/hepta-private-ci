#!/usr/bin/env python3
"""Pure multipart reconstruction copied from frozen v3; does not execute members."""
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

SCIENCE_ID = "ndu-generator-step-projection-20261215-v1"
SOURCE_SHA = "6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866"
COMMIT = "0258ddd19087b9b55c33b6df80abd253eb3ccf2c"
PARTS = [f"step_projection_{i:02d}.zip" for i in range(17)]
INDEX = "step_projection_transport.json"
DELIVERY = "step_projection_delivery.json"
NAMES = PARTS + [INDEX, DELIVERY]
CAP = 512 * 1024 * 1024
CHUNK = 256 * 1024


class IntegrityError(ValueError):
    pass


def need(condition, code):
    if not condition:
        raise IntegrityError(code)


def integer(value, maximum=CAP):
    need(type(value) is int and 0 <= value <= maximum, "invalid integer or byte bound")
    return value


def sha(value):
    need(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value), "invalid SHA256")
    return value


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def json_bytes(raw):
    return json.loads(raw, object_pairs_hook=unique_pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(IntegrityError("nonfinite JSON")))


def file_hash(path, cap, *, keep=False):
    need(not path.is_symlink() and path.is_file(), "input must be regular without symlink")
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "input byte bound")
    digest, total, blocks = hashlib.sha256(), 0, []
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            total += len(block)
            need(total <= cap, "input grew past byte bound")
            digest.update(block)
            if keep:
                blocks.append(block)
    after = path.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "input changed while hashing")
    need(total == before.st_size, "input size changed")
    return (total, digest.hexdigest(), b"".join(blocks)) if keep else (total, digest.hexdigest())


def safe_member_path(value):
    need(type(value) is str and value and "\\" not in value and "\0" not in value, "unsafe file path")
    path = PurePosixPath(value)
    need(not path.is_absolute() and value == path.as_posix()
         and all(p not in (".", "..", "") for p in path.parts), "unsafe file path")
    need((len(path.parts) >= 2 and path.parts[0] in ("sources", "outputs", "logs")) or
         value in ("input_provenance.json", "execution.json", "cloud_step_projection_bundle.py"),
         "undeclared output root")
    return path



def reconstruct(paths, declared, metadata_raw, output, report):
    index = json_bytes(metadata_raw[INDEX])
    delivery = json_bytes(metadata_raw[DELIVERY])
    need(index.get("schema") == "hepta-multipart-artifacts-v1" and index.get("request_id") == SCIENCE_ID,
         "transport index identity")
    need(delivery.get("schema") == "hepta-step-projection-delivery-v1"
         and delivery.get("request_id") == SCIENCE_ID and delivery.get("commit") == COMMIT
         and delivery.get("wrapper_sha256") == SOURCE_SHA, "delivery identity")
    need(type(delivery.get("scientific_complete")) is bool and type(delivery.get("complete")) is bool
         and delivery.get("scientific_source_reexecuted") is False, "delivery boolean contract")
    need(delivery.get("complete") == (delivery["scientific_complete"] and delivery.get("transport_complete")),
         "delivery completion consistency")
    need(delivery.get("transport_complete") is True
         and delivery.get("expected_parts") == PARTS and delivery.get("expected_index") == INDEX,
         "delivery transport incomplete")
    need(delivery["artifact"]["index"] == {"path": INDEX, "bytes": declared[INDEX]["bytes"],
         "sha256": declared[INDEX]["sha256"]}, "delivery index binding")
    parts = index["artifacts"]
    need(type(parts) is list and [p["path"] for p in parts] == PARTS, "part sequence")
    need(delivery["artifact"]["artifacts"] == parts, "delivery part binding")
    for part in parts:
        trusted = declared[part["path"]]
        need(part["bytes"] == trusted["bytes"] and sha(part["sha256"]) == trusted["sha256"],
             "part anchor mismatch")
        integer(part["chunk_count"], 16384)
    need(integer(index["part_bytes_strictly_below"]) == 30 * 1024 * 1024
         and integer(index["existing_provider_per_file_cap"]) == 32 * 1024 * 1024
         and integer(index["collection_bound"]) == CAP, "transport size contract")
    files = index["files"]
    need(type(files) is list and len(files) <= 8192
         and integer(index["file_count"], 8192) == len(files), "file count")
    seen_paths, needed, planned = set(), {p: set() for p in PARTS}, []
    unpacked = 0
    for number, record in enumerate(files):
        path = safe_member_path(record["path"])
        need(str(path) not in seen_paths, "duplicate output path")
        seen_paths.add(str(path))
        expected_size = integer(record["bytes"])
        sha(record["sha256"])
        chunks = record["chunks"]
        need(type(chunks) is list and len(chunks) == max(1, (expected_size + CHUNK - 1) // CHUNK),
             "file chunk count")
        offset = 0
        for chunk in chunks:
            part, member = chunk["artifact"], chunk["member"]
            need(part in needed and member == f"chunks/{number:05d}/{offset:010d}.bin", "chunk identity")
            need(member not in needed[part], "reused chunk")
            length = integer(chunk["bytes"], CHUNK)
            need(chunk["offset"] == offset and type(chunk["offset"]) is int
                 and length == min(CHUNK, expected_size - offset), "chunk offset or length")
            sha(chunk["sha256"])
            needed[part].add(member)
            offset += length
        need(offset == expected_size, "reconstructed size plan")
        unpacked += expected_size
        need(unpacked <= CAP, "unpacked byte limit")
        planned.append((path, record))
    need(integer(index["unpacked_bytes"]) == unpacked, "unpacked total mismatch")
    for path, record in planned:
        need(not any(str(parent) in seen_paths for parent in path.parents if str(parent) != "."),
             "file directory prefix conflict")
    with ExitStack() as stack:
        zips = {}
        for part in parts:
            name = part["path"]
            bundle = stack.enter_context(zipfile.ZipFile(paths[name]))
            members = bundle.infolist()
            need(len(members) == len(needed[name]) == part["chunk_count"], "zip member count")
            need({m.filename for m in members} == needed[name], "zip member set")
            for member in members:
                need(not member.is_dir() and not member.flag_bits & 1
                     and member.compress_type == zipfile.ZIP_STORED
                     and member.file_size <= CHUNK and member.compress_size == member.file_size
                     and not stat.S_ISLNK(member.external_attr >> 16), "invalid zip member")
            zips[name] = bundle
        partials = output / ".partials"
        partials.mkdir(mode=0o700)
        for number, (path, record) in enumerate(planned):
            temporary = partials / f"{number:05d}.part"
            digest = hashlib.sha256()
            with temporary.open("xb") as stream:
                for chunk in record["chunks"]:
                    body = zips[chunk["artifact"]].read(chunk["member"])
                    need(len(body) == chunk["bytes"] and hashlib.sha256(body).hexdigest() == chunk["sha256"],
                         "chunk bytes mismatch")
                    stream.write(body)
                    digest.update(body)
            need(temporary.stat().st_size == record["bytes"] and digest.hexdigest() == record["sha256"],
                 "file bytes mismatch")
            target = output / str(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            need(not target.exists(), "output already exists")
            os.replace(temporary, target)
            report["verified_files"].append({"path": str(path), "bytes": record["bytes"],
                                             "sha256": record["sha256"]})
        partials.rmdir()
    wrapper = output / "cloud_step_projection_bundle.py"
    need(file_hash(wrapper, 1024 * 1024)[1] == SOURCE_SHA, "reconstructed wrapper source mismatch")
    return {"artifact_count": len(parts) + 2, "unpacked_bytes": unpacked,
            "chunk_count": sum(len(x) for x in needed.values()),
            "scientific_complete_reported": delivery["scientific_complete"],
            "delivery_complete_reported": delivery["complete"]}

