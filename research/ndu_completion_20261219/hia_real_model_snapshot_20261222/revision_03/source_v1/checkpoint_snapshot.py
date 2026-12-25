"""Read one retained model and candidate as bytes; no tensor or model imports."""
from hashlib import sha256
from pathlib import Path
import ast
import io
import json
import os
import stat
import struct
import time
import zipfile

ROLE = "parameter::theta.image_refiner__2__bias"
SIZE, OFFSET, WIDTH = 119864, 75672, 512
EXPONENT = 0x7ff0000000000000
CANDIDATE_INVENTORY = [{
    "name": "image_refiner_2_bias.npy", "size": 640, "compressed": 612,
    "method": 8, "flags": 8, "local_offset": 0, "external_attr": 25165824,
}]


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def json_value(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: need(False, "nonfinite_json"))


def clock(deadline):
    need(time.monotonic() < deadline, "snapshot_deadline")


def read_pin(pin, deadline, log):
    clock(deadline)
    p = Path(pin["path"])
    need(p.is_absolute() and p.resolve(strict=True) == p, "canonical_model_input")
    need(type(pin["bytes"]) is int and 0 < pin["bytes"] <= 1048576, "input_size_bound")
    event = {"path": str(p), "returned": False, "read_bytes": 0}
    log.append(event)
    started = time.monotonic_ns()
    fd = None
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == pin["bytes"], "ordinary_single_link_input")
        chunks, total = [], 0
        while True:
            clock(deadline)
            block = os.read(fd, min(65536, pin["bytes"] + 1 - total))
            if not block:
                break
            chunks.append(block)
            total += len(block)
            event["read_bytes"] = total
            need(total <= pin["bytes"], "complete_input_bound")
        after, named = os.fstat(fd), p.lstat()
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(all(getattr(before, k) == getattr(after, k) == getattr(named, k)
                 for k in fields), "stable_model_input")
        raw = b"".join(chunks)
        need(len(raw) == pin["bytes"] and sha256(raw).hexdigest() == pin["sha256"],
             "model_input_identity")
        clock(deadline)
        event["returned"] = True
        return raw
    finally:
        if fd is not None:
            os.close(fd)
        event["wall_ns"] = time.monotonic_ns() - started


def archive(raw, expected, deadline):
    clock(deadline)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        observed = []
        infos = z.infolist()
        need(len(infos) == len(expected) and len({i.filename for i in infos}) == len(infos),
             "fixed_npz_inventory")
        for info in infos:
            name = info.filename
            mode = info.external_attr >> 16
            need(name and "/" not in name and "\\" not in name and name.endswith(".npy")
                 and not info.is_dir() and stat.S_IFMT(mode) in (0, stat.S_IFREG)
                 and mode & 0o111 == 0, "ordinary_flat_npz_member")
            need(info.file_size <= 1048576 and info.compress_type == zipfile.ZIP_DEFLATED
                 and info.flag_bits in (0, 8), "bounded_npz_member")
            observed.append(dict(name=name, size=info.file_size, compressed=info.compress_size,
                                 method=info.compress_type, flags=info.flag_bits,
                                 local_offset=info.header_offset, external_attr=info.external_attr))
        need(observed == expected and sum(i.file_size for i in infos) <= 1048576,
             "exact_npz_central_directory")
    return raw


def npy(archive_raw, member, deadline, *, shape=None, descriptor="<f8"):
    clock(deadline)
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
        info = z.getinfo(member)
        with z.open(info) as stream:
            raw = stream.read(info.file_size + 1)
        need(len(raw) == info.file_size, "complete_npy_member")
    if member == "metadata.npy":
        need(sha256(raw).hexdigest() == "8682af86f8c19f3a1c24fd2bb5c0fc1df345e66912808041da83b6607c58442c",
             "exact_retained_metadata_member")
    need(raw[:6] == b"\x93NUMPY" and raw[6:8] in (b"\x01\x00", b"\x02\x00"), "npy_version")
    width = 2 if raw[6] == 1 else 4
    start = 8 + width
    header_length = int.from_bytes(raw[8:start], "little")
    need(0 < header_length <= 4096 and start + header_length <= len(raw), "npy_header_bound")
    header = ast.literal_eval(raw[start:start + header_length].decode("latin1").strip())
    need(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"}
         and header["descr"] == descriptor and header["fortran_order"] is False
         and type(header["shape"]) is tuple
         and all(type(n) is int and 0 < n <= 131072 for n in header["shape"]), "npy_header")
    dimensions = header["shape"]
    need(1 <= len(dimensions) <= 2 and (shape is None or dimensions == tuple(shape)), "npy_shape")
    count = 1
    for n in dimensions:
        count *= n
    itemsize = 8 if descriptor == "<f8" else 1
    payload = raw[start + header_length:]
    need(count * itemsize == len(payload), "npy_payload_extent")
    if descriptor == "<f8":
        need(all((word & EXPONENT) != EXPONENT for (word,) in struct.iter_unpack("<Q", payload)),
             "finite_model_words")
    else:
        need(descriptor == "|u1", "only_metadata_u8")
    clock(deadline)
    return payload


