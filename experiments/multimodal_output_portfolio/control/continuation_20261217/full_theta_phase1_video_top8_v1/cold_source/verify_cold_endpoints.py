"""Independent clean-process reconstruction of all three fixed joint-F64 endpoints.

No gradient, norm-kernel import, coefficient update, solver, or candidate search.
The fresh codec trees and original rational assessments must match complete
producer artifacts exactly. A common feasible label remains subject to ROOT
independent data reception; original theta0 and all96 gates are unchanged.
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
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-top8-cold-v1"
PRODUCER_ROOT = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-top8-v1"
SCHEMA = "video-top8-three-endpoint-cold-reconstruction.v1"
WORK_CPU, WORK_WALL, FINAL_CPU, FINAL_WALL = 90, 140, 99, 150
FILE_CAP, TOTAL_CAP, RESERVE = 8 << 20, 128 << 20, 8 << 20
EXPECTED_BASELINE = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
BANK_SHA = "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c"
BUNDLE_SHA = "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"
TRAIN_IDS = ("P06_02","P09_01","P14_03","P08_25","P15_11","P16_02","P12_05","P22_105")
LAMBDAS = (("lambda_1",1.0),("lambda_1_2",0.5),("lambda_1_4",0.25))
PROTECTED = ((0,12288,"adapter_w"),(12288,12304,"adapter_b"),
             (14387,277555,"head0_w"),(277555,294003,"head0_b"))
EXPECTED_SOURCE_PINS = {"neural_media_codecs.py":[11489,"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"],"neural_media_model.py":[42699,"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"],"neural_media_tree.py":[24665,"d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d"],"recursive_ndu_adjoint.py":[8999,"25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71"],"neural_ndu_bridge.py":[8779,"d4afc85ea18350bbc712fe5e8224efa8369e6b99da2a29a084f77c4a9262e9e6"],"worker_helpers.py":[53465,"069d711801229621e14fe8fea7483cba9ca2fd274276c44fbc6f00a88e26f165"],"empirical_entropic_interval.py":[8862,"bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a"],"actual_ndu_assessment.py":[21617,"7c30a83f70bf22f46fe484d0c86342fb9d3dffc3b6c027aa4fe36f058288121d"],"shared_ndu_step.py":[25353,"dfac038e23e2a509ceef3d93f55d16519545cc071bbe71b34ae822f5ac8dae13"],"round_context.py":[17536,"190b155bb3ac8e9cc56f8df3535ea4944c02ce659fac989b863d30f27175333b"],"video_invariance.py":[6276,"37fdce79f7af4df55d76e473ff02733a35436925f9b095cad86386c5d2f95def"]}
PRODUCER_INPUT_PIN = {"bytes":38543,"sha256":"205ed7f914e2e513f615923f4dd7b1e0de3625b92717bb5359990650531960f8"}
GEOMETRY = {"kind":"sum_largest_absolute","dimension":48,"k":8,"old_L1_subset":True,"disjoint_basis_required":True,"original_radius_multiplier":1}
READS, PROGRESS, COUNTS = {}, {"stage":"admission"}, {"checks":0,"actual_trees_entered":0,
    "actual_trees_returned":0,"cohort_assessments":0,"local_evaluations":0,
    "inverse_calls":0,"inverse_comparisons":0,"legacy_enclosures":0,
    "bank_splits_loaded":0,"bank_codec_decodes":0,"cold_context_exact_matches":0}
WRITER, CGROUP_CPU_FILE = None, None
RUNTIME = {}
IO_COUNTS = {"calls":0,"bytes":0}
MAX_READ_BYTES = 256 << 20
MAX_READ_CALLS = 1024
MENU = {"train_contexts":8,"endpoint_labels":["lambda_1","lambda_1_2","lambda_1_4"],"law_names":["continuous_q","fine64_q","legacy_hamilton16"],"profile_names":["mean","recursive_mean_variance","implicit_cubic_q8over9"],"cold_checkpoints":3,"cold_trees":24,"model_initial":24,"model_advance":192,"model_policy":216,"model_head":1824,"codec_emit":1824,"codec_decode_generated":1824,"codec_feedback":1824,"codec_quality":1824,"train_input_target_decodes":64,"text_payload_checks":456,"prior_text_bytes_comparisons":152,"quality_positions":288,"candidate_parameter_words":2481369,"exact_total_radius_comparisons":3,"original_kappa_changes":0,"heldout_contexts":0,"gradient_calls":0,"new_solver_calls":0,"new_norm_kernel_calls":0,"new_Gram_contractions":0,"objective_training_arms":0,"candidate_generations":0,"automatic_retries":0,"sparse_basis_columns_metadata":48,"selected_video_support_words":816,"nonupdated_word_ranges_per_candidate_at_most":817,"invariance_contexts":24,"invariance_payload_positions":1824,"invariance_nonvideo_positions":1368,"invariance_first_feedback_positions":192,"invariance_state_actor_positions":216,"invariance_leaf_mass_pairs":5256,"modality_names":["text","image","audio","video"],"additional_gradient_or_codec_calls":0}


class Limited(RuntimeError):
    pass


def need(ok, reason):
    COUNTS["checks"] += 1
    if not ok:
        raise ValueError(reason)


def current_anchor_sha256():
    return RUNTIME["round_identity"]["anchor_checkpoint_sha256"]


def filter_reference_sha256():
    return RUNTIME["round_identity"]["filter_reference_checkpoint_sha256"]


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


def cgroup_cpu_snapshot():
    if CGROUP_CPU_FILE is None:
        return None
    raw = CGROUP_CPU_FILE.read_text("ascii")
    need(len(raw) <= 4096, "bounded cpu.stat observation")
    values = {}
    for line in raw.splitlines():
        key, value = line.split()
        need(key not in values and value.isdecimal(), "complete nonnegative cpu.stat fields")
        values[key] = int(value)
    need("usage_usec" in values, "cgroup total parent-plus-child CPU counter")
    return {"raw": raw, "usage_usec": values["usage_usec"]}


def whole_cpu_seconds():
    own = time.process_time() - CPU_START
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    observed = own + children.ru_utime + children.ru_stime
    group = cgroup_cpu_snapshot()
    # The unique scientific cgroup is charged in full, including interpreter/carrier
    # work before Python's START. No earlier task CPU can be subtracted as credit.
    return max(observed, 0.0 if group is None else group["usage_usec"] / 1000000)


def check():
    if (COUNTS.get("local_evaluations",0) > 2016 or COUNTS.get("inverse_calls",0) > 720
            or COUNTS.get("inverse_comparisons",0) > 57600
            or COUNTS.get("exact_quality_rows",0) > 288):
        raise Limited("fixed three-cohort rational assessment work")
    if time.monotonic() - START >= WORK_WALL or whole_cpu_seconds() >= WORK_CPU:
        raise Limited("fixed whole-scientific-cgroup work time")
    if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > 1 << 30:
        raise Limited("observed parent peak RSS exceeds common cgroup memory cap")


def final_check():
    if time.monotonic() - START >= FINAL_WALL or whole_cpu_seconds() >= FINAL_CPU:
        raise Limited("fixed whole-cgroup publication reserve time")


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
    IO_COUNTS["calls"] += 1
    IO_COUNTS["bytes"] += len(data)
    need(IO_COUNTS["calls"] <= MAX_READ_CALLS and IO_COUNTS["bytes"] <= MAX_READ_BYTES,
         "fixed complete cold-read budget")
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

    def adopt_external(self, name, final=False):
        """Register actual completed child bytes; never overwrite or normalize."""
        final_check() if final else check()
        need(name and not name.startswith("/") and all(v not in ("", ".", "..") for v in name.split("/")),
             "relative external output name")
        need(name not in {row["name"] for row in self.entries}, "one external output admission")
        raw = read_regular(self.root / name, FILE_CAP)
        ceiling = TOTAL_CAP if final else TOTAL_CAP-RESERVE
        need(self.bytes + len(raw) <= ceiling, "external bytes count in same total budget")
        row = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
        self.entries.append(row)
        self.bytes += len(raw)
        return row, raw

    def json(self, name, value, final=False):
        return self.write(name, canonical(value), final)


def cgroup_admission(expected_affinity):
    global CGROUP_CPU_FILE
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
    need(os.sched_getaffinity(0) == set(expected_affinity) and os.getpriority(os.PRIO_PROCESS, 0) == 15,
         "actual frozen single-core placement and nice 15")
    CGROUP_CPU_FILE = root / "cpu.stat"
    return {"path": str(root), "values": values, "affinity": list(expected_affinity), "nice": 15,
            "whole_cgroup_CPU_charged_without_subtraction": True,
            "initial_cpu_stat": cgroup_cpu_snapshot()}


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
    need(split == "train" and original is None and not compact and len(historical) == 8,
         "this task has train endpoints plus same-full93 invariance data only")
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
            reduced["video_invariance"] = modules["video_invariance"].compare_context(c,actual,record,historical[c])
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
    """Read retained complete actual archives; never regenerate old media."""
    tree_module, step, media = (modules[k] for k in ("neural_media_tree", "shared_ndu_step", "neural_media_model"))
    need(tuple(baseline["video_ids"]) == TRAIN_IDS and not baseline["domain_failures"]
         and not baseline["incomplete_paths"], "received original train baseline domain and identities")
    need(len(spec["anchor_trees"]) == 8, "eight independently pinned old baseline archives")
    anchors, audits, text_checks = [], [], 0
    for c, (pin, packet) in enumerate(zip(spec["anchor_trees"], packets)):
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
                 and record["checkpoint_sha256"] == current_anchor_sha256()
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
                                 "head_sha256": item["head_f32_sha256"],
                                  "quality_pair": modules["actual_ndu_assessment"].pair(quality)})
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
        "prior_root_normal_reception": spec["previous_partial"],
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
         "retained quarter is partial for the common three-law kappa problem")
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
    state = ("COMMON_FEASIBLE_CHECKPOINT_PENDING_COLD_AND_ROOT_RECEPTION" if selected_feasible else
             "PARTIAL_RESTORATION" if selected is not None else "NO_ACCEPTED_RESTORATION_DIRECTION")
    return {"schema": "actual-train-only-current-anchor-kappa-filter-decision.v1",
        "filter_reference_checkpoint_sha256": filter_reference_sha256(),
        "proposal_origin_checkpoint_sha256": current_anchor_sha256(),
        "norm_reference_checkpoint_sha256": EXPECTED_BASELINE,
        "anchor_residual": [assessment.pair(v) for v in start], "candidates": rows,
        "filter_fraction": ["1", "16"], "filter_H_bound": assessment.pair(h_bound),
        "filter_S_bound": assessment.pair(s_bound),
        "eligible_labels": [v[-1] for v in sorted(eligible)],
        "eligible_labels_inside_old_cell": within_cell,
        "all_scientifically_common_original_kappa_feasible_labels": scientific,
        "selected_restoration_label": selected, "thetaF_label": None,
        "selected_common_feasible_label_pending_cold": selected if selected_feasible else None,
        "complete_three_candidate_cold_reception_required": True,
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

def read_created(pin):
    raw = read_regular(WRITER.root / pin["name"], pin["bytes"])
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "complete cold file readback")
    return raw


def producer_file(name, files):
    need(type(name) is str and name and not name.startswith("/")
         and all(part not in ("", ".", "..") for part in name.split("/"))
         and name in files, "one canonical published producer file")
    row = files[name]
    return read_pin({"path": PRODUCER_ROOT + "/actual_one/" + name,
                     "bytes": row["bytes"], "sha256": row["sha256"]})


def original_terminal(raw, job):
    value = parse(raw)
    need(value["job_id"] == job and value["exit_code"] == 0
         and value["cancelled"] is False and value["timed_out"] is False
         and value["output_complete"] is True and value["output_durable"] is True
         and value["terminal_publication_protocol"] == 1,
         "original native complete normal terminal, no fabricated wrapper")
    for stream in ("stdout", "stderr"):
        count = value["log_bytes"][stream]
        need(count["seen"] == count["stored"] and value["log_errors"][stream] is None
             and value["log_synced"][stream] is True and value["log_truncated"][stream] is False,
             "complete original native stream")
    return value


def admit(spec, raw_input, input_sha):
    need(spec["schema"] == SCHEMA and spec["execution_binding_complete"] is True
         and spec["task_root"] == TASK and spec["output_root"] == TASK + "/actual_one",
         "new cold task and ROOT-bound actual producer identities")
    need(spec["menu"] == MENU, "fixed complete three-endpoint cold menu")
    need(spec["budget"] == {"work_cpu_seconds":90,"work_wall_seconds":140,
         "publication_cpu_deadline":99,"publication_wall_deadline":150,
         "rlimit_cpu_soft":99,"rlimit_cpu_hard":100,"service_runtime_max_seconds":155,
         "memory_max_bytes":1<<30,"memory_swap_max_bytes":0,"cpu_quota_percent":100,
         "cpu_affinity":[5],"nice":15,"file_cap_bytes":FILE_CAP,
         "total_output_cap_bytes":TOTAL_CAP,"source_file_cap_bytes":131072,
         "instrumented_read_bytes":MAX_READ_BYTES,"instrumented_read_calls":MAX_READ_CALLS,
         "bank_helper_extra_read_bytes_bound":2*1789527,"no_rlimit_as_override":True},
         "fixed cold budget; no hidden VJP/LP or expanded quality menu")
    source_root = Path(TASK) / "source"
    need(set(spec["sources"]) == set(EXPECTED_SOURCE_PINS) | {"verify_cold_endpoints.py"},
         "cold entry, nine actual runtime helpers, three-origin adapter and invariance helper")
    for name, pin in sorted(spec["sources"].items()):
        need(pin["path"] == str(source_root / name) and pin["bytes"] <= 131072,
             "canonical complete cold source")
        if name in EXPECTED_SOURCE_PINS:
            need((pin["bytes"],pin["sha256"]) == tuple(EXPECTED_SOURCE_PINS[name]),
                 "exact unchanged actual codec/tree/assessment implementation")
        read_pin(pin)
    need(Path(__file__).resolve() == source_root / "verify_cold_endpoints.py",
         "pinned independent cold entrypoint")
    pin = spec["producer_input"]
    need(pin["path"] == PRODUCER_ROOT + "/INPUT.json"
         and pin["bytes"] == PRODUCER_INPUT_PIN["bytes"]
         and pin["sha256"] == PRODUCER_INPUT_PIN["sha256"], "frozen producer input")
    producer_spec = parse(read_pin(pin))
    need(producer_spec["schema"] == "neural-media-full-theta-phase1-video-top8.v1"
         and producer_spec["implementation"]["coefficient_geometry"] == GEOMETRY
         and producer_spec["task_root"] == PRODUCER_ROOT
         and producer_spec["science_output"] == PRODUCER_ROOT + "/actual_one"
         and tuple(producer_spec["train_ids"]) == TRAIN_IDS and producer_spec["eval_ids"] == []
         and producer_spec["checkpoint"]["sha256"] == EXPECTED_BASELINE,
         "same theta0 norm center, full93 proposal and retained quarter filter")
    sys.path.insert(0, str(source_root))
    need("round_context" not in sys.modules, "no preloaded unpinned current RoundContext")
    round_module = importlib.import_module("round_context")
    need(Path(round_module.__file__).resolve() == source_root / "round_context.py",
         "same pinned pure-data RoundContext adapter")
    round_state = round_module.admit(producer_spec, read_pin, parse, need)
    RUNTIME["round_identity"] = dict(round_state["identity"])
    need(producer_spec["anchor_checkpoint"]["sha256"] == current_anchor_sha256(),
         "current generation anchor resolved by the identical frozen RoundContext")
    need(spec["runtime"] == producer_spec["runtime"], "same frozen actual CPU numeric environment")
    admitted = spec["producer_actual"]
    need(set(admitted) == {"job_id","terminal","manifest","result"},
         "only complete normal actual records are dynamically bound")
    need(type(admitted["job_id"]) is str and 1 <= len(admitted["job_id"]) <= 128,
         "actual unique producer job identifier")
    for role, filename in (("manifest","ARTIFACT_MANIFEST.json"),("result","RESULT.json")):
        need(type(admitted[role]["bytes"]) is int and 0 < admitted[role]["bytes"] <= FILE_CAP,
             "complete producer result and manifest within fixed read cap")
        need(admitted[role]["path"] == PRODUCER_ROOT + "/actual_one/" + filename,
             "actual result path under exact producer namespace")
    need(admitted["terminal"]["path"] == TASK + "/inputs/PRODUCER_TERMINAL.original.json"
         and 0 < admitted["terminal"]["bytes"] <= 65536,
         "ROOT stages original terminal bytes only, in new cold inputs")
    original_terminal(read_pin(admitted["terminal"]), admitted["job_id"])
    manifest = parse(read_pin(admitted["manifest"]))
    need(manifest["publication_complete"] is True and manifest["fixed_menu_completed"] is True
         and manifest["all_files_created_exclusively"] is True
         and manifest["scientific_status"] == "COMPLETE_FIXED_VIDEO_TOP8_ONE_LP_THREE_ENDPOINTS",
         "cold test follows a complete actual fixed producer menu")
    files = {}
    total = 0
    for item in manifest["files"]:
        name = item["name"]
        need(type(name) is str and name and not name.startswith("/")
             and all(part not in ("", ".", "..") for part in name.split("/"))
             and name not in files and type(item["bytes"]) is int
             and 0 <= item["bytes"] <= 8<<20
             and type(item["sha256"]) is str and len(item["sha256"]) == 64,
             "complete unique producer publication table")
        files[name] = item
        total += item["bytes"]
    need(total == manifest["payload_bytes"] and total <= 512<<20,
         "producer output envelope is distinct from cold output cap")
    result_raw = read_pin(admitted["result"])
    need(result_raw == producer_file("RESULT.json", files), "manifest-bound complete producer result")
    result = parse(result_raw)
    need(result["schema"] == producer_spec["schema"]
         and result["input_sha256"] == PRODUCER_INPUT_PIN["sha256"]
         and result["status"] == manifest["scientific_status"]
         and result["fixed_menu_completed"] is True and result["publication_complete"] is True
         and result["all_quality_gate_positions"] == 288 and result["objective_arms_started"] == 0
         and result["heldout_contexts_loaded"] == 0 and result["cold_reloads_performed"] == 0
         and result["thetaF_label"] is None,
         "normal producer completion is not cold or all96 feasibility")
    for name in EXPECTED_SOURCE_PINS:
        old = producer_spec["sources"][name]
        need((old["bytes"],old["sha256"]) == tuple(EXPECTED_SOURCE_PINS[name]),
             "same pinned actual computations, no comparison to an alternate model")
    for role in ("bank_manifest","bank_root_normal","checkpoint","original_bundle","baseline_assessment",
                 "anchor_checkpoint","anchor_layout","anchor_assessment","retained_manifest"):
        read_pin(producer_spec[role])
    need(producer_spec["bank_manifest"]["sha256"] == BANK_SHA
         and producer_spec["original_bundle"]["sha256"] == BUNDLE_SHA
         and producer_spec["checkpoint"]["bytes"] == producer_spec["anchor_checkpoint"]["bytes"] == 3308492,
         "original complete data identities inherited from fixed input")
    bank = parse(read_pin(producer_spec["bank_root_normal"]))
    need(bank["normal"] is True and bank["metadata_only"] is True
         and bank["file_count"] == 145 and bank["total_bytes"] == 1789527
         and bank["root"] == producer_spec["bank_root"],
         "original bank complete bytes receipt; train semantic load only")
    executable = spec["runtime"]["python_executable"]
    executable_bytes = read_regular(os.path.realpath(sys.executable), executable["bytes"])
    need(str(Path(sys.executable)) == executable["path"] and sha(executable_bytes) == executable["sha256"]
         and len(executable_bytes) == executable["bytes"]
         and platform.python_implementation() == "CPython" and platform.python_version() == "3.12.3"
         and platform.system() == "Linux", "same original actual interpreter")
    RUNTIME.update(python_executable=sys.executable, python_version=sys.version,
                   python_binary_sha256=sha(executable_bytes), cgroup=cgroup_admission([5]))
    need(resource.getrlimit(resource.RLIMIT_AS) == (resource.RLIM_INFINITY,resource.RLIM_INFINITY),
         "real cgroup limit without changing original address-space environment")
    resource.setrlimit(resource.RLIMIT_CPU,(99,100))
    signal.signal(signal.SIGALRM,alarm)
    signal.signal(signal.SIGXCPU,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(0.001,FINAL_WALL-(time.monotonic()-START)))
    for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
        os.environ[name] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.dont_write_bytecode = True
    sys.path.insert(0,str(source_root))
    check()
    torch = importlib.import_module("torch")
    need(torch.__version__ == spec["runtime"]["torch_version"] == "2.14.1+cpu",
         "same actual CPU Torch")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    need(torch.get_num_threads() == torch.get_num_interop_threads() == 1,
         "one deterministic cold runtime thread")
    modules = {"torch":torch, "round_context":round_module, "round_state":round_state}
    for name in ("neural_media_codecs","neural_media_model","neural_media_tree","recursive_ndu_adjoint",
                 "neural_ndu_bridge","worker_helpers","empirical_entropic_interval",
                 "actual_ndu_assessment","shared_ndu_step","video_invariance"):
        check()
        need(name not in sys.modules or Path(sys.modules[name].__file__).resolve() == source_root/(name+".py"),
             "no alternate project import")
        module = importlib.import_module(name)
        need(Path(module.__file__).resolve() == source_root/(name+".py"), "loaded exact cold helper")
        modules[name] = module
    RUNTIME.update(torch_version=torch.__version__,threads=1,interop_threads=1,
                   deterministic_algorithms=torch.are_deterministic_algorithms_enabled())
    WRITER.json("ADMISSION.json", {"schema":SCHEMA,"input_sha256":input_sha,"input_bytes":len(raw_input),
        "producer_actual":admitted,"producer_input":pin,"runtime":RUNTIME,"menu":MENU,
        "budget":spec["budget"],"input_pins":dict(READS),
        "new_models_or_candidates_created":False,"gradient_or_solver_modules_imported":False})
    return producer_spec, files, result, modules


def cold_parameter_receipt(raw, layout, original_raw, anchor_raw, original_layout, old_edit, label, support, modules):
    media, step, assessment = (modules[k] for k in (
        "neural_media_model","shared_ndu_step","actual_ndu_assessment"))
    need(len(raw) == 3308492 and {**original_layout,"sha256":sha(raw)} == layout,
         "complete original sixteen-block layout, candidate checksum only differs")
    words = 0
    for (value,) in struct.iter_unpack("<f",raw):
        need(math.isfinite(value) and -4 <= value <= 4, "all serialized candidate words finite and box4")
        words += 1
    need(words == 827123, "complete serialized candidate parameter count")
    declared = old_edit["selected_support_indices"]
    writes = old_edit["nonzero_direction_write_indices"]
    need(declared == support and len(support) == 816
         and type(writes) is list and writes == sorted(set(writes))
         and all(type(k) is int for k in writes) and set(writes) <= set(support)
         and old_edit["exact_zero_direction_copy_including_negative_zero"] is True,
         "complete declared sparse support and bounded write set")
    cursor = 0
    for index in writes+[827123]:
        need(raw[4*cursor:4*index] == anchor_raw[4*cursor:4*index],
             "cold every nonupdated word copied from full93, including negative zero")
        cursor = index+1
    COUNTS["algorithm_nonupdated_byte_ranges"] = COUNTS.get("algorithm_nonupdated_byte_ranges",0)+len(writes)+1
    protected = []
    for left, right, name in PROTECTED:
        part = raw[4*left:4*right]
        need(part == original_raw[4*left:4*right], "all protected original bytes including signed zero")
        protected.append({"name":name,"offset_words":left,"parameter_words":right-left,
                          "original_sha256":sha(part),"byte_identical":True})
    recomputed = step.exact_parameter_edit(original_raw,raw)
    squared = int(recomputed["squared_edit_units_2pow_minus298"])
    recomputed.update(actual_L2_at_most_one_eighth=squared*64 <= 1<<298,
                     actual_L2_squared=assessment.pair(F(squared,1<<298)),
                     actual_post_F32_edit_checked=True,nominal_step_radius_is_pre_F32=True,
                     protected_parameter_blocks_byte_identical=True,
                     protected_parameter_words=291920,free_parameter_words=535203,
                     algorithm_support_words=816,algorithm_nonupdated_words_copied_from_proposal=True,
                     algorithm_actual_write_words=len(writes))
    need(old_edit["baseline_sha256"] == EXPECTED_BASELINE
         and old_edit["proposal_anchor_sha256"] == current_anchor_sha256()
         and old_edit["filter_reference_sha256"] == filter_reference_sha256()
         and old_edit["candidate_sha256"] == sha(raw)
         and old_edit["lambda_f64_hex"] == struct.pack("<d",dict(LAMBDAS)[label]).hex()
         and old_edit["edit"] == recomputed and old_edit["protected_blocks"] == protected,
         "exact independent actual norm/protection agrees with complete producer receipt")
    COUNTS["candidate_parameter_words_checked"] = COUNTS.get("candidate_parameter_words_checked",0)+words
    COUNTS["actual_norm_comparisons"] = COUNTS.get("actual_norm_comparisons",0)+1
    return recomputed

def run(producer_spec, files, producer_result, modules):
    assessment, media, torch = (modules[k] for k in ("actual_ndu_assessment","neural_media_model","torch"))
    initial_rng = bytes(torch.get_rng_state().tolist())
    original_raw = read_pin(producer_spec["checkpoint"])
    anchor_raw = read_pin(producer_spec["anchor_checkpoint"])
    layout, floors, _originals = original_bundle(read_pin(producer_spec["original_bundle"]),assessment)
    anchor_layout = parse(read_pin(producer_spec["anchor_layout"]))
    need(sha(original_raw) == EXPECTED_BASELINE and sha(anchor_raw) == current_anchor_sha256()
         and {**layout,"sha256":current_anchor_sha256()} == anchor_layout,
         "cold original radius origin and generation anchor retain exact distinct identities")
    for left, right, _name in PROTECTED:
        need(anchor_raw[4*left:4*right] == original_raw[4*left:4*right],
             "retained protected bytes equal original theta0")
    baseline = parse(read_pin(producer_spec["baseline_assessment"]))
    anchor = parse(read_pin(producer_spec["anchor_assessment"]))
    WRITER.json("ORIGINAL_TRAIN_FLOORS.json",{
        "mapping_sha256":"f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5",
        "context_ids":list(TRAIN_IDS),"floors":[[assessment.pair(v) for v in row] for row in floors],
        "threshold_changes":False})
    train, train_inputs = load_training_packets(producer_spec,modules)
    anchors = load_anchors(producer_spec,train,anchor,modules)
    anchor_status = quality_status(anchor,baseline,floors,modules)
    previous = modules["round_context"].reference(
        modules["round_state"], quality_status(baseline, baseline, floors, modules), need)
    need(anchor_status == modules["round_state"]["endpoint"]["quality"]
         and sum(r["original_kappa_pass"] for r in anchor_status["rows"]) ==
             previous["proposal_origin_kappa_pass_count"]
         and anchor_status["all96_original_kappa_pass"] is False,
         "cold proposal quality equals rejected full93; quarter filter stays separate")
    frozen_raw = producer_file("CANDIDATES_FROZEN.json",files)
    frozen = parse(frozen_raw)
    need(frozen["schema"] == "three-anchored-LP-F32-endpoints-before-actual-selection.v1"
         and frozen["all_three_checkpoints_frozen_before_first_new_actual_tree"] is True
         and frozen["original_theta0"] == producer_spec["checkpoint"]
         and frozen["proposal_anchor"] == producer_spec["anchor_checkpoint"]
         and frozen["anchor_assessment"] == producer_spec["anchor_assessment"]
         and frozen["fixed_menu"] == producer_spec["menu"]
         and frozen["train_context_ids"] == list(TRAIN_IDS) and frozen["eval_loaded"] is False
         and set(frozen["candidates"]) == {label for label,_ in LAMBDAS},
         "all three original frozen candidates precede cold evaluation")
    need(producer_result["candidates_frozen"] == files["CANDIDATES_FROZEN.json"],
         "producer result binds same entire three-candidate menu")
    model_check = parse(producer_file("PARENT_EXACT_MODEL_CHECK.json",files))
    need(model_check == frozen["exact_model_check"]
         and model_check["actual_endpoints_run_even_if_either_proxy_flag_is_false"] is True,
         "two recorded model flags retained as diagnostics, never cold gate shortcuts")
    proposal = parse(producer_file("ANCHORED_PROPOSAL.json",files))
    basis = parse(producer_file("FRESH_BASIS_AND_MATRIX.json",files))
    need(proposal["basis_report"] == files["FRESH_BASIS_AND_MATRIX.json"]
         and basis["schema"] == "current-video-null-48-basis-and-matrix.v1"
         and basis["coefficient_geometry"] == proposal["composition"]["coefficient_geometry"]
             == model_check["coefficient_geometry"] == GEOMETRY
         and basis["proposal_origin_sha256"] == current_anchor_sha256()
         and len(basis["basis"]) == 48,"same complete declared finite sparse family")
    pixels,support = [],[]
    for i,column in enumerate(basis["basis"]):
        pixel = column["video_output_row"]
        need(type(pixel) is int and 0 <= pixel < 12288 and column["row"] == i,
             "complete declared video output positions")
        indices = list(range(618227+16*pixel,618227+16*(pixel+1)))+[814835+pixel]
        need(column["indices"] == indices,"actual shared head3 layout, not arbitrary coordinates")
        pixels.append(pixel); support.extend(indices)
    support.sort()
    need(len(set(pixels)) == 48 and len(set(support)) == 816
         and proposal["composition"]["support_indices"] == support,"complete disjoint sparse support")
    comparisons, endpoints = [], {}
    for label, _lambda in LAMBDAS:
        check()
        PROGRESS.update(stage="cold_checkpoint_load",label=label)
        saved = frozen["candidates"][label]
        expected_names = {"checkpoint":f"checkpoints/{label}.f32le",
                          "layout":f"checkpoints/{label}.layout.json",
                          "edit_file":f"checkpoints/{label}.edit.json"}
        for role, name in expected_names.items():
            need(saved[role] == files[name], "exact frozen file identity for each candidate")
        raw = producer_file(expected_names["checkpoint"],files)
        loaded_layout = parse(producer_file(expected_names["layout"],files))
        edit_document = parse(producer_file(expected_names["edit_file"],files))
        edit = cold_parameter_receipt(raw,loaded_layout,original_raw,anchor_raw,layout,edit_document,label,support,modules)
        need(edit == saved["edit"], "frozen candidate exact norm receipt")
        candidate = media.from_checkpoint(raw,loaded_layout)
        need(candidate.checkpoint() == (raw,loaded_layout),
             "fresh process loads complete candidate bytes, no stale soft graph or optimizer")
        with torch.no_grad():
            cohort, _, archives = actual_cohort(label,"train",candidate,train,modules,sha(raw),historical=anchors)
        complete_tree_matches = []
        for c, pin in enumerate(archives):
            name = f"trees/{label}/train/{c:02d}.zip"
            old_bytes = producer_file(name,files)
            new_bytes = read_created(pin)
            need(pin == files[name] and new_bytes == old_bytes,
                 "complete cold TREE/CALLS/76-media ZIP is byte-identical to actual producer")
            COUNTS["cold_context_exact_matches"] += 1
            complete_tree_matches.append({"context":c,"archive":pin,"whole_bytes_equal":True})
        structure = structural_report(cohort,anchors,modules)
        structure_pin = WRITER.json(f"structures/{label}.json",structure)
        need(read_created(structure_pin) == producer_file(f"structures/{label}.json",files),
             "all-cohort root and child public equivalence classes and actual cell flags agree")
        actual = assess_endpoint(label,cohort,modules,floors)
        assessment_name = f"assessments/{label}-train.json"
        assessment_pin = next(p for p in WRITER.entries if p["name"] == assessment_name)
        need(read_created(assessment_pin) == producer_file(assessment_name,files),
             "entire new exact three-law/three-profile/quality assessment matches")
        status = quality_status(actual,baseline,floors,modules)
        invariance = modules["video_invariance"].finish(label,cohort,actual,anchor)
        invariance.update(proposal_origin_sha256=current_anchor_sha256(),
                          filter_reference_sha256=filter_reference_sha256())
        invariance_pin = WRITER.json("invariance/"+label+".json",invariance)
        need(read_created(invariance_pin) == producer_file("invariance/"+label+".json",files),
             "whole actual first-feedback, state, actor, nonvideo and three-law invariance data")
        endpoint = {"checkpoint":saved["checkpoint"],"layout":saved["layout"],
                    "edit":edit,"quality":status,"structure":structure,
                    "comparison":assessment.comparison(baseline,actual),
                    "comparison_to_current_anchor":assessment.comparison(anchor,actual),
                    "archives":archives,"structure_file":structure_pin,
                    "video_invariance_file":invariance_pin,
                    "video_invariance_condition_pass":invariance["all_conditional_invariance_checks_pass"]}
        expected_endpoint = producer_file(f"endpoints/{label}.json",files)
        need(canonical(endpoint) == expected_endpoint,
             "entire independently reconstructed endpoint, including all96 unavailable positions")
        endpoint_pin = WRITER.json(f"endpoints/{label}.json",endpoint)
        endpoints[label] = endpoint
        comparisons.append({"label":label,"checkpoint":saved["checkpoint"],"layout":saved["layout"],
            "independent_actual_edit":edit,"all8_complete_archives":complete_tree_matches,
            "full_assessment":assessment_pin,"full_structure":structure_pin,"full_endpoint":endpoint_pin,
            "full_video_invariance":invariance_pin,
            "all_original_96_kappa_pass":status["all96_original_kappa_pass"],
            "all_complete_producer_bytes_equal":True})
        need(candidate.checkpoint() == (raw,loaded_layout),"cold inference never edits candidate")
        del candidate,raw,loaded_layout,cohort,actual,old_bytes,new_bytes,expected_endpoint
        gc.collect()

    need(COUNTS["actual_trees_entered"] == COUNTS["actual_trees_returned"] == 24
         and COUNTS["cold_context_exact_matches"] == 24
         and COUNTS["cohort_assessments"] == COUNTS["legacy_enclosures"] == 3
         and COUNTS["bank_splits_loaded"] == 1 and COUNTS["bank_codec_decodes"] == 64
         and COUNTS["bank_codec_decodes_entered"] == COUNTS["bank_codec_decodes_returned"] == 64
         and COUNTS["snapshot_count"] == 24 and COUNTS["reconstructed_node_laws"] == 216
         and COUNTS["candidate_parameter_words_checked"] == 2481369
         and COUNTS["actual_norm_comparisons"] == 3, "complete fixed cold menu, no selected-only shortcut")
    for name, expected in {"initial":24,"advance":192,"policy":216,"head":1824}.items():
        need(COUNTS["model_"+name+"_entered"] == COUNTS["model_"+name+"_returned"] == expected,
             "complete actual cold model call menu")
    for name in ("emit","decode","feedback","quality"):
        need(COUNTS["codec_"+name+"_entered"] == COUNTS["codec_"+name+"_returned"] == 1824,
             "complete actual cold codec menu")
    positions = sum(len(item["quality"]["rows"]) for item in endpoints.values())
    available = sum(row["available"] for item in endpoints.values() for row in item["quality"]["rows"])
    need(positions == 288 and COUNTS.get("exact_quality_rows", 0) == available,
         "all 288 fixed quality positions, no unavailable-to-zero conversion")
    decision = restoration_decision(modules["round_state"]["filter_endpoint"]["quality"],endpoints,modules,model_check)
    decision["all_candidates_frozen"] = files["CANDIDATES_FROZEN.json"]
    need(canonical(decision) == producer_file("TRAIN_DECISION_FROZEN.json",files),
         "exact original H/S filter and ranking, with no surrogate or NDU replacement")
    WRITER.json("TRAIN_DECISION_FROZEN.json",decision)
    need(producer_result["selected_restoration_label"] == decision["selected_restoration_label"]
         and producer_result["restoration_status"] == decision["restoration_status"]
         and producer_result["selected_common_feasible_label_pending_cold"] ==
             decision["selected_common_feasible_label_pending_cold"],
         "complete selection linkage to original producer result")
    WRITER.json("COLD_COMPARISONS.json",{"schema":SCHEMA,"all_three":comparisons,
        "original_theta0_sha256":EXPECTED_BASELINE,"generation_anchor_sha256":current_anchor_sha256(),
        "filter_reference_sha256":filter_reference_sha256(),
        "model_flags_recomputed_here":False,"model_flags_do_not_veto_actual_cold_menu":True})
    need(bytes(torch.get_rng_state().tolist()) == initial_rng,"no Torch random draw")
    modules["worker_helpers"].unchanged(Path(producer_spec["bank_root"]),train_inputs)
    need(len(train_inputs) == 72,"complete original train-only semantic file set")
    for path, pin in list(READS.items()):
        check()
        read_pin({"path":path,**pin})
    for pin in list(WRITER.entries):
        check()
        read_created(pin)
    WRITER.json("INPUT_OUTPUT_POSTIMAGES.json",{
        "complete_input_postimages":dict(READS),"train_file_postimages":train_inputs,
        "all_created_pre_manifest_files_read_back":True,"whole_bytes_equal":True,
        "instrumented_read_counters":dict(IO_COUNTS),"bank_helper_reads_accounted_separately":True,
        "original_checkpoint_and_all_producer_files_read_only":True})
    PROGRESS.update(stage="complete_all_three_cold_endpoints")
    return {"status":"COMPLETE_THREE_JOINT_F64_ENDPOINT_COLD_RECONSTRUCTIONS",
        "fixed_menu_completed":True,"all_three_complete_checkpoints_reloaded":True,
        "all24_complete_archives_byte_identical":True,
        "all3_entire_rational_assessments_byte_identical":True,
        "all3_entire_endpoint_records_byte_identical":True,
        "all3_entire_video_invariance_reports_byte_identical":True,
        "all_nonupdated_candidate_words_copied_from_full93":True,
        "basis_or_direction_derivation_not_reexecuted":True,
        "entire_original_training_decision_byte_identical":True,
        "selected_restoration_label":decision["selected_restoration_label"],
        "restoration_status":decision["restoration_status"],
        "all_original_kappa_feasible_labels":decision["all_scientifically_common_original_kappa_feasible_labels"],
        "common_feasible_label_after_cold_pending_ROOT":decision["selected_common_feasible_label_pending_cold"],
        "thetaF_label":None,"ROOT_independent_final_reception_required":True,
        "producer_result_pin":files["RESULT.json"],"cold_comparisons":comparisons,
        "quality_gate_positions":positions,"available_quality_positions":available,
        "new_VJP_calls":0,"new_Gram_contractions":0,"new_norm_kernel_calls":0,"new_solver_calls":0,
        "candidate_generations":0,"heldout_contexts":0,"objective_arms_started":0,
        "foundation_encoder_calls":0,"original_thirteen_F32_numeric_failures_reclassified":False,
        "native_derivative_Gram_direction_or_weakdual_independently_reproved":False,
        "same_pinned_actual_codec_and_assessor_algorithms_reexecuted_in_clean_process":True,
        "independent_data_receiver_remains_separate_from_this_cold_reconstruction":True,
        "no_global_optimality_or_training_success_claim":True,"deployment_accepted":False}


def main():
    global WRITER
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",required=True)
    parser.add_argument("--input-sha256",required=True)
    args = parser.parse_args()
    need(args.input == TASK+"/INPUT.json" and len(args.input_sha256) == 64,
         "fixed explicit cold input contract")
    raw_input = read_regular(args.input,65536)
    need(sha(raw_input) == args.input_sha256,"ROOT-bound complete cold input")
    spec = parse(raw_input)
    READS[args.input] = {"bytes":len(raw_input),"sha256":sha(raw_input)}
    WRITER = Writer(Path(TASK)/"actual_one")
    result, code = {}, 1
    try:
        producer_spec, files, producer_result, modules = admit(spec,raw_input,args.input_sha256)
        result = run(producer_spec,files,producer_result,modules)
        code = 0
    except Exception as error:
        result = {"status":"INCOMPLETE_OR_MISMATCHED_COLD_MENU","fixed_menu_completed":False,
            "exception_type":type(error).__name__,"exception":str(error),
            "resource_failure":isinstance(error,Limited),"traceback":traceback.format_exc(limit=12),
            "original_producer_result_reclassified":False,"thetaF_label":None,
            "no_retry_or_omitted_candidate_success":True}
    try:
        WRITER.json("PROGRESS_FINAL.json",{"progress":PROGRESS,"counters":dict(COUNTS),
                                         "read_counters":dict(IO_COUNTS)},final=True)
        RUNTIME["actual"] = {"wall_seconds":time.monotonic()-START,"cpu_seconds":whole_cpu_seconds(),
            "parent_cpu_seconds":time.process_time()-CPU_START,
            "reaped_children_cpu_seconds":resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+
                                          resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
            "whole_cgroup_cpu_stat":cgroup_cpu_snapshot(),
            "peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            "scope":"complete unique cold cgroup; no child started; before final serialization"}
        WRITER.json("RUNTIME.json",RUNTIME,final=True)
        result.update(schema=SCHEMA,input_sha256=args.input_sha256,counters=dict(COUNTS),
                      read_counters=dict(IO_COUNTS),publication_complete=True)
        WRITER.json("RESULT.json",result,final=True)
        WRITER.json("ARTIFACT_MANIFEST.json",{
            "schema":"complete-normal-or-failure-cold-prefix.v1","files":list(WRITER.entries),
            "payload_bytes":WRITER.bytes,"scientific_status":result["status"],
            "fixed_menu_completed":result["fixed_menu_completed"],"publication_complete":True,
            "all_files_created_exclusively":True},final=True)
    except Exception as error:
        print(canonical({"status":"INCOMPLETE_COLD_PUBLICATION","scientific_status":result.get("status"),
              "publication_complete":False,"exception_type":type(error).__name__,"exception":str(error),
              "known_files":WRITER.entries}).decode("ascii"),end="",flush=True)
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
    print(canonical({"status":result["status"],"exit_code":code,"publication_complete":True,
                     "files":len(WRITER.entries),"bytes":WRITER.bytes}).decode("ascii"),end="",flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
