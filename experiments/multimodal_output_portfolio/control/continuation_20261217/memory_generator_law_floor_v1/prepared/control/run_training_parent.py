"""One memory-consistent generator proposal; pure-data parent and owned lifecycle."""
import time
START = time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import types
import struct
import math
from fractions import Fraction as F

TOTAL, PARENT_RESERVE = 96 << 20, 512 << 10
CHILD_END, END = START+576, START+600
ADMISSION_SHA = "8601146ee176d9e10f1d0ea5ab32ba539a1c34241ca2c68382a66b37efa73b1d"
PHASE_SHA = "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71"
MANIFEST_SHA = "72da1022a200f85e714df44c85cb4e125d859945e444a8bb7943108e43b0c30c"
CONTINUATION_SHA = "b63107bf45e468c16c6e585df72499e4a3375f484ae340feadc547284711d01e"
OLD_MODEL_SHA = "4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"
CURRENT_FUNCTIONAL_SHA = "6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664"
VALIDATION_SOURCE_SHA = "341c7e0cf1ee05942f3314d7849a06c884e588b66e3a6792f33bac05bbc7117d"
VALIDATION_INPUT_SHA = "cf8ff9945d21d5274a0f1a0209b15029bae21c7f8f223e0c0784dcf0b813435c"
TRAIN_IDS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
TREE_SHA = "d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d"
MODEL_SHA = "bfe3c22bc05fd252a95a35264067e5facf6c968cac2b0b98f80d278edea94779"
CODEC_SHA = "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"
ACCEPTED_SHA = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
POLICY_SHA = "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
DEV_IDS = ("P03_26", "P26_30", "P28_23", "P32_07",
           "P02_13", "P11_21", "P04_26", "P07_18")
LIMITS = {"whole_seconds": 600, "child_absolute_offset_seconds": 576, "cleanup_seconds": 2,
          "cpu_soft_seconds": 480, "cpu_hard_seconds": 481, "memory_bytes": 1 << 30,
          "cpus": 1, "output_bytes": TOTAL, "parent_reserve_bytes": PARENT_RESERVE,
          "log_bytes_per_stream": 32768, "online_included": False}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def sha(raw):
    return ident(raw)["sha256"]


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "bounded regular parent input")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(len(raw) == before.st_size <= cap and fields(before) == fields(after), "stable parent input")
    return raw


def encoded(value, cap=65536):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    need(len(raw) <= cap, "bounded parent record")
    return raw


