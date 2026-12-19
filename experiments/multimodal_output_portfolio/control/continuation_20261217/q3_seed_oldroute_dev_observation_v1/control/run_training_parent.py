"""Q3 same-seed old-route dev observation; pure-data parent and owned child lifecycle."""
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
CHILD_END, END = START+156, START+180
ADMISSION_SHA = "8601146ee176d9e10f1d0ea5ab32ba539a1c34241ca2c68382a66b37efa73b1d"
PHASE_SHA = "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71"
MANIFEST_SHA = "c9a067171df1af3737b8bf498b7056a4dd7f597d600047ced5b10004399aabc1"
CONTINUATION_SHA = "99cfa25ad6f3bcd92ae6a9b4f6197cc6e469a5a58e523c0b2885dfc3b2aaea1c"
OLD_TREE_SHA = "8b367e7df7915728b9d5291aadf00daf8a49062934ce06b7baf2605d762bdda9"
OLD_TREE_BYTES = 18204
TREE_SHA = "d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d"
MODEL_SHA = "4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"
CODEC_SHA = "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"
ACCEPTED_SHA = "ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2"
SEED_SHA = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
POLICY_SHA = "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
DEV_IDS = ("P03_26", "P26_30", "P28_23", "P32_07",
           "P02_13", "P11_21", "P04_26", "P07_18")
LIMITS = {"whole_seconds": 180, "child_absolute_offset_seconds": 156, "cleanup_seconds": 2,
          "cpu_soft_seconds": 120, "cpu_hard_seconds": 121, "memory_bytes": 1 << 30,
          "cpus": 1, "output_bytes": TOTAL, "parent_reserve_bytes": PARENT_RESERVE,
          "log_bytes_per_stream": 32768, "online_included": False}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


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
    resource.setrlimit(resource.RLIMIT_CPU, (120, 121))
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



def admit_continuation(A, spec, task):
    need(ident(encoded(spec, 131072))["sha256"] == CONTINUATION_SHA
         and spec["schema"] == "q3-seed-oldroute-dev-observation-originals.v1",
         "exact observational original table")
    snapshot, incoming, total = {}, {}, 0
    for role, item in spec["originals"].items():
        path = Path(item["path"])
        need(set(item) == {"name", "path", "identity"} and path.is_absolute()
             and path.resolve() == path and not path.is_relative_to(task)
             and str(path) not in snapshot, "distinct external canonical originals")
        body = A.read(path, item["identity"]["bytes"])
        A.pin(body, item["identity"])
        incoming[role] = body
        snapshot[str(path)] = ident(body); total += len(body)
    need(len(snapshot) == 43 and total == 15561722 and total+131072 <= 16 << 20,
         "all 43 original bytes plus bounded complete new plan")
    outer, child, parent, verification, decision, models = [
        A.parse(incoming[k]) for k in ("outer_manifest", "child_manifest", "parent_receipt",
                                      "verification", "decision", "functional_models")]
    need(outer["schema"] == "hepta.neural-media.encoder-memory-q3.parent-artifacts.v1"
         and outer["manifest_excludes_itself"] is True and len(outer["files"]) == 123
         and child["schema"] == "neural-media-artifact-manifest-encoder-memory-q3-v1"
         and len(child["files"]) == 118, "actual Q3 outer and child manifests")
    listed = {r["name"]: r for r in child["files"]}
    need(len(listed) == 118, "unique original child members")
    for role, item in spec["originals"].items():
        if role in ("outer_manifest", "q3_run", "q3_source_manifest", "q3_terminal"):
            continue
        need(outer["files"][item["name"]] == item["identity"], "exact outer original mapping")
        if item["name"].startswith("calculation/") and role != "child_manifest":
            name = item["name"][12:]
            need(listed[name] == {"name": name, **item["identity"]}, "exact child original mapping")
    terminal = A.parse(incoming["q3_terminal"])
    need(terminal["job_id"] == "1a28f78b3cd-774e-94e7" and terminal["state"] == "succeeded"
         and terminal["exit_code"] == 0 and terminal["timed_out"] is False
         and terminal["cancelled"] is False and terminal["automatic_retry"] is False
         and all(terminal[k] is True for k in ("output_complete", "output_durable",
                                              "terminal_publication_confirmed")),
         "pinned normal Q3 terminal; authentication remains external")
    need(parent["passed"] is True and parent["child_started"] is True and parent["group_absent"] is True
         and parent["all_admitted_originals_after_verified"] is True
         and verification["completed"] is True and verification["input_and_source_postcheck_passed"] is True
         and verification["decision"] == decision and decision["committed"] is True
         and decision["old_checkpoint_sha256"] == ACCEPTED_SHA
         and decision["retained_checkpoint_sha256"] == SEED_SHA
         and decision["retained_text_memory_route"] is True
         and models["retained"] == decision["retained_functional_model"],
         "preserve Q3 actual accepted memory model, no new selection")
    old_run, old_source = A.parse(incoming["q3_run"]), A.parse(incoming["q3_source_manifest"])
    need(parent["plan_identity"] == spec["originals"]["q3_run"]["identity"]
         and old_run["schema"] == "hepta.neural-media.encoder-memory-q3.training-plan.v1"
         and verification["source_manifest_sha256"] == ident(incoming["q3_source_manifest"])["sha256"]
         and verification["source_sha256"] == {n: p["sha256"] for n, p in old_source["files"].items()},
         "complete prior source and plan bindings")
    return snapshot, {"schema": "q3-oldroute-dev-originals-admission.v1",
        "original_count": 43, "complete_input_bytes": total, "originals": spec["originals"],
        "all_Q3_124_originals_revalidated_here": False, "source_job_authenticated_here": False,
        "current_accepted_functional_model": models["retained"],
        "cached_references_not_reexecuted": True}, incoming


