#!/usr/bin/env python3
"""Authenticate frozen native traces for arithmetic-only endpoint qualification."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import zipfile

ARCHIVE_SHA = "7983ebfcd8194fdedda53963b579b9e25949d84835a9f0120d9495e1cc08dac0"
ARCHIVE_BYTES = 116070665
CHECKPOINT_SHA = "56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437"
OLD_IMPLEMENTATION = "64b5bf4c4eb969b1db2bab111a3e69d85a331dcb209feaaa5806572a8b677d50"
OLD_MANIFEST_SHA = "57435e7f0696cdc0aea5784ff65f40ec432c746fcd23e7edb1f2c047c6c8c7e6"
PROFILE = "hepta.joint-renewal.cached-normalized-endpoint.v1"
ROWS = 59256
WORLDS = 128
MAX_REQUEST = 64 * 1024 * 1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def loads(raw):
    def bad(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       allow_nan=False, separators=(",", ":")) + "\n").encode()


def put(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def write_json(path, value):
    put(path, encode(value))


def metadata(value):
    return (value.st_dev, value.st_ino, value.st_size, value.st_mode,
            value.st_uid, value.st_nlink, value.st_mtime_ns, value.st_ctime_ns)


def opened(path, limit, modes=None, require_owner=True):
    path = Path(path)
    first = path.lstat()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        value = os.fstat(fd)
        assert metadata(first) == metadata(value)
        assert stat.S_ISREG(value.st_mode) and value.st_nlink == 1
        assert value.st_size <= limit
        if require_owner:
            assert value.st_uid == os.geteuid()
        if modes is not None:
            assert stat.S_IMODE(value.st_mode) in modes
        stream = os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise
    return stream, value


def read(path, limit, expected=None, modes=None):
    stream, before = opened(path, limit, modes)
    with stream:
        raw = stream.read(limit + 1)
        assert len(raw) == before.st_size and len(raw) <= limit
        assert metadata(before) == metadata(os.fstat(stream.fileno()))
        assert metadata(before) == metadata(Path(path).lstat())
    if expected is not None:
        assert sha(raw) == expected
    return raw


def same_tree(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, float):
        return math.isfinite(a) and struct.pack("<d", a) == struct.pack("<d", b)
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same_tree(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(same_tree(x, y) for x, y in zip(a, b))
    return a == b


def word_hex(value, words):
    assert isinstance(value, str) and len(value) == words * 16
    assert all(c in "0123456789abcdef" for c in value)
    raw = bytes.fromhex(value)
    assert all(math.isfinite(x) for x in struct.unpack("<" + "d" * words, raw))
    return raw


def construct(archive, out, implementation, budget):
    budget()
    stream, before = opened(archive, ARCHIVE_BYTES)
    with stream:
        assert before.st_size == ARCHIVE_BYTES
        assert hashlib.file_digest(stream, "sha256").hexdigest() == ARCHIVE_SHA
        stream.seek(0)
        with zipfile.ZipFile(stream) as packet:
            names = packet.namelist()
            assert len(names) == len(set(names)) == 1470

            def member(name, limit, expected=None):
                budget()
                info = packet.getinfo(name)
                assert not info.is_dir() and info.file_size <= limit
                raw = packet.read(info)
                assert len(raw) == info.file_size
                if expected is not None:
                    assert sha(raw) == expected
                return raw

            manifest_raw = member("current/execution_v1/MANIFEST.json",
                                  1024 * 1024, OLD_MANIFEST_SHA)
            manifest = loads(manifest_raw)
            assert isinstance(manifest, dict)
            checkpoint = member("current/inputs/original_checkpoint.json",
                                1024 * 1024, CHECKPOINT_SHA)
            worlds = []
            lineage = []
            expected_global = hashlib.sha256()
            raw_global = hashlib.sha256()
            schedules = set()
            count = 0
            for ordinal in range(WORLDS):
                budget()
                filename = f"native/world_{ordinal:03}.json"
                entry = manifest[filename]
                assert set(entry) == {"bytes", "sha256"}
                native_raw = member("current/execution_v1/" + filename,
                                    32 * 1024 * 1024, entry["sha256"])
                assert len(native_raw) == entry["bytes"]
                native = loads(native_raw)
                assert native["schema"] == "hepta.weight.terminal-permutation-research.v1"
                assert native["mode"] == "audit"
                assert native["implementation_sha256"] == OLD_IMPLEMENTATION
                assert native["checkpoint_sha256"] == CHECKPOINT_SHA
                assert native["changed_network_words"] == 0
                publics = native["public_sha256"]
                assert isinstance(publics, list) and len(publics) == 1
                public_raw = member(f"current/inputs/world_{ordinal:03}.public.json",
                                    16384, publics[0])
                assert publics[0] not in schedules
                schedules.add(publics[0])
                public = loads(public_raw)
                rows = native["rows"]
                assert isinstance(rows, list) and 1 <= len(rows) <= 8192
                keys = set()
                order = hashlib.sha256()
                selected = []
                for index, row in enumerate(rows):
                    if index % 64 == 0:
                        budget()
                    key = bytes.fromhex(row["state_key_hex"])
                    assert sha(key) == row["state_sha256"] and key not in keys
                    keys.add(key)
                    state = loads(key)
                    assert same_tree(state, row["state"])
                    raw = word_hex(row["native_endpoint_f64_le_hex"], 1)
                    bank = word_hex(row["bank_f64_le_hex"], 9)
                    assert raw == bank[56:64]
                    expected = word_hex(row["verifier_endpoint_f64_le_hex"], 2)
                    values = row["verifier_endpoint"]
                    assert isinstance(values, list) and len(values) == 2
                    assert expected == struct.pack("<dd", *values)
                    lo, hi = struct.unpack("<dd", expected)
                    assert 0 <= lo <= hi <= 1
                    assert row["actual_verifier_endpoint_calls"] == 1
                    order.update(struct.pack("<Q", len(key)))
                    order.update(key)
                    expected_global.update(expected)
                    raw_global.update(raw)
                    selected.append({
                        "state": state, "state_sha256": row["state_sha256"],
                        "raw_endpoint_f64_le_hex": raw.hex(),
                        "expected_endpoint_f64_le_hex": expected.hex(),
                    })
                count += len(selected)
                assert count <= ROWS
                worlds.append({
                    "public_json": public_raw.decode(),
                    "expected_public_sha256": publics[0], "rows": selected,
                })
                lineage.append({
                    "ordinal": ordinal, "world_id": public["id"],
                    "public_sha256": publics[0], "trace_sha256": sha(native_raw),
                    "trace_bytes": len(native_raw), "rows": len(selected),
                    "ordered_state_keys_sha256": order.hexdigest(),
                })
            assert count == ROWS and len(schedules) == WORLDS
        assert metadata(before) == metadata(os.fstat(stream.fileno()))
        assert metadata(before) == metadata(Path(archive).lstat())
    request = {
        "profile": PROFILE, "expected_implementation_sha256": implementation,
        "checkpoint_json": checkpoint.decode(),
        "expected_checkpoint_sha256": CHECKPOINT_SHA, "worlds": worlds,
    }
    raw = encode(request)
    assert len(raw) <= MAX_REQUEST
    request_path = out / "CACHE_AUDIT.request.private.json"
    put(request_path, raw)
    result = {
        "schema": "hepta.endpoint-cache.existing-native-input-lineage.v1",
        "archive": str(archive), "archive_bytes": ARCHIVE_BYTES,
        "archive_sha256": ARCHIVE_SHA, "archive_members": 1470,
        "original_execution_manifest_sha256": OLD_MANIFEST_SHA,
        "checkpoint_sha256": CHECKPOINT_SHA, "worlds": lineage, "rows": count,
        "historical_endpoint_words_sha256": expected_global.hexdigest(),
        "ordered_raw_endpoint_words_sha256": raw_global.hexdigest(),
        "request_path": str(request_path), "request_bytes": len(raw),
        "request_sha256": sha(raw), "new_neural_forwards": 0,
        "new_DP_evaluations": 0, "new_worlds": 0,
        "selected_members_authenticated_by_pinned_full_archive": True,
        "all_archive_member_payloads_reread": False,
    }
    write_json(out / "INPUT_LINEAGE.private.json", result)
    return result