def check_model(raw, table):
    need(type(raw) is bytes and len(raw) == SIZE and len(table) == 21, "full_model_extent")
    offset = 0
    for name in sorted(table):
        row = table[name]
        need(row["dtype"] == "torch.float64", "full_model_dtype")
        count = 1
        for n in row["shape"]:
            need(type(n) is int and n > 0, "full_model_shape")
            count *= n
        data = raw[offset:offset + 8 * count]
        need(len(data) == 8 * count and sha256(data).hexdigest() == row["sha256"],
             "full_model_role:" + name)
        if name == ROLE:
            need(offset == OFFSET and len(data) == WIDTH, "actual_bias_selection")
        offset += len(data)
    need(offset == SIZE, "complete_model_roles")


def load_pair(spec, deadline, log):
    need(spec["schema"] == "ndu.hia.real-model-snapshot-inputs.v1"
         and spec["seed"] == 7103 and spec["slot"] == 4, "fixed_model_selection")
    blobs = {role: read_pin(pin, deadline, log) for role, pin in spec["files"].items()}
    roles = json_value(blobs["roles"])
    original, candidate = spec["original_identity"], spec["candidate_identity"]
    need(roles["original_identity"] == roles["current_identity"] == original
         and roles["candidate_identity"] == candidate and roles["assignments"] == 2069
         and roles["candidate_parameter"] == "theta.image_refiner__2__bias", "retained_model_roles")
    keep = lambda table: {k: v for k, v in table.items() if k != ROLE}
    need(keep(original) == keep(candidate) and len(keep(original)) == 20, "only_bias_role_changes")
    ids = spec["identities"]
    for value, key in ((original, "original_identity_sha256"),
                       (candidate, "candidate_identity_sha256"),
                       (keep(original), "unchanged_roles_sha256")):
        need(sha256(wire(value)).hexdigest() == ids[key], "complete_role_table_identity")
    for name in ("checkpoint", "generator", "actor"):
        archive(blobs[name], spec["npz_inventory"][name], deadline)
    archive(blobs["candidate"], CANDIDATE_INVENTORY, deadline)
    meta = json_value(npy(blobs["checkpoint"], "metadata.npy", deadline, shape=(1892,), descriptor="|u1"))
    need(meta["schema"] == "hepta.ndu.selected-checkpoint.v1"
         and meta["seed"] == 7103 and meta["step"] == 600, "retained_STEP600")
    payloads = {}
    params = [name for name in original if name.startswith("parameter::")]
    expected_members = {"parameter::model." + name.removeprefix("parameter::") + ".npy"
                        for name in params}
    observed_members = {i["name"] for i in spec["npz_inventory"]["checkpoint"]
                        if i["name"].startswith("parameter::model.")}
    need(len(params) == 18 and expected_members == observed_members, "complete_model_parameters")
    for name in params:
        param = name.removeprefix("parameter::")
        saved = npy(blobs["checkpoint"], "parameter::model." + param + ".npy",
                    deadline, shape=original[name]["shape"])
        if param.startswith("theta."):
            other = npy(blobs["generator"], param[6:].replace("__", ".") + ".npy",
                        deadline, shape=original[name]["shape"])
        else:
            need(param in ("alpha", "beta"), "fixed_actor_role")
            other = npy(blobs["actor"], {"alpha": "standard_weight.npy", "beta": "standard_bias.npy"}[param],
                        deadline, shape=original[name]["shape"])
        need(saved == other, "checkpoint_exported_role_equal")
        payloads[name] = saved
    for name in ("mean", "scale"):
        payloads["buffer::" + name] = npy(blobs["actor"], name + ".npy", deadline, shape=(96,))
    costs = [c for c, n in zip((6080, 9568, 14496, 11296, 14496), (10, 100, 100, 10, 100))
             for _ in range(n)]
    payloads["buffer::costs"] = struct.pack("<320d", *costs)
    need(set(payloads) == set(original), "all_parameters_and_buffers")
    need(meta["buffers"] == {k.removeprefix("buffer::"): original[k]
                             for k in original if k.startswith("buffer::")}, "checkpoint_buffer_bindings")
    parent = b"".join(payloads[name] for name in sorted(payloads))
    proposed = npy(blobs["candidate"], "image_refiner_2_bias.npy", deadline, shape=(64,))
    proposal = json_value(blobs["proposal"])
    slot = proposal["slot"]
    need(proposal["seed"] == 7103 and proposal["k"] == 4 and slot["changed_words"] == 64,
         "fixed_retained_proposal")
    need(parent[OFFSET:OFFSET + WIDTH] == struct.pack("<64d", *map(float.fromhex, slot["original_bias_hex"]))
         and proposed == struct.pack("<64d", *map(float.fromhex, slot["proposed_bias_hex"])),
         "saved_proposal_exact_words")
    need(sha256(proposed).hexdigest() == slot["candidate_bias_sha256"] == candidate[ROLE]["sha256"],
         "candidate_payload_identity")
    changed = parent[:OFFSET] + proposed + parent[OFFSET + WIDTH:]
    check_model(parent, original)
    check_model(changed, candidate)
    need(all(a != b for (a,), (b,) in zip(struct.iter_unpack("<Q", parent[OFFSET:OFFSET + WIDTH]),
                                        struct.iter_unpack("<Q", proposed))), "all_64_saved_changes")
    clock(deadline)
    return {"parent": parent, "candidate": changed, "original_identity": original,
            "candidate_identity": candidate, "model_inputs": spec["files"],
            "role_table_ids": ids, "full_parent_sha256": sha256(parent).hexdigest(),
            "full_candidate_sha256": sha256(changed).hexdigest()}
