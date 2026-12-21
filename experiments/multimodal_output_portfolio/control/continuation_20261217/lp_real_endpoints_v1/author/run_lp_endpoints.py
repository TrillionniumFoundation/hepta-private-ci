"""One ROOT-owned LP-coefficient composition and three real training endpoints.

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
from fractions import Fraction as F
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
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-lp-endpoints-v1"
SCHEMA = "neural-media-full-theta-phase1-LP-endpoints.v1"
WORK_CPU, WORK_WALL, FINAL_CPU, FINAL_WALL = 180, 240, 189, 250
FILE_CAP, TOTAL_CAP, RESERVE = 8 << 20, 256 << 20, 8 << 20
EXPECTED_BASELINE = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
BANK_SHA = "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c"
BUNDLE_SHA = "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"
TRAIN_IDS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
LAMBDAS = (("lambda_1", 1.0), ("lambda_1_2", 0.5), ("lambda_1_4", 0.25))
READS, PROGRESS, COUNTS = {}, {"stage": "admission"}, {"checks": 0, "actual_trees_entered": 0,
    "actual_trees_returned": 0, "cohort_assessments": 0, "local_evaluations": 0,
    "inverse_calls": 0, "inverse_comparisons": 0, "legacy_enclosures": 0,
    "bank_splits_loaded": 0, "bank_codec_decodes": 0, "cold_context_exact_matches": 0}
WRITER, RUNTIME, PROPOSAL_PROGRESS = None, {}, {}


class Limited(RuntimeError):
    pass


class ObservationSpan:
    """Read-only phase boundaries; never suppresses a scientific exception."""
    def __init__(self, owner, phase, label):
        self.owner, self.phase, self.label, self.token = owner, phase, label, None

    def __enter__(self):
        self.token = self.owner.begin(self.phase, self.label)
        return None

    def __exit__(self, exception_type, exception, traceback_object):
        try:
            self.owner.end(self.token, exception_type)
        except BaseException as recording_error:
            if exception_type is None:
                raise
            # Preserve the original scientific error if its closing observation fails.
            self.owner.recording_failed = True
            try:
                self.owner.note_recording_error(type(recording_error).__name__)
            except BaseException:
                pass  # The original scientific exception must still propagate.
        return False


class PhaseObservations:
    """Bounded raw process observations. No elapsed value controls science."""
    EXPECTED = {
        "admission": 1,
        "data_load": 1,
        "native_admission": 1,
        "proposal": 1,
        "lp_admission": 1,
        "model_check": 1,
        "direction_composition": 1,
        "native_read": 48,
        "endpoint_freeze": 1,
        "endpoint": 3,
        "postimage": 1
    }
    EVENT_CAP = 160

    def __init__(self):
        self.events, self.stack, self.recording_errors = [], [], []
        self.recording_failed = False
        self.entered = {name: 0 for name in self.EXPECTED}
        self.closed = {name: 0 for name in self.EXPECTED}
        self.normal = {name: 0 for name in self.EXPECTED}
        self.next_id = 0
        self.origin = self.snapshot()

    @staticmethod
    def snapshot():
        usage = resource.getrusage(resource.RUSAGE_SELF)
        return {
            "process_cpu_seconds": time.process_time(),
            "monotonic_seconds": time.monotonic(),
            "ru_utime_seconds": usage.ru_utime, "ru_stime_seconds": usage.ru_stime,
            "ru_minflt": usage.ru_minflt, "ru_majflt": usage.ru_majflt,
            "ru_inblock": usage.ru_inblock, "ru_oublock": usage.ru_oublock,
            "ru_nvcsw": usage.ru_nvcsw, "ru_nivcsw": usage.ru_nivcsw,
            "ru_maxrss_KiB": usage.ru_maxrss,
        }

    def phase(self, name, label):
        if name not in self.EXPECTED or type(label) is not str or not 1 <= len(label) <= 128:
            raise ValueError("fixed bounded observation phase and label")
        return ObservationSpan(self, name, label)

    def begin(self, name, label):
        if (self.entered[name] >= self.EXPECTED[name] or len(self.events) >= self.EVENT_CAP
                or len(self.stack) >= 8):
            raise ValueError("fixed observation event/count/depth cap")
        token = {"id": self.next_id, "phase": name, "label": label,
                 "parent_id": self.stack[-1]["id"] if self.stack else None}
        event = dict(token, edge="begin", raw=self.snapshot())
        self.events.append(event)
        self.stack.append(token)
        self.next_id += 1
        self.entered[name] += 1
        return token

    def end(self, token, exception_type):
        if not self.stack or self.stack[-1] != token or len(self.events) >= self.EVENT_CAP:
            raise ValueError("observation nesting or event cap")
        kind = None if exception_type is None else exception_type.__name__[:80]
        event = dict(token, edge="end", outcome="normal" if kind is None else "exception",
                     exception_type=kind, raw=self.snapshot())
        self.events.append(event)
        self.stack.pop()
        self.closed[token["phase"]] += 1
        self.normal[token["phase"]] += int(kind is None)

    def note_recording_error(self, kind):
        if len(self.recording_errors) < 8:
            self.recording_errors.append(kind[:80])

    def require_complete(self):
        if (self.entered != self.EXPECTED or self.closed != self.EXPECTED
                or self.normal != self.EXPECTED or self.stack or self.recording_errors or self.recording_failed
                or len(self.events) != 120):
            raise ValueError("complete fixed observation menu required for normal publication")

    def report(self):
        return {
            "schema": "LP-coefficient-endpoints-raw-phase-observations.v1",
            "raw_origin": self.origin, "raw_publication_snapshot": self.snapshot(),
            "expected_phase_entries": dict(self.EXPECTED), "event_capacity": self.EVENT_CAP,
            "expected_complete_boundary_events": 120,
            "entered": dict(self.entered), "closed": dict(self.closed), "normal": dict(self.normal),
            "open_phases": list(self.stack), "recording_errors": list(self.recording_errors),
            "recording_failed": self.recording_failed,
            "events": list(self.events), "events_are_raw_cumulative_observations": True,
            "clock_and_rusage_values_used_for_candidate_or_control_selection": False,
            "no_old_phase_timings_reconstructed": True,
            "resource_scope": "RUSAGE_SELF; ru_maxrss units KiB on the admitted Linux host",
        }


OBSERVATIONS = PhaseObservations()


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
        limit = {"model_initial": 24, "model_advance": 192, "model_policy": 216,
                 "model_head": 1824, "codec_emit": 1824, "codec_decode": 1824,
                 "codec_feedback": 1824, "codec_quality": 1824}[key]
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


def actual_cohort(label, split, model, packets, modules, checkpoint_sha, original=None, compact=False, historical=None):
    tree_module, assessment, step = modules["neural_media_tree"], modules["actual_ndu_assessment"], modules["shared_ndu_step"]
    need(split == "train" and original is None and not compact, "this task has train endpoints only")
    shared_public, cohort, references, archives = {}, [], [], []
    for c, packet in enumerate(packets):
        check()
        PROGRESS.update(stage="actual_tree", label=label, split=split, context=c, video_id=packet["video_id"])
        capture = Capture(model, modules["neural_media_model"], modules["neural_media_codecs"])
        COUNTS["actual_trees_entered"] += 1
        need(COUNTS["actual_trees_entered"] <= 24, "fixed 24 actual training-tree cap")
        try:
            with capture:
                actual = tree_module.build_tree_text_memory(capture, packet["embedding"], packet["mask"], shared_public)
                tree_module.evaluate_tree(actual, packet["targets"])
            COUNTS["actual_trees_returned"] += 1
            archive, record = archive_tree(actual, capture, tree_module, packet, checkpoint_sha)
            need(len(archive) <= 2 << 20, "complete tree ZIP publication subcap")
            path = f"trees/{label}/{split}/{c:02d}.zip"
            archives.append(WRITER.write(path, archive))
            reduced = assessment.snapshot(actual, packet["video_id"], check, COUNTS)
            target_text = bytes(packet["targets"][0][1])
            text_rows = []
            for payload_index, payload in enumerate(actual["payloads"]):
                if payload["mode"] == 0:
                    text_rows.append({"payload": payload_index, "bytes": len(payload["raw"]),
                        "sha256": sha(payload["raw"]), "target_sha256": sha(target_text),
                        "exact_target_bytes_equal": payload["raw"] == target_text,
                        "exact_quality_one": payload["quality"] == 1,
                        "decoded_valid": payload["decoded"][0]})
            need(len(text_rows) == 19, "complete actual text payload equality menu")
            reduced["text_payload_checks"] = text_rows
            cohort.append(reduced)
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


MENU = {
    "train_contexts": 8,
    "eval_contexts": 0,
    "parameter_words": 827123,
    "policy_words": 115,
    "restoration_rounds": 1,
    "gradient_dtype": "native_f32le",
    "coefficient_columns": 48,
    "endpoint_labels": ["lambda_1", "lambda_1_2", "lambda_1_4"],
    "endpoint_lambda": ["1", "1/2", "1/4"],
    "actual_trees": 24,
    "soft_graphs": 0,
    "proxy_head_calls": 0,
    "actual_head_calls": 1824,
    "exact_endpoint_cohorts": 3,
    "quality_rows": 288,
    "original_quality_rows_per_law": 32,
    "law_names": ["continuous_q", "fine64_q", "legacy_hamilton16"],
    "profile_names": ["mean", "recursive_mean_variance", "implicit_cubic_q8over9"],
    "cold_reconstructions": 0,
    "objective_arms_started": 0,
    "foundation_encoder_forwards": 0,
    "RNG_draws": 0,
    "automatic_additional_rounds": 0,
    "reused_quality_VJP_rows": 48,
    "new_quality_VJP_rows": 0,
    "new_Gram_contractions": 0,
    "new_exact_native_norms": 0,
    "new_norm_functional_fixtures": 0,
    "new_solver_calls": 0,
    "reused_original_basis_scales": 48,
    "native_complete_validation_passes": 1,
    "native_complete_hash_passes": 2,
    "reported_baseline_difference_rows_per_law": 32,
    "protected_parameter_words": 291920,
    "free_parameter_words": 535203,
    "text_frozen_blocks": 4,
    "extra_hard_nonregression_rows": 0,
    "exact_saved_model_primal_multiply_terms": 4608,
    "previous_independent_reference_coordinates": 96,
    "previous_model_or_codec_replays": 0,
    "LP_artifact_files": 8
}


def load_training_packets(spec, modules):
    codec, helper, torch = modules["neural_media_codecs"], modules["worker_helpers"], modules["torch"]
    original_decode = codec.decode
    before = COUNTS.get("bank_codec_decodes_returned", 0)
    def observed(mode, raw):
        check()
        COUNTS["bank_codec_decodes_entered"] = COUNTS.get("bank_codec_decodes_entered", 0) + 1
        result = original_decode(mode, raw)
        COUNTS["bank_codec_decodes_returned"] = COUNTS.get("bank_codec_decodes_returned", 0) + 1
        return result
    codec.decode = observed
    try:
        packets, identities, summary = helper.load_bank(Path(spec["bank_root"]), BANK_SHA, codec, torch, "train")
    finally:
        codec.decode = original_decode
    need(tuple(p["video_id"] for p in packets) == TRAIN_IDS
         and COUNTS["bank_codec_decodes_returned"] - before == 64, "original eight train packets only")
    COUNTS["bank_splits_loaded"] += 1
    COUNTS["bank_codec_decodes"] += 64
    WRITER.json("BANK_TRAIN.json", {"summary": summary, "identities": identities,
                "ids": list(TRAIN_IDS), "actual_encoder_forwards": 0, "eval_loaded": False})
    return packets, identities


def assess_endpoint(label, cohort, modules, floors):
    PROGRESS.update(stage="actual_three_law_assessment", label=label, split="train")
    result = modules["actual_ndu_assessment"].assess(
        cohort, modules["empirical_entropic_interval"], check, COUNTS, floors)
    raw = canonical(result)
    need(len(raw) <= 2 << 20, "complete assessment publication subcap")
    WRITER.write("assessments/" + label + "-train.json", raw)
    return result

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


def load_anchors(spec, packets, baseline, modules):
    """Read old complete training artifacts; do not regenerate the baseline."""
    tree_module, step, media = (modules[k] for k in ("neural_media_tree", "shared_ndu_step", "neural_media_model"))
    need(tuple(baseline["video_ids"]) == TRAIN_IDS and not baseline["domain_failures"]
         and not baseline["incomplete_paths"], "received original train baseline domain and identities")
    need(len(spec["baseline_trees"]) == 8, "eight independently pinned old baseline archives")
    anchors, audits, text_checks = [], [], 0
    for c, (pin, packet) in enumerate(zip(spec["baseline_trees"], packets)):
        check()
        raw = read_pin(pin)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            need(len(entries) == 78 and len({e.filename for e in entries}) == 78
                 and sum(e.file_size for e in entries) <= 2 << 20,
                 "complete bounded TREE/CALLS/76-media old archive")
            record = parse(archive.read("TREE.json"))
            calls = parse(archive.read("CALLS.json"))
            need(record["video_id"] == TRAIN_IDS[c] == packet["video_id"]
                 and record["checkpoint_sha256"] == EXPECTED_BASELINE
                 and record["targets_sha256"] == packet["target_sha256"]
                 and record["inputs_sha256"] == packet["input_sha256"]
                 and record["decoder_route"] == "text-initial-memory-v1",
                 "original actual tree/checkpoint/input/target binding")
            need(len(record["policy_nodes"]) == 9 and len(record["payloads"]) == 76
                 and len(record["payload_storage"]) == 76 and len(record["leaves"]) == 73
                 and len(record["first_branches"]) == 8, "old complete physical tree")
            expected_calls = {"model_initial": 1, "model_advance": 8, "model_policy": 9, "model_head": 76,
                              "codec_emit": 76, "codec_decode": 76, "codec_feedback": 76, "codec_quality": 76}
            need(calls["counts"] == {key + suffix: count for key, count in expected_calls.items()
                                    for suffix in ("_entered", "_returned")},
                 "old complete call observations, not a model re-execution")
            payloads = []
            for i, (item, storage) in enumerate(zip(record["payloads"], record["payload_storage"])):
                mode = ("text", "image", "audio", "video").index(item["mode"])
                name = f"media/{i:03d}.{('txt', 'png', 'wav', 'avi')[mode]}"
                need(storage["name"] == name, "canonical original media member")
                content = archive.read(name)
                need(len(content) == storage["bytes"] == item["bytes"]
                     and sha(content) == storage["sha256"] == item["sha256"],
                     "complete original public-output byte identity")
                feedback_raw = bytes.fromhex(item["feedback_f64_hex"])
                need(len(feedback_raw) == 128, "original sixteen-coordinate feedback")
                feedback = struct.unpack("<16d", feedback_raw)
                need(all(math.isfinite(v) for v in feedback) and item["decoded_valid"] is True,
                     "finite original valid feedback")
                quality = modules["actual_ndu_assessment"].fraction(item["quality"])
                if mode == 0:
                    need(content == bytes(packet["targets"][0][1]) and quality == 1,
                         "every original text emission exactly equals target bytes")
                    text_checks += 1
                payloads.append({"mode": mode, "raw": content, "feedback": list(feedback),
                                 "head_sha256": item["head_f32_sha256"]})
            need(set(archive.namelist()) == {"TREE.json", "CALLS.json"} | {
                row["name"] for row in record["payload_storage"]}, "no hidden old archive members")
        nodes = [dict(row) for row in record["policy_nodes"]]
        root_key = (bytes.fromhex(nodes[0]["state_f32_hex"]), media.tensor_words(packet["mask"]))
        need(tree_module.public_digest(root_key) == record["initial_public_sha256"]
             == nodes[0]["public_history_sha256"], "original root public bytes")
        leaves = [{"payload_ids": list(row["payload_ids"]),
                   "structural_complete": row["structural_complete"]} for row in record["leaves"]]
        counts = [row["count"] for row in record["leaves"]]
        need(all(type(n) is int and n > 0 for n in counts) and sum(counts) == 1024,
             "original full positive Hamilton leaf support")
        saved_mass = baseline["laws"]["legacy_hamilton16"]["leaf_probabilities"][c]
        need(len(saved_mass) == 73 and all(
            modules["actual_ndu_assessment"].fraction(v) == F(n, 1024)
            for v, n in zip(saved_mass, counts)), "old tree count to exact baseline assessment")
        branches = []
        for n, branch in enumerate(record["first_branches"]):
            action, stop = n // 2, 1 + 9 * n
            first_payload = leaves[stop]["payload_ids"][action]
            key = root_key + (action, payloads[first_payload]["raw"])
            need(tree_module.public_digest(key) == branch["public_key"]
                 == nodes[n + 1]["public_history_sha256"], "all old literal public branch keys")
            branches.append({**branch, "public_key": key})
        reference = {
            "decoder_route": record["decoder_route"],
            "requested_modalities": tuple(record["requested_modalities"]),
            "root_legal_actions": tuple(record["root_legal_actions"]),
            "root_key": root_key, "nodes": nodes, "payloads": payloads, "leaves": leaves,
            "branches": branches, "legacy_leaf_counts": counts, "all_text_quality_one": True,
        }
        groups, _ = step.public_skeleton(reference)
        anchors.append(reference)
        audits.append({"context": c, "video_id": packet["video_id"], "archive": pin,
                       "original_public_groups": [list(group) for group in groups],
                       "legacy_leaf_counts": counts, "all19_text_emissions_match_target": True,
                       "model_or_codec_reexecution": False})
    need(text_checks == 152, "all eight times nineteen original text emissions")
    WRITER.json("ANCHOR_ADMISSION.json", {
        "contexts": audits, "exact_text_byte_checks": text_checks,
        "baseline_kappa_feasible_under_all_laws": False,
        "prior_root_normal_reception": spec["anchor_provenance"],
        "prior_receipt_not_reexecuted_here": True,
    })
    return anchors

def structural_report(cohort, anchors, modules):
    """Preserve actor cells/public membership even if recursive NDU is unavailable."""
    def global_members(trees, is_anchor):
        roots, children = {}, {}
        for c, tree in enumerate(trees):
            roots.setdefault(tree["root_key"], []).append(c)
            for branch in tree["branches"]:
                key = branch["public_key"] if is_anchor else branch["key"]
                members = range(branch["stop_leaf"], branch["stop_leaf"] + 9) if is_anchor else branch["leaves"]
                children.setdefault(key, []).extend([[c, i] for i in members])
        return sorted(roots.values()), sorted(children.values())
    old_roots, old_children = global_members(anchors, True)
    new_roots, new_children = global_members(cohort, False)
    need(old_roots == [[c] for c in range(8)], "original distinct-root anchor classes")
    same_global = old_roots == new_roots and old_children == new_children
    result, same_cells, same_partitions = [], True, same_global
    for c, (tree, anchor) in enumerate(zip(cohort, anchors)):
        current_nodes = [tree["root_node"]] + [b["node"] for b in tree["branches"]]
        need(len(current_nodes) == len(anchor["nodes"]) == 9, "complete actual actor comparison")
        changed = []
        for index, (old, new) in enumerate(zip(anchor["nodes"], current_nodes)):
            if old["integer_counts"] != new["integer_counts"]:
                changed.append({"node": index, "before": old["integer_counts"], "after": new["integer_counts"]})
        grouped = {}
        for branch in tree["branches"]:
            grouped.setdefault(branch["key"], []).extend(branch["leaves"])
        current_members = [list(v) for v in grouped.values()]
        old_members = [list(v) for v in modules["shared_ndu_step"].public_skeleton(anchor)[0]]
        # Canonicalize only the partition comparison, never the policy/leaf law.
        current_members.sort(key=lambda row: row[0])
        old_members.sort(key=lambda row: row[0])
        partition_equal = current_members == old_members
        same_cells = same_cells and not changed
        same_partitions = same_partitions and partition_equal
        text_rows = [i for i, leaf in enumerate(tree["leaves"]) if leaf["quality"][0] != 1]
        result.append({
            "context": c, "video_id": tree["video_id"],
            "all9_actual_Hamilton16_counts": [n["integer_counts"] for n in current_nodes],
            "all9_actual_fine64": [n["fine64"] for n in tree["node_law_audit"]],
            "changed_Hamilton16_nodes": changed, "legacy_cell_unchanged": not changed,
            "before_public_groups": old_members, "after_public_groups": current_members,
            "partition_membership_unchanged": partition_equal,
            "actual_public_key_digests": [modules["neural_media_tree"].public_digest(k) for k in grouped],
            "public_key_identity_not_required_to_equal_old_state": True,
            "text_quality_not_one_leaves": text_rows,
            "all73_actual_text_qualities_one": not text_rows,
            "actual19_text_payload_checks": tree["text_payload_checks"],
            "all19_actual_text_bytes_equal": all(v["exact_target_bytes_equal"] for v in tree["text_payload_checks"]),
            "all_five_actions": all(tuple(n["legal_actions"]) == tuple(range(5)) for n in current_nodes),
            "domain_failures": tree["domain_failures"], "incomplete_paths": tree["incomplete_paths"],
        })
    return {"contexts": result, "legacy_cell_unchanged": same_cells,
            "before_root_context_classes": old_roots, "after_root_context_classes": new_roots,
            "root_public_alias_membership_unchanged": old_roots == new_roots,
            "before_global_child_members": old_children, "after_global_child_members": new_children,
            "whole_cohort_public_partition_unchanged": same_global,
            "public_partition_membership_unchanged": same_partitions,
            "algorithm_cell_status": "UNCHANGED" if same_cells else "CELL_EXIT",
            "algorithm_partition_status": "UNCHANGED" if same_partitions else "PARTITION_CHANGED",
            "algorithm_fixed_cell_accept": same_cells and same_partitions,
            "fixed_fine64_cell_assumed": False,
            "scientific_gates_independent_of_cell_status": True,
            "complete_actual_rows_saved_before_profile_availability_is_considered": True}


def quality_status(result, baseline, floors, modules):
    assessment = modules["actual_ndu_assessment"]
    rows, deficits = [], []
    supported = True
    for law in MENU["law_names"]:
        before, after = baseline["laws"][law], result["laws"][law]
        available = before["available"] and after["available"]
        supported = supported and available
        if not available:
            rows.extend({"law": law, "context": c, "modality": m, "available": False}
                        for c in range(8) for m in range(4))
            continue
        need(len(before["quality"]) == len(after["quality"]) == 32, "all original 32 coordinates per law")
        for old, new in zip(before["quality"], after["quality"]):
            c, m = old["context"], old["modality"]
            need((c, m) == (new["context"], new["modality"]), "same quality coordinate")
            q0, q = assessment.fraction(old["expected"]), assessment.fraction(new["expected"])
            kappa, target = floors[c][m], floors[c][m]
            need(assessment.fraction(old["floor"]) == assessment.fraction(new["floor"]) == kappa,
                 "original exact kappa, no baseline rebasing")
            deficit = max(F(0), target - q)
            deficits.append(deficit)
            rows.append({"law": law, "context": c, "modality": m, "available": True,
                         "q0": assessment.pair(q0), "quality": assessment.pair(q),
                         "kappa": assessment.pair(kappa), "target": assessment.pair(target),
                         "kappa_margin": assessment.pair(q - kappa),
                         "baseline_nonregression_margin": assessment.pair(q - q0),
                         "target_margin": assessment.pair(q - target),
                         "deficit": assessment.pair(deficit),
                         "original_kappa_pass": q >= kappa, "baseline_nonregression_pass": q >= q0})
    need(len(rows) == 96, "all 96 rows retained even when a law is unavailable")
    available = supported and len(deficits) == 96
    return {"rows": rows, "all_laws_available": available,
            "max_deficit": assessment.pair(max(deficits)) if available else None,
            "sum_deficit": assessment.pair(sum(deficits, F(0))) if available else None,
            "all96_original_kappa_pass": available and all(row["original_kappa_pass"] for row in rows),
            "all96_baseline_nonregression_pass": available and all(row["baseline_nonregression_pass"] for row in rows),
            "all96_target_pass": available and not any(deficits),
            "quality_anchor_is_original_theta0": True,
            "nonregression_is_explicit_additional_PhaseI_requirement": False,
            "nonregression_is_reported_diagnostic_only": True,
            "target_is_original_kappa_not_max_with_baseline": True}


def restoration_decision(baseline_status, endpoints, modules, model_check):
    assessment = modules["actual_ndu_assessment"]
    def residual(status):
        return (assessment.fraction(status["max_deficit"]),
                assessment.fraction(status["sum_deficit"]))
    start = residual(baseline_status)
    need(start[0] > 0 and not baseline_status["all96_original_kappa_pass"],
         "original anchor is infeasible for the common three-law kappa problem")
    h_bound, s_bound = F(15, 16) * start[0], start[1] - start[0] / 16
    eligible, scientific, within_cell, rows = [], [], [], []
    for order, (label, _lambda) in enumerate(LAMBDAS):
        item = endpoints[label]
        q, structure = item["quality"], item["structure"]
        full_domain = item["comparison"]["complete_candidate"] and item["comparison"]["domain_valid_candidate"]
        all_text = all(c["all73_actual_text_qualities_one"] and c["all19_actual_text_bytes_equal"]
                       for c in structure["contexts"])
        all_actions = all(c["all_five_actions"] for c in structure["contexts"])
        nonreg = q["all96_baseline_nonregression_pass"]  # Reported, never an extra hard gate.
        norm_pass = item["edit"]["actual_L2_at_most_one_eighth"]
        frozen_pass = item["edit"]["protected_parameter_blocks_byte_identical"]
        value = residual(q) if q["all_laws_available"] else None
        filter_pass = (value is not None and value[0] <= start[0]
                       and (value[0] <= h_bound or value[1] <= s_bound))
        descending = value is not None and value < start
        actual_valid = full_domain and all_text and all_actions and norm_pass and frozen_pass
        quality_gate = q["all96_original_kappa_pass"] and actual_valid
        candidate = filter_pass and actual_valid
        primary = item["comparison"]["laws"]["continuous_q"]["profiles"]["implicit_cubic_q8over9"]
        original_gate = (q["all96_original_kappa_pass"] and full_domain
                         and primary.get("strict_unquantized_improvement", False))
        row = {"label": label, "checkpoint": item["checkpoint"], "layout": item["layout"],
            "quality_residual": None if value is None else [assessment.pair(x) for x in value],
            "strict_actual_lexicographic_residual_descent": descending,
            "fixed_exact_filter_pass": filter_pass,
            "filter_H_not_increased": value is not None and value[0] <= start[0],
            "filter_H_fraction_reduction": value is not None and value[0] <= h_bound,
            "filter_S_absolute_reduction": value is not None and value[1] <= s_bound,
            "all96_baseline_nonregression_diagnostic": nonreg,
            "actual_domain_and_complete": full_domain, "all_actual_text_equalities": all_text,
            "all_five_actions": all_actions, "actual_F32_edit_L2_pass": norm_pass,
            "protected_four_blocks_byte_identical": frozen_pass,
            "original_training_gate_pass": original_gate,
            "new_PhaseI_common_original_kappa_gate_pass": quality_gate,
            "local_fixed_cell_accept": structure["algorithm_fixed_cell_accept"],
            "algorithm_cell_status": structure["algorithm_cell_status"],
            "algorithm_partition_status": structure["algorithm_partition_status"],
            "eligible_actual_restoration_point": candidate}
        rows.append(row)
        if quality_gate:
            scientific.append(label)
        if candidate:
            need(descending, "positive H0 makes the fixed filter strictly improve actual residual")
            edit_squared = int(item["edit"]["squared_edit_units_2pow_minus298"])
            eligible.append((value[0], value[1], edit_squared, order, label))
            if structure["algorithm_fixed_cell_accept"]:
                within_cell.append(label)
    selected = min(eligible)[-1] if eligible else None
    selected_feasible = selected is not None and endpoints[selected]["quality"]["all96_original_kappa_pass"]
    state = ("COMMON_FEASIBLE_CHECKPOINT_PENDING_ROOT_RECEPTION" if selected_feasible else
             "PARTIAL_RESTORATION" if selected is not None else "NO_ACCEPTED_RESTORATION_DIRECTION")
    return {"schema": "actual-train-only-original-kappa-filter-decision.v1",
        "baseline_residual": [assessment.pair(v) for v in start], "candidates": rows,
        "filter_fraction": ["1", "16"], "filter_H_bound": assessment.pair(h_bound),
        "filter_S_bound": assessment.pair(s_bound),
        "eligible_labels": [v[-1] for v in sorted(eligible)],
        "eligible_labels_inside_old_cell": within_cell,
        "all_scientifically_common_original_kappa_feasible_labels": scientific,
        "selected_restoration_label": selected, "thetaF_label": selected if selected_feasible else None,
        "restoration_status": state, "automatic_adoption": False,
        "proxy_exact_rhs_original_t_bound_pass": model_check["exact_rhs_candidate_satisfies_original_t_bound"],
        "proxy_upper_F64_rhs_original_t_bound_pass": model_check["upper_F64_rhs_candidate_satisfies_original_t_bound"],
        "proxy_checks_are_separate_from_actual_filter_and_thetaF": True,
        "actual_endpoints_and_selection_not_short_circuited_by_proxy_failure": True,
        "original_training_gate_not_substituted_by_PhaseI_feasibility": True,
        "NDU_not_used_to_rank_restoration_points": True, "baseline_nonregression_is_diagnostic_only": True,
        "eval_used": False, "objective_arms_started": 0, "cold_reloads_performed": 0,
        "fixed_cell_exit_is_reported_not_relabelled_as_scientific_failure": True,
        "new_contract_allows_actual_validated_cross_cell_retention": True,
        "no_positive_real_common_feasible_point_claimed_before_actual_assessment": True}

def admitted_previous_partial(spec, baseline_status, modules):
    """Read the previously received train result; no old neural/codec replay."""
    assessment = modules["actual_ndu_assessment"]
    pins = spec["previous_partial"]
    need(set(pins) == {"result", "rational", "structure"}, "three complete prior receiver records")
    prior = {name: parse(read_pin(pin)) for name, pin in pins.items()}
    result, rational_report, structural = prior["result"], prior["rational"], prior["structure"]
    need(result["normal"] is True and result["independent_checks"] == 23279212
         and result["selected_restoration_label"] == "lambda_1" and result["thetaF_label"] is None
         and result["restoration_status"] == "PARTIAL_RESTORATION",
         "normal prior partial result, not a feasible starting checkpoint")
    details = {row["name"]: row for row in result["complete_detail_reports"]}
    for role, name in (("rational", "RATIONAL_AND_QUALITY.json"),
                       ("structure", "STRUCTURE_AND_DECISION.json")):
        need(details[name]["bytes"] == pins[role]["bytes"] and details[name]["sha256"] == pins[role]["sha256"],
             "prior detail belongs to that independent result")
    need(rational_report["normal"] is True and structural["normal"] is True
         and len(rational_report["classifications"]) == 3, "complete prior three-endpoint reception")
    old = rational_report["classifications"][0]
    old_decision = structural["training_decision"]
    record = old_decision["candidates"][0]
    need(old["index"] == 0 and record["label"] == "lambda_1"
         and old["checkpoint_sha256"] == record["checkpoint"]["sha256"]
         == "0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2",
         "same old lambda1 checkpoint identity")
    need(old_decision["selected_restoration_label"] == "lambda_1"
         and old_decision["thetaF_label"] is None
         and old_decision["baseline_residual"] == [
             baseline_status["max_deficit"], baseline_status["sum_deficit"]],
         "same original theta0 residual, no moving anchor")
    for field in ("actual_F32_edit_L2_pass", "actual_domain_and_complete", "all_actual_text_equalities",
                  "all_five_actions", "protected_four_blocks_byte_identical",
                  "eligible_actual_restoration_point", "fixed_exact_filter_pass"):
        need(record[field] is True, "previous point retains its independently received actual gates")
    need(len(old["rows"]) == len(baseline_status["rows"]) == 96, "all previous original coordinates")
    deficits, pass_count = [], 0
    for current, before in zip(old["rows"], baseline_status["rows"]):
        coordinate = (before["law"], before["context"], before["modality"])
        need(current["available"] is True and current["law"] == coordinate[0]
             and current["context"] == coordinate[1] and current["modality"] == coordinate[2],
             "same previous coordinate without a new media decode")
        kappa = assessment.fraction(before["kappa"])
        q = assessment.fraction(current["actual_quality"])
        need(assessment.fraction(current["original_kappa"]) == kappa
             and assessment.fraction(current["baseline_quality"]) == assessment.fraction(before["quality"]),
             "same original kappa and baseline actual quality")
        delta = max(F(0), kappa-q)
        need(assessment.pair(delta) == current["deficit"], "prior positive deficit arithmetic")
        deficits.append(delta); pass_count += int(q >= kappa)
    value = (max(deficits), sum(deficits, F(0)))
    need(pass_count == 79 and [assessment.pair(x) for x in value] == record["quality_residual"]
         and old["quality_max_deficit"] == assessment.pair(value[0])
         and old["quality_total_deficit"] == assessment.pair(value[1]),
         "previous 79-of96 reference re-linked to complete original rows")
    return {"schema": "prior-received-lambda1-train-reference.v1",
            "source_records": pins, "checkpoint": record["checkpoint"], "layout": record["layout"],
            "quality_residual": [assessment.pair(x) for x in value], "original_kappa_pass_count": pass_count,
            "thetaF": None, "actual_reference_gates_received": True,
            "old_models_or_media_reexecuted": False, "new_baseline_or_new_radius_origin": False}


def compare_previous_partial(reference, endpoints, decision, modules):
    """Report new-vs-old progress without replacing old records or changing the filter."""
    assessment = modules["actual_ndu_assessment"]
    previous = tuple(assessment.fraction(v) for v in reference["quality_residual"])
    eligibility = {row["label"]: row["eligible_actual_restoration_point"] for row in decision["candidates"]}
    rows = []
    for label, _lambda in LAMBDAS:
        q = endpoints[label]["quality"]
        if not q["all_laws_available"]:
            rows.append({"label": label, "all_laws_available": False, "comparison": None})
            continue
        value = (assessment.fraction(q["max_deficit"]), assessment.fraction(q["sum_deficit"]))
        rows.append({"label": label, "all_laws_available": True,
                     "new_minus_old_H": assessment.pair(value[0]-previous[0]),
                     "new_minus_old_S": assessment.pair(value[1]-previous[1]),
                     "strict_lexicographic_H_S_improvement": value < previous,
                     "actual_filter_and_execution_gates_pass": eligibility[label],
                     "new_original_kappa_pass_count": sum(row["original_kappa_pass"] for row in q["rows"])})
    chosen = decision["selected_restoration_label"]
    keep_new = False
    if chosen is not None:
        status = endpoints[chosen]["quality"]
        candidate = (assessment.fraction(status["max_deficit"]), assessment.fraction(status["sum_deficit"]))
        keep_new = candidate < previous
    return {"schema": "same-theta0-new-LP-endpoints-vs-prior-lambda1.v1",
            "reference": reference, "all_three_new_comparisons": rows,
            "new_round_selected_restoration_label": chosen,
            "historically_retained_progress_origin": "new_LP_round" if keep_new else "previous_norm2d_round",
            "historically_retained_label": chosen if keep_new else "lambda_1",
            "tie_rule_for_historical_progress": "equal exact H,S retains the old point",
            "within_new_round_original_rank_and_filter_unchanged": True,
            "old_decision_modified": False, "old_media_replayed": False,
            "NDU_or_heldout_used_to_rank": False, "automatic_adoption": False}


def admit(spec, input_raw, input_sha):
    need(spec["schema"] == SCHEMA and spec["task_root"] == TASK
         and spec["science_output"] == TASK + "/actual_one", "frozen task/source/output identity")
    need(spec["bank_root"] == "/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-natural-bank-assembly-20261218-v11/bank_01"
         and spec["bank_manifest"]["sha256"] == BANK_SHA, "full original sixteen-packet bank")
    need(spec["implementation"] == {
        "composition": "same-original-masked-dyadic-basis-ordered-F64-multiply-add",
        "original_basis_scales_changed": 0,
        "new_VJP_calls": 0,
        "new_Gram_contractions": 0,
        "new_exact_norm_calls": 0,
        "new_solver_calls": 0,
        "complete_native_validation_calls": 48,
        "complete_native_hash_passes": 2,
        "phase_entries": {
            "admission": 1,
            "data_load": 1,
            "native_admission": 1,
            "proposal": 1,
            "lp_admission": 1,
            "model_check": 1,
            "direction_composition": 1,
            "native_read": 48,
            "endpoint_freeze": 1,
            "endpoint": 3,
            "postimage": 1
        },
        "complete_boundary_events": 120,
        "boundary_event_capacity": 160,
        "observation_JSON_cap_bytes": 1048576,
        "clock_fields": "raw process_time and monotonic",
        "rusage_scope": "RUSAGE_SELF",
        "rusage_fields": ["ru_utime", "ru_stime", "ru_minflt", "ru_majflt", "ru_inblock", "ru_oublock", "ru_nvcsw", "ru_nivcsw", "ru_maxrss"],
        "observations_affect_control_or_candidate_selection": False
    },
         "fixed saved-basis composition and bounded read-only observation contract")
    need(spec["menu"] == MENU and tuple(spec["train_ids"]) == TRAIN_IDS
         and spec["eval_ids"] == [], "complete new fixed train-only restoration menu")
    need(spec["selection"] == {
    "rank": [
        "exact_max_original_kappa_deficit",
        "exact_sum_original_kappa_deficit",
        "exact_F32_edit_squared_norm",
        "fixed_lambda_order"
    ],
    "target": "original_kappa",
    "baseline_nonregression_all96": False,
    "text_equalities_actual": True,
    "text_adapter_four_blocks_byte_identical": True,
    "domain_and_complete_required": True,
    "actual_edit_L2_at_most": [
        "1",
        "8"
    ],
    "filter_fraction": [
        "1",
        "16"
    ],
    "filter": "H<=H0 and (H<=(15/16)*H0 or S<=S0-H0/16)",
    "proxy_exact_and_upper_rhs_checks_reported_separately": True,
    "proxy_model_pass_required_for_actual_assessment": False,
    "proxy_model_pass_required_for_actual_selection": False,
    "cross_cell_actual_validated_candidate_may_be_retained": True,
    "CELL_EXIT_and_PARTITION_CHANGED_reported_separately": True,
    "NDU_used_for_restoration_selection": False,
    "eval_loaded": False,
    "objective_arms_started": 0,
    "automatic_adoption": False
},
         "signed original-kappa filter; proxy checks do not replace actual endpoint gates")
    need(spec["budget"] == {"work_cpu_seconds": WORK_CPU, "work_wall_seconds": WORK_WALL,
         "publication_cpu_deadline": FINAL_CPU, "publication_wall_deadline": FINAL_WALL,
         "rlimit_cpu_soft": 189, "rlimit_cpu_hard": 190, "service_runtime_max_seconds": 255,
         "memory_max_bytes": 1 << 30, "memory_swap_max_bytes": 0, "cpu_quota_percent": 100,
         "cpu_affinity": [0], "nice": 15, "file_cap_bytes": FILE_CAP, "total_output_cap_bytes": TOTAL_CAP,
         "source_file_cap_bytes": 131072, "no_rlimit_as_override": True}, "frozen explicit experiment budget")
    source_root = Path(TASK) / "source"
    expected_sources = {"run_lp_endpoints.py", "native_gradient_reuse.py", "lp_direction_composition.py",
                        "shared_ndu_step.py", "actual_ndu_assessment.py",
                        "neural_media_codecs.py", "neural_media_model.py", "neural_media_tree.py",
                        "recursive_ndu_adjoint.py", "neural_ndu_bridge.py", "worker_helpers.py",
                        "empirical_entropic_interval.py"}
    need(set(spec["sources"]) == expected_sources, "exact twelve-source import closure")
    for name in sorted(expected_sources):
        row = spec["sources"][name]
        need(row["path"] == str(source_root / name) and row["bytes"] <= 131072, "pinned bounded source location")
        read_pin(row)
    need(Path(__file__).resolve() == source_root / "run_lp_endpoints.py", "executing the admitted driver")
    for role in ("bank_manifest", "bank_root_normal", "checkpoint", "original_bundle", "baseline_assessment",
                 "native_reuse_binding"):
        read_pin(spec[role])
    lp_names = {"ADMISSION.json", "LP_SYSTEM.json", "NUMERICAL.json", "CERTIFICATE.json",
                "COEFFICIENTS.f64le", "RESULT.json", "RUNTIME.json", "ARTIFACT_MANIFEST.json"}
    need(set(spec["lp_publication"]) == lp_names, "whole single-LP normal publication")
    for name, pin in spec["lp_publication"].items():
        need(pin["path"] == TASK + "/inputs/lp/" + name and pin["bytes"] <= 1 << 20,
             "bounded complete LP artifact in this task")
        read_pin(pin)
    observation = spec["lp_external_observation"]
    need(observation["path"] == TASK + "/inputs/LP_EXECUTION_STATUS.original.json"
         and 0 < observation["bytes"] <= 65536,
         "bounded complete original LP execution observation")
    read_pin(observation)
    # The raw observation is pinned provenance. Its external terminal semantics
    # are checked by ROOT before dispatch, not inferred by rerunning an old job.
    need(spec["lp_followup_requirement"] == {
        "ROOT_must_receive_one_normal_LP_terminal_before_dispatch": True,
        "all8_LP_artifacts_must_be_complete_and_hash_bound": True,
        "eligible_48_coefficient_artifact_required": True,
        "no_candidate_or_incomplete_LP_does_not_authorize_generation": True,
        "LP_source_and_input_unchanged": True,
        "proxy_flags_do_not_veto_actual_endpoints": True
    }, "explicit nonautomatic LP-to-generation boundary")
    need(spec["original_signed_proposal"]["sha256"] ==
         "a6ac42e64434c7e8a0bc466fc774325df7f4b23760f298f6b499e93a0b3b1bd1"
         and spec["original_signed_proposal"]["bytes"] == 1320887,
         "same complete saved basis and represented matrix")
    read_pin(spec["original_signed_proposal"])
    need(set(spec["previous_partial"]) == {"result", "rational", "structure"},
         "three complete old independently received train reference files")
    reference_expected = {
        "result": (7384, "426374e6437889e5f4362bd078b9b80e142f56e2c93c16037e054ed7693bd62c"),
        "rational": (947447, "4e72ed007ab055828434ae7d63f2bb047b56e279699527aeabf7e0443c204c9f"),
        "structure": (299291, "70d2a34a1da1471680bd4d6ddb17b661185283c14f52a1a38b0ca9c2fcf446b1"),
    }
    for role, (size, digest) in reference_expected.items():
        pin = spec["previous_partial"][role]
        need(pin["bytes"] == size and pin["sha256"] == digest, "unchanged prior partial reference identity")
        read_pin(pin)
    need(spec["history_comparison"] == {
        "prior_checkpoint_sha256": "0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2",
        "prior_original_kappa_pass_count": 79,
        "old_point_is_not_thetaF": True,
        "same_original_theta0_and_total_radius": True,
        "new_round_filter_and_rank_unchanged": True,
        "retain_new_history_only_if_exact_H_S_strictly_lexicographically_smaller": True,
        "equal_H_S_keeps_old_reference": True,
        "old_model_and_codec_replay": False,
        "heldout_or_NDU_used_for_ranking": False
    }, "prior partial result is an explicit reference, not a new anchor or gate")
    bank_receipt = parse(read_pin(spec["bank_root_normal"]))
    need(bank_receipt["normal"] is True and bank_receipt["metadata_only"] is True
         and bank_receipt["model_imports"] == bank_receipt["decoder_calls"] == bank_receipt["training_steps"] == 0
         and bank_receipt["file_count"] == 145 and bank_receipt["total_bytes"] == 1789527
         and bank_receipt["root"] == spec["bank_root"], "ROOT normal full-bank bytes receipt")
    need(spec["checkpoint"]["sha256"] == EXPECTED_BASELINE and spec["checkpoint"]["bytes"] == 3308492
         and spec["original_bundle"]["sha256"] == BUNDLE_SHA, "complete original checkpoint and bundle")
    need(spec["baseline_assessment"]["bytes"] == 1233746
         and spec["baseline_assessment"]["sha256"] == "df1315513267fef0f1a3eb2651e134d4c16b6f5379c8dbd1576edf6df442f4b0",
         "same independently received actual train baseline assessment")
    need(set(spec["anchor_provenance"]) == {"byte_reception", "identity_execution", "rational_execution", "media_acceptance"},
         "four prior independent normal provenance records")
    receipts = {name: parse(read_pin(pin)) for name, pin in spec["anchor_provenance"].items()}
    byte = receipts["byte_reception"]
    need(byte["normal"] is True and byte["original_files"] == 111
         and byte["every_original_fully_received_and_hash_verified"] is True,
         "original actual package fully received")
    for name, expected_sha in (
        ("identity_execution", "ece82839237282402e9349a24adbb9402e9873fddc9b6b484a95f954fadb4859"),
        ("rational_execution", "7a8c15198977375d46861a834ba2c454d3c5f325ab0f378e43867c1c13e4a047")):
        terminal = receipts[name]["terminal"]
        summary = parse(terminal["output"].encode("utf-8"))
        need(terminal["exit_code"] == 0 and summary["normal"] is True
             and summary["sha256"] == expected_sha, "prior normal independent receiver identity")
    media_receipt = receipts["media_acceptance"]
    need(media_receipt["normal"] is True and media_receipt["independent_checks"] == 380942
         and media_receipt["result_sha256"] == "51b7e9c0ab4aa962dd6ca70c52b937a7b518921e49b48105c628fc881d86f128",
         "prior normal original media/target quality receiver")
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
               "actual_ndu_assessment", "shared_ndu_step", "native_gradient_reuse", "lp_direction_composition")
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


def read_created(pin):
    raw = read_regular(WRITER.root / pin["name"], pin["bytes"])
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "complete created-file readback")
    return raw


def freeze_endpoints(checkpoint_raw, layout, direction, modules):
    media, step, torch, finite = (
        modules[k] for k in ("neural_media_model", "shared_ndu_step", "torch", "lp_direction_composition"))
    need(direction.dtype == torch.float64 and tuple(direction.shape) == (827123,)
         and bool(torch.isfinite(direction).all()), "one shared finite complete masked direction")
    protection = finite.validate_protected_layout(layout)
    need(all(bool((direction[a:b] == 0).all()) for a, b, _ in finite.PROTECTED_RANGES),
         "text-safe direction before all three endpoint writes")
    saved = {}
    for label, scale in LAMBDAS:
        check()
        PROGRESS.update(stage="freeze_F32_endpoint", label=label)
        candidate = media.from_checkpoint(checkpoint_raw, layout)
        offset, arithmetic = 0, []
        with torch.no_grad():
            for name, shape in media.SHAPES:
                check()
                parameter = candidate.weights[name]
                size = math.prod(shape)
                if name in finite.PROTECTED_NAMES:
                    original = checkpoint_raw[4 * offset:4 * (offset + size)]
                    need(media.tensor_words(parameter) == original
                         and bool((direction[offset:offset + size] == 0).all()),
                         "protected block loaded unchanged; no add-zero or projection")
                    arithmetic.append({"name": name, "offset_words": offset, "parameter_words": size,
                        "box_projected_coordinates": 0, "protected_original_bytes": True,
                        "separate_F64_multiply_add_then_box_then_F32_RNE": False})
                    offset += size
                    continue
                base = parameter.detach().reshape(-1).double()
                product = direction[offset:offset + size] * scale
                proposal = base + product
                need(bool(torch.isfinite(product).all()) and bool(torch.isfinite(proposal).all()),
                     "finite separate F64 multiply/add before box projection")
                bounded = torch.clamp(proposal, -4, 4)
                rounded = bounded.to(dtype=torch.float32)
                need(bool(torch.isfinite(rounded).all()), "finite final F32 free parameters")
                parameter.copy_(rounded.reshape(shape))
                arithmetic.append({"name": name, "offset_words": offset, "parameter_words": size,
                    "box_projected_coordinates": int((bounded != proposal).sum()),
                    "protected_original_bytes": False,
                    "separate_F64_multiply_add_then_box_then_F32_RNE": True})
                offset += size
        need(offset == 827123, "all sixteen shared blocks retained once")
        raw, candidate_layout = candidate.checkpoint()
        transported = bytearray(raw)
        protected_records = []
        for left, right, name in finite.PROTECTED_RANGES:
            original = checkpoint_raw[4 * left:4 * right]
            need(raw[4 * left:4 * right] == original, "protected block already byte-identical")
            transported[4 * left:4 * right] = original  # Explicit original-byte copy, including signed zero.
            protected_records.append({"name": name, "offset_words": left, "parameter_words": right - left,
                                      "original_sha256": sha(original), "byte_identical": True})
        raw = bytes(transported)
        need(sha(raw) == candidate_layout["sha256"], "original-byte copy does not conceal a changed block")
        edit = step.exact_parameter_edit(checkpoint_raw, raw)
        squared = int(edit["squared_edit_units_2pow_minus298"])
        edit.update(actual_L2_at_most_one_eighth=squared * 64 <= (1 << 298),
                    actual_L2_squared=modules["actual_ndu_assessment"].pair(F(squared, 1 << 298)),
                    actual_post_F32_edit_checked=True, nominal_step_radius_is_pre_F32=True,
                    protected_parameter_blocks_byte_identical=True,
                    protected_parameter_words=291920, free_parameter_words=535203)
        checkpoint_pin = WRITER.write("checkpoints/" + label + ".f32le", raw)
        layout_pin = WRITER.json("checkpoints/" + label + ".layout.json", candidate_layout)
        edit_pin = WRITER.json("checkpoints/" + label + ".edit.json", {
            "baseline_sha256": EXPECTED_BASELINE, "candidate_sha256": sha(raw),
            "lambda_f64_hex": struct.pack("<d", scale).hex(), "arithmetic": arithmetic,
            "text_protection": protection, "protected_blocks": protected_records, "edit": edit})
        saved[label] = {"checkpoint": checkpoint_pin, "layout": layout_pin, "edit_file": edit_pin, "edit": edit}
        del candidate, raw, candidate_layout, transported
        gc.collect()
    return saved


def run(spec, modules):
    assessment, media, step, reuse, finite, torch = (
        modules[name] for name in ("actual_ndu_assessment", "neural_media_model", "shared_ndu_step",
                                  "native_gradient_reuse", "lp_direction_composition", "torch"))
    initial_rng = bytes(torch.get_rng_state().tolist())
    checkpoint_raw, bundle_raw = read_pin(spec["checkpoint"]), read_pin(spec["original_bundle"])
    layout, floors, _originals = original_bundle(bundle_raw, assessment)
    baseline = parse(read_pin(spec["baseline_assessment"]))
    floors_pairs = [[assessment.pair(v) for v in row] for row in floors]
    WRITER.json("ORIGINAL_TRAIN_FLOORS.json", {
        "mapping_sha256": "f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5",
        "context_ids": list(TRAIN_IDS), "floors": floors_pairs, "threshold_changes": False})
    with OBSERVATIONS.phase("data_load", "train_bank_and_saved_anchors"):
        train, train_inputs = load_training_packets(spec, modules)
        anchors = load_anchors(spec, train, baseline, modules)
    baseline_status = quality_status(baseline, baseline, floors, modules)
    need(not baseline_status["all96_original_kappa_pass"]
         and baseline_status["all96_baseline_nonregression_pass"], "explicit infeasible baseline admission")
    WRITER.json("BASELINE_PHASEI_STATUS.json", {
        "source_assessment": spec["baseline_assessment"], "quality": baseline_status,
        "no_new_baseline_model_or_NDU_run": True, "no_strict_Slater_assumed": True})
    previous_reference = admitted_previous_partial(spec, baseline_status, modules)
    previous_reference_pin = WRITER.json("PRIOR_PARTIAL_REFERENCE.json", previous_reference)
    binding = parse(read_pin(spec["native_reuse_binding"]))
    with OBSERVATIONS.phase("native_admission", "saved_48_native_rows"):
        gradient_records, gradient_root, native_read_gradient, gradient_report = reuse.admit_reuse(
            binding, read_pin, parse, media.SHAPES, checkpoint_raw, check, PROPOSAL_PROGRESS)

    # The reused helper's 2304-contraction field described its original basis-building
    # consumer. This task explicitly consumes the already saved A and basis scales.
    need(gradient_report["new_complete_contractions_required"] == 2304,
         "unchanged historical native helper scope")
    gradient_report["historical_helper_new_complete_contractions_required"] = 2304
    gradient_report["new_complete_contractions_required"] = 0
    gradient_report["this_task_reuses_saved_A_and_original_basis_scales"] = True
    gradient_report["new_task_scope"] = "complete native finite/layout check and ordered composition only"

    def read_gradient(pin):
        with OBSERVATIONS.phase("native_read", pin["sha256"]):
            return native_read_gradient(pin)

    need(COUNTS["bank_splits_loaded"] == 1, "one training-only anchor; no new VJP graph")
    lp_raw = {name: read_pin(pin) for name, pin in spec["lp_publication"].items()}
    original_proposal_raw = read_pin(spec["original_signed_proposal"])
    with OBSERVATIONS.phase("proposal", "single_fixed_saved_LP_composition"):
        direction, report = finite.compose_from_lp(
            checkpoint_raw, layout, gradient_records, baseline, floors_pairs,
            lp_raw, original_proposal_raw, parse, read_gradient, check, PROPOSAL_PROGRESS, OBSERVATIONS)
    need(report["new_VJP_calls"] == report["new_Gram_contractions"]
         == report["new_exact_norm_calls"] == report["new_solver_calls"] == 0
         and report["original_basis_scales_preserved"] is True
         and len(report["direction"]["trace"]) == 48
         and report["exact_model_check"]["rational_multiply_terms"] == 4608,
         "whole fixed coefficient composition, no solver or basis reoptimization")
    validation = gradient_report["validation"]
    need(validation["complete_gradient_validation_calls"] == 48
         and validation["complete_gradient_validation_bytes"] == 158807616
         and validation["block_sha256_checks"] == 768
         and validation["row_validation_calls"] == [1] * 48
         and validation["new_VJP_calls"] == 0,
         "one complete native finite/layout composition pass; postimage is a second full SHA pass")
    gradient_pin = WRITER.json("NATIVE_REUSE.json", gradient_report)
    direction_raw = step.float64_words(direction)
    need(len(direction_raw) == 6616984, "whole P-word F64 direction, not a hash-only direction")
    direction_pin = WRITER.write("DIRECTION.f64le", direction_raw)
    report_pin = WRITER.json("LP_COMPOSITION.json", report)
    model_check = report["exact_model_check"]
    # Proxy checks may be false. They never skip the complete actual three-endpoint menu.
    with OBSERVATIONS.phase("endpoint_freeze", "all_three_F32_checkpoints"):
        saved = freeze_endpoints(checkpoint_raw, layout, direction, modules)
    frozen_pin = WRITER.json("CANDIDATES_FROZEN.json", {
        "schema": "three-text-safe-LP-coefficient-F32-endpoints-before-actual-selection.v1",
        "baseline": spec["checkpoint"], "baseline_assessment": spec["baseline_assessment"],
        "native_gradient_reuse": gradient_pin, "direction": direction_pin, "LP_composition": report_pin,
        "prior_received_partial_reference": previous_reference_pin,
        "new_VJP_calls": 0, "reused_native_rows": 48,
        "candidates": saved, "all_three_checkpoints_frozen_before_first_new_actual_tree": True,
        "train_context_ids": list(TRAIN_IDS), "eval_loaded": False,
        "quality_targets": "original_kappa",
        "protected_parameter_names": list(finite.PROTECTED_NAMES),
        "exact_model_check": model_check,
        "proxy_model_failure_does_not_skip_actual_endpoints": True,
        "fixed_menu": MENU, "automatic_additional_rounds": 0})
    PROGRESS["candidates_frozen"] = frozen_pin
    PROPOSAL_PROGRESS["stage"] = "coefficient_composition_complete_pending_actual_acceptance"
    del direction, direction_raw, report, gradient_report, _originals, bundle_raw, lp_raw, original_proposal_raw
    gc.collect()
    endpoints = {}
    for label, _lambda in LAMBDAS:
        with OBSERVATIONS.phase("endpoint", label):
            check()
            row = saved[label]
            raw, loaded_layout = read_created(row["checkpoint"]), parse(read_created(row["layout"]))
            candidate = media.from_checkpoint(raw, loaded_layout)
            need(candidate.checkpoint() == (raw, loaded_layout), "actual endpoint loads complete frozen F32 bytes")
            with torch.no_grad():
                cohort, _, archives = actual_cohort(label, "train", candidate, train, modules, sha(raw))
            structure = structural_report(cohort, anchors, modules)
            structure_pin = WRITER.json("structures/" + label + ".json", structure)
            # This follows the full tree law/partition receipt, including domain
            # failures. Unavailable profile values are kept as unavailable.
            actual = assess_endpoint(label, cohort, modules, floors)
            status = quality_status(actual, baseline, floors, modules)
            comparison = assessment.comparison(baseline, actual)
            endpoint = {"checkpoint": row["checkpoint"], "layout": row["layout"],
                        "edit": row["edit"], "quality": status, "structure": structure,
                        "comparison": comparison, "archives": archives, "structure_file": structure_pin}
            WRITER.json("endpoints/" + label + ".json", endpoint)
            endpoints[label] = endpoint
            need(candidate.checkpoint() == (raw, loaded_layout), "endpoint inference leaves complete parameters unchanged")
            del candidate, raw, loaded_layout, cohort, actual
            gc.collect()
    need(COUNTS["actual_trees_entered"] == COUNTS["actual_trees_returned"] == 24
         and COUNTS["cohort_assessments"] == COUNTS["legacy_enclosures"] == 3
         and COUNTS["bank_splits_loaded"] == 1 and COUNTS["bank_codec_decodes"] == 64
         and COUNTS["bank_codec_decodes_entered"] == COUNTS["bank_codec_decodes_returned"] == 64
         and COUNTS["snapshot_count"] == 24 and COUNTS["reconstructed_node_laws"] == 216
         and COUNTS["cold_context_exact_matches"] == 0, "whole fixed actual operation menu")
    positions = sum(len(item["quality"]["rows"]) for item in endpoints.values())
    available_positions = sum(row["available"] for item in endpoints.values() for row in item["quality"]["rows"])
    need(positions == 288 and COUNTS["exact_quality_rows"] == available_positions,
         "all 288 quality gate positions, exact values or explicit unavailable law")
    for name, expected in {"initial": 24, "advance": 192, "policy": 216, "head": 1824}.items():
        need(COUNTS["model_" + name + "_entered"] == COUNTS["model_" + name + "_returned"] == expected,
             "complete actual model menu")
    for name in ("emit", "decode", "feedback", "quality"):
        need(COUNTS["codec_" + name + "_entered"] == COUNTS["codec_" + name + "_returned"] == 1824,
             "complete actual codec menu")
    decision = restoration_decision(baseline_status, endpoints, modules, model_check)
    decision["all_candidates_frozen"] = frozen_pin
    decision_pin = WRITER.json("TRAIN_DECISION_FROZEN.json", decision)
    historical_comparison = compare_previous_partial(previous_reference, endpoints, decision, modules)
    historical_pin = WRITER.json("PRIOR_PARTIAL_COMPARISON.json", historical_comparison)
    PROGRESS.update(stage="fixed_menu_complete", decision=decision_pin)
    need(bytes(torch.get_rng_state().tolist()) == initial_rng, "no Torch random draw")
    with OBSERVATIONS.phase("postimage", "all_original_inputs_and_created_payloads"):
        modules["worker_helpers"].unchanged(Path(spec["bank_root"]), train_inputs)
        need(sha(read_regular(spec["bank_manifest"]["path"], spec["bank_manifest"]["bytes"])) == BANK_SHA,
             "original bank manifest postimage")
        for path, pin in list(READS.items()):
            check()
            read_pin({"path": path, **pin})
        need(sha(read_pin(spec["checkpoint"])) == EXPECTED_BASELINE,
             "original baseline bytes unchanged; no new trainable baseline model constructed")
        # Re-read every previously written scientific payload; no numerical replay.
        output_postimages = []
        for pin in list(WRITER.entries):
            check()
            read_created(pin)
            output_postimages.append(pin)
        WRITER.json("INPUT_OUTPUT_POSTIMAGES.json", {
            "fixed_input_files": dict(READS), "bank_root": spec["bank_root"],
            "bank_train_files": train_inputs, "bank_train_file_count": len(train_inputs),
            "prior_scientific_output_files": output_postimages, "all_readback_equal": True,
            "baseline_unchanged": True, "all16_shared_blocks_present_in_every_checkpoint": True})
    return {"status": "COMPLETE_FIXED_THREE_ENDPOINT_LP_COEFFICIENT_RESTORATION",
            "fixed_menu_completed": True, "restoration_status": decision["restoration_status"],
            "candidates_frozen": frozen_pin, "training_decision_frozen": decision_pin,
            "prior_partial_reference": previous_reference_pin, "prior_partial_comparison": historical_pin,
            "historically_retained_progress_origin": historical_comparison["historically_retained_progress_origin"],
            "historically_retained_label": historical_comparison["historically_retained_label"],
            "selected_restoration_label": decision["selected_restoration_label"],
            "thetaF_label": decision["thetaF_label"], "checkpoint_pins": saved,
            "all_quality_gate_positions": positions, "exact_available_quality_positions": available_positions,
            "source_quality_gradient_is_frozen_feedback_proxy": True,
            "new_VJP_calls": 0, "reused_native_rows": 48,
            "same_original_text_projection_and_saved_basis_scales": True,
            "new_exact_norm_calls": 0, "new_Gram_contractions": 0, "new_solver_calls": 0,
            "LP_data_solver_not_replayed_and_no_new_gradient_computed": True,
            "signed_original_kappa_with_no_added_baseline_nonregression_gate": True,
            "proxy_checks_separate_from_actual_endpoint_selection": True,
            "original_theta0_and_total_actual_F32_radius_remain_unchanged": True,
            "actual_cpu_rng_state_unchanged_sha256": sha(initial_rng),
            "objective_arms_started": 0, "heldout_contexts_loaded": 0, "cold_reloads_performed": 0,
            "encoder_forward_or_training": False, "actual_sampling_calls": 0,
            "normal_completion_does_not_imply_a_feasible_thetaF": True,
            "next_paired_objective_task_requires_ROOT_received_common_feasible_checkpoint": True,
            "global_optimality_claimed": False, "deployment_accepted": False}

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
        with OBSERVATIONS.phase("admission", "exact_source_input_and_runtime"):
            modules = admit(spec, input_raw, args.input_sha256)
        result = run(spec, modules)
        OBSERVATIONS.require_complete()
        code = 0
    except Exception as error:
        result = {"status": "INCOMPLETE_FIXED_MENU", "fixed_menu_completed": False,
                  "exception_type": type(error).__name__, "exception": str(error),
                  "resource_failure": isinstance(error, Limited), "deployment_accepted": False,
                  "traceback": traceback.format_exc(limit=12),
                  "no_retry_or_omitted_case_success": True}
    publication = False
    try:
        observation_report = OBSERVATIONS.report()
        need(len(canonical(observation_report)) <= 1 << 20, "fixed one-MiB observation JSON cap")
        WRITER.json("PROGRESS_FINAL.json", {"progress": PROGRESS, "proposal_progress": PROPOSAL_PROGRESS,
                    "counters": COUNTS, "phase_observations": observation_report}, final=True)
        RUNTIME["phase_observation_summary"] = {key: value for key, value in observation_report.items()
                                               if key != "events"}
        RUNTIME["phase_observation_summary"]["event_count"] = len(observation_report["events"])
        RUNTIME["actual"] = {"wall_seconds": time.monotonic() - START,
            "cpu_seconds": time.process_time() - CPU_START,
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "scope": "single scientific process through work/prefix handling; before final RESULT/manifest serialization"}
        WRITER.json("RUNTIME.json", RUNTIME, final=True)
        result.update(schema=SCHEMA, input_sha256=args.input_sha256, counters=dict(COUNTS),
                      proposal_completed=PROPOSAL_PROGRESS.get("stage") == "coefficient_composition_complete_pending_actual_acceptance",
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

