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
MEDIA_SHA = "2af49e70d84bd9806bd1a181c76af956bc2f6fbd7ce275edf5686c2b04eb5adc"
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


def restored_runtime(plan, originals, lock_raw, runtime_info):
    context = {"schema":"hepta.neural-media.runtime-restoration-binding.v3",
               "job_id":"1a28ca1ecf6-774e-75fe",
               "request_digest":"70e70716be0e8275d75c5f0da57d2836ba68387f85cf365d0d2b6bce6d3a60c7",
               "root":"/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-science-restore-missing-20261218-v3",
               "failed_parent_job_id":"1a28c698725-774e-7343",
               "failed_continuation_job_id":"1a28c891074-774e-74a8"}
    need(plan["runtime_restoration"] == context, "one fixed actual restoration attempt")
    historical = originals["runtime_installation_history"]
    need(identity(historical) == {"bytes":18866,
         "sha256":"1d3881510a5f3113eaed3280119a72d89d095781d4c1aee8e45d3c9d0e87dc26",
         "git_blob":"ece6ed3fd16fa2c7aaf8b631677576e4640b4d84"}, "old V6 installation remains historical")
    body = originals["runtime_installation"]
    need(identity(body) == {"bytes":39511,
         "sha256":"fd1e36104ecefa9db590f818dea6e46dd0d4d2ea16f0100551c64ece14fa59c6",
         "git_blob":"4ae898899957351b8d1c5a7c6bc6327284893d27"}, "exact actual v3 installation original")
    restored = parse(body)
    start_raw, terminal_raw = originals["runtime_installation_start"], originals["runtime_installation_terminal"]
    need(identity(start_raw) == {"bytes":1365,
         "sha256":"75361f18705f45aab81784456a03a99b757561488b5e0d042508786b9b401f02",
         "git_blob":"b67ad7d586a78a28877645c55c41030b231b1cbb"}, "exact normal v3 start original")
    need(identity(terminal_raw) == {"bytes":733,
         "sha256":"a7c3fb0d46997a8714aebf7725ae66b35eec918ebeb600b3e4b8023651ae748d",
         "git_blob":"ac69f0d6a2663d01be6fbb2192a3686da6b83d4b"}, "exact normal v3 successful terminal")
    started, terminal = parse(start_raw), parse(terminal_raw)
    job = started["job"]
    need(job["id"] == terminal["job_id"] == context["job_id"]
         and job["request_digest"] == context["request_digest"]
         and job["host"] == "desktop" and job["launch_state"] == "launched"
         and started["launch"]["ok"] is True, "same normal restoration event")
    need(terminal["state"] == "succeeded" and type(terminal["exit_code"]) is int
         and terminal["exit_code"] == 0 and terminal["timed_out"] is False
         and terminal["cancelled"] is False
         and all(terminal[k] is True for k in ("output_complete","output_durable","terminal_publication_confirmed")),
         "actual complete successful restoration terminal")
    for stream, expected in (("stdout",len(body)),("stderr",0)):
        counts = terminal["log_bytes"][stream]
        need(type(counts["seen"]) is int and type(counts["stored"]) is int
             and counts["seen"] == counts["stored"] == expected
             and terminal["log_synced"][stream] is True and terminal["log_truncated"][stream] is False
             and terminal["log_errors"][stream] is None, "complete restoration log accounting")
    expected = {
        "source":{"bytes":31240,"sha256":"14ef49f7a1a8bafc1c1c8edeca4a1a6c306ed94da724d22dba4e12942c9276dd",
                  "git_blob":"26cc1b461508718a194124175b24a56474a67667"},
        "input":{"bytes":589766,"sha256":"3c8c4b8885bc67a64376cd18eda6e23515bacdfd13c20bf6b483b67bfaca53a5",
                 "git_blob":"2c580c3a086d057f894ed62d8cf079c79854c7db"},
        "continuation_plan":{"bytes":9102,"sha256":"13c78b1de1410a584676c4913f70fb99bccc8c3e450025288b7fb2201849c9e7",
                             "git_blob":"2dc4c43884ec3b4955ceb46323ce9aba065faea6"},
        "loaded_helper":{"bytes":29914,"sha256":"54990b9c3d6c8ac0549b979719c1b82b2c8946e1371dae5c8df401173b0f1f28",
                         "git_blob":"89988ff0a77aadd1f4a5c45ac26edacdc3ad92f3"},
        "fixed_input":{"bytes":306604,"sha256":"d66a5fc4dfd3dbdabcdb91a33f7edc1ed4cc33f97814dc7594baa3075ac75627",
                       "git_blob":"a879fed7f98100f310358ecdc72548ca240af4d5"},
        "fixed_plan":{"bytes":117709,"sha256":"24c83f92428be7766742f509e88a4274cadc1398ec36c87558de2221b26a7136",
                      "git_blob":"358477faba9bb725d0b38d639e3ab2ef65e094e2"}}
    prior = {
        "start":{"bytes":1345,"sha256":"a9a7553fb96206811b670859eb7bbaebf6d44e99fde475f52890cb3a288f10a0",
                 "git_blob":"ebb91dbb8472d8de9746b3bcc9ad2890229da279"},
        "status":{"bytes":730,"sha256":"f6bafa9de801b60734d286a7b7313ac3eca53ff7dce294faa1a28607b321a820",
                  "git_blob":"b42b5e535888dfa69dc5f6b3c4babaf0ec2da74c"},
        "receipt":{"bytes":13289,"sha256":"ac7a7eb6203afd553a009e24a9aec43166c8c45fdcd831fc0f88c8ff5e44dedf",
                   "git_blob":"cf7216148c84db6002205e4f85d3c1b1c212ddf5"}}
    second = {
        "start":{"bytes":1359,"sha256":"4c961cfd063645293609897dc8280c61e49f34f157e79e76a6b48a869d9e7e58",
                 "git_blob":"fb7f6e12a66d4cd7b4738a45365844c041e1c45f"},
        "status":{"bytes":730,"sha256":"7af3269d3f7531a295cc8a83cd58c649c1dd32b938735cd4815213a1698bf744",
                  "git_blob":"d1f2deaa3e3cf29c59eefe5db19f501d557890f9"},
        "receipt":{"bytes":19194,"sha256":"70e28ea7c7d580a4ac8614770d98400f732ca8a3c28b9a5cf3a5bdb53fbdaed4",
                   "git_blob":"9256c9d4541eff96cb95fe46553546c525810671"}}
    need(restored["schema"] == "hepta.encoder.fixed39-environment-restoration-continuation.v2"
         and restored["environment_restored"] is True and restored["unsafe_child_group"] is False
         and "error" not in restored and "publication_error" not in restored
         and all(restored[k] == v for k,v in expected.items())
         and restored["prior_failed_attempt"] == prior
         and restored["prior_job_id"] == context["failed_parent_job_id"]
         and type(restored["prior_returncode"]) is int and restored["prior_returncode"] == 1
         and restored["prior_timeout_command_seconds"] == 360
         and restored["previous_continuation_failed_attempt"] == second
         and restored["previous_continuation_job_id"] == context["failed_continuation_job_id"]
         and type(restored["previous_continuation_returncode"]) is int
         and restored["previous_continuation_returncode"] == 1
         and restored["both_failed_attempts_preserved"] is True,
         "actual successful second continuation with both failed histories")
    for key, count in (("installed_package_count",39),("final_whole_wheel_count",39),
                       ("final_whole_wheel_bytes",289775794),("reused_original_part_count",62),
                       ("reused_original_part_bytes",57905786),("reused_copied_whole_wheels",19),
                       ("reused_copied_whole_bytes",4124324),("reused_continuation_request_count",24),
                       ("reused_continuation_request_bytes",168127699),("new_logical_GET_requests",10),
                       ("actual_new_network_body_bytes",59617985),("retries",0)):
        need(type(restored[key]) is int and restored[key] == count, "exact continuation counts")
    need(restored["network_attempted"] is True
         and restored["prior_elapsed_seconds"] == 360.31218726886436
         and restored["prior_usage"] == {
             "aggregate_cpu_seconds":7.918228,"children_maxrss_bytes":44855296,
             "maxrss_values_are_not_additive":True,"parent_cpu_seconds":0.689228,
             "parent_maxrss_bytes":27140096,"reaped_children_cpu_seconds":7.229},
         "prior failed cost preserved separately from current successful cost")
    need(restored["previous_continuation_elapsed_seconds"] == 361.67396786715835
         and restored["previous_continuation_usage"] == {
             "aggregate_cpu_seconds":8.414705000000001,"children_maxrss_bytes":36130816,
             "maxrss_values_are_not_additive":True,"parent_cpu_seconds":1.406672,
             "parent_maxrss_bytes":28372992,"reaped_children_cpu_seconds":7.008033}
         and restored["unrecorded_previous_network_bytes"] is None,
         "second failed cost retained and unknown bytes stay unknown")
    need(all(restored[k] is False for k in ("model_imported","model_downloaded","encoder_accepted",
         "science_executed","automatic_next_stage","old_V6_evidence_modified","ABI_or_model_loading_tested",
         "original_failed_attempt_rewritten","original_completed_parts_redownloaded","old_incomplete_payload_read",
         "old_failed_task_modified","power_loss_durability_proven")),
         "environment-only continuation with unrevised failed history")
    need([x["name"] for x in restored["commands"]] ==
         ["01_missing_download","02_venv","03_pip","04_install","05_check","06_layout"]
         and all(type(x["returncode"]) is int and x["returncode"] == 0
                 and x["timeout"] is False and x["group_absent"] is True for x in restored["commands"]),
         "all six real restoration commands completed with absent owned groups")
    need(plan["runtime_lock"]["path"] == context["root"]+"/evidence/runtime_lock.json"
         and restored["runtime_lock"] == identity(lock_raw)
         and restored["evidence"]["evidence/runtime_lock.json"] == plan["runtime_lock"]["identity"]
         and restored["new_python"] == runtime_info["python_path"] == plan["python"]["path"],
         "newly generated actual lock and exact restored interpreter path")
    binary = restored["system_python"]
    need({k:binary[k] for k in ("bytes","sha256")} == plan["python"]["resolved_file"]
         and binary["bytes"] == 8014048
         and binary["sha256"] == "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a",
         "current interpreter bytes equal verified restoration copies")
    return {"job_id":context["job_id"],"request_digest":context["request_digest"],
            "receipt":identity(body),"normal_start":identity(start_raw),"normal_terminal":identity(terminal_raw),
            "historical_V6_receipt":identity(historical),"historical_receipt_is_current_installation":False,
            "failed_parent_originals":prior,"failed_parent_receipt_is_current_installation":False,
            "failed_continuation_originals":second,"failed_continuation_is_current_installation":False,
            "failed_parent_bodies_rehashed_here":False,"current_source_input_plan":expected,
            "runtime_lock":identity(lock_raw),"current_interpreter_checked":True,
            "all_installed_payloads_rehashed_here":False,"normal_H_authentication_owned_by_ROOT":True}