def output_schedule():
    caps = {"initialization.json": 65536, "input_originals.json": 65536,
            "functional_models.json": 32768, "route_checks.json": 131072,
            "comparison.json": 32768, "cohort_metrics.json": 131072,
            "verification.json": 262144, "ARTIFACT_MANIFEST.json": 262144}
    for role in ("accepted", "seed"):
        caps[f"checkpoints/{role}.f32le"] = 3308492
        caps[f"checkpoints/{role}.layout.json"] = 16384
    for prefix in ("reference/baseline_dev", "reference/memory_dev", "seed_oldroute_dev"):
        for i in range(8):
            caps[f"{prefix}/tree_{i:02d}.json"] = 131072 if prefix.startswith("reference/") else 196608
            if not prefix.startswith("reference/"):
                caps[f"{prefix}/tree_{i:02d}.payloads.bin"] = 76*32768
        caps[prefix+"/interval_input.json"] = 196608
        caps[prefix+"/interval.json"] = 65536
        caps[prefix+"/content.json"] = 4096
    need(len(caps) == 53 and sum(caps.values()) == 32024472
         and sum(caps.values())+PARENT_RESERVE == 32548760 <= TOTAL,
         "all 53 child files and original parent reserve")
    return caps


def inspect_functional(A, files, report, incoming):
    def functional(checkpoint_sha, memory):
        value = {"schema": "neural-media-functional-model.v1", "checkpoint_sha256": checkpoint_sha,
            "model_source_sha256": MODEL_SHA, "codec_source_sha256": CODEC_SHA,
            "tree_route_source_sha256": TREE_SHA if memory else OLD_TREE_SHA,
            "tree_entrypoint": "build_tree_text_memory" if memory else "build_tree",
            "route": "text-initial-memory-v1" if memory else "current-h-v1"}
        return {**value, "identity_sha256": ident(encoded(value))["sha256"]}
    identities = {"accepted_oldroute": functional(ACCEPTED_SHA, False),
        "seed_oldroute": functional(SEED_SHA, False), "seed_memory": functional(SEED_SHA, True)}
    mapping = {"definition_source_sha256": OLD_TREE_SHA, "exact_prefix_bytes": OLD_TREE_BYTES,
        "actual_module_sha256": TREE_SHA, "original_build_tree_definition_unchanged": True}
    original = A.parse(incoming["functional_models"])
    need(original["accepted"] == identities["accepted_oldroute"]
         and original["historical_seed"] == identities["seed_oldroute"]
         and original["retained"] == identities["seed_memory"],
         "same weights for route ablation, ef11 is only the separate old reference")
    expected = {"models": identities, "old_route_execution_mapping": mapping,
        "newly_observed": "seed_oldroute", "cached": ["accepted_oldroute", "seed_memory"],
        "current_accepted_before_and_after": identities["seed_memory"],
        "scientific_acceptance_performed": False}
    need(A.parse(files["functional_models.json"]) == expected and report["functional_models"] == identities
         and report["continuation"]["functional_models"] == identities
         and report["continuation"]["old_route_execution_mapping"] == mapping
         and report["current_accepted_functional_model_before"] == identities["seed_memory"]
         and report["current_accepted_functional_model_after"] == identities["seed_memory"],
         "no acceptance or model-state transition in observational execution")
    accepted, seed = [files[f"checkpoints/{r}.f32le"] for r in ("accepted", "seed")]
    need(len(accepted) == len(seed) == 3308492
         and ident(accepted)["sha256"] == ACCEPTED_SHA and ident(seed)["sha256"] == SEED_SHA
         and accepted == incoming["accepted_checkpoint"] and seed == incoming["seed_checkpoint"]
         and accepted[57088:57548] == seed[57088:57548]
         and ident(seed[57088:57548])["sha256"] == POLICY_SHA, "complete checkpoint and all policy words")
    seed_layout = A.parse(files["checkpoints/seed.layout.json"])
    for role in ("accepted", "seed"):
        raw = files[f"checkpoints/{role}.f32le"]; layout_raw = files[f"checkpoints/{role}.layout.json"]
        layout = A.parse(layout_raw)
        need(layout_raw == incoming[role+"_layout"] and layout["layout"] == seed_layout["layout"]
             and layout["sha256"] == ident(raw)["sha256"] and layout["parameters"] == 827123
             and layout["static_output_feedback"] is False
             and all(math.isfinite(x) and abs(x) <= 4 for (x,) in struct.iter_unpack("<f", raw)),
             "complete original finite checkpoint and exact layout")
    return identities, mapping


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
    need(len(rows) == 8, "fixed eight dev contexts")
    return {"schema": "q3-observational-cohort-metrics.v1", "contexts": rows,
        "fixed_mu_quality": pack([sum(qp(r["fixed_mu_quality"][m]) for r in rows)/8 for m in range(4)]),
        "policy_weighted_quality": pack([sum(qp(r["policy_weighted_quality"][m]) for r in rows)/8 for m in range(4)]),
        "expected_fee": pack([sum(qp(r["expected_fee"]) for r in rows)/8])[0],
        "expected_reward": pack([sum(qp(r["expected_reward"]) for r in rows)/8])[0],
        "incomplete_mass": sum(r["incomplete_mass"] for r in rows),
        "law_denominator": 8192, "fixed_mu_denominator": 584,
        "qualities_recomputed_from_saved_rational_fields_only": True,
        "natural_population_guarantee": False}


