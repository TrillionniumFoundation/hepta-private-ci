"""One ROOT-owned, bounded full-parameter recursive-NDU proposal experiment.

This source was prepared statically. It never replays a previous job, changes a
repository ref, installs dependencies, or substitutes heldout information for
training. The original model, codecs, tree builder and two-output adjoint bridge
are loaded only after their complete bytes and the runtime have been admitted.
"""
import argparse
import gc
import hashlib
import importlib
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile

START, CPU_START = time.monotonic(), time.process_time()
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-recursive-one-step-v1"
SCHEMA = "neural-media-full-theta-recursive-one-step.v1"
WORK_CPU, WORK_WALL, FINAL_CPU, FINAL_WALL = 180, 240, 189, 250
FILE_CAP, TOTAL_CAP, RESERVE = 8 << 20, 256 << 20, 8 << 20
EXPECTED_BASELINE = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
BANK_SHA = "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c"
BUNDLE_SHA = "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"
TRAIN_IDS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
EVAL_IDS = ("P03_26", "P26_30", "P28_23", "P32_07", "P02_13", "P11_21", "P04_26", "P07_18")
ARMS = ("mean", "implicit_cubic_q8over9")
READS, PROGRESS, COUNTS = {}, {"stage": "admission"}, {"checks": 0, "actual_trees_entered": 0,
    "actual_trees_returned": 0, "cohort_assessments": 0, "local_evaluations": 0,
    "inverse_calls": 0, "inverse_comparisons": 0, "legacy_enclosures": 0,
    "bank_splits_loaded": 0, "bank_codec_decodes": 0, "cold_context_exact_matches": 0}
WRITER, RUNTIME, PROPOSAL_PROGRESS = None, {}, {}


class Limited(RuntimeError):
    pass


def need(ok, reason):
    COUNTS["checks"] += 1
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
            + "\n").encode("ascii")


def no_duplicates(items):
    value = {}
    for key, item in items:
        need(key not in value, "duplicate JSON key")
        value[key] = item
    return value