def admit(plan):
    lock_raw, runtime_info = runtime(plan)
    caps = {name:1 << 20 for name in ("preparation_terminal","encoding_terminal",
            "preparation_parent","encoding_parent","root_bank_reception","runtime_installation_history")}
    caps.update(runtime_installation=2 << 20, runtime_installation_start=8192,
                runtime_installation_terminal=8192)
    need(type(plan["origin_originals"]) is list and len(plan["origin_originals"]) == len(caps)
         and {x["role"] for x in plan["origin_originals"]} == set(caps),
         "nine ROOT-reviewed originals with separate installation history and current event")
    originals, origin_snapshot = {}, {}
    for item in plan["origin_originals"]:
        need(set(item) == {"role","path","identity"}, "origin original record")
        path = Path(item["path"])
        need(path.is_absolute() and path.resolve() == path, "canonical original receipt path")
        body = read(path,caps[item["role"]])
        pin(body,item["identity"])
        originals[item["role"]] = body
        origin_snapshot[str(path)] = item["identity"]
    installation = restored_runtime(plan,originals,lock_raw,runtime_info)
    root, snapshot, bank_info = bank(plan,lock_raw)
    snapshot.update(origin_snapshot)
    for key, path in ((plan["runtime_lock"]["identity"],plan["runtime_lock"]["path"]),
                      (plan["python"]["resolved_file"],runtime_info["resolved_python"])):
        snapshot[path] = key
    return root, snapshot, {"runtime":runtime_info,"runtime_restoration":installation,"bank":bank_info,
                           "root_frozen_plan_is_external_origin_trust_anchor":True,
                           "origin_originals":plan["origin_originals"]}


def unchanged(snapshot):
    for name, expected in snapshot.items():
        pin(read(Path(name), expected["bytes"]), expected)