def route_observation(old_records, old_bundles, memory_records, memory_bundles):
    rows, terminal = [], []
    for packet, (old, old_body, new, new_body) in enumerate(zip(
            old_records, old_bundles, memory_records, memory_bundles)):
        need(old["video_id"] == new["video_id"]
             and old["targets_sha256"] == new["targets_sha256"], "same observation context and targets")
        old_raw, new_raw = [], []
        for record, body, result in ((old, old_body, old_raw), (new, new_body, new_raw)):
            storage = record["payload_storage"]
            cursor = 0
            for index, payload in enumerate(record["payloads"]):
                need(storage["offsets"][index] == cursor, "complete observation offsets")
                part = body[cursor:cursor+payload["bytes"]]
                need(len(part) == payload["bytes"] and hashlib.sha256(part).hexdigest() == payload["sha256"],
                     "complete observation payload bytes")
                result.append(part)
                cursor += len(part)
            need(len(result) == 76 and cursor == len(body)
                 and storage["bundle"]["bytes"] == len(body)
                 and storage["bundle"]["sha256"] == hashlib.sha256(body).hexdigest(),
                 "all 76 observed payloads")
        node_equal = [{k: v for k, v in n.items() if k != "encoder_memory_f32_sha256"} == o
                      for o, n in zip(old["policy_nodes"], new["policy_nodes"])]
        counts_equal = [a["path"] == b["path"] and a["count"] == b["count"]
                        for a, b in zip(old["leaves"], new["leaves"])]
        nontext = [old_raw[j] == new_raw[j] for j, p in enumerate(old["payloads"]) if p["mode"] != "text"]
        roots = [old_raw[j] == new_raw[j] for j in (0, 4, 13)]
        row = {"video_id": old["video_id"], "packet_index": packet,
            "initial_h0_f32_hex": old["policy_nodes"][0]["state_f32_hex"],
            "memory_c_equals_fresh_old_h0": new["encoder_memory"]["f32_hex"] == old["policy_nodes"][0]["state_f32_hex"],
            "policy_nodes_equal_ignoring_added_memory_field": node_equal,
            "canonical_paths_and_counts_equal": counts_equal,
            "nontext_payload_bytes_equal": nontext, "root_text_payload_bytes_equal": roots}
        need(len(node_equal) == 9 and len(counts_equal) == 73 and len(nontext) == 57, "complete comparison shape")
        rows.append(row)
        for branch in range(8):
            for j, sigma in enumerate((-1, 1)):
                index = 5+9*branch+j
                a, b = old["payloads"][index], new["payloads"][index]
                need(a["mode"] == b["mode"] == "text", "terminal text index")
                terminal.append({"video_id": old["video_id"], "payload_index": index,
                    "first_action": branch//2, "first_sigma": (-1, 1)[branch % 2], "last_sigma": sigma,
                    "old_raw_hex": old_raw[index].hex(), "memory_raw_hex": new_raw[index].hex(),
                    "old_sha256": a["sha256"], "memory_sha256": b["sha256"],
                    "old_quality": a["quality"], "memory_quality": b["quality"],
                    "raw_equal": old_raw[index] == new_raw[index]})
    need(len(rows) == 8 and len(terminal) == 128, "complete eight-context route observation")
    comparable = all(r["memory_c_equals_fresh_old_h0"]
        and all(r["policy_nodes_equal_ignoring_added_memory_field"])
        and all(r["canonical_paths_and_counts_equal"])
        and all(r["nontext_payload_bytes_equal"])
        and all(r["root_text_payload_bytes_equal"]) for r in rows)
    return {"schema": "q3-seed-oldroute-vs-memory-observed-bytes.v1", "contexts": rows,
        "terminal_text": terminal, "all_route_isolation_checks_passed": comparable,
        "all_608_raw_payloads_checked_per_law": True, "same_frozen_seed_weights": True,
        "old_route_reexecuted": True, "memory_route_reexecuted": False,
        "used_for_training_selection_or_acceptance": False,
        "different_functional_model_observation_not_a_new_checkpoint": True}


