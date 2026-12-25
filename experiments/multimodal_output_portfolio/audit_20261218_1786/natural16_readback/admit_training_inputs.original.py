"""Read-only admission of exact natural bank bytes; no Torch/model/codec execution."""
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import stat
import struct

IDS = ("P03_26", "P26_30", "P28_23", "P32_07", "P02_13", "P11_21", "P04_26", "P07_18",
       "P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
MODES = ("text", "image", "audio", "video")
BANK_LIMIT = 8 << 20
LOCK_SHA = "d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623"
API_SHA = "b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b"
MODEL = "f9972ac22e696a105c482202646979e33e4b5a1e"
ENCODE_SHA = "02cdcda3b556226ef3778584cc4be1a8af8ec90a4e58f048469c538555c68a79"
MEDIA_SHA = "91c54659e75a8d8ecc4e5bd2c54dcf44202b2ab4a06ffe34fe6f05b7cafc7c35"
CODEC_SHA = "434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f"


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def pairs(items):
    value = {}
    for key, item in items:
        need(key not in value, "duplicate JSON key")
        value[key] = item
    return value


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def root_path(value):
    need(type(value) is str and 0 < len(value) <= 1024, "actual absolute root required")
    path = Path(value)
    need(path.is_absolute() and path.resolve() == path and path.is_dir(), "canonical existing root")
    return path


def child(root, name):
    need(type(name) is str and 0 < len(name) <= 512 and not name.startswith("/")
         and all(x not in ("", ".", "..") for x in name.split("/")), "relative file name")
    path = root
    for part in name.split("/"):
        path /= part
        need(not path.is_symlink(), "no path symlink")
    return path


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded regular file")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    need(len(raw) == before.st_size <= cap and stamp(before) == stamp(after), "stable complete read")
    return raw


def pin(raw, wanted):
    need(type(wanted) is dict and set(wanted) == {"bytes", "sha256"}
         and type(wanted["bytes"]) is int and wanted == {
             "bytes": len(raw), "sha256": identity(raw)["sha256"]}, "exact externally frozen bytes")


def inventory(root, max_files, total_cap, one_cap):
    found, total = {}, 0
    for path in root.rglob("*"):
        need(not path.is_symlink(), "no namespace symlink")
        if path.is_dir():
            continue
        need(path.is_file() and len(found) < max_files, "bounded regular namespace")
        raw = read(path, one_cap)
        total += len(raw)
        need(total <= total_cap, "total namespace bytes")
        found[path.relative_to(root).as_posix()] = raw
    return found


def runtime(plan):
    need(type(plan["python"]) is dict and set(plan["python"]) == {"path", "resolved_file"},
         "actual interpreter binding")
    import sys
    need(sys.executable == plan["python"]["path"] and platform.python_version() == "3.12.3",
         "actual declared isolated Python")
    target = Path(sys.executable).resolve(strict=True)
    pin(read(target, 32 << 20), plan["python"]["resolved_file"])
    raw = read(Path(plan["runtime_lock"]["path"]), 65536)
    pin(raw, plan["runtime_lock"]["identity"])
    need(identity(raw)["sha256"] == LOCK_SHA, "reviewed runtime lock")
    lock = parse(raw)
    actual = {}
    for dist in importlib.metadata.distributions():
        name = dist.metadata.get("Name")
        if name:
            name = name.lower().replace("_", "-").replace(".", "-")
            need(name not in actual, "unambiguous installed distribution")
            actual[name] = dist.version
    need(lock["schema"] == "hepta.encoder.environment-lock.v1"
         and lock["python"] == platform.python_version() and lock["python_executable"] == sys.executable
         and actual == lock["packages"]
         and actual["torch"] == "2.14.1+cpu", "actual complete installed version map")
    return raw, {"python_path": sys.executable, "resolved_python": str(target),
                 "resolved_python_identity": plan["python"]["resolved_file"],
                 "runtime_lock_sha256": LOCK_SHA, "packages": actual,
                 "package_version_map_is_not_binary_integrity_proof": True}

def bank(plan, lock_raw):
    root = root_path(plan["bank_root"])
    files = inventory(root, 295, BANK_LIMIT, 262144)
    need(len(files) == 295, "complete natural bank namespace")
    for name, key in (("BANK_MANIFEST.json", "bank_manifest"), ("result.json", "bank_result")):
        pin(files[name], plan[key])
    spec, result = parse(files["BANK_MANIFEST.json"]), parse(files["result.json"])
    need(result["schema"] == "epic16-natural-encoder64-v1"
         and all(result[k] is True for k in ("complete", "source_unchanged", "inputs_unchanged", "bank_format_ready"))
         and result["exit_code"] == 0 and result["forward_attempts"] == result["completed_forwards"] == 64
         and result["completed_packets"] == 16 and result["pending_forward"] is None
         and result["pending_output"] is None and result["actual_tower_calls"] == {"vision": 32, "audio": 16, "language": 64}
         and all(result[k] is False for k in ("accepted", "model_parameters_changed", "training_executed")),
         "complete actual sixty-four-forward result")
    records = {}
    def take(item):
        need(type(item) is dict and set(item) == {"name", "bytes", "sha256"}, "producer file record")
        raw = files[item["name"]]
        pin(raw, {k: item[k] for k in ("bytes", "sha256")})
        need(records.setdefault(item["name"], item) == item, "one path one byte identity")
        return raw
    for item in result["completed_files"]:
        need(item["name"] not in records, "unique completed file")
        take(item)
    need(set(records) == set(files)-{"result.json"} and
         result["completed_file_bytes"] == sum(len(files[n]) for n in records), "exact producer completion inventory")
    need(take(result["bank_manifest"]) == files["BANK_MANIFEST.json"], "result to bank binding")
    need(spec["schema"] == "epic16-neural-media-bank-v1"
         and spec["candidate_manifest_git"] == "da04c042773e088f0e6a4d17b158d497e5c135c6"
         and spec["model_parameters_changed"] is False and spec["actual_forward_count"] == 64
         and spec["first12_synthetic_rows_used"] == 0 and spec["model_revision"] == MODEL
         and spec["runtime_lock_sha256"] == LOCK_SHA and len(spec["packets"]) == 16, "fixed natural cohort")
    ev = lambda name: files["evidence/"+name+".original.json"]
    need(ev("runtime_lock") == lock_raw and identity(ev("model_api"))["sha256"] == API_SHA,
         "actual original runtime and fixed model metadata")
    pin(ev("source_manifest"), plan["producer_source_manifest"])
    closure = parse(ev("source_manifest"))
    need(closure["sources"] == plan["producer_sources"]
         and set(closure["sources"]) == {"epic_bank_support.py", "epic_media_windows.py", "prepare_epic16.py",
                                        "encode_epic64.py", "neural_media_codecs.py"}
         and closure["sources"]["encode_epic64.py"]["sha256"] == ENCODE_SHA
         and closure["sources"]["epic_media_windows.py"]["sha256"] == MEDIA_SHA
         and closure["sources"]["neural_media_codecs.py"]["sha256"] == CODEC_SHA, "reviewed producer closure")
    producer_sha = identity(ev("source_manifest"))["sha256"]
    media, mr, api = parse(ev("media_manifest")), parse(ev("media_result")), parse(ev("model_api"))
    need(spec["source_manifest_sha256"] == result["source_manifest_sha256"] == producer_sha
         and media["preparation_source_manifest_sha256"] == producer_sha
         and media["schema"] == "epic16-canonical-damaged-media-v1" and media["complete"] is True
         and media["candidate_manifest_git"] == spec["candidate_manifest_git"]
         and all(mr[k] is True for k in ("complete", "source_unchanged", "originals_unchanged"))
         and mr["exit_code"] == 0 and mr["decoded_contexts"] == 16 and mr["encoder_forwards"] == 0,
         "complete source-bound natural preparation")
    need(spec["media_manifest_sha256"] == result["media_manifest_sha256"] == mr["media_manifest"]["sha256"]
         == identity(ev("media_manifest"))["sha256"]
         and result["media_result_sha256"] == identity(ev("media_result"))["sha256"]
         and result["runtime_lock_sha256"] == LOCK_SHA and result["model_revision"] == api["sha"] == MODEL,
         "preparation/model/runtime linkage")
    assets = result["assets_before"]
    need(assets == result["assets_after"] and set(assets) == {a["rfilename"] for a in api["siblings"]}
         and len(assets) == 15, "producer reports complete unchanged model assets")
    for item in api["siblings"]:
        got = assets[item["rfilename"]]
        need(got["bytes"] == item["size"] and ("lfs" not in item or got["sha256"] == item["lfs"]["sha256"]),
             "producer complete model size/LFS identity")
    need(len(media["packets"]) == 16 and len(result["forward_records"]) == 64, "complete original linkage")
    for i, packet in enumerate(spec["packets"]):
        need(packet["video_id"] == IDS[i] and packet["participant_id"] == IDS[i].split("_")[0]
             and packet["split"] == ("eval" if i < 8 else "train") and packet["mask"] == [1, 1, 1, 1],
             "fixed order, participant split and mask")
        for key in ("video_id", "participant_id", "split", "mask", "inputs", "targets", "provenance", "original"):
            need(packet[key] == media["packets"][i][key], "prepared original packet identity")
        need(len(packet["inputs"]) == len(packet["targets"]) == len(packet["encoder_rows"]) == 4,
             "four original modalities")
        for item in packet["inputs"]+packet["targets"]+[packet["provenance"]]:
            take(item)
        embedding = take(packet["embedding"])
        need(len(embedding) == 12288, "four complete unit F32 vectors")
        for m, row in enumerate(packet["encoder_rows"]):
            raw = take(row["forward_record"])
            record, words = parse(raw), take(row["raw_and_unit_vectors"])
            unit = embedding[m*3072:(m+1)*3072]
            need(len(words) == 6144 and words[3072:] == unit and row["forward_record_sha256"] == identity(raw)["sha256"]
                 and row["forward_record"] == result["forward_records"][4*i+m]
                 and record["vectors"] == row["raw_and_unit_vectors"] and record["index"] == 4*i+m
                 and record["packet_index"] == i and record["input"] == packet["inputs"][m],
                 "complete original forward and vector byte linkage")
            need(row["modality"] == record["modality"] == MODES[m]
                 and row["input_sha256"] == record["input_sha256"] == packet["inputs"][m]["sha256"]
                 and row["unit_f32_sha256"] == record["unit_f32_sha256"] == identity(unit)["sha256"]
                 and record["raw_f32_sha256"] == identity(words[:3072])["sha256"]
                 and record["model_revision"] == MODEL and record["runtime_lock_sha256"] == LOCK_SHA
                 and record["tower_calls"] == {"vision": int(m in (1, 3)), "audio": int(m == 2), "language": 1},
                 "fixed actual encoder input, output and tower records")
            shape = record["hidden_shape"]
            need(type(shape) is list and len(shape) == 3 and shape[0] == 1 and type(shape[1]) is int
                 and 0 < shape[1] <= 1024 and shape[2] == 768, "actual bounded hidden shape")
            values = struct.unpack("<1536f", words)
            need(all(math.isfinite(x) for x in values) and abs(sum(x*x for x in values[768:])-1) <= 1e-4,
                 "finite returned F32 words and unit point check")
    summary = {"bank_manifest": plan["bank_manifest"], "bank_result": plan["bank_result"],
               "bank_files": len(files), "bank_bytes": sum(map(len, files.values())),
               "actual_forward_records_bound": 64, "producer_source_manifest": plan["producer_source_manifest"],
               "producer_sources": plan["producer_sources"], "model_revision": MODEL,
               "full_original_video_and_weight_bytes_rehashed_here": False,
               "processor_or_hidden_tensors_recomputed": False,
               "producer_origin_authenticated_here": False}
    return root, {str(root/n): {"bytes": len(v), "sha256": identity(v)["sha256"]} for n, v in files.items()}, summary


def admit(plan):
    lock_raw, runtime_info = runtime(plan)
    root, snapshot, bank_info = bank(plan, lock_raw)
    expected = {"preparation_terminal", "encoding_terminal", "preparation_parent", "encoding_parent", "root_bank_reception", "runtime_installation"}
    need(type(plan["origin_originals"]) is list and len(plan["origin_originals"]) == 6
         and {x["role"] for x in plan["origin_originals"]} == expected, "six ROOT-reviewed actual origin originals")
    for item in plan["origin_originals"]:
        need(set(item) == {"role", "path", "identity"}, "origin original record")
        path = Path(item["path"])
        need(path.is_absolute() and path.resolve() == path, "canonical original receipt path")
        body = read(path, 1 << 20)
        pin(body, item["identity"])
        if item["role"] == "runtime_installation":
            need(identity(body)["sha256"] == "1d3881510a5f3113eaed3280119a72d89d095781d4c1aee8e45d3c9d0e87dc26",
                 "actual reviewed V6 installation receipt")
        snapshot[str(path)] = item["identity"]
    for key, path in ((plan["runtime_lock"]["identity"], plan["runtime_lock"]["path"]),
                      (plan["python"]["resolved_file"], runtime_info["resolved_python"])):
        snapshot[path] = key
    return root, snapshot, {"runtime": runtime_info, "bank": bank_info,
                            "root_frozen_plan_is_external_origin_trust_anchor": True,
                            "origin_originals": plan["origin_originals"]}


def unchanged(snapshot):
    for name, expected in snapshot.items():
        pin(read(Path(name), expected["bytes"]), expected)
