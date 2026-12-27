"""Read frozen file identities and NPY/safetensors metadata; no array math."""

import ast
import hashlib
import json
from pathlib import Path
import struct
import zipfile


def file_identity(path):
    path = Path(path)
    if not path.is_file():
        return {"path": str(path), "exists": False}
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"path": str(path), "exists": True, "bytes": path.stat().st_size, "sha256": digest}


def npz_members(source, selected, result):
    with zipfile.ZipFile(source) as archive:
        result["member_names"] = archive.namelist()
        result["members_read"] = []
        result["members"] = {}
        for name in selected:
            if name not in result["member_names"]:
                result["members"][name] = {"exists": False}
                continue
            member = archive.getinfo(name)
            if member.file_size > 32 * 1024 * 1024:
                raise ValueError("member exceeds fixed read-only budget")
            with archive.open(name) as stream:
                magic = stream.read(8)
                if magic[:6] != b"\x93NUMPY" or magic[6] not in (1, 2, 3):
                    raise ValueError("NPY header rejected")
                width = 2 if magic[6] == 1 else 4
                length_raw = stream.read(width)
                length = int.from_bytes(length_raw, "little")
                if length > 16384:
                    raise ValueError("NPY metadata exceeds bound")
                header_raw = stream.read(length)
                header = ast.literal_eval(header_raw.decode("utf-8" if magic[6] == 3 else "latin1").strip())
                whole = hashlib.sha256(magic + length_raw + header_raw)
                payload = hashlib.sha256()
                payload_bytes = 0
                while chunk := stream.read(1024 * 1024):
                    whole.update(chunk)
                    payload.update(chunk)
                    payload_bytes += len(chunk)
            result["members_read"].append(name)
            result["members"][name] = {
                "exists": True, "npy_version": list(magic[6:]),
                "shape": list(header["shape"]), "dtype": header["descr"],
                "fortran_order": header["fortran_order"], "npy_bytes": member.file_size,
                "npy_sha256": whole.hexdigest(), "raw_bytes": payload_bytes,
                "raw_sha256": payload.hexdigest(), "zip_crc32": member.CRC,
            }
    return result


def npz_identity(path, selected, expected_sha256):
    result = file_identity(path)
    result["expected_sha256"] = expected_sha256
    result["matches_expected"] = result.get("sha256") == expected_sha256
    if not result["matches_expected"]:
        return result
    return npz_members(path, selected, result)


def safetensor_identity(path, key, expected_sha256):
    result = file_identity(path)
    result["expected_sha256"] = expected_sha256
    result["matches_expected"] = result.get("sha256") == expected_sha256
    if not result["matches_expected"]:
        return result
    with Path(path).open("rb") as stream:
        length = struct.unpack("<Q", stream.read(8))[0]
        if length > 16 * 1024 * 1024:
            raise ValueError("safetensors metadata exceeds bound")
        metadata = json.loads(stream.read(length))
        result["tensor_names"] = sorted(name for name in metadata if name != "__metadata__")
        info = metadata.get(key)
        if info is None:
            result["selected_tensor"] = {"key": key, "exists": False}
            return result
        start, end = info["data_offsets"]
        if end < start or 8 + length + end > result["bytes"]:
            raise ValueError("safetensors byte range rejected")
        stream.seek(8 + length + start)
        digest = hashlib.sha256()
        remaining = end - start
        while remaining:
            chunk = stream.read(min(1024 * 1024, remaining))
            if not chunk:
                raise ValueError("short tensor payload")
            digest.update(chunk)
            remaining -= len(chunk)
        result["selected_tensor"] = {"key": key, "exists": True, **info,
                                     "raw_bytes": end - start, "raw_sha256": digest.hexdigest(),
                                     "storage_dtype_conversion_performed": False}
    return result