def parse(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def check():
    if time.monotonic() - START >= WORK_WALL or time.process_time() - CPU_START >= WORK_CPU:
        raise Limited("fixed scientific work time")
    if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > 1 << 30:
        raise Limited("observed peak RSS exceeds scientific memory cap")


def final_check():
    if time.monotonic() - START >= FINAL_WALL or time.process_time() - CPU_START >= FINAL_CPU:
        raise Limited("fixed publication reserve time")


def alarm(_signum, _frame):
    raise Limited("hard publication/CPU signal")


def read_regular(path, cap):
    p = Path(path)
    need(p.is_absolute() and p.resolve() == p, "absolute canonical nonsymlink input path")
    with p.open("rb") as handle:
        before = os.fstat(handle.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded regular input")
        data = handle.read(cap + 1)
        after = os.fstat(handle.fileno())
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(before) == stamp(after) == stamp(os.lstat(p)) and len(data) == before.st_size,
         "stable complete input read")
    return data


def read_pin(record):
    raw = read_regular(record["path"], record["bytes"])
    need(len(raw) == record["bytes"] and sha(raw) == record["sha256"], "full input pin: " + record["path"])
    previous = READS.setdefault(record["path"], {"bytes": len(raw), "sha256": sha(raw)})
    need(previous == {"bytes": len(raw), "sha256": sha(raw)}, "one path one complete identity")
    return raw


class Writer:
    def __init__(self, root):
        need(str(root) == TASK + "/actual_one", "one fixed new output identity")
        need(not root.exists(), "never overwrite or replay an existing science output")
        root.mkdir(parents=True, exist_ok=False)
        self.root, self.entries, self.bytes = root, [], 0

    def write(self, name, raw, final=False):
        final_check() if final else check()
        need(type(raw) is bytes and len(raw) <= FILE_CAP, "single output cap")
        need(name and not name.startswith("/") and all(v not in ("", ".", "..") for v in name.split("/")),
             "relative output path")
        need(name not in {r["name"] for r in self.entries}, "no output overwrite")
        ceiling = TOTAL_CAP if final else TOTAL_CAP - RESERVE
        need(self.bytes + len(raw) <= ceiling, "total output cap with final reserve")
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        row = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
        self.entries.append(row)
        self.bytes += len(raw)
        return row

    def json(self, name, value, final=False):
        return self.write(name, canonical(value), final)


def cgroup_admission():
    lines = Path("/proc/self/cgroup").read_text().splitlines()
    matches = [line[3:] for line in lines if line.startswith("0::")]
    need(len(matches) == 1 and matches[0].startswith("/"), "actual cgroup v2 membership")
    root = Path("/sys/fs/cgroup") / matches[0].lstrip("/")
    values = {name: (root / name).read_text().strip()
              for name in ("memory.max", "memory.swap.max", "cpu.max", "memory.events")}
    need(values["memory.max"] == str(1 << 30) and values["memory.swap.max"] == "0",
         "real 1GiB cgroup and zero swap, not an address-space surrogate")
    quota, period = values["cpu.max"].split()
    need(quota != "max" and int(quota) == int(period), "actual 100 percent CPU quota")
    need(os.sched_getaffinity(0) == {0} and os.getpriority(os.PRIO_PROCESS, 0) == 15,
         "actual CPU 0 single-core and nice 15")
    return {"path": str(root), "values": values, "affinity": [0], "nice": 15}


def zip_bytes(members):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name, raw in members:
            need(type(raw) is bytes and len(raw) <= FILE_CAP, "archive member cap")
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type, info.create_system, info.external_attr = zipfile.ZIP_STORED, 3, 0o100600 << 16
            archive.writestr(info, raw)
    result = buffer.getvalue()
    need(len(result) <= FILE_CAP, "complete per-context archive cap")
    return result


class Capture:
    """Transparent per-call observations; never change a model/codec return value."""
    def __init__(self, model, media, codec):
        self.model, self.media, self.codec = model, media, codec
        self.calls, self.emitted, self.counts, self.saved = [], [], {}, {}
        self.last_head = None

    def enter(self, family, method):
        check()
        key = family + "_" + method
        self.counts[key + "_entered"] = self.counts.get(key + "_entered", 0) + 1
        COUNTS[key + "_entered"] = COUNTS.get(key + "_entered", 0) + 1
        limit = {"model_initial": 80, "model_advance": 640, "model_policy": 720,
                 "model_head": 6080, "codec_emit": 6080, "codec_decode": 6080,
                 "codec_feedback": 6080, "codec_quality": 6080}[key]
        need(COUNTS[key + "_entered"] <= limit, "fixed actual operation cap: " + key)
        PROGRESS["operation"] = key
        PROGRESS["current_tree_counts"] = self.counts

    def returned(self, family, method):
        key = family + "_" + method
        self.counts[key + "_returned"] = self.counts.get(key + "_returned", 0) + 1
        COUNTS[key + "_returned"] = COUNTS.get(key + "_returned", 0) + 1

    def initial(self, embedding, mask):
        self.enter("model", "initial")
        result = self.model.initial(embedding, mask)
        raw = self.media.tensor_words(result)
        self.calls.append({"kind": "initial", "embedding_f32_sha256": sha(self.media.tensor_words(embedding)),
                           "mask_f32_hex": self.media.tensor_words(mask).hex(), "state_f32_hex": raw.hex()})
        self.returned("model", "initial")
        return result

    def advance(self, state, action, observation, remaining, mask):
        self.enter("model", "advance")
        result = self.model.advance(state, action, observation, remaining, mask)
        self.calls.append({"kind": "advance", "state_f32_hex": self.media.tensor_words(state).hex(),
                           "action": action, "observation_f32_hex": self.media.tensor_words(observation).hex(),
                           "remaining": remaining, "result_f32_hex": self.media.tensor_words(result).hex()})
        self.returned("model", "advance")
        return result

    def policy(self, state, remaining, mask):
        self.enter("model", "policy")
        result = self.model.policy(state, remaining, mask)
        self.calls.append({"kind": "policy", "state_f32_hex": self.media.tensor_words(state).hex(),
                           "remaining": remaining, "probabilities_f32_hex": self.media.tensor_words(result).hex()})
        self.returned("model", "policy")
        return result

    def head(self, state, mode, innovation=0):
        self.enter("model", "head")
        result = self.model.head(state, mode, innovation)
        raw = self.media.tensor_words(result)
        self.last_head = raw
        self.calls.append({"kind": "head", "argument_f32_hex": self.media.tensor_words(state).hex(),
                           "mode": mode, "innovation": innovation, "bytes": len(raw), "sha256": sha(raw)})
        self.returned("model", "head")
        return result

    def __enter__(self):
        for name in ("emit", "decode", "feedback", "quality"):
            original = getattr(self.codec, name)
            self.saved[name] = original
            def observed(*args, _name=name, _original=original, **kwargs):
                self.enter("codec", _name)
                value = _original(*args, **kwargs)
                item = {"kind": "codec_" + _name, "mode": args[0]}
                if _name == "emit":
                    self.emitted.append((args[0], value))
                    item.update(bytes=len(value), sha256=sha(value))
                elif _name == "decode":
                    item.update(input_bytes=len(args[1]), input_sha256=sha(args[1]),
                                valid=value[0], status=value[2])
                elif _name == "feedback":
                    item["f64_hex"] = struct.pack("<16d", *value).hex()
                else:
                    item["quality"] = [str(value.numerator), str(value.denominator)]
                self.calls.append(item)
                self.returned("codec", _name)
                return value
            setattr(self.codec, name, observed)
        return self

    def __exit__(self, _kind, _value, _trace):
        for name, original in self.saved.items():
            setattr(self.codec, name, original)

    def members(self):
        return [(f"media/{i:03d}.{('txt', 'png', 'wav', 'avi')[mode]}", raw)
                for i, (mode, raw) in enumerate(self.emitted)]


def archive_tree(actual, capture, tree_module, packet, checkpoint_sha):
    record = tree_module.text_memory_tree_record(actual)
    need(len(capture.emitted) == 76 and all(mode == payload["mode"] and raw == payload["raw"]
         for (mode, raw), payload in zip(capture.emitted, actual["payloads"])), "all actual output bytes captured")
    expected = {"model_initial": 1, "model_advance": 8, "model_policy": 9, "model_head": 76,
                "codec_emit": 76, "codec_decode": 76, "codec_feedback": 76, "codec_quality": 76}
    need(capture.counts == {name + suffix: n for name, n in expected.items()
                           for suffix in ("_entered", "_returned")}, "exact actual per-tree call menu")
    record.update(video_id=packet["video_id"], targets_sha256=packet["target_sha256"],
                  inputs_sha256=packet["input_sha256"], checkpoint_sha256=checkpoint_sha,
                  payloads_fully_saved=True,
                  payload_storage=[{"name": name, "bytes": len(raw), "sha256": sha(raw)}
                                   for name, raw in capture.members()],
                  all_raw_head_tensors_saved=False, all_raw_head_tensor_commitments_saved=True)
    members = [("TREE.json", canonical(record)), ("CALLS.json", canonical({
        "calls": capture.calls, "counts": capture.counts, "transparent_observations": True,
        "model_input_targets": False}))]
    members.extend(capture.members())
    return zip_bytes(members), record


def compare_original_baseline(record, original, packet):
    need(original["video_id"] == packet["video_id"]
         and original["targets_sha256"] == packet["target_sha256"], "original context/target binding")
    differences = []
    for key in ("decoder_route", "initial_public_sha256", "encoder_memory", "policy_nodes", "leaves",
                "first_branches", "root_legal_actions", "requested_modalities"):
        if record[key] != original[key]:
            differences.append({"field": key, "original_sha256": sha(canonical(original[key])),
                                "live_sha256": sha(canonical(record[key]))})
    need(len(record["payloads"]) == len(original["payloads"]) == 76, "original complete payload menu")
    for index, (actual, saved) in enumerate(zip(record["payloads"], original["payloads"])):
        for key in actual:
            need(key in saved, "original baseline payload schema")
            if actual[key] != saved[key]:
                differences.append({"payload": index, "field": key,
                                    "original": saved[key], "live": actual[key]})
    return {"video_id": packet["video_id"], "exact": not differences, "differences": differences,
            "same_complete_checkpoint": True, "live_baseline_used_for_both_arms": True,
            "old_output_identity_claimed_only_if_exact": True}


def actual_cohort(label, split, model, packets, modules, checkpoint_sha, original=None, compact=False, historical=None):
    tree_module, assessment, step = modules["neural_media_tree"], modules["actual_ndu_assessment"], modules["shared_ndu_step"]
    shared_public, cohort, references, archives = {}, [], [], []
    for c, packet in enumerate(packets):
        check()
        PROGRESS.update(stage="actual_tree", label=label, split=split, context=c, video_id=packet["video_id"])
        capture = Capture(model, modules["neural_media_model"], modules["neural_media_codecs"])
        COUNTS["actual_trees_entered"] += 1
        need(COUNTS["actual_trees_entered"] <= 80, "fixed 80 actual-context call cap")
        try:
            with capture:
                actual = tree_module.build_tree_text_memory(capture, packet["embedding"], packet["mask"], shared_public)
                tree_module.evaluate_tree(actual, packet["targets"])
            COUNTS["actual_trees_returned"] += 1
            archive, record = archive_tree(actual, capture, tree_module, packet, checkpoint_sha)
            path = f"trees/{label}/{split}/{c:02d}.zip"
            archives.append(WRITER.write(path, archive))
            if original is not None:
                need(type(historical) is list, "caller-owned historical comparison record")
                historical.append(compare_original_baseline(record, original[c], packet))
            cohort.append(assessment.snapshot(actual, packet["video_id"], check, COUNTS))
            if compact:
                references.append(step.compact_training_reference(actual))
            PROGRESS["last_complete_actual_archive"] = archives[-1]
            del actual, archive, record
        except Exception as error:
            # A failing builder has no complete returned tree. Preserve its actual
            # per-call prefix and emitted bytes, without inventing absent leaves.
            prefix = {"label": label, "split": split, "context": c, "video_id": packet["video_id"],
                      "checkpoint_sha256": checkpoint_sha, "exception_type": type(error).__name__,
                      "exception": str(error), "counts": capture.counts, "calls": capture.calls,
                      "complete_tree_returned": COUNTS["actual_trees_returned"] == COUNTS["actual_trees_entered"]}
            members = [("FAILURE.json", canonical(prefix))] + capture.members()
            if capture.last_head is not None:
                members.append(("last_head.f32le", capture.last_head))
            try:
                WRITER.write(f"failure/{label}-{split}-{c:02d}.zip", zip_bytes(members), final=True)
            except Exception as publication_error:
                PROGRESS["tree_failure_publication_error"] = type(publication_error).__name__ + ": " + str(publication_error)
            raise
        del capture
        gc.collect()
    return cohort, references, archives

def assess_and_save(label, split, cohort, modules, thresholds):
    PROGRESS.update(stage="exact_actual_assessment", label=label, split=split)
    result = modules["actual_ndu_assessment"].assess(
        cohort, modules["empirical_entropic_interval"], check, COUNTS, thresholds)
    WRITER.json(f"assessments/{label}-{split}.json", result)
    return result


def training_decision(baseline, candidates, assessment):
    comparisons = {arm: assessment.comparison(baseline, candidates[arm]) for arm in ARMS}
    eligible = {}
    for arm in ARMS:
        report, delta = candidates[arm], comparisons[arm]
        objective = delta["laws"]["continuous_q"]["profiles"]["implicit_cubic_q8over9"]
        eligible[arm] = (
            not report["domain_failures"] and not report["incomplete_paths"]
            and all(report["laws"][law]["all_original32_quality_floors_pass"] is True
                    for law in assessment.LAW_NAMES)
            and objective.get("strict_unquantized_improvement", False))
    choices = [arm for arm in ARMS if eligible[arm]]
    selected, reason = None, "no fixed proposal meets every training gate"
    if len(choices) == 1:
        selected, reason = choices[0], "unique feasible primary-NDU improvement"
    elif len(choices) == 2:
        a = assessment.interval(candidates[ARMS[0]], "continuous_q", "implicit_cubic_q8over9")
        b = assessment.interval(candidates[ARMS[1]], "continuous_q", "implicit_cubic_q8over9")
        if a[0] > b[1]:
            selected, reason = ARMS[0], "mean-trained proposal has strictly larger certified training NDU"
        elif b[0] > a[1]:
            selected, reason = ARMS[1], "NDU-trained proposal has strictly larger certified training NDU"
        else:
            reason = "both feasible, but exact intervals do not strictly order them; no tie-breaking search"
    return {"schema": "fixed-pair-training-only-decision.v1", "eligible": eligible, "selected": selected,
            "reason": reason, "comparisons_to_live_baseline": comparisons,
            "NDU_minus_mean": assessment.comparison(candidates[ARMS[0]], candidates[ARMS[1]]),
            "primary_target": "continuous_q / implicit_cubic_q8over9",
            "training_quality_gate": "all original 32 thresholds under every one of the three complete laws",
            "strict_unquantized_margin": ["1", str(1 << 32)], "selection_used_eval": False,
            "legacy_CE_and_historical_uniform_content_B_reported_separately": True,
            "automatic_adoption": False}


def load_packets(split, spec, modules):
    codec, helper, torch = modules["neural_media_codecs"], modules["worker_helpers"], modules["torch"]
    original_decode = codec.decode
    before = COUNTS.get("bank_codec_decodes_returned", 0)
    PROGRESS.update(stage="load_bank_split", split=split)
    def observed(mode, raw):
        check()
        COUNTS["bank_codec_decodes_entered"] = COUNTS.get("bank_codec_decodes_entered", 0) + 1
        PROGRESS["last_bank_decode"] = {"mode": mode, "bytes": len(raw), "sha256": sha(raw), "split": split}
        result = original_decode(mode, raw)
        COUNTS["bank_codec_decodes_returned"] = COUNTS.get("bank_codec_decodes_returned", 0) + 1
        return result
    codec.decode = observed
    try:
        packets, identities, summary = helper.load_bank(Path(spec["bank_root"]), BANK_SHA, codec, torch, split)
    finally:
        codec.decode = original_decode
    expected_ids = TRAIN_IDS if split == "train" else EVAL_IDS
    need(tuple(packet["video_id"] for packet in packets) == expected_ids
         and COUNTS["bank_codec_decodes_returned"] - before == 64, "exact model-facing split and 64 real data decodes")
    COUNTS["bank_splits_loaded"] += 1
    COUNTS["bank_codec_decodes"] += 64
    WRITER.json(f"BANK_{split.upper()}.json", {"summary": summary, "identities": identities,
                "ids": list(expected_ids), "actual_encoder_forwards": 0,
                "frozen_before_load": split != "eval" or PROGRESS.get("training_decision_frozen") is True})
    return packets, identities


def original_bundle(raw, assessment):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        need(len(entries) == 16 and len({entry.filename for entry in entries}) == 16
             and sum(entry.file_size for entry in entries) <= 4 << 20, "exact bounded original bundle")
        layout_raw, mapping_raw = archive.read("checkpoint.layout.json"), archive.read("mapping.json")
        need(sha(layout_raw) == "d7ff3867518113ab94144a158ef32ce6be66f216003dc2011bdda343b1a63b77"
             and sha(mapping_raw) == "f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5",
             "unchanged full layout and original quality mapping")
        layout, mapping = parse(layout_raw), parse(mapping_raw)
        originals = [parse(archive.read(f"tree_{c:02d}.json")) for c in range(8)]
    need(tuple(tree["video_id"] for tree in originals) == TRAIN_IDS, "original threshold context identities")
    rows = [row for row in mapping["greater_equal_inequalities"] if row["kind"] == "quality"]
    need(len(rows) == 32 and {(r["context"], r["modality"]) for r in rows}
         == {(c, m) for c in range(8) for m in range(4)}, "exact original 32 quality coordinates")
    floors = [[None] * 4 for _ in range(8)]
    for row in rows:
        value = assessment.fraction(row["rhs"])
        need(0 <= value <= 1, "original quality floor")
        floors[row["context"]][row["modality"]] = value
    return layout, floors, originals


def admit(spec, input_raw, input_sha):
    need(spec["schema"] == SCHEMA and spec["task_root"] == TASK
         and spec["science_output"] == TASK + "/actual_one", "frozen task/source/output identity")
    need(spec["bank_root"] == "/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-natural-bank-assembly-20261218-v11/bank_01"
         and spec["bank_manifest"]["sha256"] == BANK_SHA, "full original sixteen-packet bank")
    need(spec["menu"] == {
        "train_contexts": 8, "eval_contexts": 8, "parameter_words": 827123, "policy_words": 115,
        "objective_arms": list(ARMS), "steps_per_arm": 1, "step": "1/8", "gradient_norm_cap": "1",
        "actual_trees": 80, "soft_graphs": 8, "Torch_VJP_calls": 16,
        "exact_hot_or_baseline_cohorts": 6, "cold_context_reconstructions": 32,
        "original_train_quality_rows": 32, "heldout_nonregression_rows_per_law": 32,
        "law_names": ["continuous_q", "fine64_q", "legacy_hamilton16"],
        "profile_names": ["mean", "recursive_mean_variance", "implicit_cubic_q8over9"],
        "repair_steps": 0, "line_search": 0, "new_encoder_forwards": 0, "RNG_draws": 0},
        "complete original menu plus explicitly fixed new one-step experiment")
    need(spec["budget"] == {"work_cpu_seconds": WORK_CPU, "work_wall_seconds": WORK_WALL,
         "publication_cpu_deadline": FINAL_CPU, "publication_wall_deadline": FINAL_WALL,
         "rlimit_cpu_soft": 189, "rlimit_cpu_hard": 190, "service_runtime_max_seconds": 255,
         "memory_max_bytes": 1 << 30, "memory_swap_max_bytes": 0, "cpu_quota_percent": 100,
         "cpu_affinity": [0], "nice": 15, "file_cap_bytes": FILE_CAP, "total_output_cap_bytes": TOTAL_CAP,
         "source_file_cap_bytes": 65536, "no_rlimit_as_override": True}, "frozen explicit experiment budget")
    source_root = Path(TASK) / "source"
    expected_sources = {"run_full_theta_pair.py", "shared_ndu_step.py", "actual_ndu_assessment.py",
                        "neural_media_codecs.py", "neural_media_model.py", "neural_media_tree.py",
                        "recursive_ndu_adjoint.py", "neural_ndu_bridge.py", "worker_helpers.py",
                        "empirical_entropic_interval.py"}
    need(set(spec["sources"]) == expected_sources, "exact ten-source import closure")
    for name in sorted(expected_sources):
        row = spec["sources"][name]
        need(row["path"] == str(source_root / name) and row["bytes"] <= 65536, "pinned bounded source location")
        read_pin(row)
    need(Path(__file__).resolve() == source_root / "run_full_theta_pair.py", "executing the admitted driver")
    for role in ("bank_manifest", "bank_root_normal", "checkpoint", "original_bundle"):
        read_pin(spec[role])
    bank_receipt = parse(read_pin(spec["bank_root_normal"]))
    need(bank_receipt["normal"] is True and bank_receipt["metadata_only"] is True
         and bank_receipt["model_imports"] == bank_receipt["decoder_calls"] == bank_receipt["training_steps"] == 0
         and bank_receipt["file_count"] == 145 and bank_receipt["total_bytes"] == 1789527
         and bank_receipt["root"] == spec["bank_root"], "ROOT normal full-bank bytes receipt")
    need(spec["checkpoint"]["sha256"] == EXPECTED_BASELINE and spec["checkpoint"]["bytes"] == 3308492
         and spec["original_bundle"]["sha256"] == BUNDLE_SHA, "complete original checkpoint and bundle")
    executable = spec["runtime"]["python_executable"]
    executable_bytes = read_regular(os.path.realpath(sys.executable), executable["bytes"])
    need(str(Path(sys.executable)) == executable["path"]
         and len(executable_bytes) == executable["bytes"] and sha(executable_bytes) == executable["sha256"],
         "pinned original desktop Python executable")
    need(platform.python_implementation() == "CPython" and platform.python_version() == "3.12.3"
         and platform.system() == "Linux", "observed original Python version and operating system")
    RUNTIME.update(python_executable=sys.executable, python_version=sys.version,
                   python_binary_sha256=sha(executable_bytes), cgroup=cgroup_admission())
    as_limits = resource.getrlimit(resource.RLIMIT_AS)
    need(as_limits == (resource.RLIM_INFINITY, resource.RLIM_INFINITY),
         "retain original unlimited address-space limits, enforce actual cgroup memory")
    resource.setrlimit(resource.RLIMIT_CPU, (189, 190))
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, FINAL_WALL - (time.monotonic() - START)))
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["NUMEXPR_NUM_THREADS"] = "1"
    os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source_root))
    check()
    torch = importlib.import_module("torch")
    need(torch.__version__ == spec["runtime"]["torch_version"] == "2.14.1+cpu", "original actual CPU Torch")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    need(torch.get_num_threads() == torch.get_num_interop_threads() == 1, "one Torch compute thread")
    RUNTIME.update(torch_version=torch.__version__, threads=1, interop_threads=1,
                   deterministic_algorithms=torch.are_deterministic_algorithms_enabled())
    modules = {"torch": torch}
    ordered = ("neural_media_codecs", "neural_media_model", "neural_media_tree", "recursive_ndu_adjoint",
               "neural_ndu_bridge", "worker_helpers", "empirical_entropic_interval",
               "actual_ndu_assessment", "shared_ndu_step")
    for name in ordered:
        check()
        need(name not in sys.modules or Path(sys.modules[name].__file__).resolve() == source_root / (name + ".py"),
             "no unpinned project module")
        module = importlib.import_module(name)
        need(Path(module.__file__).resolve() == source_root / (name + ".py"), "actual loaded source location")
        modules[name] = module
    WRITER.json("ADMISSION.json", {"schema": SCHEMA, "input_sha256": input_sha,
                "input_bytes": len(input_raw), "runtime": RUNTIME, "input_pins": READS,
                "menu": spec["menu"], "budget": spec["budget"],
                "cloud_priority_status": spec["cloud_priority_status"],
                "no_previous_unknown_job_replayed": True})
    return modules


