"""Q3 persistent initial-memory text route; original resource and owned child lifecycle."""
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
MANIFEST_SHA = "59e9bbba151c968b78b93c73bdadc2e52322edbb749fc85dc2601c4677cfc7ca"
CONTINUATION_SHA = "6e2ddb08a28f2ec7e7cd8521fe76890506f7a6a9fe44e690f1affe586de89a37"
OLD_TREE_SHA = "8b367e7df7915728b9d5291aadf00daf8a49062934ce06b7baf2605d762bdda9"
OLD_TREE_BYTES = 18204
TREE_SHA = "d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d"
MODEL_SHA = "4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"
CODEC_SHA = "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"
ACCEPTED_SHA = "ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2"
SEED_SHA = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
POLICY_SHA = "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
TRAIN_TEXT = (b"carry bowl", b"pick up teapot", b"pick up plate", b"get plate",
              b"stir frying pan contents", b"walk into the kitchen", b"enter kitchen", b"open fridge")
LIMITS = {"whole_seconds": 600, "child_absolute_offset_seconds": 576, "cleanup_seconds": 2,
          "cpu_soft_seconds": 480, "cpu_hard_seconds": 481, "memory_bytes": 1 << 30,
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



def admit_continuation(A, spec, task):
    need(ident(encoded(spec, 131072))["sha256"] == CONTINUATION_SHA
         and spec["schema"] == "encoder-memory-q1-originals.v1", "exact continuation table")
    snapshot, total = {}, 0
    for item in spec["originals"].values():
        path = Path(item["path"])
        need(set(item) == {"name", "path", "identity"} and path.is_absolute()
             and path.resolve() == path and not path.is_relative_to(task)
             and str(path) not in snapshot, "distinct external canonical originals")
        body = A.read(path, item["identity"]["bytes"])
        A.pin(body, item["identity"])
        snapshot[str(path)] = ident(body); total += len(body)
    need(len(snapshot) == 51 and total == 15894538 and total+131072 <= 16 << 20,
         "all original bytes plus bounded complete new plan")
    return snapshot, {"schema": "encoder-memory-q3-input-admission.v1",
        "original_count": 51, "complete_input_bytes": total, "originals": spec["originals"],
        "all_Q1_120_originals_revalidated_here": False, "source_job_authenticated_here": False,
        "cached_baselines_not_reexecuted": True}


def output_schedule():
    caps = {"initialization.json": 65536, "input_originals.json": 65536,
            "functional_models.json": 32768, "proposal.json": 262144, "decision.json": 16384,
            "seed_invariance.json": 131072, "distances.json": 16384,
            "verification.json": 262144, "ARTIFACT_MANIFEST.json": 262144}
    for role in ("accepted", "seed", "proposed"):
        caps[f"checkpoints/{role}.f32le"] = 3308492
        caps[f"checkpoints/{role}.layout.json"] = 16384
    prefixes = ["reference/"+label for label in ("baseline_train", "seed_train", "baseline_eval")]
    prefixes += ["candidate_train", "retained_eval"]
    for prefix in prefixes:
        for i in range(8):
            caps[f"{prefix}/tree_{i:02d}.json"] = 131072 if prefix.startswith("reference/") else 196608
            if not prefix.startswith("reference/"):
                caps[f"{prefix}/tree_{i:02d}.payloads.bin"] = 76*32768
        caps[prefix+"/interval_input.json"] = 196608
        caps[prefix+"/interval.json"] = 65536
        caps[prefix+"/content.json"] = 4096
    for i in range(8):
        for name in ("text.txt", "image.png", "audio.wav", "video.avi"):
            caps[f"representatives/packet_{i:02d}/{name}"] = 32768
    caps["representatives.json"] = 65536
    need(len(caps) == 119 and sum(caps.values()) == 59671396
         and sum(caps.values())+PARENT_RESERVE == 60195684 <= TOTAL,
         "all 119 child files and original parent reserve")
    return caps


def units(word):
    e, m = (word >> 23) & 255, word & 0x7fffff
    need(e != 255, "finite F32 word")
    value = m if e == 0 else ((1 << 23)+m) << (e-1)
    return -value if word >> 31 else value


def distance(a, b):
    total, changed = 0, 0
    need(len(a) == len(b) == 3308492, "complete distance operands")
    for (x,), (y,) in zip(struct.iter_unpack("<I", a), struct.iter_unpack("<I", b)):
        if x != y:
            changed += 1; total += (units(y)-units(x))**2
    return {"words_compared": 827123, "changed_words": changed,
            "squared_integer_units_2pow_minus298": str(total)}


def inspect_functional(A, files, report):
    def functional(checkpoint_sha, memory):
        value = {"schema": "neural-media-functional-model.v1", "checkpoint_sha256": checkpoint_sha,
            "model_source_sha256": MODEL_SHA, "codec_source_sha256": CODEC_SHA,
            "tree_route_source_sha256": TREE_SHA if memory else OLD_TREE_SHA,
            "tree_entrypoint": "build_tree_text_memory" if memory else "build_tree",
            "route": "text-initial-memory-v1" if memory else "current-h-v1"}
        return {**value, "identity_sha256": ident(encoded(value))["sha256"]}
    identities = {"accepted": functional(ACCEPTED_SHA, False),
        "historical_seed": functional(SEED_SHA, False), "candidate": functional(SEED_SHA, True)}
    mapping = {"definition_source_sha256": OLD_TREE_SHA, "exact_prefix_bytes": OLD_TREE_BYTES,
        "actual_module_sha256": TREE_SHA, "original_build_tree_definition_unchanged": True}
    need(report["functional_models"] == identities
         and report["continuation"]["functional_models"] == identities
         and report["continuation"]["old_route_execution_mapping"] == mapping
         and report["source_sha256"]["neural_media_tree.py"] == TREE_SHA
         and report["source_sha256"]["neural_media_model.py"] == MODEL_SHA
         and report["source_sha256"]["neural_media_codecs.py"] == CODEC_SHA,
         "whole functional identity and distinct legacy-definition/execution-module roles")
    expected_proposal = {"schema": "q3-encoder-memory-route-proposal.v1", "candidate_exists": True,
        "complete_checkpoint_saved": True, "source_method": "text uses persistent c=h0; other heads and actor use current h",
        "candidate_functional_identity": identities["candidate"], "seed_functional_identity": identities["historical_seed"],
        "parameter_words_edited": 0, "policy_words_edited": 0, "new_BP": 0, "new_policy_search": 0,
        "new_optimizer_or_margin_solver": 0, "cached_payload_used_as_emission": False,
        "targets_or_packet_ids_enter_candidate_builder": False, "acceptance_not_decided_at_proposal_publication": True}
    need(A.parse(files["proposal.json"]) == expected_proposal == report["routing_proposal"],
         "one new routing proposal with no parameter or solver update")
    accepted, seed, proposed = [files[f"checkpoints/{r}.f32le"] for r in ("accepted", "seed", "proposed")]
    need(ident(accepted)["sha256"] == ACCEPTED_SHA and ident(seed)["sha256"] == SEED_SHA
         and proposed == seed and accepted[57088:57548] == seed[57088:57548]
         and ident(seed[57088:57548])["sha256"] == POLICY_SHA, "all seed and policy words unchanged")
    seed_layout = A.parse(files["checkpoints/seed.layout.json"])
    for role in ("accepted", "seed", "proposed"):
        raw = files[f"checkpoints/{role}.f32le"]; layout = A.parse(files[f"checkpoints/{role}.layout.json"])
        need(len(raw) == 3308492 and layout["layout"] == seed_layout["layout"]
             and layout["sha256"] == ident(raw)["sha256"] and layout["parameters"] == 827123
             and layout["static_output_feedback"] is False, "complete original typed layout")
    need(A.parse(files["checkpoints/proposed.layout.json"]) == seed_layout
         and all(math.isfinite(x) and abs(x) <= 4 for (x,) in struct.iter_unpack("<f", proposed)),
         "original seed layout and finite bounded full words")
    measured = {"schema": "q3-full-checkpoint-distances.v1",
        "seed_to_candidate": distance(seed, proposed), "accepted_to_candidate": distance(accepted, proposed),
        "new_parameter_edit_applied": False, "accepted_total_radius_claimed": False,
        "functional_model_changed_despite_identical_seed_weights": True,
        "seed_sha256": SEED_SHA, "accepted_sha256": ACCEPTED_SHA, "candidate_sha256": SEED_SHA}
    need(measured["seed_to_candidate"]["changed_words"] == 0
         and measured["seed_to_candidate"]["squared_integer_units_2pow_minus298"] == "0"
         and A.parse(files["distances.json"]) == measured == report["distances"],
         "exact complete distance with route change kept separate from parameter distance")
    return identities, mapping


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def interval_gate(old, new):
    def endpoint(row):
        return F(int(row["numerator"]), int(row["denominator"]))
    lower = endpoint(new["ce_interval"]["lower"])-endpoint(old["ce_interval"]["upper"])
    margin = F(1, 1 << 32)
    return {"new_minus_old_quantized_ce_lower": pair(lower), "required_unquantized_margin": pair(margin),
            "strictly_accepted": lower > margin, "unquantized_ce_gain_lower": pair(lower-margin)}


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


def inspect_child(A, calculation, bank_sha, continuation_spec):
    caps = output_schedule()
    files = A.inventory(calculation, 119, TOTAL-PARENT_RESERVE, 4 << 20)
    need(set(files) == set(caps) and all(len(files[n]) <= caps[n] for n in caps),
         "exact complete Q3 child namespace")
    v, manifest = A.parse(files["verification.json"]), A.parse(files["ARTIFACT_MANIFEST.json"])
    listed = {r["name"]: r for r in manifest["files"]}
    expected = {n: {"name": n, **ident(b)} for n, b in files.items() if n != "ARTIFACT_MANIFEST.json"}
    need(len(listed) == len(manifest["files"]) == 118 and listed == expected
         and manifest["schema"] == "neural-media-artifact-manifest-encoder-memory-q3-v1"
         and manifest["verification_sha256"] == ident(files["verification.json"])["sha256"]
         and manifest["total_before_manifest"] == sum(r["bytes"] for r in listed.values())
         and manifest["output_cap"] == TOTAL, "full child manifest including its own reserved size")
    need(v["schema"] == "natural-neural-media-encoder-memory-q3-v1" and v["completed"] is True
         and v["input_and_source_postcheck_passed"] is True and v["baseline_reexecuted"] is False
         and v["source_manifest_sha256"] == MANIFEST_SHA and v["input_bank"]["manifest_sha256"] == bank_sha
         and v["torch_version"] == "2.14.1+cpu" and v["torch_threads"] == 1
         and v["model_parameters"] == 827123 and v["frozen_policy_parameters"] == 115
         and v["frozen_policy_sha256"] == POLICY_SHA
         and v["new_policy_search_calls"] == v["backprop_calls"] == v["large_encoder_new_forward_calls_in_worker"] == 0
         and v["optimizer_calls"] == v["head_parameter_words_edited"] == 0
         and v["proposal_count_completed"] == 1 and v["all_seed_parameter_words_unchanged"] is True
         and v["actual_tree_count"] == 16 and v["strict_batch_count"] == 2
         and v["actual_policy_calls"] == 144 and v["actual_advance_calls"] == 128
         and v["actual_initial_calls"] == 16 and v["exact_leaf_scores"] == 1168
         and v["cached_tree_records_reused"] == 24 and v["cached_interval_reports_reused"] == 3
         and v["cached_interval_enclose_calls"] == 0, "complete work and explicit cached baseline roles")
    need(all(v[k] is False for k in ("foundation_encoder_trained", "pretrained_decoder_used",
              "natural_population_improvement_established", "full_neural_global_optimality_established",
              "deployment_accepted")) and v["torch_cpu_rng_state_unchanged"] is True
         and v["policy_parameters_unchanged"] is True, "scientific and deployment boundaries")
    originals = continuation_spec["originals"]
    need(A.parse(files["initialization.json"]) == v["continuation"]
         and v["continuation"]["originals"] == originals
         and A.parse(files["input_originals.json"])["originals"] == originals,
         "same full admitted original roles")
    for role in ("accepted", "seed"):
        for suffix, original_role in ((".f32le", role+"_checkpoint"), (".layout.json", role+"_layout")):
            need(ident(files[f"checkpoints/{role}"+suffix]) == originals[original_role]["identity"],
                 "whole saved checkpoint/layout exactly copied from actual original")
    for label in ("baseline_train", "seed_train", "baseline_eval"):
        for i in range(8):
            need(ident(files[f"reference/{label}/tree_{i:02d}.json"]) == originals[f"{label}_tree_{i}"]["identity"],
                 "cached original tree body retained verbatim")
        for name in ("interval_input", "interval"):
            need(ident(files[f"reference/{label}/{name}.json"]) == originals[label+"_"+name]["identity"],
                 "cached original numerical record retained verbatim")
    identities, old_mapping = inspect_functional(A, files, v)
    need(type(v["decision"]["committed"]) is bool, "typed retained route decision")
    cohorts = {label: inspect_cohort(A, files, label, not label.startswith("reference/"),
                   memory=label == "candidate_train" or (label == "retained_eval" and v["decision"]["committed"]))
               for label in ("reference/baseline_train", "reference/seed_train", "reference/baseline_eval",
                             "candidate_train", "retained_eval")}
    old_records, old_interval, old_content, _ = cohorts["reference/baseline_train"]
    seed_records, _si, _sc, _ = cohorts["reference/seed_train"]
    new_records, new_interval, new_content, new_bytes = cohorts["candidate_train"]
    eval_records, eval_interval, eval_content, eval_bytes = cohorts["retained_eval"]
    _old_eval_records, old_eval_interval, old_eval_content, _ = cohorts["reference/baseline_eval"]
    invariant_rows, invariants_passed = [], True
    roots_for_text = {0: 0, 4: 4, 13: 13}
    for b in range(8):
        for j, root in enumerate((4, 13)):
            roots_for_text[5+9*b+j] = root
    for i, (old, new) in enumerate(zip(seed_records, new_records)):
        item = originals[f"seed_bundle_{i}"]; seed_body = A.read(Path(item["path"]), item["identity"]["bytes"])
        A.pin(seed_body, item["identity"])
        new_body = files[f"candidate_train/tree_{i:02d}.payloads.bin"]
        memory = new["encoder_memory"]; c_words = bytes.fromhex(memory["f32_hex"])
        memory_same = (len(c_words) == 64 and ident(c_words)["sha256"] == memory["sha256"]
            and memory["f32_hex"] == old["policy_nodes"][0]["state_f32_hex"]
            and memory["policy_reads_memory_as_extra_feature"] is False)
        node_flags = [set(after) == set(before) | {"encoder_memory_f32_sha256"}
            and all(after[k] == value for k, value in before.items())
            and after["encoder_memory_f32_sha256"] == ident(c_words)["sha256"]
            for before, after in zip(old["policy_nodes"], new["policy_nodes"])]
        nodes = len(node_flags) == 9 and all(node_flags)
        nontext, roots, routed, targets, arguments = [], [], [], [], []
        need(new["video_id"] == old["video_id"], "same immutable training context")
        for j, p in enumerate(old["payloads"]):
            start = old["payload_storage"]["offsets"][j]
            old_raw = seed_body[start:start+p["bytes"]]
            q = new["payloads"][j]; offset = new["payload_storage"]["offsets"][j]
            new_raw = new_body[offset:offset+q["bytes"]]; is_text = p["mode"] == "text"
            node_index = 0 if j < 4 or (j-4) % 9 == 0 else (j-4)//9+1
            public_hex = new["policy_nodes"][node_index]["state_f32_hex"]
            arguments.append(q["emission_public_state_f32_hex"] == public_hex
                and q["model_head_argument_state_f32_hex"] == (memory["f32_hex"] if is_text else public_hex)
                and q["text_uses_encoder_memory"] is is_text)
            if not is_text: nontext.append(old_raw == new_raw)
            if j in (0, 4, 13): roots.append(old_raw == new_raw)
            if is_text:
                r = roots_for_text[j]; root = old["payloads"][r]
                root_start = old["payload_storage"]["offsets"][r]
                root_raw = seed_body[root_start:root_start+root["bytes"]]
                routed.append(new_raw == root_raw and q["head_f32_sha256"] == root["head_f32_sha256"])
                targets.append(new_raw == TRAIN_TEXT[i])
        counts = [l["count"] for l in old["leaves"]] == [l["count"] for l in new["leaves"]]
        need((len(nontext), len(roots), len(routed), len(targets), len(arguments)) == (57, 3, 19, 19, 76),
             "all raw memory-route witnesses present")
        invariants_passed = invariants_passed and memory_same and nodes and counts and all(nontext+roots+routed+targets+arguments)
        invariant_rows.append({"packet_index": i, "video_id": new["video_id"],
            "memory_equals_seed_h0": memory_same, "all_nine_original_node_fields_equal": nodes,
            "node_original_fields_equal": node_flags, "all_leaf_counts_equal": counts,
            "nontext_original_bytes_equal": nontext, "three_root_original_bytes_equal": roots,
            "text_heads_and_bytes_equal_original_root_sigma": routed, "all_text_payloads_equal_train_target": targets,
            "recorded_public_and_routed_arguments_correct": arguments})
    invariants = {"schema": "encoder-memory-fresh-tree-invariants.v1", "contexts": invariant_rows,
        "nodes_compared": 72, "nontext_payloads_compared": 456, "root_text_payloads_compared": 24,
        "text_heads_and_payloads_compared": 152, "head_arguments_checked": 608, "all_passed": invariants_passed,
        "hash_only_nontext_comparison": False, "targets_only_used_after_tree": True}
    need(A.parse(files["seed_invariance.json"]) == invariants == v["seed_invariants"],
         "independent full raw route, h/actor/count and media invariants")
    need(all(old_content[k] == new_content[k] for k in
             ("schema", "contexts", "paths_per_context", "denominator", "canonical_paths_sha256", "context_ids")),
         "same complete train comparison domain")
    gains = [F(*map(int, b))-F(*map(int, a))
             for a, b in zip(old_content["quality_means"], new_content["quality_means"])]
    complete, improved = new_content["incomplete_path_count"] == 0, all(q > 0 for q in gains)
    content_gate = {"schema": "actual-completion-and-content-gate-v1", "mu_denominator": 584,
        "canonical_paths_sha256": new_content["canonical_paths_sha256"], "context_ids": new_content["context_ids"],
        "quality_before": old_content["quality_means"], "quality_after": new_content["quality_means"],
        "quality_gain": [pair(q) for q in gains], "strict_per_modality_threshold": ["0", "1"],
        "candidate_incomplete_path_count": new_content["incomplete_path_count"],
        "all_candidate_paths_complete": complete, "all_modalities_strictly_improved": improved,
        "content_gate_passed": complete and improved, "incomplete_path_locations_preserved_in_actual_trees": True,
        "selection_uses_evaluation_targets": False}
    gate = interval_gate(old_interval, new_interval); both = gate["strictly_accepted"] and content_gate["content_gate_passed"]
    commit = bool(both and invariants_passed)
    proposed_sha = ident(files["checkpoints/proposed.f32le"])["sha256"]
    retained_identity = identities["candidate"] if commit else identities["accepted"]
    decision = {"schema": "encoder-memory-q3-decision.v1", "gate": gate, "content_gate": content_gate,
        "ndu_and_content_passed": both, "candidate_certificate_passed": invariants_passed,
        "seed_invariants_passed": invariants_passed, "committed": commit,
        "old_checkpoint_sha256": ACCEPTED_SHA, "seed_checkpoint_sha256": SEED_SHA,
        "proposed_checkpoint_sha256": proposed_sha,
        "retained_checkpoint_sha256": proposed_sha if commit else ACCEPTED_SHA,
        "old_functional_model": identities["accepted"], "proposed_functional_model": identities["candidate"],
        "retained_functional_model": retained_identity, "retained_text_memory_route": commit,
        "frozen_policy_sha256": POLICY_SHA, "selection_used_evaluation_targets": False,
        "baseline_reexecuted": False, "historical_seed_route_was_accepted": False}
    need(A.parse(files["decision.json"]) == decision == v["decision"], "complete latest-accepted-state gate")
    need(v["evaluation"]["finite_pairwise"] == interval_gate(old_eval_interval, eval_interval)
         and v["evaluation"]["content_before"] == old_eval_content
         and v["evaluation"]["content_after"] == eval_content
         and v["evaluation"]["used_for_selection"] is False
         and v["evaluation"]["baseline_reexecuted"] is False
         and v["evaluation"]["retained_functional_model"] == retained_identity,
         "post-decision held-out observation with exact retained route")
    need(A.parse(files["functional_models.json"]) == {**identities, "retained": retained_identity,
         "old_route_execution_mapping": old_mapping}, "full functional identity handoff")
    if not commit:
        for old, new in zip(_old_eval_records, eval_records):
            need(all(old[k] == new[k] for k in
                     ("policy_nodes", "payloads", "leaves", "first_branches", "initial_public_sha256",
                      "video_id", "targets_sha256", "source_record_schema")),
                 "HOLD restores both original parameter bytes and original route")
    reps = A.parse(files["representatives.json"])
    need(len(reps) == 8, "one representative per eval context")
    for i, (row, record) in enumerate(zip(reps, eval_records)):
        leaf_index = min(range(73), key=lambda j: (-record["leaves"][j]["count"], j))
        leaf = record["leaves"][leaf_index]
        need(row["packet_index"] == i and row["leaf_index"] == leaf_index
             and row["count"] == leaf["count"] and row["selection_uses_target"] is False
             and len(row["files"]) == 4, "probability/source-order representative rule")
        body = files[f"retained_eval/tree_{i:02d}.payloads.bin"]
        for item, payload_id in zip(row["files"], leaf["payload_ids"]):
            p = record["payloads"][payload_id]; offset = record["payload_storage"]["offsets"][payload_id]
            need(item == {"name": item["name"], **ident(files[item["name"]])}
                 and files[item["name"]] == body[offset:offset+p["bytes"]],
                 "representative raw byte aliases match complete original media")
    retained_name = "checkpoints/proposed.f32le" if commit else "checkpoints/accepted.f32le"
    need(v["final_checkpoint"] == {"name": retained_name, **ident(files[retained_name])}
         and v["full_checkpoint_count"] == 3 and v["full_checkpoint_bytes"] == 9925476
         and v["canonical_tree_payload_bundle_files"] == 16
         and v["canonical_tree_payloads_saved"] == 1216
         and v["canonical_tree_payload_bytes"] == new_bytes+eval_bytes
         and v["canonical_tree_head_emissions"] == v["canonical_tree_byte_decodes"] == 1216
         and v["diagnostic_head_emissions"] == v["diagnostic_byte_decodes"] == 0,
         "complete bounded new media with unchanged parameters and explicit route metadata")
    return {"verification": ident(files["verification.json"]), "child_files": 119,
        "child_output_bytes": sum(map(len, files.values())), "cached_tree_records": 24,
        "new_trees": 16, "new_payloads": 1216, "new_payload_bytes": new_bytes+eval_bytes,
        "functional_models": {**identities, "retained": retained_identity},
        "independently_checked_memory_route_invariants": invariants,
        "actual_candidate_committed": commit,
        "codec_or_model_reexecuted_by_parent": False, "scientific_gain_required_for_execution_pass": False}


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
    report = {"schema": "hepta.neural-media.encoder-memory-q3.parent.v1", "passed": False,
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
                          "bank_result", "producer_source_manifest", "producer_sources", "origin_originals", "runtime_restoration", "limits", "memory_continuation"}
             and plan["schema"] == "hepta.neural-media.encoder-memory-q3.training-plan.v1"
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
        continuation_snapshot, continuation_report = admit_continuation(A, plan["memory_continuation"], task)
        need(not set(snapshot).intersection(continuation_snapshot), "separate existing source roles")
        snapshot.update(continuation_snapshot)
        report["memory_continuation_admission"] = continuation_report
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
                                                plan["memory_continuation"])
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
    index = encoded({"schema": "hepta.neural-media.encoder-memory-q3.parent-artifacts.v1",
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