def put(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def alarm(_signal, _frame):
    raise TimeoutError("absolute parent deadline")


def resource_state():
    groups = [x[3:] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::/")]
    need(len(groups) == 1 and ".." not in Path(groups[0]).parts, "cgroup v2 identity")
    cg = Path("/sys/fs/cgroup")/groups[0].lstrip("/")
    memory, cpu = (cg/"memory.max").read_text().strip(), (cg/"cpu.max").read_text().split()
    need(memory.isdecimal() and 0 < int(memory) <= 1 << 30, "finite cgroup MemoryMax <=1 GiB")
    need(len(cpu) == 2 and all(x.isdecimal() for x in cpu) and 0 < int(cpu[0]) <= int(cpu[1]), "one CPU quota")
    need(os.nice(0) <= 15, "nice cannot be raised")
    os.nice(15-os.nice(0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (480, 481))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    return {"memory_max_bytes": int(memory), "cpu_max": cpu, "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.nice(0), "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)), "file_limit_bytes": 4 << 20}


def load_module(name, path, expected):
    raw = read(path, 65536)
    need(ident(raw)["sha256"] == expected, "fixed helper byte identity")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    return module, raw



def admit_continuation(A, spec, task, bank_sha, plan_bytes):
    need(ident(encoded(spec, 131072)[:-1])["sha256"] == CONTINUATION_SHA
         and spec["schema"] == "memory-consistent-generator-law-floor-originals.v1",
         "exact continuation without terminal LF; functional identities retain their LF")
    snapshot, raw, total = {}, {}, 0
    originals, parse = spec["originals"], A.parse
    need(len(originals) == 36, "36 complete external original roles")
    for role, item in originals.items():
        path = Path(item["path"])
        need(set(item) == {"name", "path", "identity"} and path.is_absolute()
             and path.resolve() == path and not path.is_relative_to(task)
             and str(path) not in snapshot, "distinct external canonical originals")
        body = A.read(path, item["identity"]["bytes"])
        A.pin(body, item["identity"])
        raw[role] = body
        snapshot[str(path)] = ident(body); total += len(body)
    need(len(snapshot) == 36 and total == 5263533 and plan_bytes == 20952
         and total+plan_bytes <= 16 << 20, "complete pinned originals and exact plan")
    total += plan_bytes
    outer, child, parent, verification, decision, models = [
        parse(raw[k]) for k in ("outer_manifest", "child_manifest", "parent_receipt",
                               "verification", "decision", "functional_models")]
    need(outer["schema"] == "hepta.neural-media.encoder-memory-q3.parent-artifacts.v1"
         and outer["manifest_excludes_itself"] is True and len(outer["files"]) == 123
         and child["schema"] == "neural-media-artifact-manifest-encoder-memory-q3-v1"
         and len(child["files"]) == 118, "actual completed Q3 manifests")
    child_files = {r["name"]: r for r in child["files"]}
    need(len(child_files) == 118, "no duplicate child names")
    for role, record in originals.items():
        if role in ("outer_manifest", "q3_run", "q3_source_manifest", "q3_terminal",
                    "accepted_model_source", "validation_result", "validation_terminal"):
            continue
        need(outer["files"][record["name"]] == record["identity"], "original outer mapping")
        if record["name"].startswith("calculation/") and role != "child_manifest":
            name = record["name"][12:]
            need(child_files[name] == {"name": name, **record["identity"]}, "original child mapping")
    terminal = parse(raw["q3_terminal"])
    need(terminal["job_id"] == "1a28f78b3cd-774e-94e7" and terminal["state"] == "succeeded"
         and terminal["exit_code"] == 0 and terminal["timed_out"] is False
         and terminal["cancelled"] is False and terminal["automatic_retry"] is False
         and all(terminal[k] is True for k in ("output_complete", "output_durable",
                                               "terminal_publication_confirmed")),
         "pinned normal Q3 terminal; external authentication remains ROOT's role")
    need(parent["passed"] is True and parent["child_started"] is True and parent["group_absent"] is True
         and parent["all_admitted_originals_after_verified"] is True
         and verification["completed"] is True and verification["input_and_source_postcheck_passed"] is True
         and verification["decision"] == decision and decision["committed"] is True
         and decision["old_checkpoint_sha256"] == "ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2"
         and decision["retained_checkpoint_sha256"] == ACCEPTED_SHA
         and decision["retained_text_memory_route"] is True,
         "preserve actual Q3 accepted memory model and earlier accepted baseline roles")
    need(sha(raw["seed_checkpoint"]) == ACCEPTED_SHA
         and sha(raw["seed_checkpoint"][57088:57548]) == POLICY_SHA
         and sha(raw["accepted_model_source"]) == OLD_MODEL_SHA,
         "full incumbent checkpoint, policy and original inference source")
    old_run, old_source = parse(raw["q3_run"]), parse(raw["q3_source_manifest"])
    need(parent["plan_identity"] == originals["q3_run"]["identity"]
         and verification["source_manifest_sha256"] == sha(raw["q3_source_manifest"])
         and old_run["schema"] == "hepta.neural-media.encoder-memory-q3.training-plan.v1"
         and old_run["bank_manifest"]["sha256"] == bank_sha
         and verification["input_bank"]["manifest_sha256"] == bank_sha
         and verification["source_sha256"] == {n: p["sha256"] for n, p in old_source["files"].items()},
         "original source, runtime and bank provenance")
    need(models["accepted"] == decision["old_functional_model"]
         and models["candidate"] == models["retained"] == decision["retained_functional_model"]
         and models["historical_seed"]["checkpoint_sha256"] == ACCEPTED_SHA
         and models["historical_seed"]["route"] == "current-h-v1",
         "three previously declared functional identities")
    validation, observed = parse(raw["validation_result"]), parse(raw["validation_terminal"])
    need(validation["schema"] == "hepta.memory-consistent-training-validation.v1"
         and validation["source_sha256"] == VALIDATION_SOURCE_SHA
         and validation["input_sha256"] == VALIDATION_INPUT_SHA
         and validation["validation_updated_model_sha256"] == MODEL_SHA
         and validation["q3_retained_functional_identity"] == CURRENT_FUNCTIONAL_SHA
         and all(validation[k] is True for k in (
             "complete", "passed", "default_compatibility_passed", "memory_expansion_passed",
             "fixed_call_schedule_passed", "full_checkpoint_unchanged", "full_gradient_arrays_saved",
             "input_originals_after_verified", "policy_bytes_unchanged", "rng_unchanged"))
         and validation["development_payloads_or_targets_read"] is False
         and validation["parameters_updated"] is False and len(validation["completed_files"]) == 17,
         "actual completed route and gradient validation; no scientific acceptance inherited")
    need(observed["job_id"] == spec["validation_job_id"] == "1a28fca6e47-774e-9830"
         and observed["state"] == "succeeded" and observed["exit_code"] == 0
         and observed["timed_out"] is False and observed["cancelled"] is False
         and observed["automatic_retry"] is False
         and all(observed[k] is True for k in ("output_complete", "output_durable",
                                                "terminal_publication_confirmed")),
         "pinned normal validation terminal")
    floor = spec["quality_floors"]
    need(floor["accepted_functional_identity"] == CURRENT_FUNCTIONAL_SHA
         and floor["checkpoint_sha256"] == ACCEPTED_SHA
         and floor["outer_manifest_sha256"] == sha(raw["outer_manifest"])
         and len(floor["rows"]) == 8, "fixed actual-law floor identity")
    for i, row in enumerate(floor["rows"]):
        need(row["video_id"] == TRAIN_IDS[i]
             and row["tree_identity"] == originals[f"memory_train_tree_{i}"]["identity"]
             and row["all_canonical_leaf_count"] == 73 and row["law_denominator"] == 1024
             and len(row["policy_law_quality_floor"]) == 4, "32 fixed conditional quality floors")
    return snapshot, {
        "schema": "memory-generator-law-floor-input-admission.v1", "originals": originals,
        "complete_input_bytes_including_plan": total, "incumbent_checkpoint_sha256": ACCEPTED_SHA,
        "current_accepted_functional_model": models["retained"],
        "normal_Q3_terminal_raw_sha256": sha(raw["q3_terminal"]),
        "validation_result_sha256": sha(raw["validation_result"]),
        "validation_terminal_sha256": sha(raw["validation_terminal"]),
        "validation_all_18_payloads_rehashed_here": False,
        "source_job_authenticated_here": False, "all_Q3_124_originals_revalidated_here": False}, raw


def output_schedule():
    caps = {"initialization.json": 65536, "input_originals.json": 65536,
        "source_execution_mapping.json": 16384, "proposal.json": 32768,
        "train_quality.json": 131072, "decision.json": 32768, "functional_models.json": 32768,
        "checkpoint_distances.json": 8192, "development_observation.json": 131072,
        "verification.json": 262144, "ARTIFACT_MANIFEST.json": 262144}
    for role in ("incumbent", "proposed", "retained"):
        caps[f"checkpoints/{role}.f32le"] = 3308492
        caps[f"checkpoints/{role}.layout.json"] = 16384
    for prefix in ("reference/memory_train", "reference/memory_dev",
                   "train_baseline", "train_candidate", "retained_dev"):
        for i in range(8):
            caps[f"{prefix}/tree_{i:02d}.json"] = 131072 if prefix.startswith("reference/") else 196608
            if not prefix.startswith("reference/"):
                caps[f"{prefix}/tree_{i:02d}.payloads.bin"] = 76*32768
        caps[prefix+"/interval_input.json"] = 196608
        caps[prefix+"/interval.json"] = 65536
        caps[prefix+"/content.json"] = 4096
    need(len(caps) == 96 and sum(caps.values()) == 78930788
         and sum(caps.values())+PARENT_RESERVE == 79455076 <= TOTAL,
         "96 complete child originals plus unchanged parent reserve")
    return caps


def inspect_functional(A, files, report, incoming, model_raw):
    decision = A.parse(files["decision.json"])
    need(type(decision["committed"]) is bool, "one explicit finite decision")
    bodies = {r: files[f"checkpoints/{r}.f32le"] for r in ("incumbent", "proposed", "retained")}
    layout0 = A.parse(incoming["seed_layout"])
    for role, body in bodies.items():
        layout = A.parse(files[f"checkpoints/{role}.layout.json"])
        need(len(body) == 3308492 and body[57088:57548] == incoming["seed_checkpoint"][57088:57548]
             and sha(body[57088:57548]) == POLICY_SHA
             and layout["layout"] == layout0["layout"] and layout["parameters"] == 827123
             and layout["sha256"] == sha(body) and layout["static_output_feedback"] is False
             and all(math.isfinite(x) and abs(x) <= 4 for (x,) in struct.iter_unpack("<f", body)),
             "full finite checkpoint, original layout and all policy words")
    need(bodies["incumbent"] == incoming["seed_checkpoint"]
         and A.parse(files["checkpoints/incumbent.layout.json"]) == layout0
         and bodies["retained"] == bodies["proposed" if decision["committed"] else "incumbent"],
         "literal retained bytes without partial rollback")
    def functional(checkpoint_sha, source_sha):
        value = {"schema": "neural-media-functional-model.v1", "checkpoint_sha256": checkpoint_sha,
            "model_source_sha256": source_sha, "codec_source_sha256": CODEC_SHA,
            "tree_route_source_sha256": TREE_SHA, "tree_entrypoint": "build_tree_text_memory",
            "route": "text-initial-memory-v1"}
        return {**value, "identity_sha256": sha(encoded(value))}
    incumbent = functional(ACCEPTED_SHA, OLD_MODEL_SHA)
    candidate = functional(sha(bodies["proposed"]), MODEL_SHA)
    retained = candidate if decision["committed"] else incumbent
    need(incumbent == A.parse(incoming["functional_models"])["retained"]
         and incumbent["identity_sha256"] == CURRENT_FUNCTIONAL_SHA
         and report["current_accepted_functional_model_before"] == incumbent
         and report["current_accepted_functional_model_after"] == retained,
         "HOLD keeps the complete old class/source/route tuple")
    old_prefix = incoming["accepted_model_source"].split(b"def soft_partition(", 1)[0]
    new_prefix = model_raw.split(b"def soft_partition(", 1)[0]
    need(sha(incoming["accepted_model_source"]) == OLD_MODEL_SHA and sha(model_raw) == MODEL_SHA
         and old_prefix == new_prefix and len(old_prefix) > 6000,
         "real inference and loader prefix, not a source-label assertion")
    execution = {"schema": "memory-generator-execution-source-mapping.v1",
        "accepted_and_HOLD_class_source_sha256": OLD_MODEL_SHA,
        "training_and_candidate_class_source_sha256": MODEL_SHA,
        "shared_inference_prefix_bytes": len(old_prefix), "shared_inference_prefix_sha256": sha(old_prefix),
        "shared_inference_definitions_exact_bytes_equal": True,
        "actual_tree_module_source_sha256": TREE_SHA, "runtime_layout_checked_by_outer_contract": True,
        "identity_is_not_cross_environment_floating_point_equivalence": True}
    expected = {"incumbent": incumbent, "candidate": candidate, "retained": retained,
        "execution_sources": execution, "numeric_runtime_and_layout_bound_by_outer_contract": True}
    need(A.parse(files["source_execution_mapping.json"]) == execution
         and A.parse(files["functional_models.json"]) == expected, "complete functional roles")
    distance = {"incumbent_to_candidate": checkpoint_distance(bodies["incumbent"], bodies["proposed"]),
                "retained_checkpoint_sha256": sha(bodies["retained"])}
    need(A.parse(files["checkpoint_distances.json"]) == distance,
         "exact saved-word displacement; no new incumbent R8 acceptance guard")
    return expected


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def inspect_cohort(A, files, prefix, fresh, memory=False):
    records, paths, totals, atoms, incomplete, payload_bytes = [], [], [F(0)]*4, [], 0, 0
    modes = ("text", "image", "audio", "video")
    for packet in range(8):
        name = f"{prefix}/tree_{packet:02d}.json"; record = A.parse(files[name])
        need(record["schema"] == "neural-media-complete-tree-payload-v1"
             and record["source_record_schema"] == ("neural-media-actual-tree-text-initial-memory-v1"
                  if memory else "neural-media-actual-tree-completion-v1")
             and record["requested_modalities"] == [True]*4
             and len(record["policy_nodes"]) == 9 and len(record["payloads"]) == 76
             and len(record["leaves"]) == 73, "complete typed tree records")
        if memory:
            c = bytes.fromhex(record["encoder_memory"]["f32_hex"])
            need(len(c) == 64 and all(math.isfinite(x) and abs(x) <= 1 for (x,) in struct.iter_unpack("<f", c))
                 and record["encoder_memory"] == {"f32_hex": c.hex(), "sha256": ident(c)["sha256"],
                     "source": "same tree model.initial output before actions",
                     "policy_reads_memory_as_extra_feature": False}
                 and c.hex() == record["policy_nodes"][0]["state_f32_hex"]
                 and record["decoder_route"] == "text-initial-memory-v1"
                 and record["markov_state"] == "persistent encoder c plus current public h; actor uses original h only"
                 and record["memory_is_not_a_cached_head_or_payload"] is True
                 and record["head_argument_is_before_innovation"] is True,
                 "separate persistent encoder memory with original current public state")
            for node in record["policy_nodes"]:
                need(node["encoder_memory_f32_sha256"] == ident(c)["sha256"], "one immutable per-tree memory")
            for index, payload in enumerate(record["payloads"]):
                node_index = 0 if index < 4 or (index-4) % 9 == 0 else (index-4)//9+1
                public_hex = record["policy_nodes"][node_index]["state_f32_hex"]
                is_text = payload["mode"] == "text"
                need(payload["emission_public_state_f32_hex"] == public_hex
                     and payload["model_head_argument_state_f32_hex"] == (c.hex() if is_text else public_hex)
                     and payload["text_uses_encoder_memory"] is is_text,
                     "head argument is before the original innovation, never private re-tanh")
        else:
            need("encoder_memory" not in record and "decoder_route" not in record,
                 "legacy route is not mislabeled as the new functional model")
        storage = record["payload_storage"]; body = files.get(name[:-5]+".payloads.bin")
        need(storage["count"] == 76 and len(storage["offsets"]) == 76
             and storage["deduplicated"] is False and record["payloads_fully_saved"] is True,
             "all canonical payloads indexed")
        qualities, cursor = [], 0
        for index, payload in enumerate(record["payloads"]):
            need(storage["offsets"][index] == cursor and 0 <= payload["bytes"] <= 32768,
                 "contiguous source-approved payload offsets")
            q = F(*map(int, payload["quality"])); need(0 <= q <= 1, "finite quality domain")
            qualities.append(q)
            if fresh:
                piece = body[cursor:cursor+payload["bytes"]]
                need(ident(piece) == {"bytes": payload["bytes"], "sha256": payload["sha256"]},
                     "full original new payload slices")
            cursor += payload["bytes"]
        need(all(sum(p["mode"] == m for p in record["payloads"]) == 19 for m in modes),
             "19 canonical emissions of each modality")
        if fresh:
            need(cursor == len(body) and storage["bundle"] == {"name": name[:-5]+".payloads.bin", **ident(body)},
                 "whole new bundle without hidden bytes")
            payload_bytes += cursor
        for node in record["policy_nodes"]:
            words = struct.unpack("<5f", bytes.fromhex(node["policy_f32_hex"]))
            legal = node["legal_actions"]
            need(legal == sorted(set(legal)) and legal and all(0 <= j < 5 for j in legal)
                 and all(math.isfinite(x) and x > 0 for x in words), "represented legal actor")
            p = [F.from_float(x) for x in words]; z = sum(p[j] for j in legal)
            norm = [p[j]/z if j in legal else F(0) for j in range(5)]
            quotas = [(16-len(legal))*x for x in norm]; floors = [int(q//1) for q in quotas]
            order = sorted(legal, key=lambda j: (-(quotas[j]-floors[j]), j))
            for j in order[:16-len(legal)-sum(floors)]: floors[j] += 1
            need(node["integer_counts"] == [floors[j]+int(j in legal) for j in range(5)]
                 and node["normalized_represented_probabilities"] == [pair(x) for x in norm],
                 "original exact Hamilton integerization, no actor replay")
        k = record["policy_nodes"][0]["integer_counts"]
        template = [([0, 1, 2, 3], ["STOP"], 0, 64*k[4])]
        for branch in range(8):
            a, s, first = branch//2, (-1, 1)[branch%2], 4+9*branch
            ell = record["policy_nodes"][branch+1]["integer_counts"]
            current = [0, 1, 2, 3]; current[a] = first
            template.append((current, [a, s, "STOP"], 1, 2*k[a]*ell[4]))
            for b in range(4):
                for j, t in enumerate((-1, 1)):
                    ids = list(current); ids[b] = first+1+2*b+j
                    template.append((ids, [a, s, b, t], 2, k[a]*ell[b]))
        for leaf, (ids, path, depth, count) in zip(record["leaves"], template):
            need(leaf["payload_ids"] == ids and leaf["path"] == path and leaf["depth"] == depth
                 and leaf["count"] == count and all(record["payloads"][i]["mode"] == modes[m]
                                                   for m, i in enumerate(ids)), "all 73 canonical leaves")
            q = sum(qualities[i] for i in ids)/8 + min(qualities[i] for i in ids)/2
            fee = F(8+5*depth+1+int(depth < 2), 64)
            complete = all(record["payloads"][i]["structural_complete"] for i in ids)
            reward = q-fee if complete else F(-1); incomplete += int(not complete)
            need(leaf["quality"] == pair(q) and leaf["fee"] == pair(fee)
                 and leaf["reward"] == pair(reward) and leaf["reward_q32_raw"] == round(reward*(1 << 32))
                 and leaf["structural_complete"] is complete, "saved actual score and failure law")
            for m, i in enumerate(ids): totals[m] += qualities[i]
            if count:
                atoms.append({"count": count, "reward_q32_raw": leaf["reward_q32_raw"],
                              "continuation_f64_bits": "0000000000000000"})
        need(sum(l["count"] for l in record["leaves"]) == 1024, "all per-tree mass retained")
        paths.append([l["path"] for l in record["leaves"]]); records.append(record)
    raw_input = json.dumps({"eta_f64_bits": "3ff0000000000000", "atoms": atoms},
                           sort_keys=True, separators=(",", ":")).encode("ascii")
    need(files[prefix+"/interval_input.json"] == raw_input and sum(a["count"] for a in atoms) == 8192,
         "original complete cohort law including failure")
    interval = A.parse(files[prefix+"/interval.json"])
    need(interval["input_sha256"] == ident(raw_input)["sha256"] and interval["total_count"] == 8192
         and interval["atom_count"] == len(atoms), "original interval report binding")
    content = {"schema": "fixed-uniform-canonical-path-content-v1", "contexts": 8,
        "paths_per_context": 73, "denominator": 584,
        "canonical_paths_sha256": ident(json.dumps(paths, separators=(",", ":")).encode("ascii"))["sha256"],
        "quality_means": [pair(x/584) for x in totals], "incomplete_path_count": incomplete,
        "policy_counts_used_as_mu": False, "context_ids": [r["video_id"] for r in records]}
    need(A.parse(files[prefix+"/content.json"]) == content, "exact fixed-mu original summaries")
    return records, interval, content, payload_bytes


def cohort_metrics(records):
    def qp(value):
        return F(*map(int, value))
    def pack(values):
        return [[str(x.numerator), str(x.denominator)] for x in values]
    rows = []
    for record in records:
        qualities = [qp(p["quality"]) for p in record["payloads"]]
        weighted, uniform, fee, reward, incomplete_mass = [F(0)]*4, [F(0)]*4, F(0), F(0), 0
        depth_mass = [0, 0, 0]
        for leaf in record["leaves"]:
            count = leaf["count"]
            for m, index in enumerate(leaf["payload_ids"]):
                uniform[m] += qualities[index]
                weighted[m] += count*qualities[index]
            fee += count*qp(leaf["fee"])
            reward += count*qp(leaf["reward"])
            depth_mass[leaf["depth"]] += count
            incomplete_mass += count*int(not leaf["structural_complete"])
        need(sum(depth_mass) == 1024, "all recorded law mass")
        rows.append({"video_id": record["video_id"], "targets_sha256": record["targets_sha256"],
            "fixed_mu_quality": pack([q/73 for q in uniform]),
            "policy_weighted_quality": pack([q/1024 for q in weighted]),
            "expected_fee": pack([fee/1024])[0], "expected_reward": pack([reward/1024])[0],
            "depth_mass": depth_mass, "incomplete_mass": incomplete_mass,
            "law_denominator": 1024,
            "root_counts": record["policy_nodes"][0]["integer_counts"],
            "all_node_counts": [n["integer_counts"] for n in record["policy_nodes"]]})
    need(len(rows) == 8, "fixed eight contexts")
    return {"schema": "memory-generator-law-floor-cohort-metrics.v1", "contexts": rows,
        "fixed_mu_quality": pack([sum(qp(r["fixed_mu_quality"][m]) for r in rows)/8 for m in range(4)]),
        "policy_weighted_quality": pack([sum(qp(r["policy_weighted_quality"][m]) for r in rows)/8 for m in range(4)]),
        "expected_fee": pack([sum(qp(r["expected_fee"]) for r in rows)/8])[0],
        "expected_reward": pack([sum(qp(r["expected_reward"]) for r in rows)/8])[0],
        "incomplete_mass": sum(r["incomplete_mass"] for r in rows),
        "law_denominator": 8192, "fixed_mu_denominator": 584,
        "qualities_recomputed_from_saved_rational_fields_only": True,
        "natural_population_guarantee": False}

def comparable_record(record):
    value = dict(record)
    value["payload_storage"] = dict(record["payload_storage"])
    value["payload_storage"]["bundle"] = {
        k: v for k, v in record["payload_storage"]["bundle"].items() if k != "name"}
    return value

def law_floor_gate(metrics, floor):
    rows = []
    need(len(metrics["contexts"]) == len(floor["rows"]) == 8, "exact floor row domain")
    for actual, fixed in zip(metrics["contexts"], floor["rows"]):
        need(actual["video_id"] == fixed["video_id"] and actual["law_denominator"] == 1024,
             "same conditional context and full candidate law")
        for m, (value, threshold) in enumerate(zip(
                actual["policy_weighted_quality"], fixed["policy_law_quality_floor"])):
            q, kappa = F(*map(int, value)), F(*map(int, threshold))
            need(F(0) <= q <= 1 and F(0) <= kappa <= 1, "bounded rational quality")
            delta = q-kappa
            rows.append({"video_id": actual["video_id"], "modality": m,
                         "candidate": value, "floor": threshold,
                         "difference": [str(delta.numerator), str(delta.denominator)],
                         "passed": delta >= 0})
    need(len(rows) == 32, "all conditional floors without omissions")
    return {"schema": "memory-generator-32-conditional-law-floor.v1", "rows": rows,
            "passed": all(r["passed"] for r in rows), "tolerance": ["0", "1"],
            "measure": "each context: same actual candidate count/chance law as CE",
            "context_prior_for_global_CE": ["1", "8"],
            "pathwise_floor_claimed": False, "natural_population_guarantee": False}

def checkpoint_distance(before, after):
    need(len(before) == len(after) == 3308492, "two full exact F32 checkpoints")
    def units(word):
        sign, exponent, mantissa = word >> 31, (word >> 23) & 255, word & 8388607
        need(exponent != 255, "finite checkpoint distance words")
        magnitude = mantissa if exponent == 0 else (8388608+mantissa) << (exponent-1)
        return -magnitude if sign else magnitude
    changed, squared = 0, 0
    for (a,), (b,) in zip(struct.iter_unpack("<I", before), struct.iter_unpack("<I", after)):
        changed += int(a != b)
        squared += (units(a)-units(b))**2
    return {"old_sha256": sha(before), "new_sha256": sha(after), "changed_F32_words": changed,
            "squared_norm_integer": str(squared), "squared_norm_scale_exponent": -298,
            "is_a_new_total_radius_acceptance_gate": False,
            "repair_R8_center_is_post_soft_candidate_not_incumbent": True}




def improvement(old, new):
    def endpoint(value):
        return F(int(value["numerator"]), int(value["denominator"]))
    lower = endpoint(new["ce_interval"]["lower"]) - endpoint(old["ce_interval"]["upper"])
    return {"new_minus_old_quantized_ce_lower": pair(lower),
            "required_unquantized_margin": pair(F(1, 1 << 32)),
            "strictly_accepted": lower > F(1, 1 << 32),
            "unquantized_ce_gain_lower": pair(lower - F(1, 1 << 32))}

def content_improvement(old, new):
    for field in ("schema", "contexts", "paths_per_context", "denominator",
                  "canonical_paths_sha256", "context_ids"):
        need(old[field] == new[field], "fixed-mu public cohort binding")
    need(old["policy_counts_used_as_mu"] is False and new["policy_counts_used_as_mu"] is False,
               "mu cannot follow the policy")
    before = [F(int(a), int(b)) for a, b in old["quality_means"]]
    after = [F(int(a), int(b)) for a, b in new["quality_means"]]
    need(len(before) == len(after) == 4
               and all(F(0) <= q <= F(1) for q in before+after), "four exact content means")
    gains = [b-a for a, b in zip(before, after)]
    complete = new["incomplete_path_count"] == 0
    improved = all(q > 0 for q in gains)
    result = {"schema": "actual-completion-and-content-gate-v1",
              "mu_denominator": 584, "canonical_paths_sha256": new["canonical_paths_sha256"],
              "context_ids": new["context_ids"],
              "quality_before": [pair(q) for q in before], "quality_after": [pair(q) for q in after],
              "quality_gain": [pair(q) for q in gains],
              "strict_per_modality_threshold": ["0", "1"],
              "candidate_incomplete_path_count": new["incomplete_path_count"],
              "all_candidate_paths_complete": complete, "all_modalities_strictly_improved": improved,
              "content_gate_passed": complete and improved,
              "incomplete_path_locations_preserved_in_actual_trees": True,
              "selection_uses_evaluation_targets": False}
    need(len(json.dumps(result, separators=(",", ":")).encode("ascii")) <= 4096,
               "bounded content decision")
    return result


def inspect_root_repairs(A, raw_files, verification, train_records):
    ids = ["P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105"]
    lengths = (10, 14, 13, 9, 24, 21, 13, 11)
    fields = (("root_initial_calls", "proposal_root_initial_calls"),
              ("root_head_calls", "proposal_text_head_calls"),
              ("root_byte_decodes", "proposal_text_byte_decodes"),
              ("lstsq_calls", "proposal_lstsq_calls"),
              ("private_feature_views_constructed", "proposal_private_feature_views"),
              ("sweeps_completed", "proposal_solver_sweeps"),
              ("groups_visited", "proposal_solver_groups"),
              ("constraints_scanned", "proposal_solver_constraint_scans"),
              ("dual_block_visits", "proposal_solver_blocks"),
              ("dual_block_changes", "proposal_solver_block_changes"),
              ("paired_block_solves", "proposal_solver_paired_blocks"),
              ("single_block_solves", "proposal_solver_single_blocks"),
              ("degenerate_pair_fallbacks", "proposal_solver_degenerate_pairs"),
              ("box_projection_calls", "proposal_solver_box_projections"),
              ("nnqp_candidates_compared", "proposal_solver_nnqp_candidates"),
              ("reconstruction_groups_completed", "proposal_solver_reconstruction_groups"),
              ("reconstruction_support_entries", "proposal_solver_reconstruction_support"),
              ("slot_batch_calls", "proposal_solver_slot_batch_calls"),
              ("slot_batches_scored", "proposal_solver_slot_batches_scored"),
              ("batched_score_words", "proposal_solver_full_score_words"),
              ("geometry_dot_calls", "proposal_solver_geometry_dots"))
    counts = {name: 0 for name, _ in fields}
    complete_stops = ("completed_fixed_sweeps", "stationary_complete_sweep")
    stops = {k: 0 for k in complete_stops+("solver_cpu_budget", "solver_wall_budget",
                                         "nonfinite_generation", "dual_reconstruction_drift")}
    reasons = tuple(stops)[2:]+("F32 parameter box; no post-certificate clamp",
              "combined exact F32 head edit exceeds radius",
              "actual F32 legal margin or decoded target mismatch")
    batch_positions = [list(range(length+1)) for length in lengths for _ in (0, -1, 1)]
    batch_sizes = [len(row) for row in batch_positions]
    applied = 0
    def hx(value, size):
        return type(value) is str and len(value) == size and all(c in "0123456789abcdef" for c in value)
    proposal = A.parse(raw_files["proposal.json"])
    decision = A.parse(raw_files["decision.json"])
    row = proposal["root_text_repair"]
    gradients = [["adapter_w",49152],["adapter_b",64],["flow1_w",5632],["flow1_b",128],["flow2_w",2048],["flow2_b",64],["head0_w",1052672],["head0_b",65792],["head1_w",196608],["head1_b",12288],["head2_w",1024000],["head2_b",64000],["head3_w",786432],["head3_b",49152]]
    need(proposal["generator_step_schema"] == "fixed-policy-generator-soft-step.v1"
         and proposal["objective"] == "continuous-soft-policy-joint"
         and proposal["generator_parameters"] == 827008 and proposal["frozen_policy_parameters"] == 115
         and proposal["gradient_block_count"] == 14 and proposal["policy_bytes_unchanged"] is True
         and proposal["surrogate_text_route"] == "text-initial-memory-v1"
         and proposal["surrogate_initial_memory_detached"] is False
         and proposal["frozen_policy_sha256"] == POLICY_SHA
         and proposal["policy_probabilities_and_count_law_frozen"] is False
         and [[b["name"], b["gradient_bytes"]] for b in proposal["gradient_blocks"]] == gradients
         and all(hx(b["gradient_sha256"], 64) for b in proposal["gradient_blocks"]),
         "all fourteen generator gradients; no policy updates or detached-h claim")
    need(proposal["old_checkpoint_sha256"] == decision["old_checkpoint_sha256"]
         and proposal["candidate_checkpoint_sha256"] == decision["candidate_checkpoint_sha256"]
         and proposal["soft_step_metadata_scope"] == "pre-repair candidate only"
         and proposal["total_proposal_norm_certified"] is False, "bound sparse-repair proposal")
    need(row["schema"] == "post-soft-three-root-hildreth-slot-batch-v2"
         and row["method"] == "persistent-nnqp2-slot-batch-v2"
         and row["dtype"] == "torch.float64"
         and (row["gamma"], row["generation_margin"], row["combined_edit_radius"])
             == ("1/256", "1/128", "8")
         and row["generation_ball_projection"] is False and row["ball_projection_calls"] == 0
         and row["persistent_shared_multipliers"] is True and row["persistent_box_residual"] is True
         and row["normalized_gram_determinant_floor"] == "1/1099511627776"
         and row["dual_reconstruction_relative_tolerance"] == "1/4294967296"
         and (row["active_multiplier_cap"], row["dual_reconstruction_group_cap"],
              row["dual_reconstruction_support_cap"]) == (47232, 369, 47232)
         and (row["anchors"], row["legal_competitors_per_probe"], row["slots"]) == (369, 66027, 25)
         and (row["sweep_cap"], row["group_cap"], row["constraint_scan_cap"]) == (64, 23616, 4225728)
         and (row["slot_batch_cap"], row["full_score_word_cap"], row["batch_size_cap"],
              row["dense_multiplier_cells"], row["geometry_dot_cap"]) == (1536, 6069312, 25, 94833, 300)
         and row["solver_order"] == "view wavefront; ascending position; same per-slot view order"
         and row["per_slot_order_unchanged"] is True
         and row["cross_slot_F64_bitidentical_claimed"] is False
         and (row["solver_cpu_cap_seconds"], row["solver_wall_cap_seconds"]) == (4, 8)
         and row["view_order"] == [0, -1, 1]
         and row["solver_caps_are_cooperative_and_share_outer_deadline"] is True
         and row["actual_tree_evaluations_added"] == 0 and row["evaluation_targets_used"] is False,
         "fixed solver, finite work and training-only scope")
    need(all(row[k] is False for k in ("full_inequality_qp_minimum_claimed", "infeasibility_claimed",
         "f32_edit_minimum_claimed", "soft_checkpoint_saved",
         "external_radius_replay_from_final_checkpoint_alone", "external_full_margin_replay_from_hashes_alone"))
         and row["probe_whole_finite_head_required"] is True
         and row["multiplier_values_saved"] is False and row["dual_lower_bound_certified"] is False
         and row["exact_floating_dual_invariant_claimed"] is False, "limited certificate scope")
    need(len(row["roots"]) == 8 and len(row["views"]) == 24
         and row["private_feature_views_constructed"] == 24, "complete frozen root views")
    for i, root in enumerate(row["roots"]):
        need(len(root) == 4 and root[0] == ids[i] and root[3] == lengths[i]
             and hx(root[1], 64) and root[2] == train_records[i]["targets_sha256"][0], "fixed root metadata")
        for j, sigma in enumerate((0, -1, 1)):
            view = row["views"][3*i+j]
            need(len(view) == 3 and view[:2] == [i, sigma] and hx(view[2], 64)
                 and (sigma != 0 or view[2] == root[1]), "fixed private-feature view metadata")
    need(row["root_columns"] == ["video_id", "base_h_f32_sha256", "target_sha256", "target_bytes"]
         and row["view_columns"] == ["packet_index", "innovation", "private_feature_f32_sha256"]
         and row["probe_columns"] == ["view_index", "head_f32_sha256", "payload_hex", "payload_sha256",
             "minimum_margin_integer_units_2pow_minus149", "target_equal"]
         and row["solver_slot_columns"] == ["position", "active_views", "groups_visited",
             "dual_block_changes", "maximum_observed_deficit_f64_bits"], "compact table layouts")
    need(len(row["before"]) == 24 and len(row["after"]) in (0, 24)
         and row["root_head_calls"] == row["root_byte_decodes"] == 24+len(row["after"])
         and row["root_initial_calls"] == 8+(8 if row["after"] else 0)
         and row["lstsq_calls"] == 0, "returned probe and initial counts")
    for label in ("before", "after"):
        certified = True
        for i, probe in enumerate(row[label]):
            need(len(probe) == 6 and probe[0] == i and hx(probe[1], 64)
                 and type(probe[2]) is str and len(probe[2]) <= 126
                 and type(probe[4]) is str and len(probe[4]) <= 90
                 and str(int(probe[4])) == probe[4] and type(probe[5]) is bool,
                 "bounded actual probe report")
            body = bytes.fromhex(probe[2])
            body.decode("utf-8", errors="strict")
            root = row["roots"][i//3]
            matched = ident(body)["sha256"] == root[2] and len(body) == root[3]
            need(0 < len(body) <= 63 and body.hex() == probe[2]
                 and ident(body)["sha256"] == probe[3] and probe[5] == matched,
                 "reported actual payload bytes and target identity")
            certified = certified and int(probe[4]) >= (1 << 141) and matched
        if row[label]:
            need(row[label+"_certified"] is certified, "reported exact integer margin conjunction")
    need(row["solver_stop"] in stops and len(row["solver_slots"]) == 25
         and all(type(row[k]) is int for k, _ in fields)
         and all(type(row[k]) is int for k in ("active_multiplier_peak", "active_multipliers")),
         "complete finite-work diagnostic types")
    n, sweeps = row["groups_visited"], row["sweeps_completed"]
    scored, calls = row["slot_batches_scored"], row["slot_batch_calls"]
    whole, tail = divmod(scored, 24)
    call_whole, call_tail = divmod(calls, 24)
    expected_groups = whole*369+sum(batch_sizes[:tail])
    expected_words = 257*(call_whole*369+sum(batch_sizes[:call_tail]))
    largest = max(batch_sizes[:min(calls, 24)], default=0)
    need(0 <= scored <= calls <= 1536 and calls <= scored+1
         and 0 <= n == expected_groups <= 23616
         and 0 <= sweeps <= 64 and sweeps <= whole <= sweeps+1
         and row["constraints_scanned"] == n*179-scored
         and row["batched_score_words"] == expected_words <= 6069312
         and type(row["max_batch_size"]) is int and row["max_batch_size"] == largest <= 25
         and 24 <= row["geometry_dot_calls"] <= 300
         and 0 <= row["dual_block_changes"] <= row["dual_block_visits"] <= n
         and row["paired_block_solves"]+row["single_block_solves"] == row["dual_block_visits"]
         and 0 <= row["degenerate_pair_fallbacks"] <= row["single_block_solves"]
         and row["box_projection_calls"] == 2*row["dual_block_changes"]
         and row["paired_block_solves"] <= row["nnqp_candidates_compared"] <= 5*row["paired_block_solves"]
         and 0 <= row["active_multipliers"] <= row["active_multiplier_peak"]
             <= min(66027, 2*row["dual_block_changes"])
         and 0 <= row["reconstruction_groups_completed"] <= 369
         and 0 <= row["reconstruction_support_entries"] <= row["active_multipliers"]
         and type(row["dual_reconstruction_completed"]) is bool,
         "bounded scored wavefront prefix, not the old position-major prefix")
    stage = row["solver_stage"]
    need(stage in ("setup", "sweeps", "reconstruction", "completed_reconstruction"),
         "finite solver stage")
    if stage == "setup":
        need(calls == scored == n == sweeps == 0
             and row["setup_cpu_seconds_f64_bits"] is None
             and row["setup_wall_seconds_f64_bits"] is None,
             "setup may stop before the first wavefront")
    else:
        need(row["geometry_dot_calls"] == 300
             and hx(row["setup_cpu_seconds_f64_bits"], 16)
             and hx(row["setup_wall_seconds_f64_bits"], 16),
             "all setup and geometry included in the same solver clock")
    if stage in ("setup", "sweeps"):
        need(row["reconstruction_groups_completed"] == row["reconstruction_support_entries"] == 0
             and row["dual_reconstruction_completed"] is False,
             "no reconstruction before the sweep loop finishes")
    need(row["dual_reconstruction_completed"] is (stage == "completed_reconstruction"),
         "stage and reconstruction observation agree")
    updates = 0
    for position, slot in enumerate(row["solver_slots"]):
        active = 3*sum(position <= length for length in lengths)
        visited = whole*active+sum(position in positions for positions in batch_positions[:tail])
        need(len(slot) == 5 and slot[:3] == [position, active, visited]
             and type(slot[3]) is int and 0 <= slot[3] <= visited and hx(slot[4], 16),
             "every slot has the exact scored view prefix")
        updates += slot[3]
    need(updates == row["dual_block_changes"]
         and all(hx(row[k], 16) for k in ("solver_cpu_seconds_f64_bits", "solver_wall_seconds_f64_bits",
             "total_repair_cpu_seconds_f64_bits", "total_repair_wall_seconds_f64_bits"))
         and row["repair_cost_included_in_worker_total"] is True
         and type(row["applied"]) is bool, "nonadditive repair cost observation")
    if row["solver_stop"] == "completed_fixed_sweeps":
        need(sweeps == 64 and n == 23616 and row["constraints_scanned"] == 4225728,
             "all declared fixed sweeps completed")
    if row["solver_stop"] in complete_stops:
        need(1 <= sweeps <= 64 and n == 369*sweeps
             and row["dual_reconstruction_completed"] is True
             and row["reconstruction_groups_completed"] == 369
             and row["reconstruction_support_entries"] == row["active_multipliers"]
             and hx(row["multiplier_support_sha256"], 64)
             and all(hx(row[k], 16) for k in ("generation_edit_norm_f64_bits",
                 "dual_reconstruction_max_abs_f64_bits", "dual_reconstruction_tolerance_f64_bits",
                 "boxed_dual_f64_point_bits")), "complete point reconstruction, not a dual certificate")
    stops[row["solver_stop"]] += 1
    if row["applied"]:
        need(row["solver_stop"] in complete_stops
             and row["all_parameters_in_box"] is True and row["radius_passed_exact_f32"] is True
             and 0 <= int(row["edit_squared_integer_units_2pow_minus298"]) <= (64 << 298)
             and int(row["radius_squared_integer_bound"]) == (64 << 298)
             and row["edited_words_compared"] == 109225 and row["unchanged_tail_exact"] is True
             and row["nontext_parameters_unchanged"] is True and row["after_certified"] is True
             and row["certified_retained_text_paths_per_context"] == 57
             and row["root_certificate_is_not_full_tree_acceptance"] is True
             and len(row["after"]) == 24 and row["fallback"] is None,
             "reported combined bounded F32 three-view certificate")
        applied += 1
    else:
        need(row["rejection"] in reasons and row["fallback"] == "unchanged soft candidate"
             and (row["solver_stop"] in complete_stops
                  or row["rejection"] == row["solver_stop"]),
             "finite noncertificate keeps soft proposal; no infeasibility conclusion")
    for name in counts:
        counts[name] += row[name]

    need(verification["proposal_work"] == row and verification["proposal_calls"] == 1
         and verification["proposal_returned"] is True, "one returned repair and original complete observation")
    return {"counts": counts, "solver_stops": stops, "applied": applied, "rejected": 1-applied,
            "soft_checkpoint_absent_external_norm_replay_not_claimed": True,
            "full_logits_and_private_features_absent_external_margin_replay_not_claimed": True,
            "repair_cpu_is_subset_of_worker_cpu": True}


def inspect_child(A, calculation, bank_sha, spec, incoming, source_spec, bank_root, model_raw, admission):
    caps = output_schedule()
    files = A.inventory(calculation, 96, TOTAL-PARENT_RESERVE, 4 << 20)
    need(set(files) == set(caps) and all(len(files[n]) <= caps[n] for n in caps), "96 exact bounded child originals")
    v, manifest = A.parse(files["verification.json"]), A.parse(files["ARTIFACT_MANIFEST.json"])
    listed = {r["name"]: r for r in manifest["files"]}
    expected = {n: {"name": n, **ident(b)} for n, b in files.items() if n != "ARTIFACT_MANIFEST.json"}
    need(len(listed) == len(manifest["files"]) == 95 and listed == expected
         and manifest["schema"] == "neural-media-artifact-manifest-memory-generator-law-floor-v1"
         and manifest["verification_sha256"] == sha(files["verification.json"])
         and manifest["total_before_manifest"] == sum(r["bytes"] for r in listed.values())
         and manifest["output_cap"] == TOTAL, "full child manifest including verification")
    prefix = {r["name"]: r for r in v["artifact_prefix"]}
    need(len(prefix) == len(v["artifact_prefix"]) == 94
         and prefix == {n: r for n, r in expected.items() if n != "verification.json"}
         and v["artifact_bytes_before_final"] == sum(r["bytes"] for r in prefix.values()), "complete pre-final prefix")
    fixed = {"model_parameters": 827123, "generator_parameters": 827008, "frozen_policy_parameters": 115,
        "actual_tree_count": 24, "strict_batch_count": 3, "content_summary_count": 3,
        "proposal_calls": 1, "full_checkpoint_count": 3, "full_checkpoint_bytes": 9925476,
        "canonical_tree_head_emissions": 1824, "canonical_tree_byte_decodes": 1824,
        "canonical_tree_payload_bundle_files": 24, "canonical_tree_payloads_saved": 1824,
        "actual_policy_calls": 216, "actual_advance_calls": 192, "actual_initial_calls": 24,
        "exact_leaf_scores": 1752, "surrogate_head_calls": 608, "surrogate_policy_calls": 72,
        "surrogate_advance_calls": 64, "surrogate_initial_calls": 8, "surrogate_autograd_calls": 1,
        "cached_tree_records_reused": 16, "cached_interval_reports_reused": 2,
        "input_validation_byte_decodes": 128, "cached_interval_enclose_calls": 0,
        "large_encoder_new_forward_calls_in_worker": 0, "new_policy_search_calls": 0,
        "observed_extra_candidate_attempts": 0}
    need(all(type(v[k]) is int and v[k] == value for k, value in fixed.items()), "one complete proposal schedule")
    need(v["schema"] == "natural-neural-media-memory-generator-law-floor-v1" and v.get("failure") is None
         and v["source_manifest_sha256"] == MANIFEST_SHA
         and v["source_sha256"] == {n:p["sha256"] for n,p in source_spec.items()}
         and v["torch_version"] == "2.14.1+cpu" and v["torch_threads"] == 1
         and v["frozen_policy_sha256"] == POLICY_SHA
         and v["scientific_acceptance_protocol"] == "strict-CE-and-32-conditional-law-floors-v1",
         "new protocol with exact current scientific closure")
    yes = ("completed", "input_and_source_postcheck_passed", "historical_strict_B_unchanged",
        "fresh_baseline_and_all_32_floor_equalities_verified", "proposal_returned",
        "torch_cpu_rng_state_unchanged", "policy_parameters_unchanged", "all_new_canonical_payloads_saved",
        "surrogate_is_not_actual_serialized_CE", "proposal_repair_counts_are_separate",
        "development_loaded_for_model_after_saved_decision", "scientific_acceptance_performed",
        "all_prior_scientific_files_left_unchanged")
    no = ("foundation_encoder_trained", "pretrained_decoder_used", "natural_population_improvement_established",
          "full_neural_global_optimality_established", "deployment_accepted", "provenance_authority_created_here")
    need(all(v[k] is True for k in yes) and all(v[k] is False for k in no), "complete scope without deployment authority")
    need(A.parse(files["initialization.json"]) == v["continuation"] == admission
         and A.parse(files["input_originals.json"]) == {"originals":spec["originals"], "all_revalidated":True,
             "original_count":36, "cached_dev_metadata_used_for_selection":False}, "same admitted raw originals")
    for label in ("memory_train", "memory_dev"):
        for i in range(8):
            need(files[f"reference/{label}/tree_{i:02d}.json"] == incoming[f"{label}_tree_{i}"], "cached tree original")
        for name in ("interval_input", "interval", "content"):
            need(files[f"reference/{label}/{name}.json"] == incoming[label+"_"+name], "cached numerical original")
    identities = inspect_functional(A, files, v, incoming, model_raw)
    cohorts = {name: inspect_cohort(A, files, name, not name.startswith("reference/"), memory=True)
               for name in ("reference/memory_train", "train_baseline", "train_candidate",
                            "reference/memory_dev", "retained_dev")}
    bank_raw = A.read(bank_root/"BANK_MANIFEST.json", 262144)
    need(sha(bank_raw) == bank_sha, "same full bank metadata")
    packets = A.parse(bank_raw)["packets"]
    train, dev = [[p for p in packets if p["split"] == split] for split in ("train", "eval")]
    need(tuple(p["video_id"] for p in train) == TRAIN_IDS and tuple(p["video_id"] for p in dev) == DEV_IDS
         and v["training_contexts"] == list(TRAIN_IDS) and v["development_contexts"] == list(DEV_IDS),
         "frozen train and postdecision development membership")
    bank_records = {}
    for packet in packets:
        for record in packet["inputs"]+packet["targets"]+[packet["embedding"]]:
            need(bank_records.setdefault(record["name"],record) == record, "one bank original identity")
    need(v["input_identities"] == bank_records and v["input_bank"]["manifest_sha256"] == bank_sha
         and (v["input_bank"]["packet_count"],v["input_bank"]["train_count"],v["input_bank"]["eval_count"]) == (16,8,8),
         "all model-facing bank bytes remain pinned")
    for name, (records, interval, content, _size) in cohorts.items():
        cohort = dev if name in ("reference/memory_dev", "retained_dev") else train
        need(content["context_ids"] == [p["video_id"] for p in cohort]
             and interval["schema"] == "empirical-count-entropic-exact-input-interval-v1"
             and interval["interval_for_declared_exact_inputs"] is True
             and interval["input_provenance_verified"] is False and interval["population_error_bound"] is None
             and interval["production_adopted"] is False and interval["candidate_accepted"] is False,
             "finite saved interval scope")
        lo,hi = interval["ce_interval"]["lower"],interval["ce_interval"]["upper"]
        need(F(int(lo["numerator"]),int(lo["denominator"])) <= F(int(hi["numerator"]),int(hi["denominator"])),
             "ordered exact saved endpoints")
        for record, packet in zip(records,cohort):
            need(record["video_id"] == packet["video_id"]
                 and record["targets_sha256"] == [r["sha256"] for r in packet["targets"]], "bound actual targets")
    cached, baseline, candidate, old_dev, retained = [cohorts[n] for n in
        ("reference/memory_train","train_baseline","train_candidate","reference/memory_dev","retained_dev")]
    need(all(comparable_record(a) == comparable_record(b) for a,b in zip(cached[0],baseline[0]))
         and cached[1:3] == baseline[1:3], "fresh full baseline reproduces original Q3 law")
    metrics0, metrics1 = cohort_metrics(baseline[0]),cohort_metrics(candidate[0])
    floor = spec["quality_floors"]
    floor0,floor1 = law_floor_gate(metrics0,floor),law_floor_gate(metrics1,floor)
    need(floor0["passed"] and all(F(*map(int,r["difference"])) == 0 for r in floor0["rows"])
         and baseline[2]["quality_means"][0] == ["1","1"], "all 32 baseline floors and strict-B saturation")
    ce, legacy = improvement(baseline[1],candidate[1]),content_improvement(baseline[2],candidate[2])
    committed = ce["strictly_accepted"] and floor1["passed"]
    quality = {"schema":"memory-generator-training-quality.v1","fixed_floors":floor,
        "baseline":metrics0,"candidate":metrics1,"fresh_baseline_floor_equality":floor0,
        "candidate_actual_law_floor_gate":floor1,"historical_uniform_strict_B":legacy,
        "candidate_CE_and_floors_use_same_full_law":True}
    need(legacy["content_gate_passed"] is False
         and A.parse(files["train_quality.json"]) == v["quality_measures"] == quality, "separate exact measures and gates")
    d = A.parse(files["decision.json"])
    expected_d = {"schema":"memory-generator-law-floor-decision.v1","candidate_number":1,
        "committed":committed,"finite_pairwise":ce,"quality_floor_gate":floor1,
        "legacy_B_pass":False,"legacy_CE_and_B_pass":False,"new_law_floor_pass":floor1["passed"],
        "new_protocol_commit":committed,"historical_uniform_strict_B":legacy,"old_strict_B_reclassified_as_pass":False,
        "new_acceptance_protocol":"strict-CE-and-32-conditional-law-floors-v1",
        "old_checkpoint_sha256":ACCEPTED_SHA,"candidate_checkpoint_sha256":identities["candidate"]["checkpoint_sha256"],
        "old_functional_model":identities["incumbent"],"proposed_functional_model":identities["candidate"],
        "retained_functional_model":identities["retained"],"retained_checkpoint_sha256":identities["retained"]["checkpoint_sha256"],
        "policy_parameters_unchanged":True,"selection_uses_development":False,
        "retained_class_is_legacy_on_HOLD":not committed,"deployment_accepted":False}
    need(d == v["decision"] == expected_d, "strict CE and own-law 32 floors, never historical B relabeling")
    proposal = A.parse(files["proposal.json"])
    need(proposal["step"] == "1/8" and proposal["global_norm_cap"] == "1/1"
         and proposal["parameter_clip"] == ["-4","4"]
         and proposal["gradient_scope"] == "14 generator blocks; fixed policy derivatives through h retained"
         and proposal["actual_serialized_objective_gradient_claimed"] is False
         and proposal["self_normalized_ratio_gradient"] is False and proposal["full_gradient_arrays_saved"] is False,
         "original surrogate scope without an actual-CE gradient claim")
    def f64(bits):
        need(type(bits) is str and len(bits) == 16 and all(c in "0123456789abcdef" for c in bits), "binary64 word")
        value = struct.unpack(">d",bytes.fromhex(bits))[0]
        need(math.isfinite(value), "finite observed scalar")
        return value
    norm = f64(proposal["gradient_l2_f64_bits"])
    need(norm >= 0 and f64(proposal["scale_f64_bits"]) == (1/8)/max(1,norm)
         and len(proposal["gradient_commitment_sha256"]) == 64
         and all(c in "0123456789abcdef" for c in proposal["gradient_commitment_sha256"]),
         "reported norm/scale relation; hashes do not replay full gradients")
    f64(proposal["surrogate_value_f64_bits"])
    repair = inspect_root_repairs(A,files,v,baseline[0])
    if not committed:
        need(all(comparable_record(a) == comparable_record(b) for a,b in zip(old_dev[0],retained[0]))
             and old_dev[1:3] == retained[1:3], "HOLD reproduces original legacy-class memory dev law")
    observation = {"schema":"memory-generator-postdecision-development.v1",
        "baseline":cohort_metrics(old_dev[0]),"retained":cohort_metrics(retained[0]),
        "finite_pairwise":improvement(old_dev[1],retained[1]),
        "historical_uniform_content_difference":content_improvement(old_dev[2],retained[2]),
        "retained_functional_model":identities["retained"],"used_for_selection":False,
        "new_candidate_generated_from_development":False}
    need(A.parse(files["development_observation.json"]) == v["development_observation"] == observation,
         "complete postdecision development observation")
    fresh = [baseline,candidate,retained]
    need(v["canonical_tree_payload_bytes"] == sum(c[3] for c in fresh)
         and v["strict_positive_atoms"] == sum(c[1]["atom_count"] for c in fresh),
         "all new payload bytes and own-law positive atoms")
    return {"verification":ident(files["verification.json"]),"child_files":96,
        "child_bytes":sum(map(len,files.values())),"fresh_trees":24,"fresh_payloads":1824,
        "committed":committed,"new_protocol_commit":committed,"legacy_B_pass":False,
        "legacy_CE_and_B_pass":False,"new_law_floor_pass":floor1["passed"],
        "complete_functional_models":identities,"repair":repair,
        "codec_or_model_reexecuted_by_parent":False,"interval_engine_reexecuted_by_parent":False}


def inventory_output(out):
    found, issues, total = {}, [], 0
    for p in out.rglob("*"):
        if p.is_symlink() or (not p.is_dir() and not p.is_file()):
            issues.append(str(p.relative_to(out)))
            continue
        if p.is_dir():
            continue
        name = p.relative_to(out).as_posix()
        if len(found) >= 512:
            issues.append("file-count overflow; raw namespace retained")
            break
        size = p.stat().st_size
        total += size
        item = {"bytes": size, "sha256": None}
        try:
            item = ident(read(p, 4 << 20))
        except BaseException as exc:
            if isinstance(exc, TimeoutError):
                raise
            item["read_error"] = type(exc).__name__+": "+str(exc)[:256]
            issues.append(name)
        found[name] = item
    return found, issues, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--plan-sha256", required=True)
    ap.add_argument("--source-sha256", required=True)
    args = ap.parse_args()
    source_path = Path(__file__)
    need(source_path.is_absolute() and source_path.resolve() == source_path
         and source_path.name == "run_training_parent.py", "canonical staged parent")
    source_raw = read(source_path, 98304)
    need(ident(source_raw)["sha256"] == args.source_sha256, "externally bound parent source")
    need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3) and sys.flags.isolated
         and sys.dont_write_bytecode and not sys.flags.optimize
         and sys.orig_argv[1:5] == ["-I", "-B", "-u", str(source_path)], "fixed isolated file invocation")
    control, task = source_path.parent, source_path.parent.parent
    need(control.name == "control" and task.resolve() == task and Path(args.plan) == task/"RUN_BOUND.json",
         "fixed owned stage layout")
    out = task/"run_01"
    need(not out.exists() and not out.is_symlink(), "fresh single run, no retry")
    os.umask(0o077)
    out.mkdir(mode=0o700)
    report = {"schema": "hepta.neural-media.memory-generator-law-floor.parent.v1", "passed": False,
              "scientific_acceptance_protocol": "strict-CE-and-32-conditional-law-floors-v1",
              "scientific_acceptance_performed": None, "production_owner_change_requested": False,
              "deployment_accepted": False, "automatic_retries": 0, "child_started": False,
              "group_absent": None, "limits": LIMITS, "source_identity": ident(source_raw),
              "outer_terminal_exit_zero_required": True, "online_included": False}
    A, snapshot, phase_row = None, {}, None
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, CHILD_END-time.monotonic()))
    try:
        report["observed_resources"] = resource_state()
        A, admission_raw = load_module("typed_v2_input_admission", control/"admit_training_inputs.py", ADMISSION_SHA)
        phase, phase_raw = load_module("typed_v2_frozen_phase", control/"frozen_phase.py", PHASE_SHA)
        plan_raw = read(task/"RUN_BOUND.json", 131072)
        need(ident(plan_raw)["sha256"] == args.plan_sha256, "ROOT frozen exact input plan")
        plan = A.parse(plan_raw)
        need(set(plan) == {"schema", "task_root", "python", "runtime_lock", "bank_root", "bank_manifest",
                          "bank_result", "producer_source_manifest", "producer_sources", "origin_originals", "runtime_restoration", "limits", "generator_continuation"}
             and plan["schema"] == "hepta.neural-media.memory-generator-law-floor.training-plan.v1"
             and plan["task_root"] == str(task) and plan["limits"] == LIMITS, "exact plan and unchanged limits")
        report["plan_identity"] = ident(plan_raw)
        manifest_raw = read(task/"sources/SOURCE_MANIFEST.json", 65536)
        need(ident(manifest_raw)["sha256"] == MANIFEST_SHA, "fixed weights-plus-route source manifest")
        source_spec = A.parse(manifest_raw)["files"]
        original_bytes = {"control/run_training_parent.py": source_raw,
                          "control/admit_training_inputs.py": admission_raw, "control/frozen_phase.py": phase_raw,
                          "RUN_BOUND.json": plan_raw, "sources/SOURCE_MANIFEST.json": manifest_raw}
        for name, item in source_spec.items():
            body = A.read(A.child(task/"sources", name), 65536)
            need(A.identity(body) == {k: item[k] for k in ("bytes", "sha256", "git_blob")}, "frozen worker byte identity")
            original_bytes["sources/"+name] = body
        paths = tuple(p for p in task.rglob("*") if not p.is_relative_to(out))
        need(not any(p.is_symlink() for p in paths)
             and {p.relative_to(task).as_posix() for p in paths if p.is_file()} == set(original_bytes),
             "exact pre-materialized source/plan namespace")
        bank_root, snapshot, admission = A.admit(plan)
        need(not bank_root.is_relative_to(task) and not task.is_relative_to(bank_root)
             and all(not Path(p).is_relative_to(task) for p in snapshot), "read-only external originals")
        report["admission"] = admission
        continuation_snapshot, continuation_report, incoming = admit_continuation(
            A, plan["generator_continuation"], task, plan["bank_manifest"]["sha256"], len(plan_raw))
        need(not set(snapshot).intersection(continuation_snapshot), "separate existing source roles")
        snapshot.update(continuation_snapshot)
        report["generator_continuation_admission"] = continuation_report
        snapshot.update({str(task/n): ident(b) for n, b in original_bytes.items()})
        remaining = CHILD_END-time.monotonic()
        need(0 < remaining <= 576, "remaining shared stage-plus-child duration")
        argv = [sys.executable, "-I", "-B", "-u", str(task/"sources/neural_media_worker.py"),
                "--bank-root", str(bank_root), "--bank-manifest-sha256", plan["bank_manifest"]["sha256"],
                "--source-manifest-sha256", MANIFEST_SHA, "--plan-sha256", args.plan_sha256,
                "--output", str(out/"calculation"),
                "--remaining-seconds", repr(remaining)]
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1",
                           TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
        for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                     "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "RAYON_NUM_THREADS"):
            environment[name] = "1"
        os.chdir(task)
        signal.setitimer(signal.ITIMER_REAL, 0)
        phase_row = phase.run_phase(argv, environment=environment,
            logs={"stdout": out/"child.stdout", "stderr": out/"child.stderr"}, deadline=CHILD_END, cap=32768)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, END-time.monotonic()))
        report.update(child_started="pid" in phase_row, group_absent=phase_row.get("group_absent"))
        put(out/"child_phase.json", encoded(phase_row))
        need(phase_row["complete"] and phase_row.get("group_absent") is True, "child lifecycle/resource failure")
        report["child_result"] = inspect_child(A, out/"calculation", plan["bank_manifest"]["sha256"],
            plan["generator_continuation"], incoming, source_spec, bank_root,
            original_bytes["sources/neural_media_model.py"], continuation_report)
        report["scientific_acceptance_performed"] = True
        report["passed"] = True
    except BaseException as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    finally:
        signal.setitimer(signal.ITIMER_REAL, max(0.001, END-time.monotonic()))
        if A is not None and snapshot:
            try:
                A.unchanged(snapshot)
                report["all_admitted_originals_after_verified"] = True
            except BaseException as exc:
                if isinstance(exc, TimeoutError):
                    raise
                report.update(passed=False, original_postcheck_error={"type": type(exc).__name__, "message": str(exc)[:1000]})
    artifacts, issues, total = inventory_output(out)
    if issues:
        report.update(passed=False, inventory_issues=issues)
    allowed = {"child.stdout", "child.stderr", "child_phase.json"} | {"calculation/"+n for n in output_schedule()}
    if not set(artifacts) <= allowed:
        report.update(passed=False, unexpected_output_namespace=True)
    if total > TOTAL-131072:
        report.update(passed=False, output_cap_exceeded=True)
    if time.monotonic() >= END:
        report.update(passed=False, absolute_deadline_exceeded=True)
    usage = {n: resource.getrusage(k) for n, k in (("self", resource.RUSAGE_SELF), ("reaped_children", resource.RUSAGE_CHILDREN))}
    report["usage_before_publication"] = {n: {"user_cpu_seconds": u.ru_utime, "system_cpu_seconds": u.ru_stime,
        "cpu_seconds": u.ru_utime+u.ru_stime, "maxrss_bytes": u.ru_maxrss*1024} for n, u in usage.items()}
    report.update(aggregate_cpu_seconds=sum(u.ru_utime+u.ru_stime for u in usage.values()),
                  cpu_limit_scope="per process 480/481; no aggregate 480-second CPU claim",
                  peak_RSS_values_not_additive=True, elapsed_before_publication=time.monotonic()-START,
                  output_bytes_before_parent_records=total, external_collection_reserve_bytes=131072,
                  normal_error_prefix_retained=True, hard_kill_may_prevent_final_receipt=True)
    receipt = encoded(report)
    index = encoded({"schema": "hepta.neural-media.memory-generator-law-floor.parent-artifacts.v1",
                     "files": dict(artifacts, **{"parent_receipt.json": ident(receipt)}),
                     "manifest_excludes_itself": True, "external_input_and_source_originals_excluded": True}, 131072)
    need(total+len(receipt)+len(index)+131072 <= TOTAL, "whole output including external receipt reserve")
    put(out/"parent_receipt.json", receipt)
    put(out/"ARTIFACT_MANIFEST.json", index)
    passed = report["passed"] and time.monotonic() < END
    signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({"passed": passed, "deployment_accepted": False, "task": str(task),
                      "parent_receipt": ident(receipt), "artifact_manifest": ident(index)}), flush=True)
    return 0 if passed and time.monotonic() < END else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(json.dumps({"parent_failed": type(error).__name__, "reason": str(error)[:1000],
                          "raw_prefix_preserved": True, "automatic_retries": 0}), flush=True)
        raise SystemExit(1)