def observational_comparisons(intervals, metrics):
    def endpoint(value):
        return F(int(value["numerator"]), int(value["denominator"]))
    def qp(value):
        return F(*map(int, value))
    def packed(value):
        return [str(value.numerator), str(value.denominator)]
    margin, rows = F(1, 1 << 32), {}
    for name, before, after in (
            ("seed_oldroute_minus_accepted_oldroute", "accepted_oldroute", "seed_oldroute"),
            ("seed_memory_minus_seed_oldroute", "seed_oldroute", "seed_memory"),
            ("seed_memory_minus_accepted_oldroute", "accepted_oldroute", "seed_memory")):
        old, new = intervals[before]["ce_interval"], intervals[after]["ce_interval"]
        lo = endpoint(new["lower"])-endpoint(old["upper"])
        hi = endpoint(new["upper"])-endpoint(old["lower"])
        a, b = metrics[before], metrics[after]
        rows[name] = {"before": before, "after": after,
            "quantized_ce_difference": {"lower": packed(lo), "upper": packed(hi)},
            "unquantized_ce_difference": {"lower": packed(lo-margin), "upper": packed(hi+margin)},
            "Q32_difference_error_allowance": packed(margin),
            "strictly_positive_from_interval": lo > margin,
            "strictly_negative_from_interval": hi < -margin,
            "fixed_mu_quality_difference": [packed(qp(b["fixed_mu_quality"][m])-qp(a["fixed_mu_quality"][m])) for m in range(4)],
            "policy_weighted_quality_difference": [packed(qp(b["policy_weighted_quality"][m])-qp(a["policy_weighted_quality"][m])) for m in range(4)],
            "expected_fee_difference": packed(qp(b["expected_fee"])-qp(a["expected_fee"])),
            "expected_reward_difference": packed(qp(b["expected_reward"])-qp(a["expected_reward"]))}
    return {"schema": "q3-observational-dev-three-laws.v1", "comparisons": rows,
        "within_saved_finite_dev_benchmark_only": True, "candidate_selection_performed": False,
        "training_or_scientific_acceptance_performed": False, "quality_floor_contract": None,
        "three_law_path_decomposition_not_full_factorial_design": True,
        "same_seed_route_interpretation_requires_route_checks": True,
        "search_or_solver_called": False, "confirmatory_unseen_test_claimed": False}