def run(spec, modules):
    assessment, media, step = (modules[name] for name in
                               ("actual_ndu_assessment", "neural_media_model", "shared_ndu_step"))
    torch = modules["torch"]
    initial_rng = bytes(torch.get_rng_state().tolist())
    checkpoint_raw, bundle_raw = read_pin(spec["checkpoint"]), read_pin(spec["original_bundle"])
    layout, floors, originals = original_bundle(bundle_raw, assessment)
    model = step.trainable_checkpoint(checkpoint_raw, layout)
    WRITER.write("checkpoints/baseline.f32le", checkpoint_raw)
    WRITER.json("checkpoints/baseline.layout.json", layout)
    WRITER.json("ORIGINAL_TRAIN_FLOORS.json", {"mapping_sha256": "f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5",
                "context_ids": list(TRAIN_IDS), "floors": [[assessment.pair(v) for v in row] for row in floors],
                "threshold_changes": False})
    train, train_inputs = load_packets("train", spec, modules)
    historical = []
    baseline_train, references, baseline_train_archives = actual_cohort(
        "baseline", "train", model, train, modules, EXPECTED_BASELINE, original=originals,
        compact=True, historical=historical)
    WRITER.json("HISTORICAL_BASELINE.json", {"comparisons": historical,
                "all_historical_fields_reproduced": all(r["exact"] for r in historical),
                "new_pair_uses_same_live_baseline_even_if_historical_rounding_drifts": True,
                "historical_fixed_catalog_bound_not_transferred": True})
    train_baseline_result = assess_and_save("baseline", "train", baseline_train, modules, floors)
    PROGRESS["stage"] = "matched_shared_theta_proposals"
    pair_result = step.propose_fixed_pair(model, train, references, check=check, progress=PROPOSAL_PROGRESS)
    need(COUNTS["bank_splits_loaded"] == 1, "no evaluation load during proposal")
    candidates, saved_pair = pair_result["candidates"], {}
    for arm in ARMS:
        item = candidates[arm]
        stem = "mean" if arm == "mean" else "ndu"
        checkpoint_pin = WRITER.write(f"checkpoints/{stem}.f32le", item["checkpoint_bytes"])
        layout_pin = WRITER.json(f"checkpoints/{stem}.layout.json", item["checkpoint_layout"])
        gradient_pin = WRITER.write(f"gradients/{stem}.f64le", item["gradient_f64le"])
        gradient_layout_pin = WRITER.json(f"gradients/{stem}.layout.json", item["record"]["gradient_layout"])
        saved_pair[arm] = {"checkpoint": checkpoint_pin, "layout": layout_pin, "gradient": gradient_pin,
                           "gradient_layout": gradient_layout_pin, "proposal": item["record"]}
    trace = {key: value for key, value in pair_result.items() if key != "candidates"}
    WRITER.json("PROPOSAL_TRACE.json", trace)
    pair_pin = WRITER.json("PAIR_FROZEN.json", {
        "schema": "complete-paired-checkpoints-before-heldout.v1", "baseline_sha256": EXPECTED_BASELINE,
        "candidates": saved_pair, "train_context_ids": list(TRAIN_IDS), "heldout_loaded": False,
        "bank_splits_loaded": COUNTS["bank_splits_loaded"], "same_budget_and_initial_theta": True,
        "parameters_trainable": 827123, "policy_parameters_unfrozen": 115,
        "proxy": "frozen-baseline-actual-feedback/public-partition, continuous floor-mixture, soft terminal quality",
        "codec_rounding_or_actual_partition_derivative_claimed": False})
    PROGRESS["pair_frozen"] = pair_pin
    del references, pair_result, baseline_train
    gc.collect()
    train_results, hot_archives = {}, {"baseline": {"train": baseline_train_archives}}
    for arm in ARMS:
        item = candidates[arm]
        label = "mean" if arm == "mean" else "ndu"
        cohort, _, archives = actual_cohort(label, "train", item["model"], train, modules,
                                            item["record"]["checkpoint_sha256"])
        train_results[arm] = assess_and_save(label, "train", cohort, modules, floors)
        hot_archives[arm] = {"train": archives}
        del cohort
    decision = training_decision(train_baseline_result, train_results, assessment)
    decision["pair_frozen"] = pair_pin
    decision_pin = WRITER.json("TRAIN_DECISION_FROZEN.json", decision)
    PROGRESS["training_decision_frozen"] = True
    PROGRESS["training_decision_pin"] = decision_pin
    need(COUNTS["bank_splits_loaded"] == 1, "training selection frozen before first heldout load")
    evaluation, eval_inputs = load_packets("eval", spec, modules)
    baseline_eval, _, baseline_eval_archives = actual_cohort(
        "baseline", "eval", model, evaluation, modules, EXPECTED_BASELINE)
    eval_baseline_result = assess_and_save("baseline", "eval", baseline_eval, modules, None)
    hot_archives["baseline"]["eval"] = baseline_eval_archives
    del baseline_eval
    eval_results, eval_comparisons = {}, {}
    for arm in ARMS:
        item = candidates[arm]
        label = "mean" if arm == "mean" else "ndu"
        cohort, _, archives = actual_cohort(label, "eval", item["model"], evaluation, modules,
                                            item["record"]["checkpoint_sha256"])
        eval_results[arm] = assess_and_save(label, "eval", cohort, modules, None)
        eval_comparisons[arm] = assessment.comparison(eval_baseline_result, eval_results[arm])
        hot_archives[arm]["eval"] = archives
        del cohort
    cold_records = []
    for arm in ARMS:
        label = "mean" if arm == "mean" else "ndu"
        stored = saved_pair[arm]
        raw = read_regular(WRITER.root / stored["checkpoint"]["name"], stored["checkpoint"]["bytes"])
        loaded_layout = parse(read_regular(WRITER.root / stored["layout"]["name"], stored["layout"]["bytes"]))
        need(sha(raw) == stored["checkpoint"]["sha256"]
             and sha(canonical(loaded_layout)) == stored["layout"]["sha256"], "frozen full checkpoint readback")
        cold = media.from_checkpoint(raw, loaded_layout)
        need(cold.checkpoint() == (raw, loaded_layout), "whole cold parameter roundtrip")
        for split, packets in (("train", train), ("eval", evaluation)):
            _, _, archives = actual_cohort("cold_" + label, split, cold, packets, modules, sha(raw))
            for context, (hot, fresh) in enumerate(zip(hot_archives[arm][split], archives)):
                check()
                hot_bytes = read_regular(WRITER.root / hot["name"], hot["bytes"])
                cold_bytes = read_regular(WRITER.root / fresh["name"], fresh["bytes"])
                need(sha(hot_bytes) == hot["sha256"] and sha(cold_bytes) == fresh["sha256"]
                     and len(hot_bytes) == hot["bytes"] and len(cold_bytes) == fresh["bytes"],
                     "complete saved hot/cold archive pins before byte comparison")
                same = hot_bytes == cold_bytes
                cold_records.append({"arm": arm, "split": split, "context": context,
                                     "hot": hot, "cold": fresh, "complete_archive_bytes_equal": same,
                                     "no_new_inverse_needed_when_full_inputs_equal": same})
                need(same, "actual cold graph/media/policy/call bytes must equal frozen hot checkpoint output")
                COUNTS["cold_context_exact_matches"] += 1
        del cold
        gc.collect()
    need(COUNTS["actual_trees_entered"] == COUNTS["actual_trees_returned"] == 80
         and COUNTS["cohort_assessments"] == COUNTS["legacy_enclosures"] == 6
         and COUNTS["cold_context_exact_matches"] == 32 and COUNTS["bank_codec_decodes"] == 128
         and COUNTS["snapshot_count"] == 80 and COUNTS["reconstructed_node_laws"] == 720
         and COUNTS["exact_quality_rows"] == 576,
         "whole fixed menu completed, no hidden omitted evaluation")
    for name, expected in {"initial": 80, "advance": 640, "policy": 720, "head": 6080}.items():
        need(COUNTS["model_" + name + "_entered"] == COUNTS["model_" + name + "_returned"] == expected,
             "complete actual model operation count")
    for name in ("emit", "decode", "feedback", "quality"):
        need(COUNTS["codec_" + name + "_entered"] == COUNTS["codec_" + name + "_returned"] == 6080,
             "complete actual codec operation count")
    need(bytes(torch.get_rng_state().tolist()) == initial_rng, "no Torch CPU random draw")
    modules["worker_helpers"].unchanged(Path(spec["bank_root"]), {**train_inputs, **eval_inputs})
    need(sha(read_regular(spec["bank_manifest"]["path"], spec["bank_manifest"]["bytes"])) == BANK_SHA,
         "full bank manifest postimage")
    for path, pin in list(READS.items()):
        read_pin({"path": path, **pin})
    need(model.checkpoint() == (checkpoint_raw, layout), "baseline parameters unchanged through all inference")
    for arm in ARMS:
        need(candidates[arm]["model"].checkpoint() ==
             (candidates[arm]["checkpoint_bytes"], candidates[arm]["checkpoint_layout"]),
             "complete hot candidate parameters unchanged after checkpoint freeze")
    WRITER.json("INPUT_POSTIMAGES.json", {"fixed_files": dict(READS), "bank_root": spec["bank_root"],
                "bank_files": {**train_inputs, **eval_inputs}, "bank_file_count": len(train_inputs) + len(eval_inputs),
                "all_readback_equal": True, "full_parameter_models_unchanged_after_freeze": True})
    WRITER.json("COLD_RELOAD.json", {"contexts": cold_records, "complete_matches": 32,
                "actual_full_parameter_reloads": 2, "inherited_hot_exact_assessments": True,
                "no_saved_state_only_substitution": True})
    fixed_selected = decision["selected"]
    candidate_holdout = {}
    for arm in ARMS:
        comparison = eval_comparisons[arm]
        primary = comparison["laws"]["continuous_q"]["profiles"]["implicit_cubic_q8over9"]
        candidate_holdout[arm] = {
            "complete": comparison["complete_candidate"], "domain_valid": comparison["domain_valid_candidate"],
            "all_three_laws_per_context_modality_nonregression": all(
                comparison["laws"][law]["all32_nonregression"] for law in assessment.LAW_NAMES),
            "primary_strict_unquantized_improvement": primary.get("strict_unquantized_improvement", False),
            "old_legacy_CE_gate": comparison["legacy_entropic"]["original_CE_gate_passed"],
            "historical_uniform_content_B_gate": comparison["historical_uniform_content_B_passed"]}
    holdout_pass = fixed_selected is not None and all(candidate_holdout[fixed_selected][key] for key in (
        "complete", "domain_valid", "all_three_laws_per_context_modality_nonregression",
        "primary_strict_unquantized_improvement"))
    heldout = {"schema": "frozen-pair-heldout-check-only.v1", "training_decision_frozen": decision_pin,
               "selected_before_heldout": fixed_selected, "selected_after_heldout": fixed_selected,
               "candidate_gates": candidate_holdout, "comparisons_to_same_live_baseline": eval_comparisons,
               "NDU_minus_mean": assessment.comparison(eval_results[ARMS[0]], eval_results[ARMS[1]]),
               "selected_heldout_gate_passed": holdout_pass, "heldout_used_for_step_or_selection": False,
               "old_CE_and_uniform_content_B_retained_as_distinct_gates": True,
               "deployment_accepted": False, "fixed_catalog_global_bound_transferred": False}
    WRITER.json("HELDOUT_REPORT.json", heldout)
    return {"status": "COMPLETE_FIXED_FULL_THETA_RECURSIVE_NDU_PAIR",
            "fixed_menu_completed": True, "pair_frozen": pair_pin, "training_decision_frozen": decision_pin,
            "training_selected": fixed_selected, "selected_heldout_gate_passed": holdout_pass,
            "checkpoint_pins": saved_pair, "source_objective_is_soft_proxy": True,
            "actual_encoder_training_or_forward": False, "all_16_adapter_flow_heads_policy_blocks_included_in_update": True,
            "actual_cpu_rng_state_unchanged_sha256": sha(initial_rng), "actual_sampling_calls": 0,
            "global_neural_optimality_claimed": False, "population_generalization_claimed": False,
            "deployment_accepted": False}


