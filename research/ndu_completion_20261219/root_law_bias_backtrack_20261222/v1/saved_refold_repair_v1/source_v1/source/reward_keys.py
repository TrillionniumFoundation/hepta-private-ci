"""Bounded saved reward-word inspection; no NumPy, probability law, scoring or exp/log."""
import ast
import hashlib
import io
import math
import struct
import zipfile

HEADER_LIMIT = 2048
ARCHIVE_LIMIT = 1 << 27
PAYLOAD_LIMIT = 1 << 26
MEMBER_LIMIT = 256
ROLES = ("baseline", "candidate")
REQUIRED = ("input_index.npy", "ids.npy", "baseline_reward.npy", "candidate_reward.npy")


def need(ok, name):
    if not ok:
        raise ValueError(name)


def digest(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def npy(raw, descr, shape):
    need(type(raw) is bytes and raw[:6] == b"\x93NUMPY"
         and raw[6:8] in (b"\x01\x00", b"\x02\x00"), "reward_npy_magic_version")
    width = 2 if raw[6] == 1 else 4
    need(len(raw) >= 8 + width, "reward_npy_length_prefix")
    length = int.from_bytes(raw[8:8 + width], "little")
    end = 8 + width + length
    count = math.prod(shape)
    need(0 < length <= HEADER_LIMIT and end + 8 * count == len(raw)
         and raw[end - 1:end] == b"\n", "reward_npy_exact_extent")
    header = ast.literal_eval(raw[8 + width:end].decode("ascii"))
    need(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"}
         and header["descr"] == descr and header["fortran_order"] is False
         and type(header["shape"]) is tuple and header["shape"] == shape
         and all(type(v) is int for v in header["shape"]), "reward_npy_exact_layout")
    return raw[end:]


def member(archive, info, descr, shape):
    extent = 8 * math.prod(shape)
    need(extent <= info.file_size <= extent + HEADER_LIMIT + 12,
         "reward_member_declared_extent")
    with archive.open(info) as stream:
        raw = stream.read(extent + HEADER_LIMIT + 13)
        need(stream.read(1) == b"", "reward_member_complete_EOF")
    need(len(raw) == info.file_size, "reward_member_actual_extent")
    payload = npy(raw, descr, shape)
    return payload, dict(npy=digest(raw), payload=digest(payload), crc32=info.CRC,
                         compression=info.compress_type)


def finite_keys(payload):
    need(type(payload) is bytes and len(payload) == 320 * 8, "one_reward_row_extent")
    keys = set()
    for (word,) in struct.iter_unpack("<Q", payload):
        need(word & 0x7ff0000000000000 != 0x7ff0000000000000, "finite_saved_reward")
        # Fraction.from_float(+0.0) == Fraction.from_float(-0.0); other finite words inject.
        keys.add(0 if word & 0x7fffffffffffffff == 0 else word)
    return keys


def volume(raw, start, ids):
    need(type(raw) is bytes and len(raw) <= ARCHIVE_LIMIT, "bounded_saved_npz")
    need(type(start) is int and start in range(0, 512, 32)
         and len(ids) == 512 and len(set(ids)) == 512
         and all(type(v) is int for v in ids), "fixed_reward_volume_context")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [i.filename for i in infos]
        need(4 <= len(infos) <= MEMBER_LIMIT and len(set(names)) == len(names)
             and set(REQUIRED) <= set(names), "unique_complete_reward_members")
        need(sum(i.file_size for i in infos) <= PAYLOAD_LIMIT + MEMBER_LIMIT * (HEADER_LIMIT + 12),
             "bounded_archive_declared_payload")
        for info in infos:
            name = info.filename
            need(name.endswith(".npy") and name[:-4] and name[:-4].isascii()
                 and all(c.isalnum() or c == "_" for c in name[:-4])
                 and not info.is_dir() and not (info.flag_bits & 1)
                 and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and 0 <= info.compress_size <= ARCHIVE_LIMIT
                 and 0 <= info.file_size <= PAYLOAD_LIMIT + HEADER_LIMIT + 12,
                 "ordinary_bounded_npz_member")
        by_name = dict(zip(names, infos))
        payloads, members = {}, {}
        for name, descr, shape in (("input_index.npy", "<i8", (32,)), ("ids.npy", "<i8", (32,)),
                                   ("baseline_reward.npy", "<f8", (32, 320)),
                                   ("candidate_reward.npy", "<f8", (32, 320))):
            payloads[name], members[name] = member(archive, by_name[name], descr, shape)
    indices = struct.unpack("<32q", payloads["input_index.npy"])
    identifiers = struct.unpack("<32q", payloads["ids.npy"])
    need(indices == tuple(range(start, start + 32))
         and identifiers == tuple(ids[start:start + 32]), "saved_reward_row_order_and_ids")
    rows = []
    for row in range(32):
        lo, hi = row * 320 * 8, (row + 1) * 320 * 8
        baseline = finite_keys(payloads["baseline_reward.npy"][lo:hi])
        candidate = finite_keys(payloads["candidate_reward.npy"][lo:hi])
        union = baseline | candidate
        rows.append(dict(input_index=start + row, identifier=ids[start + row],
            baseline_new_keys=len(baseline), candidate_new_keys=len(candidate - baseline),
            pair_keys=len(union), canonical_key_sha256=hashlib.sha256(
                b"".join(struct.pack("<Q", value) for value in sorted(union))).hexdigest()))
    return dict(members=members, rows=rows, distinct_pair_keys=sum(row["pair_keys"] for row in rows),
                source_archive=digest(raw), semantics="Fresh per-pair cache; both roles; signed zeros equal.")


def inspect(boot, inner, trials, ids, files, emit, checkpoint):
    rows, keys, volumes = 0, 0, []
    for trial in trials:
        seed, k = trial["seed"], trial["k"]
        need(type(seed) is int and seed in (7103, 8207, 9301)
             and type(k) is int and 0 <= k < 8, "fixed_reward_trial_address")
        for start in range(0, 512, 32):
            checkpoint()
            relative = str(seed) + "/k" + str(k) + "/ARRAYS_" + str(start).zfill(3) + ".npz"
            path = inner / relative
            boot.need(boot.identity(path) == files[relative], "original_reward_archive_identity")
            need(files[relative]["bytes"] <= ARCHIVE_LIMIT, "archive_cap_before_read")
            raw = path.read_bytes()
            boot.need(digest(raw) == files[relative], "actual_reward_archive_bytes")
            report = volume(raw, start, ids)
            del raw
            boot.need(boot.identity(path) == files[relative], "unchanged_reward_archive_after_read")
            report.update(seed=seed, k=k, relative=relative)
            emit(report)
            volumes.append(dict(relative=relative, keys=report["distinct_pair_keys"],
                                archive_identity=files[relative]))
            rows += len(report["rows"])
            keys += report["distinct_pair_keys"]
    need(rows == len(trials) * 512 and len(volumes) == len(trials) * 16, "complete_saved_reward_key_scan")
    return dict(schema="hepta.saved-reward-cache-cardinality.v1", total_keys=keys,
        pair_rows=rows, volumes=volumes, consumed_members_per_volume=list(REQUIRED),
        new_exp_calls=0, new_log_calls=0, new_reward_evaluations=0,
        scope="Exact cardinality of saved finite F64 reward keys only; no exp values recomputed.")
