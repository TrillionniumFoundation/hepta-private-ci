"""One generator proposal from accepted policy855; 115 policy words stay fixed.
No downloads, pretrained decoder, model API, actor target input, or data sampling.
The ROOT-owned outer supervisor must enforce the independently frozen CPU/memory/wall limits.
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
ARMS = ("generator_joint_gated",)
ROUNDS = 1
POLICY_INPUTS = {
    "manifest": {
        "bytes": 8831,
        "sha256": "b4e1b3cd0f485cf50fa85259691f9535ee62ecb48bb889f0775e0cba58c35117"
    },
    "result": {
        "bytes": 10785,
        "sha256": "bcb37d6f4c028c3f292bdad704e19670253a0c840dcdbb43ec204f7d64d121c3"
    },
    "selection": {
        "bytes": 22933,
        "sha256": "9a11814583fd32104bdec5cdb1fbbae3f4491455eb62542fbe3eb06ae028eece"
    },
    "word_diff": {
        "bytes": 15606,
        "sha256": "3a158a53e1afe0d90a0c730da61564c91a30dc9aaa472043c02e961e2f10c7a5"
    },
    "layout": {
        "bytes": 1234,
        "sha256": "1c6a70dfd8cc897f2f231437ff1942665a9fe0fd1cf69388f627dbcdea033714"
    },
    "selected_checkpoint": {
        "bytes": 3308492,
        "sha256": "ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2"
    },
    "selected_policy": {
        "bytes": 460,
        "sha256": "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
    },
    "baseline_policy": {
        "bytes": 460,
        "sha256": "faf1524721baf4c90176c2d73e33eb7e989152b1410dc7b7bef8c55845e49b07"
    },
    "baseline_checkpoint": {
        "bytes": 3308492,
        "sha256": "dfa478a6641996d7025a09b2ca87d97b695b013670e8e43ecbc9d66a1d6d604e"
    }
}
MODULES = ("neural_media_codecs", "neural_media_model", "neural_media_tree")
REPORT = {"schema": "natural-neural-media-policy-fixed-generator-v1", "completed": False,
          "foundation_encoder_trained": False, "pretrained_decoder_used": False,
          "natural_population_improvement_established": False,
          "full_neural_global_optimality_established": False,
          "deployment_accepted": False, "rounds": []}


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


def load_bank(root, expected, codec, torch):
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
    need(len({p["video_id"].split("_")[0] for p in packets}) == 16, "participant disjoint")
    return packets, identities, {
        "manifest_sha256": expected, "derived_input_bytes": total,
        "packet_count": 16, "train_count": 8, "eval_count": 8,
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
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
             "bounded regular continuation original")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    need(stamp(before) == stamp(after) and len(raw) == before.st_size <= cap
         and type(wanted) is dict and set(wanted) == {"bytes", "sha256"}
         and type(wanted["bytes"]) is int and wanted == {"bytes": len(raw), "sha256": sha(raw)},
         "complete stable externally pinned continuation original")
    return raw


def continuation_inputs(args, base):
    plan_raw = read_relative(base.parent, "RUN_BOUND.json", 65536)
    need(sha(plan_raw) == args.plan_sha256, "same frozen parent plan")
    spec = parse(plan_raw)["policy_continuation"]
    need(set(spec) == {"schema", "originals"} and spec["schema"] == "accepted-policy855-continuation.v1"
         and type(spec["originals"]) is dict
         and set(spec["originals"]) == set(POLICY_INPUTS),
         "exact continuation originals; no implicit latest checkpoint")
    originals, raw, total = spec["originals"], {}, len(plan_raw)
    need(len({r["path"] for r in originals.values()}) == len(originals), "distinct original paths")
    for role, record in originals.items():
        need(type(record) is dict and set(record) == {"path", "identity"}
             and not Path(record["path"]).is_relative_to(base.parent),
             "external read-only continuation inputs")
        need(record["identity"] == POLICY_INPUTS[role], "fixed actual continuation identity")
        cap = POLICY_INPUTS[role]["bytes"]
        raw[role] = read_continuation_file(record["path"], record["identity"], cap)
        total += len(raw[role])
        need(total <= 8 << 20, "nine complete continuation inputs plus exact plan")
    manifest, result, selection, diff, layout = [parse(raw[k]) for k in
                                                ("manifest", "result", "selection", "word_diff", "layout")]
    names = {"result":"result.json","selection":"selection.json","word_diff":"policy_word_diff.json","layout":"baseline_layout.original.json","selected_checkpoint":"selected_checkpoint.f32le","selected_policy":"selected_policy.f32le","baseline_policy":"baseline_policy.f32le"}
    need(manifest["schema"] == "hepta.policy-coordinate.artifacts.v1" and manifest["complete"] is True
         and manifest["manifest_excludes_itself"] is True and len(manifest["files"]) == 59,
         "actual policy-only completed manifest")
    for role, name in names.items():
        need(manifest["files"][name] == {"name": name, **POLICY_INPUTS[role]}, "original subset / manifest")
    need(result["schema"] == "hepta.policy-coordinate-inner.result.v1"
         and result["complete"] is True and result["exit_code"] == 0
         and result["candidates_completed"] == 920 and result["bias_update_candidates_completed"] == 40
         and result["best_all_index"] == 855 and result["selection_frozen"] is True
         and result["generator_bytes_unchanged"] is True and result["input_postcheck_passed"] is True
         and result["selection"] == manifest["files"]["selection.json"]
         and result["strict_positive_B_passed"] is False and result["deployment_accepted"] is False,
         "completed accepted inner-policy observation; no inherited B or deployment claim")
    selected = selection["best_all_policy"]
    need(selection["schema"] == "hepta.fixed-generator.policy-coordinate-selection.v1"
         and selection["evaluation_used"] is False and selection["candidates_complete"] == 920
         and selected["candidate_index"] == 855 and selected["coordinate"] == 106
         and selected["step"] == ["1", "1"] and selected["sign"] == 1
         and selected["versus_baseline"]["strictly_accepted"] is True
         and selected["policy_f32le_sha256"] == POLICY_INPUTS["selected_policy"]["sha256"],
         "actual train-selected policy855; no new selection")
    before, after = raw["baseline_checkpoint"], raw["selected_checkpoint"]
    offset, size = 57088, 460
    need(before[:offset] == after[:offset] and before[offset+size:] == after[offset+size:]
         and before[offset:offset+size] == raw["baseline_policy"]
         and after[offset:offset+size] == raw["selected_policy"], "all generator bytes unchanged in inner update")
    need(diff["baseline_checkpoint_sha256"] == sha(before) and diff["selected_checkpoint_sha256"] == sha(after)
         and diff["generator_bytes_unchanged"] is True and diff["selected_changed_coordinates"] == [106]
         and len(diff["rows"]) == 115, "complete original policy word diff")
    changes = []
    for i, row in enumerate(diff["rows"]):
        position = offset+4*i
        old_word, new_word = before[position:position+4], after[position:position+4]
        need(row["coordinate"] == i and row["checkpoint_byte_offset"] == position
             and row["baseline_word"] == old_word.hex() and row["selected_word"] == new_word.hex(),
             "each policy word and its real full-checkpoint offset")
        if old_word != new_word:
            changes.append(i)
    need(changes == [106] and layout["sha256"] == sha(before), "old layout belongs to old baseline")
    derived_layout = dict(layout, sha256=sha(after))
    observed = {"schema": "policy-fixed-generator-load.v1", "originals": originals,
                "selected_index": 855, "full_checkpoint_bytes": len(after), "policy_bytes": size,
                "policy_offset": offset, "original_layout_sha256_field": layout["sha256"],
                "selected_checkpoint_sha256": sha(after), "selected_policy_sha256": sha(raw["selected_policy"]),
                "derived_selected_layout_not_original": True, "all_policy_artifacts_revalidated_here": False,
                "source_job_authenticated_here": False, "execution_authorization_is_external": True,
                "continuation_unique_input_bytes_including_plan": total, "initializer_called": False,
                "new_policy_search": False, "inherited_strict_positive_B_passed": False}
    return raw, originals, selected, derived_layout, observed

def run(args, out):
    base, bank_root = Path(__file__).resolve().parent, Path(args.bank_root)
    need(bank_root.is_absolute() and bank_root.resolve() == bank_root, "canonical bank root")
    need(sys.platform == "linux" and len(os.sched_getaffinity(0)) == 1, "single Linux CPU")
    loaded, source_bytes, source_manifest_sha = load_sources(base, args.source_manifest_sha256)
    codec, model_api, tree_api = [loaded[name] for name in MODULES]
    core = loaded["empirical_entropic_interval"]
    torch = model_api.torch
    need(model_api.PARAMETERS == 827123 and model_api.FUSION
         == "typed-text-image-audio-video-4x768-to-4x4-v2", "typed initial V2 architecture")
    need(torch.__version__ == "2.14.1+cpu", "frozen CPU Torch version")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    need(torch.get_default_dtype() == torch.float32, "default F32")
    packets, input_identities, bank_info = load_bank(bank_root, args.bank_manifest_sha256,
                                                  codec, torch)
    training = [p for p in packets if p["split"] == "train"]
    evaluation = [p for p in packets if p["split"] == "eval"]
    need(len(training) == len(evaluation) == 8, "fixed split size")
    REPORT.update({"source_manifest_sha256": source_manifest_sha,
                   "source_sha256": {name: sha(raw) for name, raw in source_bytes.items()},
                   "input_bank": bank_info, "input_identities": input_identities,
                   "initial_fusion": model_api.FUSION, "model_parameters": model_api.PARAMETERS,
                   "trainable_parameters": model_api.GENERATOR_PARAMETERS, "frozen_policy_parameters": 115,
                   "torch_version": torch.__version__, "torch_threads": torch.get_num_threads(),
                   "eta_f64_bits": tree_api.ONE_BITS, "discrete_policy_denominator": 16,
                   "proposal_count_required": ROUNDS, "proposal_count_completed": 0,
                   "actual_tree_count": 0, "strict_batch_count": 0, "oracle_count": 0,
                   "canonical_tree_payload_bytes": 0, "canonical_tree_payloads_saved": 0,
                   "canonical_tree_payload_bundle_files": 0,
                   "content_summary_count": 0, "content_gate_count": 0, "strict_positive_atoms": 0,
                   "proposal_root_initial_calls": 0, "proposal_text_head_calls": 0,
                   "proposal_text_byte_decodes": 0, "proposal_lstsq_calls": 0,
                   "proposal_private_feature_views": 0, "proposal_solver_sweeps": 0,
                   "proposal_solver_groups": 0, "proposal_solver_constraint_scans": 0,
                   "proposal_solver_blocks": 0,
                   "proposal_solver_block_changes": 0,
                   "proposal_solver_paired_blocks": 0,
                   "proposal_solver_single_blocks": 0,
                   "proposal_solver_degenerate_pairs": 0,
                   "proposal_solver_box_projections": 0,
                   "proposal_solver_nnqp_candidates": 0,
                   "proposal_solver_reconstruction_groups": 0,
                   "proposal_solver_reconstruction_support": 0,
                   "proposal_solver_slot_batch_calls": 0, "proposal_solver_slot_batches_scored": 0,
                   "proposal_solver_full_score_words": 0, "proposal_solver_geometry_dots": 0,
                   "proposal_solver_stops": {"completed_fixed_sweeps": 0, "stationary_complete_sweep": 0,
                                             "solver_cpu_budget": 0, "solver_wall_budget": 0,
                                             "nonfinite_generation": 0, "dual_reconstruction_drift": 0},
                   "proposal_repairs_applied": 0, "proposal_repairs_rejected": 0,
                   "proposal_counter_scope": "completed proposal diagnostics; in-flight failure not reconstructed",
                   "initialization_rng_only": False, "parameter_initialization_rng_calls": 0,
                   "trajectory_sampling_rng_calls": 0,
                   "prior_policy_artifacts_retroactively_upgraded_to_full_media": False})
    incoming, continuation_originals, selected, derived_layout, initialization = continuation_inputs(args, base)
    rng_before = bytes(torch.get_rng_state().tolist())
    initial = model_api.from_checkpoint(incoming["selected_checkpoint"], derived_layout)
    frozen_policy = model_api.policy_words(initial)
    need(frozen_policy == incoming["selected_policy"], "loaded exact selected policy bytes")
    rng_loaded = bytes(torch.get_rng_state().tolist())
    need(rng_loaded == rng_before, "loader does not advance post-import CPU RNG state")
    initialization.update({"torch_cpu_rng_before_sha256": sha(rng_before),
                           "torch_cpu_rng_after_load_sha256": sha(rng_loaded),
                           "rng_observation_scope": "CPU global state after imports; not runtime entropy proof"})
    out.json("initialization.json", initialization, 65536)
    REPORT["continuation"] = initialization
    raw, layout = initial.checkpoint()
    need(raw == incoming["selected_checkpoint"], "full loaded checkpoint original roundtrip")
    initial_file = out.write("checkpoints/initial.f32le", raw, 4*model_api.PARAMETERS)
    out.json("checkpoints/initial.layout.json", layout, 16384)
    REPORT["initial_checkpoint"] = initial_file
    final_models, final_train_reports, final_checkpoint, comparisons = {}, {}, {}, []

    def checkpoint(model, name):
        data, meta = model.checkpoint()
        need(model_api.policy_words(model) == frozen_policy == data[57088:57548],
             "every saved full checkpoint retains all original policy bytes")
        item = out.write(name+".f32le", data, 4*model_api.PARAMETERS)
        out.json(name+".layout.json", meta, 16384)
        return item

    def batch(model, cohort, name):
        trees, public = [], {}
        for index, packet in enumerate(cohort):
            out.check()
            tree = tree_api.build_tree(model, packet["embedding"], packet["mask"], public)
            tree_api.evaluate_tree(tree, packet["targets"])
            record = tree_api.tree_record(tree)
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
            out.json(f"{name}/tree_{index:02d}.json", record, 131072)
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
        return trees, enclosed, sha(interval_input), content

    initial_actual_inputs = []
    for arm in ARMS:
        out.check()
        current = model_api.copy.deepcopy(initial)
        current.static = False
        initial_trees, old_report, input_digest, old_content = batch(current, training, arm+"/train_initial")
        need([node["integer_counts"] for tree in initial_trees for node in tree["nodes"]] == selected["node_counts"]
             and "".join(node["policy_f32_hex"] for tree in initial_trees for node in tree["nodes"])
                 == selected["node_policy_f32le_hex"]
             and [leaf["count"] for tree in initial_trees for leaf in tree["leaves"]]
                 == selected["all_canonical_leaf_counts"]
             and all(old_report[k] == value for k, value in selected["interval"].items())
             and old_content["quality_means"] == selected["qualities_and_cost"]["fixed_mu_quality"],
             "fresh 72-node / 584-leaf selected baseline law and full fixed-mu quality")
        REPORT["fresh_selected_baseline_verified"] = True
        del initial_trees
        initial_actual_inputs.append(input_digest)
        previous_checkpoint = initial_file
        for number in range(ROUNDS):
            out.check()
            candidate, proposal = model_api.propose(current, training, factorized=False,
                                                     check=out.check, generator_only=True)
            need(model_api.policy_words(candidate) == frozen_policy
                 and proposal["gradient_block_count"] == 14 and proposal["generator_parameters"] == 827008
                 and proposal["policy_bytes_unchanged"] is True, "frozen-policy generator proposal")
            repair = proposal["root_text_repair"]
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
                 and repair["solver_stop"] in REPORT["proposal_solver_stops"]
                 and repair["actual_tree_evaluations_added"] == 0
                 and repair["evaluation_targets_used"] is False, "fixed sparse-repair work")
            for source, destination in (("root_initial_calls", "proposal_root_initial_calls"),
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
                                        ("geometry_dot_calls", "proposal_solver_geometry_dots")):
                REPORT[destination] += repair[source]
            REPORT["proposal_solver_stops"][repair["solver_stop"]] += 1
            REPORT["proposal_repairs_applied" if repair["applied"] else "proposal_repairs_rejected"] += 1
            prefix = f"{arm}/round_{number+1:02d}"
            # The full proposal is persisted even if evaluation or acceptance later fails.
            proposed_file = checkpoint(candidate, "checkpoints/"+arm+f"_proposal_{number+1:02d}")
            proposal["old_checkpoint_sha256"] = previous_checkpoint["sha256"]
            proposal["candidate_checkpoint_sha256"] = proposed_file["sha256"]
            out.json(prefix+"/proposal.json", proposal, 32768)
            candidate_trees, candidate_report, _, candidate_content = batch(candidate, training, prefix+"/actual")
            del candidate_trees
            gate = tree_api.improvement(old_report, candidate_report)
            content_gate = tree_api.content_improvement(old_content, candidate_content)
            REPORT["content_gate_count"] += 1
            both = gate["strictly_accepted"] and content_gate["content_gate_passed"]
            commit = both
            decision = {
                "arm": arm, "round": number+1, "gate": gate, "committed": commit,
                "content_gate": content_gate, "ndu_and_content_passed": both,
                "selection_used_evaluation_targets": False,
                "ungated_control": False, "frozen_policy_sha256": sha(frozen_policy),
                "old_checkpoint_sha256": previous_checkpoint["sha256"],
                "proposed_checkpoint_sha256": proposed_file["sha256"],
                "retained_checkpoint_sha256": proposed_file["sha256"] if commit
                                               else previous_checkpoint["sha256"],
                "strict_reference_input_sha256": candidate_report["input_sha256"],
            }
            out.json(prefix+"/decision.json", decision, 16384)
            REPORT["rounds"].append(decision)
            REPORT["proposal_count_completed"] += 1
            if commit:
                current, old_report, previous_checkpoint = candidate, candidate_report, proposed_file
                old_content = candidate_content
            del candidate
        final_models[arm], final_train_reports[arm] = current, old_report
        final_checkpoint[arm] = previous_checkpoint
    need(len(set(initial_actual_inputs)) == 1,
         "one chain uses its freshly reconstructed accepted baseline")

    extensions = (".txt", ".png", ".wav", ".avi")
    final_eval = {}
    for arm in ARMS:
        out.check()
        baseline = model_api.copy.deepcopy(initial)
        baseline.static = False
        baseline_trees, baseline_eval, _, baseline_content = batch(baseline, evaluation, arm+"/eval_initial")
        del baseline_trees
        final_trees, final_eval[arm], _, final_content = batch(final_models[arm], evaluation, arm+"/eval_final")
        oracle = tree_api.oracle(core, final_trees)
        out.json(arm+"/fixed_generator_oracle.json", oracle, 262144)
        REPORT["oracle_count"] += 1
        comparison = {"arm": arm, "same_checkpoint_initial": initial_file["sha256"],
                      "final_checkpoint": final_checkpoint[arm]["sha256"],
                      "finite_evaluation_pairwise": tree_api.improvement(baseline_eval, final_eval[arm]),
                      "held_out_participants": [p["video_id"] for p in evaluation],
                      "natural_population_confidence_claimed": False,
                      "training_set_gate_guarantees_evaluation_gain": False,
                       "evaluation_content_before": baseline_content, "evaluation_content_after": final_content,
                       "evaluation_content_used_for_selection": False}
        comparisons.append(comparison)
        selected = []
        for index, tree in enumerate(final_trees):
            # Select by probability and source order, never by target quality.
            leaf_index = min(range(73), key=lambda j: (-tree["leaves"][j]["count"], j))
            leaf = tree["leaves"][leaf_index]
            files = []
            for mode, payload_id in enumerate(leaf["payload_ids"]):
                payload = tree["payloads"][payload_id]
                name = f"{arm}/representatives/packet_{index:02d}/"+codec.MODES[mode]+extensions[mode]
                files.append(out.write(name, payload["raw"], codec.PAYLOAD_CAP))
            selected.append({"packet_index": index, "leaf_index": leaf_index,
                             "count": leaf["count"], "selection_uses_target": False, "files": files})
        out.json(arm+"/representatives.json", selected, 65536)
    ordered = {}
    for a in ARMS:
        ordered[a] = {b: tree_api.improvement(final_eval[b], final_eval[a]) for b in ARMS if a != b}
    REPORT.update({"comparisons": comparisons, "final_arm_pairwise_comparisons": ordered,
                   "final_checkpoints": final_checkpoint, "fixed_generator_oracles": 1,
                   "full_checkpoint_count": 2,
                   "full_checkpoint_bytes": 2*4*model_api.PARAMETERS,
                   "actual_head_emissions": 32*76+REPORT["proposal_text_head_calls"],
                   "actual_byte_decodes": 32*76+REPORT["proposal_text_byte_decodes"],
                   "canonical_tree_head_emissions": 32*76, "canonical_tree_byte_decodes": 32*76,
                   "output_count_scope": "tree plus proposal outputs; input-validation decodes excluded",
                   "actual_policy_calls": 32*9, "exact_leaf_scores": 32*73,
                   "proposal_surrogate_graphs": 1, "all_proposals_saved": True,
                   "proposal_contract": "one 14-block generator soft step with fixed policy then original bounded text repair",
                   "repair_minimum_over_margin_inequalities_claimed": False,
                   "repair_gamma": "1/256", "repair_combined_text_radius": "8",
                   "repair_solver": {"method": "persistent-nnqp2-slot-batch-v2",
                                      "dtype": "float64", "view_order": [0, -1, 1], "sweeps": 64,
                                      "generation_margin": "1/128", "generation_ball_projection": False,
                                      "persistent_multipliers": True, "persistent_box_residual": True,
                                      "slot_batch_cap": 1536, "batch_size_cap": 25,
                                      "full_score_word_cap": 6069312, "geometry_dot_cap": 300,
                                      "per_slot_order_unchanged": True, "F64_bitidentical_claimed": False,
                                      "cpu_seconds": 4, "wall_seconds": 8, "cooperative_caps": True},
                   "extra_actual_tree_evaluations": 0,
                    "generation_contract": "target-free-UTF8-legal-menu-completion-v1",
                    "utf8_language_is_not_semantic_quality": True,
                    "proxy_gradient_is_not_actual_byte_gradient": True,
                    "fixed_mu_contexts": 8, "fixed_mu_paths_per_context": 73,
                    "failure_net_reward": ["-1", "1"], "zero_mass_paths_preserved": True,
                    "strict_per_modality_content_gain_required": True,
                    "content_gate_scope": "single_joint_gated_generator_proposal",
                   "all_gradient_arrays_saved": False, "all_prefix_payloads_saved": False,
                   "all_canonical_tree_payloads_saved": True,
                   "proposal_repair_payloads_fully_saved": False,
                   "payload_scope": "all 76 emissions of each baseline/proposal/eval tree; repair probes excluded",
                   "representative_payloads_saved": 8*4,
                   "empirical_count_law_not_sample_estimate": True,
                   "large_encoder_new_forward_calls_in_worker": 0,
                   "joint_claim_scope": "fixed finite bank, fixed score/fee, serialized law only",
                   "completed": True})
    need(REPORT["proposal_count_completed"] == 1 and REPORT["actual_tree_count"] == 32
          and REPORT["canonical_tree_payload_bundle_files"] == 32
          and REPORT["canonical_tree_payloads_saved"] == 2432
          and 0 <= REPORT["canonical_tree_payload_bytes"] <= 2432*32768
          and REPORT["strict_batch_count"] == 4 and REPORT["oracle_count"] == 1
          and REPORT["content_summary_count"] == 4 and REPORT["content_gate_count"] == 1
          and 4 <= REPORT["strict_positive_atoms"] <= 2336
          and REPORT["proposal_lstsq_calls"] == 0 and REPORT["proposal_private_feature_views"] == 24
          and 8 <= REPORT["proposal_root_initial_calls"] <= 16
          and 24 <= REPORT["proposal_text_head_calls"] <= 48
          and 0 <= REPORT["proposal_solver_sweeps"] <= 64
          and 0 <= REPORT["proposal_solver_groups"] <= 23616
          and 0 <= REPORT["proposal_solver_constraint_scans"] <= 4225728
          and 0 <= REPORT["proposal_solver_blocks"] <= 23616
          and 0 <= REPORT["proposal_solver_reconstruction_groups"] <= 369
          and 0 <= REPORT["proposal_solver_reconstruction_support"] <= 47232
          and 0 <= REPORT["proposal_solver_slot_batches_scored"] <= REPORT["proposal_solver_slot_batch_calls"] <= 1536
          and 0 <= REPORT["proposal_solver_full_score_words"] <= 6069312
          and 24 <= REPORT["proposal_solver_geometry_dots"] <= 300
          and sum(REPORT["proposal_solver_stops"].values()) == 1
          and REPORT["proposal_text_head_calls"] == REPORT["proposal_text_byte_decodes"]
          and REPORT["proposal_repairs_applied"]+REPORT["proposal_repairs_rejected"] == 1,
          "one complete generator proposal and four actual full-cohort batches")
    need(bytes(torch.get_rng_state().tolist()) == rng_before
         and model_api.policy_words(initial) == frozen_policy
         and all(model_api.policy_words(m) == frozen_policy for m in final_models.values()),
         "post-import CPU RNG state and policy bytes unchanged throughout")
    REPORT["torch_cpu_rng_state_unchanged"] = True
    REPORT["frozen_policy_sha256"] = sha(frozen_policy)
    REPORT["policy_parameters_unchanged"] = True
    REPORT["policy_probabilities_and_count_law_frozen"] = False
    for role, record in continuation_originals.items():
        need(read_continuation_file(record["path"], record["identity"], len(incoming[role])) == incoming[role],
             "continuation original unchanged")
    need(sha(read_relative(base.parent, "RUN_BOUND.json", 65536)) == args.plan_sha256,
         "frozen continuation plan unchanged")
    unchanged(bank_root, input_identities)
    need(sha(read_relative(bank_root, "BANK_MANIFEST.json", 262144))
         == args.bank_manifest_sha256, "bank manifest unchanged")
    for name, expected_raw in source_bytes.items():
        need(read_relative(base, name, 65536) == expected_raw, "source bytes unchanged")
    need(sha(read_relative(base, "SOURCE_MANIFEST.json", 65536))
         == source_manifest_sha, "source manifest unchanged")
    REPORT["input_and_source_postcheck_passed"] = True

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
                         {"schema": "neural-media-artifact-manifest-policy-fixed-generator-v1",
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

