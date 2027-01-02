"""Exact bounded custody adapter. No imports of the former solver or consumer."""
import hashlib
import json
import os
import stat

FILES = [
    {
        "path": "actual_once/science/SHARED_DOMAIN.private.json",
        "bytes": 720715,
        "sha256": "e6c59ffb0130aed16686c2a3dda92e7b9f28e1f4c75affd8e4912b7a6d48d69b",
        "name": "SHARED_DOMAIN.private.json"
    },
    {
        "path": "actual_once/science/DIRECT_DENSE_KKT.private.json",
        "bytes": 596533,
        "sha256": "8690aaded2cc68bd8da196b8978bf0d7809d2b3f4859c8f30dbccc4124f0f4d2",
        "name": "DIRECT_DENSE_KKT.private.json"
    },
    {
        "path": "actual_once/science/SHARED_OBJECTIVE.private.json",
        "bytes": 429437,
        "sha256": "586a5117d004f3f64ae57ef99e2416d8f9d86e08855463f07acb4788ac49d3bc",
        "name": "SHARED_OBJECTIVE.private.json"
    },
    {
        "path": "actual_once/science/ORIGINAL_CURRENT.f32le",
        "bytes": 384,
        "sha256": "3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff",
        "name": "ORIGINAL_CURRENT.f32le"
    },
    {
        "path": "actual_once/science/ORIGINAL_PARENT.f32le",
        "bytes": 384,
        "sha256": "e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5",
        "name": "ORIGINAL_PARENT.f32le"
    },
    {
        "path": "actual_once/science/DIRECT_FINAL.f32le",
        "bytes": 384,
        "sha256": "94b763194d300b531f424dc9cbc9ed28ffe2ae17566aecd256463b1e49901ccf",
        "name": "DIRECT_FINAL.f32le"
    },
    {
        "path": "actual_once/science/DIRECT_F32_OBJECTIVE.private.json",
        "bytes": 1601,
        "sha256": "3785bbff8a33d1cf4fdc6c6fa9c1e83e6c4669b711779d49cb72fcaa86208551",
        "name": "DIRECT_F32_OBJECTIVE.private.json"
    },
    {
        "path": "actual_once/science/DIRECT_ENDPOINT_OBJECTIVE.private.json",
        "bytes": 20710,
        "sha256": "5cd1b9a1a43b3f2bb61f39d66dfd0eb493eb5dc3f96e19a31f26fe5702abf94d",
        "name": "DIRECT_ENDPOINT_OBJECTIVE.private.json"
    },
    {
        "path": "actual_once/science/DIRECT_F32_SELECTION.private.json",
        "bytes": 867,
        "sha256": "18036625c1752b7eb2ba3db373d9e34bbe1616c2d6b7b54a53af1d88dff0667f",
        "name": "DIRECT_F32_SELECTION.private.json"
    },
    {
        "path": "actual_once/science/DIRECT_F32_PHYSICAL.private.json",
        "bytes": 237974,
        "sha256": "cf36b5c7525810036d891f7ae513fb0bc3282024aa509d7ae2db30541ec96eb2",
        "name": "DIRECT_F32_PHYSICAL.private.json"
    }
]
ARCHIVE = {
    "file_name": "Same12_v5_Typing_Alias_r1_Actual_Complete.private.zip",
    "bytes": 7043918,
    "sha256": "8590fcf06014c23167b5ef4b9518a96b062040b51c06a860a35679f03b8c683d",
    "library_file_id": "libfile_fde3_f-92daacee3b7c8191a9f3309a09e5adb9_8da960a3c0b48191a74898256d846263",
}
MAX_MEMBER_BYTES = 1 << 20
MAX_TOTAL_BYTES = 3 << 20


def require(x, reason):
    if not x:
        raise ValueError(reason)


