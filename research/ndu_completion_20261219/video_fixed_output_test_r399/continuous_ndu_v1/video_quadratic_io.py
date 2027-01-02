"""Fixed saved-video byte reader; no Torch import or pickle execution."""

import array
import hashlib
import io
import json
import os
import stat
import struct
import sys
import tarfile
import zipfile

BINDING_BYTES = 21424
BINDING_SHA256 = "26ff669998f0e56d73d84cd771da619c48ca5c6e3efdb2d94d5dd684985cfb34"
ARCHIVE_BYTES = 13596842
ARCHIVE_SHA256 = "11fa4d0c31179df0ae41c4b602ba2d4be8d716fcfc7e37698e1b0d7eb9e64450"
VALUES = 34 * 12288
ROLES = ("copy", "final100", "target", "delivered")


class Refusal(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Refusal(message)


def error_record(error):
    raw = str(error).encode("utf-8", "backslashreplace")
    return {
        "type": type(error).__name__,
        "message_prefix": raw[:4096].decode("utf-8", "replace"),
        "message_bytes": len(raw),
        "message_sha256": hashlib.sha256(raw).hexdigest(),
        "message_complete": len(raw) <= 4096,
    }


def identity(value):
    return {key: getattr(value, key) for key in (
        "st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
        "st_size", "st_mtime_ns", "st_ctime_ns",
    )}


def read_pinned(path, size, sha256, row, keep=True):
    path = os.fspath(path)
    require(type(path) is str and len(path.encode("utf-8")) <= 4096, "input path bound")
    row.update(path=path, expected_bytes=size, expected_sha256=sha256,
               status="OPENING", bytes_read=0)
    fd = None
    primary = None
    payload = bytearray() if keep else None
    digest = hashlib.sha256()
    try:
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        before = os.fstat(fd)
        row["before"] = identity(before)
        require(stat.S_ISREG(before.st_mode), "input is not a regular file")
        require(before.st_size == size, "input size differs from frozen pin")
        row["status"] = "READING"
        while True:
            chunk = os.read(fd, min(1 << 20, size - row["bytes_read"] + 1))
            if not chunk:
                break
            digest.update(chunk)
            row["bytes_read"] += len(chunk)
            row["prefix_sha256"] = digest.hexdigest()
            require(row["bytes_read"] <= size, "input exceeds frozen size")
            if keep:
                payload.extend(chunk)
        row["sha256"] = digest.hexdigest()
        row["after_fd"] = identity(os.fstat(fd))
        row["after_path"] = identity(os.stat(path, follow_symlinks=False))
        require(row["bytes_read"] == size, "input incomplete EOF")
        require(row["before"] == row["after_fd"] == row["after_path"],
                "input identity changed while reading")
        require(row["sha256"] == sha256, "input SHA256 differs from frozen pin")
        row["status"] = "COMPLETE"
        return bytes(payload) if keep else None
    except BaseException as error:
        primary = error
        row["status"] = "FAILED"
        row["error"] = error_record(error)
        raise
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                row["close_error"] = error_record(error)
                row["status"] = "FAILED"
                if primary is None:
                    raise


def no_float(value):
    raise Refusal("floating JSON field in fixed input binding")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key in input binding")
        result[key] = value
    return result


def zip_shape(info):
    return {
        "name": info.filename, "bytes": info.file_size,
        "compressed_bytes": info.compress_size, "compression": info.compress_type,
        "crc32": info.CRC, "flags": info.flag_bits,
        "header_offset": info.header_offset,
    }


def load_fixed_inputs(archive_path, binding_path, journal):
    journal["binding_read"] = {}
    raw = read_pinned(binding_path, BINDING_BYTES, BINDING_SHA256,
                      journal["binding_read"])
    binding = json.loads(raw, parse_float=no_float, parse_constant=no_float,
                         object_pairs_hook=unique_object)
    require(binding["archive"]["bytes"] == ARCHIVE_BYTES and
            binding["archive"]["sha256"] == ARCHIVE_SHA256, "archive binding")
    journal["archive_before"] = {}
    raw_archive = read_pinned(archive_path, ARCHIVE_BYTES, ARCHIVE_SHA256,
                              journal["archive_before"])
    targets = {value[0] for value in binding["sources"].values()}
    selected = {}
    journal["tar_members"] = []
    expected = binding["members"]
    require(len(expected) == 28, "fixed tar member count")
    with tarfile.open(fileobj=io.BytesIO(raw_archive), mode="r:gz") as archive:
        for ordinal, member in enumerate(archive):
            row = {"ordinal": ordinal, "name": member.name, "status": "ENTERED"}
            journal["tar_members"].append(row)
            require(ordinal < len(expected), "extra tar member")
            pin = expected[ordinal]
            require(member.isfile() and not member.linkname, "nonregular tar member")
            require(member.name == pin["name"] and member.size == pin["bytes"],
                    "tar member identity")
            require(0 <= member.size <= 4 * 1024 * 1024, "tar member size")
            with archive.extractfile(member) as handle:
                data = handle.read(member.size + 1)
            row.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            require(len(data) == pin["bytes"] and row["sha256"] == pin["sha256"],
                    "tar member whole pin")
            if member.name in targets:
                selected[member.name] = data
            row["status"] = "COMPLETE"
    require(len(journal["tar_members"]) == 28 and set(selected) == targets,
            "missing tar member")
    journal["zip_members"] = []
    retained = {}
    for entry in binding["pytorch_zip"]:
        name = entry["tar_member"]
        row = {"tar_member": name, "status": "ENTERED", "members": []}
        journal["zip_members"].append(row)
        metadata = {item["name"]: item for item in entry["metadata"]}
        with zipfile.ZipFile(io.BytesIO(selected[name])) as archive:
            infos = archive.infolist()
            require([zip_shape(info) for info in infos] == entry["members"],
                    "complete ZIP directory differs from fixed metadata")
            require(len({info.filename for info in infos}) == len(infos),
                    "duplicate ZIP member")
            for info in infos:
                current = {"name": info.filename, "status": "ENTERED"}
                row["members"].append(current)
                require(not info.is_dir() and info.compress_type == zipfile.ZIP_STORED
                        and not (info.flag_bits & 1), "unsupported ZIP member")
                require(info.file_size <= VALUES * 4, "ZIP member size")
                data = archive.read(info)
                current.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                require(len(data) == info.file_size, "incomplete ZIP member")
                if info.filename in metadata:
                    item = metadata[info.filename]
                    require(data == bytes.fromhex(item["hex"]) and
                            current["sha256"] == item["sha256"], "metadata whole bytes")
                else:
                    retained[(name, info.filename)] = data
                current["status"] = "COMPLETE"
        row["status"] = "COMPLETE"
    words = {}
    journal["word_arrays"] = {}
    for role in ROLES:
        source = tuple(binding["sources"][role])
        data = retained[source]
        require(len(data) == VALUES * 4, "FP32 storage length")
        values = array.array("I")
        require(values.itemsize == 4, "platform uint32 width")
        values.frombytes(data)
        if sys.byteorder != "little":
            values.byteswap()
        require(len(values) == VALUES, "FP32 storage word count")
        words[role] = values
        journal["word_arrays"][role] = {
            "source": list(source), "words": len(values),
            "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        }
    context = "science/TEST.CONTEXT_TARGET.pt"
    ids = []
    for field, storage in (("capture_ids", "archive/data/2"),
                           ("window_starts", "archive/data/3")):
        data = retained[(context, storage)]
        pin = binding["identity_storage_pins"][field]
        require(len(data) == 272 and hashlib.sha256(data).hexdigest() == pin["sha256"],
                "window identity storage pin")
        decoded = list(struct.unpack("<34q", data))
        require(decoded == binding[field], "window identity ordering")
        ids.append(decoded)
    journal["layout"] = {
        "shape": binding["shape"], "stride": binding["stride"],
        "storage_offset": binding["storage_offset"], "byteorder": "little",
        "capture_ids": ids[0], "window_starts": ids[1],
        "metadata_interpreted_by_pickle": False,
    }
    return words, ids[0], ids[1], binding