def inspect_child(A, calculation, bank_sha, continuation_spec, incoming, source_spec, bank_root):
    caps = output_schedule()
    files = A.inventory(calculation, 53, TOTAL-PARENT_RESERVE, 4 << 20)
    need(set(files) == set(caps) and all(len(files[n]) <= caps[n] for n in caps),
         "exact complete observational child namespace")
    v, manifest = A.parse(files["verification.json"]), A.parse(files["ARTIFACT_MANIFEST.json"])
    listed = {r["name"]: r for r in manifest["files"]}
    expected = {n: {"name": n, **ident(b)} for n, b in files.items() if n != "ARTIFACT_MANIFEST.json"}
    need(len(listed) == len(manifest["files"]) == 52 and listed == expected
         and manifest["schema"] == "neural-media-artifact-manifest-q3-oldroute-dev-observation-v1"
         and manifest["verification_sha256"] == ident(files["verification.json"])["sha256"]
         and manifest["total_before_manifest"] == sum(r["bytes"] for r in listed.values())
         and manifest["output_cap"] == TOTAL, "full child manifest")
    prefix = {r["name"]: r for r in v["artifact_prefix"]}
    need(len(prefix) == len(v["artifact_prefix"]) == 51
         and prefix == {n: r for n, r in expected.items() if n != "verification.json"}
         and v["artifact_bytes_before_final"] == sum(r["bytes"] for r in prefix.values()),
         "actual original publication prefix")
    need(v["schema"] == "natural-neural-media-q3-oldroute-dev-observation-v1"
         and v["completed"] is True and v.get("failure") is None
         and v["input_and_source_postcheck_passed"] is True and v["baseline_reexecuted"] is False
         and v["observational_only"] is True and v["scientific_acceptance_performed"] is False
         and v["source_manifest_sha256"] == MANIFEST_SHA
         and v["source_sha256"] == {n: p["sha256"] for n, p in source_spec.items()}
         and v["input_bank"]["manifest_sha256"] == bank_sha
         and v["torch_version"] == "2.14.1+cpu" and v["torch_threads"] == 1
         and v["model_parameters"] == 827123 and v["frozen_policy_parameters"] == 115
         and v["frozen_policy_sha256"] == POLICY_SHA, "fixed observation and complete source roles")
    zeros = ("new_policy_search_calls", "backprop_calls", "optimizer_calls",
             "large_encoder_new_forward_calls_in_worker", "parameter_words_edited",
             "training_tree_count", "cached_interval_enclose_calls", "diagnostic_head_emissions",
             "diagnostic_byte_decodes", "observed_extra_candidate_attempts")
    need(all(v[k] == 0 for k in zeros)
         and v["actual_tree_count"] == 8 and v["strict_batch_count"] == 1
         and v["actual_policy_calls"] == 72 and v["actual_advance_calls"] == 64
         and v["actual_initial_calls"] == 8 and v["exact_leaf_scores"] == 584
         and v["cached_tree_records_reused"] == 16 and v["cached_interval_reports_reused"] == 2
         and v["observed_dev_contexts"] == list(DEV_IDS), "single fresh dev cohort without optimization")
    need(all(v[k] is False for k in ("foundation_encoder_trained", "pretrained_decoder_used",
             "natural_population_improvement_established", "full_neural_global_optimality_established",
             "deployment_accepted", "provenance_authority_created_here"))
         and all(v[k] is True for k in ("torch_cpu_rng_state_unchanged", "policy_parameters_unchanged",
             "all_parameter_words_unchanged", "all_Q1_Q2_Q3_scientific_files_left_unchanged",
             "evaluator_observation_not_training_or_checkpoint_selection")),
         "unchanged models and explicit non-authorizing scope")
    originals = continuation_spec["originals"]
    need(A.parse(files["initialization.json"]) == v["continuation"]
         and v["continuation"]["originals"] == originals
         and v["continuation"]["complete_input_bytes_including_plan"] == 15580078
         and A.parse(files["input_originals.json"]) == {"originals": originals, "all_revalidated": True,
             "original_count": 43, "two_cached_dev_references_not_new_execution": True},
         "same actual admitted input table")
    for label in ("baseline_dev", "memory_dev"):
        for i in range(8):
            need(files[f"reference/{label}/tree_{i:02d}.json"] == incoming[f"{label}_tree_{i}"],
                 "cached original tree byte equality")
        for name in ("interval_input", "interval", "content"):
            need(files[f"reference/{label}/{name}.json"] == incoming[label+"_"+name],
                 "cached original numerical bytes, no fresh interval claim")
    identities, mapping = inspect_functional(A, files, v, incoming)
    cohorts = {
        "accepted_oldroute": inspect_cohort(A, files, "reference/baseline_dev", False),
        "seed_oldroute": inspect_cohort(A, files, "seed_oldroute_dev", True),
        "seed_memory": inspect_cohort(A, files, "reference/memory_dev", False, memory=True)}
    bank_raw = A.read(bank_root/"BANK_MANIFEST.json", 262144)
    need(ident(bank_raw)["sha256"] == bank_sha, "same pinned bank for exact dev target identities")
    dev = [p for p in A.parse(bank_raw)["packets"] if p["split"] == "eval"]
    need(tuple(p["video_id"] for p in dev) == DEV_IDS, "actual original dev membership")
    for label, (records, interval, content, _size) in cohorts.items():
        need(content["context_ids"] == list(DEV_IDS)
             and interval["schema"] == "empirical-count-entropic-exact-input-interval-v1"
             and interval["interval_for_declared_exact_inputs"] is True
             and interval["input_provenance_verified"] is False
             and interval["population_error_bound"] is None
             and interval["production_adopted"] is False and interval["candidate_accepted"] is False,
             "finite saved interval scope, never acceptance")
        lo, hi = interval["ce_interval"]["lower"], interval["ce_interval"]["upper"]
        need(F(int(lo["numerator"]), int(lo["denominator"])) <=
             F(int(hi["numerator"]), int(hi["denominator"])), "ordered saved exact endpoints")
        for record, packet in zip(records, dev):
            need(record["video_id"] == packet["video_id"]
                 and record["targets_sha256"] == [p["sha256"] for p in packet["targets"]],
                 "same dev/target role across all three laws")
    baseline, baseline_interval, baseline_content, _ = cohorts["accepted_oldroute"]
    fresh, fresh_interval, fresh_content, new_bytes = cohorts["seed_oldroute"]
    memory, memory_interval, memory_content, _ = cohorts["seed_memory"]
    old_evaluation = A.parse(incoming["verification"])["evaluation"]
    need(old_evaluation["content_before"] == baseline_content
         and old_evaluation["content_after"] == memory_content
         and old_evaluation["retained_functional_model"] == identities["seed_memory"],
         "preserve prior Q3 dev report and current accepted route")
    fresh_bodies = [files[f"seed_oldroute_dev/tree_{i:02d}.payloads.bin"] for i in range(8)]
    memory_bodies = [incoming[f"memory_bundle_{i}"] for i in range(8)]
    route = route_observation(fresh, fresh_bodies, memory, memory_bodies)
    need(A.parse(files["route_checks.json"]) == route
         and v["same_seed_route_isolation_checks_passed"] == route["all_route_isolation_checks_passed"],
         "recompute observational isolation booleans; false is not an acceptance failure")
    metrics = {key: cohort_metrics(rows[0]) for key, rows in cohorts.items()}
    need(A.parse(files["cohort_metrics.json"]) == metrics
         and all(metrics[k]["fixed_mu_quality"] == rows[2]["quality_means"] for k, rows in cohorts.items()),
         "exact rational per-context and mixture metrics")
    comparison = observational_comparisons({k: rows[1] for k, rows in cohorts.items()}, metrics)
    need(A.parse(files["comparison.json"]) == comparison == v["comparison"],
         "three complete law comparisons; no result-dependent decision")
    need(v["full_checkpoint_count"] == 2 and v["full_checkpoint_bytes"] == 6616984
         and v["canonical_tree_head_emissions"] == v["canonical_tree_byte_decodes"] == 608
         and v["canonical_tree_payload_bundle_files"] == 8 and v["canonical_tree_payloads_saved"] == 608
         and v["canonical_tree_payload_bytes"] == new_bytes
         and v["content_summary_count"] == 1 and v["strict_positive_atoms"] == fresh_interval["atom_count"]
         and v["fixed_mu_contexts"] == 8 and v["fixed_mu_paths_per_context"] == 73
         and v["failure_net_reward"] == ["-1", "1"]
         and v["input_validation_byte_decodes"] == 128
         and v["all_input_validation_decodes_excluded_from_output_count"] is True
         and v["all_new_canonical_payloads_saved"] is True, "exact finite work and full output roles")
    return {"verification": ident(files["verification.json"]), "child_files": 53,
        "child_bytes": sum(map(len, files.values())), "fresh_dev_trees": 8,
        "fresh_payloads": 608, "cached_memory_payloads_checked": 608,
        "new_payload_bytes": new_bytes, "whole_functional_identities": identities,
        "current_accepted_functional_model_unchanged": identities["seed_memory"],
        "same_seed_route_isolation_checks_passed": route["all_route_isolation_checks_passed"],
        "observational_only": True, "scientific_acceptance_performed": False,
        "comparison": comparison, "codec_or_model_reexecuted_by_parent": False,
        "interval_engine_reexecuted_by_parent": False}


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
    source_raw = read(source_path, 65536)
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
    report = {"schema": "hepta.neural-media.q3-oldroute-dev.observation-parent.v1", "passed": False,
              "observational_only": True, "scientific_acceptance_performed": False,
              "current_accepted_model_change_requested": False,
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
                          "bank_result", "producer_source_manifest", "producer_sources", "origin_originals", "runtime_restoration", "limits", "observation_continuation"}
             and plan["schema"] == "hepta.neural-media.q3-oldroute-dev.observation-plan.v1"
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
            A, plan["observation_continuation"], task)
        need(not set(snapshot).intersection(continuation_snapshot), "separate existing source roles")
        snapshot.update(continuation_snapshot)
        report["observation_continuation_admission"] = continuation_report
        snapshot.update({str(task/n): ident(b) for n, b in original_bytes.items()})
        remaining = CHILD_END-time.monotonic()
        need(0 < remaining <= 156, "remaining shared stage-plus-child duration")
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
            plan["observation_continuation"], incoming, source_spec, bank_root)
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
                  cpu_limit_scope="per process 120/121; no aggregate 120-second CPU claim",
                  peak_RSS_values_not_additive=True, elapsed_before_publication=time.monotonic()-START,
                  output_bytes_before_parent_records=total, external_collection_reserve_bytes=131072,
                  normal_error_prefix_retained=True, hard_kill_may_prevent_final_receipt=True)
    receipt = encoded(report)
    index = encoded({"schema": "hepta.neural-media.q3-oldroute-dev.observation-artifacts.v1",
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