def read_verified(input_root, checkpoint):
    require(callable(checkpoint), "CHECKPOINT")
    rootfd = os.open(input_root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    values, records, total = {}, [], 0
    try:
        for item in FILES:
            checkpoint()
            name = item["name"]
            require("/" not in name and name not in (".", ".."), "FLAT_MEMBER")
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=rootfd)
            try:
                before = os.fstat(fd)
                require(stat.S_ISREG(before.st_mode) and before.st_size == item["bytes"]
                        and before.st_size <= MAX_MEMBER_BYTES, "REGULAR_BOUND_INPUT")
                chunks, count = [], 0
                while True:
                    checkpoint()
                    block = os.read(fd, min(65536, item["bytes"] + 1 - count))
                    if not block:
                        break
                    count += len(block)
                    require(count <= item["bytes"], "EXACT_INPUT_LENGTH")
                    chunks.append(block)
                after = os.fstat(fd)
                require((before.st_dev, before.st_ino, before.st_size,
                         before.st_mtime_ns, before.st_ctime_ns) ==
                        (after.st_dev, after.st_ino, after.st_size,
                         after.st_mtime_ns, after.st_ctime_ns), "INPUT_MUTATION")
                raw = b"".join(chunks)
                require(len(raw) == item["bytes"] and
                        hashlib.sha256(raw).hexdigest() == item["sha256"], "INPUT_SHA")
            finally:
                os.close(fd)
            total += len(raw)
            require(total <= MAX_TOTAL_BYTES, "ALL_INPUT_BYTES")
            values[name] = raw
            records.append(dict(item, observed_bytes=len(raw),
                                observed_sha256=hashlib.sha256(raw).hexdigest(),
                                stat_version=[before.st_dev,before.st_ino,before.st_size,
                                              before.st_mtime_ns,before.st_ctime_ns]))
    finally:
        os.close(rootfd)
    require(len(values) == 10, "ALL_TEN_INPUTS")
    return values, {"input_files_read":len(records), "input_bytes_read":total,
                    "files":records, "original_archive":ARCHIVE}


def _object(pairs):
    result = {}
    for key,value in pairs:
        require(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def json_object(raw):
    # Decimal JSON numbers outside the selected exact rational fields remain text.
    # Complete carrier parsing includes keys holding already-exposed TRAIN labels.
    value = json.loads(raw.decode("utf-8","strict"), object_pairs_hook=_object,
                       parse_float=lambda text: text,
                       parse_constant=lambda text: (_ for _ in ()).throw(
                           ValueError("NONFINITE_JSON_CONSTANT")))
    require(type(value) is dict, "JSON_OBJECT")
    return value


def prepare_kernel(K, raw, meter):
    # Exactly four complete JSON carriers are parsed. No X/bias/labels/row-score
    # computation is performed. Saved Q/f/constant already encode original TRAIN.
    domain = json_object(raw["SHARED_DOMAIN.private.json"])
    kkt = json_object(raw["DIRECT_DENSE_KKT.private.json"])
    objective = json_object(raw["SHARED_OBJECTIVE.private.json"])
    incumbent = json_object(raw["DIRECT_F32_OBJECTIVE.private.json"])
    require(incumbent.get("rowwise_equals_expanded") is True and
            incumbent.get("NDU_or_financial_reward") is False, "SAVED_OBJECTIVE_SCOPE")
    require("objective_value" in incumbent, "SAVED_INCUMBENT_J")
    context = K.prepare(domain,kkt,objective,raw["ORIGINAL_CURRENT.f32le"],
                        raw["ORIGINAL_PARENT.f32le"],raw["DIRECT_FINAL.f32le"],meter)
    meter.tick("JSON_carriers_lexically_parsed",4)
    return context, incumbent["objective_value"]


def verify_again(input_root, first, checkpoint):
    raw, report = read_verified(input_root,checkpoint)
    require(set(raw) == set(first) and all(raw[k] == first[k] for k in raw),
            "INPUT_FULL_BYTE_AFTER_PARITY")
    return report