def main():
    global WRITER
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    need(args.input == TASK + "/INPUT.json" and len(args.input_sha256) == 64, "fixed explicit input contract")
    input_raw = read_regular(args.input, 65536)
    need(sha(input_raw) == args.input_sha256, "ROOT-fixed complete input hash")
    spec = parse(input_raw)
    READS[args.input] = {"bytes": len(input_raw), "sha256": sha(input_raw)}
    WRITER = Writer(Path(TASK) / "actual_one")
    result, code = {}, 1
    try:
        modules = admit(spec, input_raw, args.input_sha256)
        result = run(spec, modules)
        code = 0
    except Exception as error:
        result = {"status": "INCOMPLETE_FIXED_MENU", "fixed_menu_completed": False,
                  "exception_type": type(error).__name__, "exception": str(error),
                  "resource_failure": isinstance(error, Limited), "deployment_accepted": False,
                  "traceback": traceback.format_exc(limit=12),
                  "no_retry_or_omitted_case_success": True}
    publication = False
    try:
        WRITER.json("PROGRESS_FINAL.json", {"progress": PROGRESS, "proposal_progress": PROPOSAL_PROGRESS,
                    "counters": COUNTS}, final=True)
        RUNTIME["actual"] = {"wall_seconds": time.monotonic() - START,
            "cpu_seconds": time.process_time() - CPU_START,
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "scope": "single scientific process through work/prefix handling; before final RESULT/manifest serialization"}
        WRITER.json("RUNTIME.json", RUNTIME, final=True)
        result.update(schema=SCHEMA, input_sha256=args.input_sha256, counters=dict(COUNTS),
                      proposal_completed=PROPOSAL_PROGRESS.get("stage") == "pair_complete_pending_actual_acceptance",
                      publication_complete=True)
        WRITER.json("RESULT.json", result, final=True)
        manifest = {"schema": "complete-normal-or-failure-prefix.v1", "files": list(WRITER.entries),
                    "payload_bytes": WRITER.bytes, "scientific_status": result["status"],
                    "fixed_menu_completed": result["fixed_menu_completed"], "publication_complete": True,
                    "all_files_created_exclusively": True}
        WRITER.json("ARTIFACT_MANIFEST.json", manifest, final=True)
        publication = True
    except Exception as error:
        print(canonical({"status": "UNKNOWN_PUBLICATION_PREFIX", "scientific_status": result.get("status"),
                         "publication_complete": False, "reason": type(error).__name__ + ": " + str(error),
                         "known_files": WRITER.entries}).decode("ascii"), end="", flush=True)
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    print(canonical({"status": result["status"], "exit_code": code, "publication_complete": publication,
                     "files": len(WRITER.entries), "bytes": WRITER.bytes}).decode("ascii"), end="", flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
