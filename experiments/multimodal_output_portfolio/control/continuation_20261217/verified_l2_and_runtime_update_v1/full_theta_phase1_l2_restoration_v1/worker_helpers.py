"""One memory-consistent generator step with conditional actual-law quality floors.
Original strict uniform-content B remains a separate historical diagnostic.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import stat
import struct
import sys
import time
import traceback
import types

START = time.monotonic()
LIMIT = 96 * 1024 * 1024
RESERVE = 512 * 1024
CORE_GIT = "e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40"
CANDIDATES = (
    ("P03_26", "eval"), ("P26_30", "eval"), ("P28_23", "eval"), ("P32_07", "eval"),
    ("P02_13", "eval"), ("P11_21", "eval"), ("P04_26", "eval"), ("P07_18", "eval"),
    ("P06_02", "train"), ("P09_01", "train"), ("P14_03", "train"), ("P08_25", "train"),
    ("P15_11", "train"), ("P16_02", "train"), ("P12_05", "train"), ("P22_105", "train"),
)
from fractions import Fraction as F

CONTINUATION_SHA = "b63107bf45e468c16c6e585df72499e4a3375f484ae340feadc547284711d01e"
MEMORY_TREE_SHA = "d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d"
OLD_MODEL_SHA = "4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"
MODEL_SHA = "bfe3c22bc05fd252a95a35264067e5facf6c968cac2b0b98f80d278edea94779"
ACCEPTED_SHA = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
CURRENT_FUNCTIONAL_SHA = "6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664"
POLICY_SHA = "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
VALIDATION_SOURCE_SHA = "341c7e0cf1ee05942f3314d7849a06c884e588b66e3a6792f33bac05bbc7117d"
VALIDATION_INPUT_SHA = "cf8ff9945d21d5274a0f1a0209b15029bae21c7f8f223e0c0784dcf0b813435c"
MODULES = ("neural_media_codecs", "neural_media_model", "neural_media_tree")
REPORT = {"schema": "natural-neural-media-memory-generator-law-floor-v1", "completed": False,
          "scientific_acceptance_protocol": "strict-CE-and-32-conditional-law-floors-v1",
          "historical_strict_B_unchanged": True, "foundation_encoder_trained": False,
          "pretrained_decoder_used": False, "natural_population_improvement_established": False,
          "full_neural_global_optimality_established": False, "deployment_accepted": False}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def no_duplicates(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "duplicate JSON key")
        out[k] = v
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def read_relative(root, name, cap):
    need(type(name) is str and name and not name.startswith("/")
         and all(p not in ("", ".", "..") for p in name.split("/")), "relative input path")
    path = root
    for part in name.split("/"):
        path /= part
        need(not path.is_symlink(), "no input symlinks")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(f.fileno())
        need(stat.S_ISREG(info.st_mode) and 0 <= info.st_size <= cap, "bounded regular input")
        raw = f.read(cap + 1)
    need(len(raw) <= cap, "bounded input bytes")
    return raw


class Output:
    def __init__(self, root, seconds):
        need(root.is_absolute() and 0 < seconds <= 576 and math.isfinite(seconds),
             "new output root / remaining duration")
        root.mkdir(parents=True, exist_ok=False)
        self.root, self.deadline, self.bytes, self.files = root, time.monotonic()+seconds, 0, []

    def check(self):
        need(time.monotonic() < self.deadline, "cooperative phase deadline")

    def write(self, name, raw, cap, final=False):
        if not final:
            self.check()
        need(type(raw) is bytes and len(raw) <= cap, "output file cap")
        ceiling = LIMIT if final else LIMIT-RESERVE
        need(self.bytes+len(raw) <= ceiling, "total output cap")
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        self.bytes += len(raw)
        item = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
        self.files.append(item)
        return item

    def json(self, name, value, cap=262144, final=False):
        return self.write(name, canonical(value), cap, final)


def load_sources(base, expected):
    raw = read_relative(base, "SOURCE_MANIFEST.json", 65536)
    need(sha(raw) == expected, "externally fixed source manifest")
    manifest = parse(raw)
    records = manifest["files"]
    expected_names = {m+".py" for m in MODULES} | {"neural_media_worker.py",
                                                "empirical_entropic_interval.py"}
    need(set(records) == expected_names, "exact source closure")
    sources = {}
    for name in sorted(records):
        data = read_relative(base, name, 65536)
        need(len(data) == records[name]["bytes"] and sha(data) == records[name]["sha256"],
             "source byte identity")
        sources[name] = data
    need(hashlib.sha1(b"blob "+str(len(sources["empirical_entropic_interval.py"])).encode()
                     +b"\0"+sources["empirical_entropic_interval.py"]).hexdigest() == CORE_GIT,
         "unchanged rigorous reference")
    loaded = {}
    for name in (*MODULES, "empirical_entropic_interval"):
        module = types.ModuleType(name)
        module.__file__ = str(base/(name+".py"))
        sys.modules[name] = module
        exec(compile(sources[name+".py"], module.__file__, "exec"), module.__dict__)
        loaded[name] = module
    return loaded, sources, sha(raw)


def load_bank(root, expected, codec, torch, selected_split):
    need(selected_split in ("train", "eval"), "explicit model-facing split")
    raw = read_relative(root, "BANK_MANIFEST.json", 262144)
    need(sha(raw) == expected, "externally fixed natural input bank")
    bank = parse(raw)
    need(bank["schema"] == "epic16-neural-media-bank-v1"
         and bank["candidate_manifest_git"] == "da04c042773e088f0e6a4d17b158d497e5c135c6"
         and bank["model_parameters_changed"] is False
         and len(bank["packets"]) == 16, "bank cohort / frozen encoder")
    expected_text = (
        "put plates on the side", "pick up small pot", "take dish with wraps",
        "open sandwich bread", "pick up tray", "pouring kale", "pick up chillies",
        "pick up plate", "carry bowl", "pick up teapot", "pick up plate",
        "get plate", "stir frying pan contents", "walk into the kitchen",
        "enter kitchen", "open fridge",
    )
    seen, identities, packets, total = set(), {}, [], len(raw)
    def take(record, cap):
        nonlocal total
        need(set(record) == {"name", "bytes", "sha256"}, "input file record")
        data = read_relative(root, record["name"], cap)
        need(type(record["bytes"]) is int and len(data) == record["bytes"]
             and sha(data) == record["sha256"], "input byte identity")
        previous = identities.setdefault(record["name"], dict(record))
        need(previous == record, "one input path / one identity")
        if record["name"] not in seen:
            total += len(data)
            seen.add(record["name"])
        need(total <= 8*1024*1024, "derived input bank cap")
        return data
    for i, (record, (video, split)) in enumerate(zip(bank["packets"], CANDIDATES)):
        need(record["video_id"] == video and record["split"] == split
             and record["participant_id"] == video.split("_")[0]
             and record["mask"] == [1, 1, 1, 1], "fixed participant / split / present mask")
        need(len(record["inputs"]) == len(record["targets"]) == len(record["encoder_rows"]) == 4,
             "four actual modalities")
        if split != selected_split:
            continue
        target_bytes = [take(r, codec.PAYLOAD_CAP) for r in record["targets"]]
        input_bytes = [take(r, codec.PAYLOAD_CAP) for r in record["inputs"]]
        targets = [codec.decode(m, data) for m, data in enumerate(target_bytes)]
        inputs = [codec.decode(m, data) for m, data in enumerate(input_bytes)]
        need(all(v[0] for v in targets + inputs), "valid finite input / target codecs")
        need(target_bytes[0] == expected_text[i].encode("utf-8"), "frozen narration bytes")
        text = target_bytes[0].decode("utf-8")
        damaged_text = "".join(c if c.isspace() or j % 2 == 0 else "_"
                               for j, c in enumerate(text)).encode("utf-8")
        need(input_bytes[0] == damaged_text, "fixed partial text input")
        for m in (1, 2, 3):
            damaged = list(targets[m][1])
            if m == 1:
                for y in range(8, 24):
                    for x in range(8, 24):
                        damaged[96*y+3*x:96*y+3*x+3] = [128]*3
            elif m == 2:
                damaged[4000:12000] = [0]*8000
            else:
                damaged[3072:3*3072] = [128]*(2*3072)
            need(tuple(damaged) == inputs[m][1], "fixed damaged numeric input")
        vectors = take(record["embedding"], 12288)
        need(len(vectors) == 12288, "four unit768 F32LE bank")
        values = struct.unpack("<3072f", vectors)
        need(all(math.isfinite(v) for v in values), "finite encoder words")
        for m, row in enumerate(record["encoder_rows"]):
            words = vectors[3072*m:3072*(m+1)]
            need(row["modality"] == codec.MODES[m]
                 and row["input_sha256"] == sha(input_bytes[m])
                 and row["unit_f32_sha256"] == sha(words)
                 and type(row["forward_record_sha256"]) is str
                 and len(row["forward_record_sha256"]) == 64
                 and all(c in "0123456789abcdef" for c in row["forward_record_sha256"]),
                 "encoder input / output linkage")
            norm2 = sum(float(v)*float(v) for v in values[768*m:768*(m+1)])
            need(abs(norm2-1) <= 1e-4, "unit bank point-value check")
        packets.append({
            "video_id": video, "split": split,
            "embedding": torch.tensor(values, dtype=torch.float32, device="cpu").reshape(4, 768),
            "mask": torch.ones(4, dtype=torch.float32, device="cpu"), "targets": targets,
            "target_sha256": [sha(x) for x in target_bytes],
            "input_sha256": [sha(x) for x in input_bytes],
        })
    need(len({v.split("_")[0] for v, _ in CANDIDATES}) == 16
         and len(packets) == len({p["video_id"].split("_")[0] for p in packets}) == 8,
         "participant disjoint and exact selected cohort")
    return packets, identities, {
        "manifest_sha256": expected, "derived_input_bytes": total,
        "packet_count": 8, "selected_split": selected_split,
        "train_count": 8 if selected_split == "train" else 0,
        "eval_count": 8 if selected_split == "eval" else 0,
        "original_video_content_rechecked_here": False,
        "encoder_forward_reexecuted": False,
        "encoder_producer_authentication_established_here": False,
        "byte_binding_is_not_external_provenance_authentication": True,
    }


def unchanged(root, records):
    for record in records.values():
        data = read_relative(root, record["name"], record["bytes"])
        need(len(data) == record["bytes"] and sha(data) == record["sha256"], "input unchanged")


def record_cost():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {"wall_seconds": time.monotonic()-START, "user_cpu_seconds": usage.ru_utime,
            "system_cpu_seconds": usage.ru_stime, "cpu_seconds": usage.ru_utime+usage.ru_stime,
            "reported_process_peak_rss_bytes": usage.ru_maxrss*1024,
            "rss_scope": "Linux process ru_maxrss, not exclusive model working bytes"}


def read_continuation_file(path, wanted, cap):
    need(type(path) is str and 0 < len(path) <= 1024, "bounded continuation path")
    p = Path(path)
    need(p.is_absolute() and p.resolve() == p, "canonical continuation original")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
             "bounded regular continuation original")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    need(stamp(before) == stamp(after) == stamp(os.lstat(p)) and after.st_nlink == 1
         and len(raw) == before.st_size <= cap
         and type(wanted) is dict and set(wanted) == {"bytes", "sha256"}
         and type(wanted["bytes"]) is int and wanted == {"bytes": len(raw), "sha256": sha(raw)},
         "complete stable externally pinned continuation original")
    return raw


def continuation_inputs(args, base):
    plan_raw = read_relative(base.parent, "RUN_BOUND.json", 131072)
    need(sha(plan_raw) == args.plan_sha256, "same exact frozen parent plan")
    spec = parse(plan_raw)["generator_continuation"]
    need(sha(canonical(spec)[:-1]) == CONTINUATION_SHA
         and spec["schema"] == "memory-consistent-generator-law-floor-originals.v1",
         "fixed new generator and validation input table")
    originals, raw, total = spec["originals"], {}, len(plan_raw)
    need(len(originals) == 36 and len({r["path"] for r in originals.values()}) == 36,
         "36 distinct original sources, Q3 and validation records")
    for role, record in originals.items():
        need(set(record) == {"name", "path", "identity"}
             and not Path(record["path"]).is_relative_to(base.parent), "external original roles")
        raw[role] = read_continuation_file(record["path"], record["identity"], record["identity"]["bytes"])
        total += len(raw[role])
        need(total <= 16 << 20, "complete original inputs plus exact plan cap")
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
         and old_run["bank_manifest"]["sha256"] == args.bank_manifest_sha256
         and verification["input_bank"]["manifest_sha256"] == args.bank_manifest_sha256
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
        need(row["video_id"] == CANDIDATES[i+8][0]
             and row["tree_identity"] == originals[f"memory_train_tree_{i}"]["identity"]
             and row["all_canonical_leaf_count"] == 73 and row["law_denominator"] == 1024
             and len(row["policy_law_quality_floor"]) == 4, "32 fixed conditional quality floors")
    return raw, originals, floor, {
        "schema": "memory-generator-law-floor-input-admission.v1", "originals": originals,
        "complete_input_bytes_including_plan": total, "incumbent_checkpoint_sha256": ACCEPTED_SHA,
        "current_accepted_functional_model": models["retained"],
        "normal_Q3_terminal_raw_sha256": sha(raw["q3_terminal"]),
        "validation_result_sha256": sha(raw["validation_result"]),
        "validation_terminal_sha256": sha(raw["validation_terminal"]),
        "validation_all_18_payloads_rehashed_here": False,
        "source_job_authenticated_here": False, "all_Q3_124_originals_revalidated_here": False}


def cached_tree(record, packet, codec, api, bundle=None, memory=False):
    need(record["schema"] == "neural-media-complete-tree-payload-v1"
         and record["source_record_schema"] == ("neural-media-actual-tree-text-initial-memory-v1"
              if memory else "neural-media-actual-tree-completion-v1")
         and record["video_id"] == packet["video_id"] and record["targets_sha256"] == packet["target_sha256"]
         and record["requested_modalities"] == [True]*4 and record["payloads_fully_saved"] is True
         and len(record["policy_nodes"]) == 9 and len(record["payloads"]) == 76
         and len(record["leaves"]) == 73 and len(record["first_branches"]) == 8,
         "fixed actual cached tree and cohort")
    payloads, leaves, cursor = [], [], 0
    storage = record["payload_storage"]
    need(storage["count"] == 76 and len(storage["offsets"]) == 76
         and storage["deduplicated"] is False, "complete original payload mapping")
    for index, p in enumerate(record["payloads"]):
        mode, quality = codec.MODES.index(p["mode"]), F(*map(int, p["quality"]))
        need(F(0) <= quality <= 1 and storage["offsets"][index] == cursor
             and type(p["bytes"]) is int and 0 <= p["bytes"] <= 32768, "cached payload domain")
        if bundle is not None:
            body = bundle[cursor:cursor+p["bytes"]]
            need(len(body) == p["bytes"] and sha(body) == p["sha256"], "all seed bundle original slices")
        payloads.append({"mode": mode, "quality": quality})
        cursor += p["bytes"]
    if bundle is not None:
        need(cursor == len(bundle) and storage["bundle"]["sha256"] == sha(bundle)
             and storage["bundle"]["bytes"] == len(bundle), "complete seed bundle without trailing bytes")
    k = record["policy_nodes"][0]["integer_counts"]
    template = [([0, 1, 2, 3], ["STOP"], 0, 64*k[4])]
    for branch in range(8):
        action, sigma, first = branch//2, (-1, 1)[branch%2], 4+9*branch
        ell = record["policy_nodes"][branch+1]["integer_counts"]
        current = [0, 1, 2, 3]; current[action] = first
        template.append((current, [action, sigma, "STOP"], 1, 2*k[action]*ell[4]))
        for b in range(4):
            for j, t in enumerate((-1, 1)):
                terminal = list(current); terminal[b] = first+1+2*b+j
                template.append((terminal, [action, sigma, b, t], 2, k[action]*ell[b]))
    for leaf, (ids, path, depth, count) in zip(record["leaves"], template):
        need(leaf["payload_ids"] == ids and leaf["path"] == path
             and leaf["depth"] == depth and leaf["count"] == count, "all canonical counts and paths")
        quality = codec.joint_quality([payloads[i]["quality"] for i in ids])
        complete = all(record["payloads"][i]["structural_complete"] for i in ids)
        reward = quality-codec.fee(depth) if complete else F(-1)
        need(leaf["quality"] == api.pair(quality) and leaf["fee"] == api.pair(codec.fee(depth))
             and leaf["reward"] == api.pair(reward) and leaf["reward_q32_raw"] == codec.q32(reward)
             and leaf["structural_complete"] is complete, "cached exact score/fee/Q32 fields")
        leaves.append(dict(leaf))
    need(sum(l["count"] for l in leaves) == 1024, "all cached positive and zero masses retained")
    return {"requested_modalities": (True,)*4, "payloads": payloads, "leaves": leaves}


def cached_batch(incoming, label, cohort, codec, api, out, bundles=None, memory=False):
    records, trees = [], []
    for index, packet in enumerate(cohort):
        body = incoming[f"{label}_tree_{index}"]
        record = parse(body)
        trees.append(cached_tree(record, packet, codec, api, None if bundles is None else bundles[index], memory))
        records.append(record)
        out.write(f"reference/{label}/tree_{index:02d}.json", body, 131072)
    atoms = [{"count": l["count"], "reward_q32_raw": l["reward_q32_raw"],
              "continuation_f64_bits": api.ZERO_BITS}
             for t in trees for l in t["leaves"] if l["count"] > 0]
    raw_input = json.dumps({"eta_f64_bits": api.ONE_BITS, "atoms": atoms},
                           sort_keys=True, separators=(",", ":")).encode("ascii")
    need(raw_input == incoming[label+"_interval_input"]
         and sum(a["count"] for a in atoms) == 8192, "cached original complete law")
    enclosed = parse(incoming[label+"_interval"])
    need(enclosed["input_sha256"] == sha(raw_input) and enclosed["total_count"] == 8192
         and enclosed["atom_count"] == len(atoms), "cached exact original interval binding")
    content = api.content_summary(trees)
    content["context_ids"] = [p["video_id"] for p in cohort]
    need(canonical(content) == incoming[label+"_content"], "exact cached content original")
    out.write(f"reference/{label}/interval_input.json", raw_input, 196608)
    out.write(f"reference/{label}/interval.json", incoming[label+"_interval"], 65536)
    out.json(f"reference/{label}/content.json", content, 4096)
    return records, enclosed, content


def fresh_batch(model, cohort, name, out, tree_api, core, codec, *, text_memory=False):
    trees, records, public = [], [], {}
    for index, packet in enumerate(cohort):
        out.check()
        builder = tree_api.build_tree_text_memory if text_memory else tree_api.build_tree
        recorder = tree_api.text_memory_tree_record if text_memory else tree_api.tree_record
        tree = builder(model, packet["embedding"], packet["mask"], public)
        tree_api.evaluate_tree(tree, packet["targets"])
        record = recorder(tree)
        record["video_id"] = packet["video_id"]
        record["targets_sha256"] = packet["target_sha256"]
        offsets, bodies, cursor = [], [], 0
        for payload in tree["payloads"]:
            raw = payload["raw"]
            need(type(raw) is bytes and len(raw) <= codec.PAYLOAD_CAP
                 and sha(raw) == payload["sha256"], "actual canonical codec payload")
            offsets.append(cursor)
            bodies.append(raw)
            cursor += len(raw)
        need(len(bodies) == 76 and cursor <= 76*codec.PAYLOAD_CAP, "bounded complete tree bytes")
        bundle_name = f"{name}/tree_{index:02d}.payloads.bin"
        bundled = b"".join(bodies)
        bundle = out.write(bundle_name, bundled, 76*codec.PAYLOAD_CAP)
        need(read_relative(out.root, bundle_name, 76*codec.PAYLOAD_CAP) == bundled,
             "full canonical payload bundle byte readback")
        record["source_record_schema"] = record["schema"]
        record["schema"] = "neural-media-complete-tree-payload-v1"
        record["payloads_fully_saved"] = True
        record["payload_storage"] = {"schema": "concatenated-codec-bytes.v1",
                                     "bundle": bundle, "offsets": offsets,
                                     "count": 76, "deduplicated": False}
        out.json(f"{name}/tree_{index:02d}.json", record, 196608)
        records.append(record)
        REPORT["canonical_tree_payload_bytes"] += cursor
        REPORT["canonical_tree_payloads_saved"] += len(bodies)
        REPORT["canonical_tree_payload_bundle_files"] += 1
        trees.append(tree)
        REPORT["actual_tree_count"] += 1
    interval_input, enclosed = tree_api.strict_batch(core, trees)
    out.write(name+"/interval_input.json", interval_input, 192*1024)
    out.json(name+"/interval.json", enclosed, 65536)
    REPORT["strict_batch_count"] += 1
    REPORT["strict_positive_atoms"] += enclosed["atom_count"]
    content = tree_api.content_summary(trees)
    content["context_ids"] = [packet["video_id"] for packet in cohort]
    REPORT["content_summary_count"] += 1
    out.check()
    out.json(name+"/content.json", content, 4096)
    return trees, records, enclosed, content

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


def check_repair_work(repair):
    need(repair["schema"] == "post-soft-three-root-hildreth-slot-batch-v2"
         and repair["anchors"] == 369 and repair["legal_competitors_per_probe"] == 66027
         and repair["root_initial_calls"] in (8, 16)
         and repair["root_head_calls"] == repair["root_byte_decodes"]
         and repair["root_head_calls"] in (24, 48) and repair["lstsq_calls"] == 0
         and repair["private_feature_views_constructed"] == 24
         and 0 <= repair["sweeps_completed"] <= 64
         and 0 <= repair["groups_visited"] <= 23616
         and 0 <= repair["constraints_scanned"] <= 4225728
         and 0 <= repair["slot_batches_scored"] <= repair["slot_batch_calls"] <= 1536
         and repair["slot_batch_calls"] <= repair["slot_batches_scored"]+1
         and 0 <= repair["batched_score_words"] <= 6069312
         and 0 <= repair["max_batch_size"] <= 25 and 24 <= repair["geometry_dot_calls"] <= 300
         and repair["per_slot_order_unchanged"] is True
         and repair["cross_slot_F64_bitidentical_claimed"] is False
         and 0 <= repair["dual_block_changes"] <= repair["dual_block_visits"] <= repair["groups_visited"]
         and repair["paired_block_solves"]+repair["single_block_solves"] == repair["dual_block_visits"]
         and 0 <= repair["degenerate_pair_fallbacks"] <= repair["single_block_solves"]
         and repair["box_projection_calls"] == 2*repair["dual_block_changes"]
         and 0 <= repair["reconstruction_groups_completed"] <= 369
         and 0 <= repair["reconstruction_support_entries"] <= 47232
         and repair["generation_ball_projection"] is False
         and repair["dual_lower_bound_certified"] is False
         and repair["solver_stop"] in ("completed_fixed_sweeps", "stationary_complete_sweep",
                     "solver_cpu_budget", "solver_wall_budget", "nonfinite_generation",
                     "dual_reconstruction_drift")
         and repair["actual_tree_evaluations_added"] == 0
         and repair["evaluation_targets_used"] is False, "fixed sparse-repair work")

def run(args, out):
    base, bank_root = Path(__file__).resolve().parent, Path(args.bank_root)
    need(bank_root.is_absolute() and bank_root.resolve() == bank_root, "canonical bank root")
    need(sys.platform == "linux" and len(os.sched_getaffinity(0)) == 1, "single Linux CPU")
    loaded, source_bytes, source_manifest_sha = load_sources(base, args.source_manifest_sha256)
    codec, model_api, tree_api = [loaded[name] for name in MODULES]
    core, torch = loaded["empirical_entropic_interval"], model_api.torch
    need(model_api.PARAMETERS == 827123 and torch.__version__ == "2.14.1+cpu", "fixed CPU model/runtime")
    need(sha(source_bytes["neural_media_model.py"]) == MODEL_SHA
         and sha(source_bytes["neural_media_tree.py"]) == MEMORY_TREE_SHA,
         "new training source and unchanged actual memory route")
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    need(torch.get_default_dtype() == torch.float32, "default F32")
    incoming, originals, floor, initialization = continuation_inputs(args, base)
    legacy = types.ModuleType("accepted_inference_model")
    legacy.__file__ = originals["accepted_model_source"]["path"]
    old_prefix = incoming["accepted_model_source"].split(b"def soft_partition(", 1)[0]
    new_prefix = source_bytes["neural_media_model.py"].split(b"def soft_partition(", 1)[0]
    need(old_prefix == new_prefix and len(old_prefix) > 6000,
         "exact shared class, checkpoint loader and inference definitions")
    exec(compile(incoming["accepted_model_source"], legacy.__file__, "exec"), legacy.__dict__)
    training, train_inputs, train_bank = load_bank(
        bank_root, args.bank_manifest_sha256, codec, torch, "train")
    rng_before = bytes(torch.get_rng_state().tolist())
    accepted = legacy.from_checkpoint(incoming["seed_checkpoint"], parse(incoming["seed_layout"]))
    training_model = model_api.from_checkpoint(incoming["seed_checkpoint"], parse(incoming["seed_layout"]))
    for parameter in accepted.parameters():
        parameter.requires_grad_(False)
    frozen_policy = incoming["seed_checkpoint"][57088:57548]
    need(model_api.policy_words(accepted) == model_api.policy_words(training_model) == frozen_policy,
         "same complete accepted parameters; only generator derivatives enabled for proposal")
    def functional(checkpoint_sha, source_sha):
        value = {"schema": "neural-media-functional-model.v1", "checkpoint_sha256": checkpoint_sha,
                 "model_source_sha256": source_sha,
                 "codec_source_sha256": sha(source_bytes["neural_media_codecs.py"]),
                 "tree_route_source_sha256": MEMORY_TREE_SHA,
                 "tree_entrypoint": "build_tree_text_memory", "route": "text-initial-memory-v1"}
        return {**value, "identity_sha256": sha(canonical(value))}
    incumbent_identity = functional(ACCEPTED_SHA, OLD_MODEL_SHA)
    need(incumbent_identity == parse(incoming["functional_models"])["retained"]
         and incumbent_identity["identity_sha256"] == CURRENT_FUNCTIONAL_SHA,
         "original accepted functional tuple remains byte-for-byte unchanged")
    REPORT.update(source_manifest_sha256=source_manifest_sha,
        source_sha256={n: sha(b) for n, b in source_bytes.items()}, input_bank=train_bank,
        input_identities=train_inputs, model_parameters=827123, generator_parameters=827008,
        frozen_policy_parameters=115, frozen_policy_sha256=POLICY_SHA,
        torch_version=torch.__version__, torch_threads=1, initial_fusion=model_api.FUSION,
        continuation=initialization, canonical_tree_payload_bytes=0, canonical_tree_payloads_saved=0,
        canonical_tree_payload_bundle_files=0, actual_tree_count=0, strict_batch_count=0,
        strict_positive_atoms=0, content_summary_count=0, proposal_calls=0, proposal_returned=False,
        large_encoder_new_forward_calls_in_worker=0, new_policy_search_calls=0,
        current_accepted_functional_model_before=incumbent_identity)
    out.json("initialization.json", initialization, 65536)
    out.json("input_originals.json", {"originals": originals, "all_revalidated": True,
        "original_count": 36, "cached_dev_metadata_used_for_selection": False}, 65536)
    execution = {"schema": "memory-generator-execution-source-mapping.v1",
        "accepted_and_HOLD_class_source_sha256": OLD_MODEL_SHA,
        "training_and_candidate_class_source_sha256": MODEL_SHA,
        "shared_inference_prefix_bytes": len(old_prefix), "shared_inference_prefix_sha256": sha(old_prefix),
        "shared_inference_definitions_exact_bytes_equal": True,
        "actual_tree_module_source_sha256": MEMORY_TREE_SHA,
        "runtime_layout_checked_by_outer_contract": True,
        "identity_is_not_cross_environment_floating_point_equivalence": True}
    out.json("source_execution_mapping.json", execution, 16384)
    def checkpoint(model, label):
        body, layout = model.checkpoint()
        need(body[57088:57548] == frozen_policy, "all 115 policy words frozen")
        item = out.write("checkpoints/"+label+".f32le", body, 3308492)
        out.json("checkpoints/"+label+".layout.json", layout, 16384)
        return body, layout, item
    incumbent_raw, incumbent_layout, incumbent_file = checkpoint(accepted, "incumbent")
    need(incumbent_raw == incoming["seed_checkpoint"]
         and incumbent_layout == parse(incoming["seed_layout"])
         and training_model.checkpoint()[0] == incumbent_raw, "exact two class loaders")
    cached_records, cached_interval, cached_content = cached_batch(
        incoming, "memory_train", training, codec, tree_api, out, memory=True)
    baseline_trees, baseline_records, baseline_interval, baseline_content = fresh_batch(
        accepted, training, "train_baseline", out, tree_api, core, codec, text_memory=True)
    need(all(comparable_record(a) == comparable_record(b)
             for a, b in zip(cached_records, baseline_records))
         and baseline_interval == cached_interval and baseline_content == cached_content,
         "fresh complete baseline equals all cached Q3 train fields except bundle path")
    baseline_metrics = cohort_metrics(baseline_records)
    baseline_floor = law_floor_gate(baseline_metrics, floor)
    need(baseline_floor["passed"] and all(F(*map(int, r["difference"])) == 0
         for r in baseline_floor["rows"]), "all fresh baseline 32 means exactly equal frozen floors")
    need(baseline_content["quality_means"][0] == ["1", "1"], "historical strict-all-B text saturation")
    REPORT["fresh_baseline_and_all_32_floor_equalities_verified"] = True
    del baseline_trees
    out.check()
    REPORT["proposal_calls"] += 1
    candidate, proposal = model_api.propose(training_model, training, factorized=False,
        check=out.check, generator_only=True, text_route="text-initial-memory-v1")
    REPORT["proposal_returned"] = True
    proposed_raw, proposed_layout, proposed_file = checkpoint(candidate, "proposed")
    proposal["old_checkpoint_sha256"] = incumbent_file["sha256"]
    proposal["candidate_checkpoint_sha256"] = proposed_file["sha256"]
    out.json("proposal.json", proposal, 32768)
    need(proposal["generator_parameters"] == 827008 and proposal["gradient_block_count"] == 14
         and proposal["policy_bytes_unchanged"] is True
         and proposal["surrogate_text_route"] == "text-initial-memory-v1"
         and proposal["surrogate_initial_memory_detached"] is False,
         "one actual memory-route generator-only proposal")
    check_repair_work(proposal["root_text_repair"])
    REPORT["proposal_work"] = proposal["root_text_repair"]
    candidate_trees, candidate_records, candidate_interval, candidate_content = fresh_batch(
        candidate, training, "train_candidate", out, tree_api, core, codec, text_memory=True)
    candidate_metrics = cohort_metrics(candidate_records)
    ce_gate = tree_api.improvement(baseline_interval, candidate_interval)
    historical_B = tree_api.content_improvement(baseline_content, candidate_content)
    floor_gate = law_floor_gate(candidate_metrics, floor)
    need(historical_B["content_gate_passed"] is False,
         "old strict-all-B remains impossible with incumbent text mean one")
    committed = ce_gate["strictly_accepted"] and floor_gate["passed"]
    candidate_identity = functional(proposed_file["sha256"], MODEL_SHA)
    retained = candidate if committed else accepted
    retained_identity = candidate_identity if committed else incumbent_identity
    quality = {"schema": "memory-generator-training-quality.v1", "fixed_floors": floor,
        "baseline": baseline_metrics, "candidate": candidate_metrics,
        "fresh_baseline_floor_equality": baseline_floor, "candidate_actual_law_floor_gate": floor_gate,
        "historical_uniform_strict_B": historical_B,
        "candidate_CE_and_floors_use_same_full_law": True}
    out.json("train_quality.json", quality, 131072)
    decision = {"schema": "memory-generator-law-floor-decision.v1", "candidate_number": 1,
        "committed": committed, "finite_pairwise": ce_gate, "quality_floor_gate": floor_gate,
        "legacy_B_pass": historical_B["content_gate_passed"],
        "legacy_CE_and_B_pass": ce_gate["strictly_accepted"] and historical_B["content_gate_passed"],
        "new_law_floor_pass": floor_gate["passed"], "new_protocol_commit": committed,
        "historical_uniform_strict_B": historical_B, "old_strict_B_reclassified_as_pass": False,
        "new_acceptance_protocol": "strict-CE-and-32-conditional-law-floors-v1",
        "old_checkpoint_sha256": incumbent_file["sha256"], "candidate_checkpoint_sha256": proposed_file["sha256"],
        "old_functional_model": incumbent_identity, "proposed_functional_model": candidate_identity,
        "retained_functional_model": retained_identity,
        "retained_checkpoint_sha256": retained_identity["checkpoint_sha256"],
        "policy_parameters_unchanged": True, "selection_uses_development": False,
        "retained_class_is_legacy_on_HOLD": not committed, "deployment_accepted": False}
    out.json("decision.json", decision, 32768)
    retained_raw, retained_layout, retained_file = checkpoint(retained, "retained")
    need(retained_raw == (proposed_raw if committed else incumbent_raw),
         "literal commit or complete rollback")
    out.json("functional_models.json", {"incumbent": incumbent_identity, "candidate": candidate_identity,
        "retained": retained_identity, "execution_sources": execution,
        "numeric_runtime_and_layout_bound_by_outer_contract": True}, 32768)
    out.json("checkpoint_distances.json", {
        "incumbent_to_candidate": checkpoint_distance(incumbent_raw, proposed_raw),
        "retained_checkpoint_sha256": retained_file["sha256"]}, 8192)
    REPORT["decision"] = decision
    del candidate_trees
    # Model-facing development originals and all development metrics follow the fixed decision.
    evaluation, dev_inputs, dev_bank = load_bank(
        bank_root, args.bank_manifest_sha256, codec, torch, "eval")
    dev_records, dev_interval, dev_content = cached_batch(
        incoming, "memory_dev", evaluation, codec, tree_api, out, memory=True)
    dev_trees, retained_records, retained_interval, retained_content = fresh_batch(
        retained, evaluation, "retained_dev", out, tree_api, core, codec, text_memory=True)
    if not committed:
        need(all(comparable_record(a) == comparable_record(b)
                 for a, b in zip(dev_records, retained_records))
             and retained_interval == dev_interval and retained_content == dev_content,
             "HOLD uses original legacy class and reproduces cached complete memory dev law")
    observation = {"schema": "memory-generator-postdecision-development.v1",
        "baseline": cohort_metrics(dev_records), "retained": cohort_metrics(retained_records),
        "finite_pairwise": tree_api.improvement(dev_interval, retained_interval),
        "historical_uniform_content_difference": tree_api.content_improvement(dev_content, retained_content),
        "retained_functional_model": retained_identity, "used_for_selection": False,
        "new_candidate_generated_from_development": False}
    out.json("development_observation.json", observation, 131072)
    del dev_trees
    input_identities = dict(train_inputs)
    for name, identity in dev_inputs.items():
        need(input_identities.setdefault(name, identity) == identity, "one bank path one identity")
    REPORT.update(input_identities=input_identities,
        input_bank={"manifest_sha256": args.bank_manifest_sha256, "packet_count": 16,
                    "train_count": 8, "eval_count": 8, "training_phase": train_bank,
                    "postdecision_development_phase": dev_bank,
                    "encoder_forward_reexecuted": False},
        quality_measures=quality, development_observation=observation,
        current_accepted_functional_model_after=retained_identity,
        full_checkpoint_count=3, full_checkpoint_bytes=9925476,
        canonical_tree_head_emissions=1824, canonical_tree_byte_decodes=1824,
        actual_policy_calls=216, actual_advance_calls=192, actual_initial_calls=24,
        exact_leaf_scores=1752, surrogate_head_calls=608, surrogate_policy_calls=72,
        surrogate_advance_calls=64, surrogate_initial_calls=8, surrogate_autograd_calls=1,
        surrogate_is_not_actual_serialized_CE=True, proposal_repair_counts_are_separate=True,
        cached_tree_records_reused=16, cached_interval_reports_reused=2,
        cached_interval_enclose_calls=0, all_new_canonical_payloads_saved=True,
        input_validation_byte_decodes=128, policy_parameters_unchanged=True,
        training_contexts=[p["video_id"] for p in training],
        development_contexts=[p["video_id"] for p in evaluation],
        development_loaded_for_model_after_saved_decision=True,
        scientific_acceptance_performed=True, observed_extra_candidate_attempts=0,
        all_prior_scientific_files_left_unchanged=True)
    need(REPORT["actual_tree_count"] == 24 and REPORT["strict_batch_count"] == 3
         and REPORT["canonical_tree_payloads_saved"] == 1824
         and REPORT["proposal_calls"] == 1, "one proposal and exactly three complete cohorts")
    need(bytes(torch.get_rng_state().tolist()) == rng_before
         and accepted.checkpoint()[0] == training_model.checkpoint()[0] == incumbent_raw
         and all(model_api.policy_words(m) == frozen_policy
                 for m in (accepted, training_model, candidate, retained)),
         "unchanged RNG, original incumbent, soft-step input and all policy words")
    REPORT["torch_cpu_rng_state_unchanged"] = True
    for role, item in originals.items():
        need(read_continuation_file(item["path"], item["identity"], len(incoming[role])) == incoming[role],
             "full original postcheck")
    unchanged(bank_root, input_identities)
    need(sha(read_relative(bank_root, "BANK_MANIFEST.json", 262144)) == args.bank_manifest_sha256,
         "bank manifest unchanged")
    for name, body in source_bytes.items():
        need(read_relative(base, name, 65536) == body, "source bytes unchanged")
    need(sha(read_relative(base, "SOURCE_MANIFEST.json", 65536)) == source_manifest_sha
         and sha(read_relative(base.parent, "RUN_BOUND.json", 131072)) == args.plan_sha256,
         "both complete source and input manifests unchanged")
    REPORT["input_and_source_postcheck_passed"] = True
    REPORT["completed"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bank-root", required=True)
    parser.add_argument("--bank-manifest-sha256", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--remaining-seconds", required=True, type=float)
    args = parser.parse_args()
    out = None
    failed = None
    try:
        for pin in (args.bank_manifest_sha256, args.source_manifest_sha256, args.plan_sha256):
            need(len(pin) == 64 and all(c in "0123456789abcdef" for c in pin), "external SHA256")
        output = Path(args.output)
        need(output.is_absolute() and output.parent.resolve() == output.parent,
             "canonical fresh output parent")
        out = Output(output, args.remaining_seconds)
        run(args, out)
    except BaseException as error:
        failed = error
        REPORT["completed"] = False
        REPORT["failure"] = {"type": type(error).__name__, "message": str(error)[:2048],
                             "traceback": traceback.format_exc()[-16384:]}
    finally:
        REPORT["actual_cost"] = record_cost()
        REPORT["outer_hard_resource_receipt_required"] = True
        REPORT["provenance_authority_created_here"] = False
        if out is not None:
            REPORT["artifact_prefix"] = list(out.files)
            REPORT["artifact_bytes_before_final"] = out.bytes
            try:
                result = out.json("verification.json", REPORT, 262144, final=True)
                out.json("ARTIFACT_MANIFEST.json",
                         {"schema": "neural-media-artifact-manifest-memory-generator-law-floor-v1",
                          "files": list(out.files), "verification_sha256": result["sha256"],
                          "total_before_manifest": out.bytes, "output_cap": LIMIT},
                         262144, final=True)
            except BaseException as publication_error:
                if failed is None:
                    failed = publication_error
                print(json.dumps({"publication_failed": type(publication_error).__name__,
                                  "completed": False}), file=sys.stderr)
        else:
            print(json.dumps({"completed": False, "failure": REPORT.get("failure")}), file=sys.stderr)
    if failed is not None:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

