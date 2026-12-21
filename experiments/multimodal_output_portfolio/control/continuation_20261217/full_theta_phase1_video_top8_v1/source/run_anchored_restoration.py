"""One fresh joint-F64 restoration round with one isolated data LP.

Full93 is the fixed proposal origin only; the retained quarter supplies H/S.
Every final parameter distance is measured from original theta0. ROOT alone runs science.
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
import subprocess
import sys
import time
import traceback
import zipfile

START, CPU_START = time.monotonic(), time.process_time()
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-top8-v1"
SCHEMA = "neural-media-full-theta-phase1-video-top8.v1"
WORK_CPU, WORK_WALL, FINAL_CPU, FINAL_WALL = 180, 240, 189, 250
FILE_CAP, TOTAL_CAP, RESERVE = 8 << 20, 512 << 20, 8 << 20
EXPECTED_BASELINE = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FUNCTIONAL_SEED = "d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b"
CGROUP_CPU_FILE = None
BANK_SHA = "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c"
BUNDLE_SHA = "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"
TRAIN_IDS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
LAMBDAS = (("lambda_1", 1.0), ("lambda_1_2", 0.5), ("lambda_1_4", 0.25))
READS, PROGRESS, COUNTS = {}, {"stage": "admission"}, {"checks": 0, "actual_trees_entered": 0,
    "actual_trees_returned": 0, "cohort_assessments": 0, "local_evaluations": 0,
    "inverse_calls": 0, "inverse_comparisons": 0, "legacy_enclosures": 0,
    "bank_splits_loaded": 0, "bank_codec_decodes": 0, "cold_context_exact_matches": 0}
WRITER, RUNTIME, PROPOSAL_PROGRESS = None, {}, {}


EXPECTED_SOURCE_PINS = {"actual_ndu_assessment.py":[21617,"7c30a83f70bf22f46fe484d0c86342fb9d3dffc3b6c027aa4fe36f058288121d"],"empirical_entropic_interval.py":[8862,"bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a"],"neural_media_codecs.py":[11489,"628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36"],"neural_media_model.py":[42699,"4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8"],"neural_media_tree.py":[24665,"d16dfa15cbf24f548c3d83e1c9339c80585230cd53c4a472a749c68138e5f97d"],"neural_ndu_bridge.py":[8779,"d4afc85ea18350bbc712fe5e8224efa8369e6b99da2a29a084f77c4a9262e9e6"],"recursive_ndu_adjoint.py":[8999,"25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71"],"shared_ndu_step.py":[25353,"dfac038e23e2a509ceef3d93f55d16519545cc071bbe71b34ae822f5ac8dae13"],"worker_helpers.py":[53465,"069d711801229621e14fe8fea7483cba9ca2fd274276c44fbc6f00a88e26f165"],"anchored_feedback.py":[5060,"310cb6d7df7d0d56b3f41e5531b2e113c4a684394d7a1dc704bcbea43c6c4ade"],"anchored_restoration_proxy.py":[12694,"9b4e9e29fc8427f37c8bcb3766d00e45fdbd6fb8363a25e01d61768e8714619b"],"anchored_norm_matrix.py":[28488,"d02475ed5272d7877b8544c9feece2892b18a66705da4769eb44198b13325a06"],"solve_anchored_lp.py":[47374,"283a4c51f22878d9cc205a310ae230ab02cfa09ebd9a25151bed56518c0904b3"],"joint_ndu_bundle.py":[44318,"e32e530bb0e9e3d43a52f053f08bea5ff1a48213a08bbed580abe86ff7a7766c"],"primal32_adjoint64.py":[15952,"872b737df26369a8a61d6dcbf534914849a836fbd55abcd5357fc8144941d73f"],"round_context.py":[17536,"190b155bb3ac8e9cc56f8df3535ea4944c02ce659fac989b863d30f27175333b"],"video_invariance.py":[6276,"37fdce79f7af4df55d76e473ff02733a35436925f9b095cad86386c5d2f95def"],"anchored_radius.py":[31667,"2cc9272e5ba1fd7b80886d6423ceaa694058b38ffa4968a46e29e17a70196a9c"],"fixed_cell_quality.py":[4769,"9a88249b9f38e35adaaaf2946b9faebc37db665e5a9b730672b26143c4f0653f"]}
IMPLEMENTATION = {"fresh_VJP_rows":48,"new_sparse_video_basis_columns":48,"all_new_Gram_entries":2304,"original_theta0_radius_origin":True,"proposal_origin":"rejected_full93","filter_reference":"ROOT_retained_quarter","nominal_radius_rule":"(127-ceil(1024*sqrt(cold_exact_full93_edit_squared)))/1024","native_gradient_dtype":"F64_continuous_lift","full_native_gradient_bytes":317615232,"canonical_public_alias_tensors_shared":True,"first_views_from_charged_quality_graphs":16,"first_view_parameters_per_row":17,"exact_RREF_single_canonical_null":True,"basis_shift_range":[0,32],"norm_fixtures":8,"norm_fixture_square_terms":136,"maximum_basis_norm_trials":1584,"basis_exact_product_division_cap":200000,"exact_fraction_bit_cap":32768,"composition_exact_square_terms":816,"selected_output_rows":48,"support_words":816,"score_native_rows":[16,17],"score_F64_products":417792,"Gram_F64_products":39168,"full_native_reads_for_basis":50,"full_native_bytes_for_basis":330849200,"only_nonzero_direction_support_words_updated":True,"all_other_F32_words_original_copy":True,"one_existing_isolated_SciPy_child":True,"whole_parent_child_cgroup_CPU_budget":True,"actual_joint64_v3_reception_required":True,"old_VJP_or_Gram_reuse":False,"old_empirical_reserve_reused":False,"legacy_proxy":"fixed_origin_leaf_masses_full_media_feedback_chain","phase_entries":{"admission":1,"data_load":1,"radius":1,"proxy":1,"proposal":1,"basis_row":48,"norm":56,"gram":1,"model_build":1,"lp_child":1,"model_check":1,"direction_composition":1,"native_read":50,"endpoint_freeze":1,"endpoint":3,"postimage":1},"complete_boundary_events":338,"boundary_event_capacity":512,"observation_JSON_cap_bytes":1048576,"CPU_placement_must_be_ROOT_frozen_before_dispatch":True,"thetaF_requires_separate_full_three_checkpoint_cold_receipt":True,"RoundContext_required":True,"F32_primal_matches_current_cold_archive_commitments":True,"historical_full_forward_container_is_new_primal_gate":False,"historical_functional_seed_sha256":"d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b","independent_norm_receipt_kind":"cold_verified_rejected_full93_original_origin_norm","current_literal_whole_cohort_derived":True,"invariance_sidecar_not_an_added_original_gate":True,"coefficient_geometry":{"kind":"sum_largest_absolute","dimension":48,"k":8,"old_L1_subset":True,"disjoint_basis_required":True,"original_radius_multiplier":1},"LP_variables":98,"LP_constraint_rows":244,"LP_raw_primal_products":23912,"LP_max_counted_rational_products":38792,"parent_coefficient_square_terms":48,"composition_coefficient_square_terms":48}
SELECTION = {"rank": ["exact_max_original_kappa_deficit", "exact_sum_original_kappa_deficit", "exact_F32_edit_squared_norm", "fixed_lambda_order"], "target": "original_kappa", "baseline_nonregression_all96": False, "text_equalities_actual": True, "text_adapter_four_blocks_byte_identical": True, "domain_and_complete_required": True, "actual_edit_L2_at_most": ["1", "8"], "filter_fraction": ["1", "16"], "filter": "H<=Hbar and (H<=(15/16)*Hbar or S<=Sbar-Hbar/16)", "proxy_exact_and_upper_rhs_checks_reported_separately": True, "proxy_model_pass_required_for_actual_assessment": False, "proxy_model_pass_required_for_actual_selection": False, "cross_cell_actual_validated_candidate_may_be_retained": True, "CELL_EXIT_and_PARTITION_CHANGED_reported_separately": True, "NDU_used_for_restoration_selection": False, "eval_loaded": False, "objective_arms_started": 0, "automatic_adoption": False, "filter_reference": "ROOT_retained_quarter_distinct_from_proposal_full93", "total_edit_reference": "original_theta0", "heldout_or_NDU_used_for_ranking": False}
LP_OPTIONS = {"maxiter": 10000, "time_limit": 4, "presolve": True, "dual_feasibility_tolerance": 1e-10, "primal_feasibility_tolerance": 1e-10, "simplex_dual_edge_weight_strategy": "steepest-devex", "disp": False, "threads": 1, "parallel": False, "small_matrix_value": 1e-12}
LP_CAPS = {"work_cpu_seconds":12,"work_wall_seconds":20,"publish_cpu_seconds":15,"publish_wall_seconds":25,"rlimit_cpu_soft":15,"rlimit_cpu_hard":16,"address_space_bytes":1073741824,"source_bytes":131072,"input_json_bytes":65536,"single_input_bytes":2097152,"input_bytes_two_pass_total":8388608,"single_output_bytes":1048576,"total_output_bytes":4194304,"checks":500000,"rational_multiply_terms":38792,"solver_calls":1}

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
    EXPECTED = {"admission": 1, "data_load": 1, "radius": 1, "proxy": 1, "proposal": 1, "basis_row": 48, "norm": 56, "gram": 1, "model_build": 1, "lp_child": 1, "model_check": 1, "direction_composition": 1, "native_read": 50, "endpoint_freeze": 1, "endpoint": 3, "postimage": 1}
    EVENT_CAP = 512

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
                or len(self.events) != 338):
            raise ValueError("complete fixed observation menu required for normal publication")

    def report(self):
        return {
            "schema": "anchored-feedback-round-raw-phase-observations.v1",
            "raw_origin": self.origin, "raw_publication_snapshot": self.snapshot(),
            "expected_phase_entries": dict(self.EXPECTED), "event_capacity": self.EVENT_CAP,
            "expected_complete_boundary_events": 338,
            "entered": dict(self.entered), "closed": dict(self.closed), "normal": dict(self.normal),
            "open_phases": list(self.stack), "recording_errors": list(self.recording_errors),
            "recording_failed": self.recording_failed,
            "events": list(self.events), "events_are_raw_cumulative_observations": True,
            "clock_and_rusage_values_used_for_candidate_or_control_selection": False,
            "no_old_phase_timings_reconstructed": True,
            "resource_scope": "RUSAGE_SELF snapshots are inclusive; child and common-cgroup totals are separate",
        }


OBSERVATIONS = None  # Constructed inside main, never by a module-level trial loop.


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


MENU = {"train_contexts":8,"eval_contexts":0,"parameter_words":827123,"policy_words":115,"restoration_rounds":1,"gradient_dtype":"native_f64le","coefficient_columns":48,"endpoint_labels":["lambda_1","lambda_1_2","lambda_1_4"],"endpoint_lambda":["1","1/2","1/4"],"actual_trees":24,"soft_graphs":8,"proxy_head_calls":608,"actual_head_calls":1824,"exact_endpoint_cohorts":3,"quality_rows":288,"original_quality_rows_per_law":32,"law_names":["continuous_q","fine64_q","legacy_hamilton16"],"profile_names":["mean","recursive_mean_variance","implicit_cubic_q8over9"],"cold_reconstructions":0,"objective_arms_started":0,"foundation_encoder_forwards":0,"RNG_draws":0,"automatic_additional_rounds":0,"reused_quality_VJP_rows":0,"new_quality_VJP_rows":48,"new_Gram_contractions":2304,"new_norm_functional_fixtures":8,"new_solver_calls":1,"reused_original_basis_scales":0,"reported_baseline_difference_rows_per_law":32,"protected_parameter_words":291920,"free_parameter_words":535203,"text_frozen_blocks":4,"extra_hard_nonregression_rows":0,"exact_saved_model_primal_multiply_terms":4608,"previous_independent_reference_coordinates":192,"previous_model_or_codec_replays":0,"LP_artifact_files":8,"feedback_forward_calls":48,"feedback_backward_calls":288,"single_isolated_LP_process":1,"fresh_native_dtype_block_assertions":768,"native_row_bytes":6616984,"native_total_bytes":317615232,"quality_forward_containers":8,"quality_forward_container_bytes":29182848,"quality_forward_segments":1696,"new_LP_model_compact_basis_provenance":True,"cold_reconstructions_in_separate_contract":24,"new_sparse_basis_norm_families":48,"algorithm_selected_video_words":816,"algorithm_copied_words":826307,"native_file_read_calls_before_postimages":50,"native_file_postimage_read_calls":48,"native_file_bytes_read_total":648464432,"first_private_views":16,"exact_RREF_calls":1,"canonical_nullvectors":1,"score_F64_products":417792,"new_Gram_F64_products":39168,"basis_shift_trials_per_column_at_most":33,"sparse_norm_fixture_terms":136,"sparse_child_norm_terms":816,"invariance_contexts":24,"invariance_payload_positions":1824,"invariance_nonvideo_positions":1368,"invariance_first_feedback_positions":192,"invariance_state_actor_positions":216,"invariance_leaf_mass_pairs":5256,"modality_names":["text","image","audio","video"],"new_unbuffered_full_step_target":True,"old_empirical_reserve_reused":False,"coefficient_geometry":{"kind":"sum_largest_absolute","dimension":48,"k":8,"old_L1_subset":True,"disjoint_basis_required":True,"original_radius_multiplier":1},"LP_variables":98,"LP_constraint_rows":244,"parent_coefficient_square_terms":48,"composition_coefficient_square_terms":48}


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

def load_joint_anchors(spec, train, anchor_assessment, anchors, modules):
    """Derive the complete current literal cohort, then bind the unchanged joint API."""
    api, context_module = modules["joint_ndu_bundle"], modules["round_context"]
    state = modules["round_state"]
    endpoint = state["endpoint"]
    root_members, child_members = {}, {}
    for context, reference in enumerate(anchors):
        root_members.setdefault(reference["root_key"], []).append(context)
        groups, _ = modules["shared_ndu_step"].public_skeleton(reference)
        expected_leaf_groups = (tuple(range(1,19)),) + tuple(
            tuple(range(1+9*n,10+9*n)) for n in range(2,8))
        need(tuple(tuple(g) for g in groups) == expected_leaf_groups,
             "UNSUPPORTED_PUBLIC_COHORT: compare public_skeleton leaf groups, not branch indices")
        for n, branch in enumerate(reference["branches"]):
            child_members.setdefault(branch["public_key"], []).extend(
                [context, leaf] for leaf in range(1+9*n, 10+9*n))
    roots, children = list(root_members.values()), list(child_members.values())
    cross = [members for members in children if len({c for c,_ in members}) > 1]
    need(roots == [[c] for c in range(8)] and not cross
         and roots == endpoint["structure"]["after_root_context_classes"]
         and children == endpoint["structure"]["after_global_child_members"],
         "UNSUPPORTED_PUBLIC_COHORT or cold partition mismatch; flags alone are insufficient")
    joint_anchors = []
    for context, original_pin in enumerate(spec["anchor_trees"]):
        name = state["entry"]["all8_complete_archives"][context]["archive"]["name"]
        pin = dict(original_pin, name=name)
        received = context_module.leaf_record(
            state, anchor_assessment, pin, anchors[context], context, train[context]["video_id"], need)
        joint_anchors.append(api.admit_archive_context(
            read_pin(pin), pin, train[context], received, context, current_anchor_sha256()))
    need(len({a["root"] for a in joint_anchors}) == 8
         and all(a["root"] == anchors[i]["root_key"] for i,a in enumerate(joint_anchors)),
         "same actual roots in archive adapter and joint graph")
    WRITER.json("JOINT_ALIAS_ADMISSION.json", dict(
        checkpoint_sha256=current_anchor_sha256(), round_identity=state["identity"], context_count=8,
        root_classes=roots, global_child_members=children, cross_root_child_aliases=cross,
        supported_classes_proved_from_current_literal_archives=True,
        candidate_partitions_must_be_rebuilt=True,
        complete_cold_result=spec["previous_partial"]["cold_result"],
        complete_cold_comparisons_are_in_result=spec["previous_partial"]["cold_result"],
        ROOT_acceptance=spec["previous_partial"]["root_acceptance"],
        leaf_adapter_is_derived_from_cold_verified_originals_not_an_original_receiver_file=True,
        independent_codec_algorithm_claimed=False, model_codec_forwards_in_this_admission=0))
    return joint_anchors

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

def admitted_previous_partial(spec, baseline_status, modules):
    """Resolve the ROOT/cold-accepted point from the same frozen RoundContext."""
    return modules["round_context"].reference(modules["round_state"], baseline_status, need)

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
    return {"schema": "same-theta0-video-null-endpoints-vs-retained-quarter.v1",
            "reference": reference, "all_three_new_comparisons": rows,
            "new_round_selected_restoration_label": chosen,
            "historically_retained_progress_origin": "new_joint_F64_proxy_round" if keep_new else "previous_ROOT_accepted_round",
            "historically_retained_label": chosen if keep_new else reference["received_label"],
            "tie_rule_for_historical_progress": "equal exact H,S retains the old point",
            "formula_unchanged_and_filter_referenced_to_retained_quarter": True,
            "proposal_origin_distinct_full93": True,
            "old_decision_modified": False, "old_media_replayed": False,
            "NDU_or_heldout_used_to_rank": False, "automatic_adoption": False}


def admit_native_terminal(raw, job):
    terminal = parse(raw)
    need(terminal["job_id"] == job and terminal["exit_code"] == 0
         and terminal["cancelled"] is False and terminal["timed_out"] is False
         and terminal["output_complete"] is True and terminal["output_durable"] is True
         and terminal["terminal_publication_protocol"] == 1,
         "pinned direct native normal exit, without a fabricated wrapper")
    for stream in ("stdout", "stderr"):
        count = terminal["log_bytes"][stream]
        need(count["seen"] == count["stored"] and terminal["log_errors"][stream] is None
             and terminal["log_synced"][stream] is True
             and terminal["log_truncated"][stream] is False,
             "complete original native stream terminal")
    return terminal


def admit_functional(record):
    """Consume both actual joint64 science and its complete independent v3 receipt."""
    expected = {
        "scientific_input": (34848,"fd76bd674fcf73f63748c61d604a45142d255f52c126db52d08bab7d320e9436"),
        "scientific_result": (6798,"7597f2e04555173299fc0bd661a9b9791a3e667f26db38c6ae8788863b526bcf"),
        "scientific_manifest": (5008,"26913f36cac11639d4c4de9863e5ae42981d143b3cc38051a7fca67eac5c0fd2"),
        "scientific_terminal": (502,"29bf7ff3c24feb64c0492803a6ce61be6426360aacdef4d8c2bdc6cacfa558b6"),
        "independent_result": (59366,"a0c6b1e11f93d62462a142dc5630cd1f2df903eb62e34f0fb6228c7d40aedde6"),
        "independent_manifest": (256,"968da0730be4f9c434b998ebfa53741a648f02e3ff5e1da74e4638614e9ba5f3"),
        "independent_terminal": (498,"e8cb19ce4b536ac93c57f74ac68f437d5d2ef2346750d0a3719c8d8bcc7e0bbb")}
    need(set(record) == set(expected), "complete fixed prior joint64 science and reception")
    raw = {}
    for name, identity in expected.items():
        need((record[name]["bytes"],record[name]["sha256"]) == identity,
             "exact previously received joint64 input identity")
        raw[name] = read_pin(record[name])
    admit_native_terminal(raw["scientific_terminal"],"1a2982e7dd8-d253-3311")
    admit_native_terminal(raw["independent_terminal"],"1a29848ab1f-d253-33f5")
    source_input = parse(raw["scientific_input"])
    result, manifest = parse(raw["scientific_result"]),parse(raw["scientific_manifest"])
    independent, received_manifest = parse(raw["independent_result"]),parse(raw["independent_manifest"])
    need(source_input["checkpoint"]["sha256"] == FUNCTIONAL_SEED
         and source_input["origin"]["sha256"] == EXPECTED_BASELINE
         and source_input["thetaF"] is None and source_input["functional_only"] is True,
         "historical functional seed remains distinct from this new proposal anchor")
    for name in ("joint_ndu_bundle.py","primal32_adjoint64.py","neural_media_model.py",
                 "neural_media_codecs.py","neural_ndu_bridge.py","recursive_ndu_adjoint.py","worker_helpers.py"):
        old_pin = source_input["sources"][name]
        need((old_pin["bytes"],old_pin["sha256"]) == tuple(EXPECTED_SOURCE_PINS[name]),
             "new quality graph uses the exact functionally checked common chain")
    need(result["schema"] == "actual-joint-ndu-bundle-f32-primal-f64-adjoint-functional.v2"
         and result["menu_completed"] is True and result["functional_passed"] is True
         and result["checkpoint_sha256"] == FUNCTIONAL_SEED
         and result["native_primary_comparison_is_independent_JVP_substitution"] is False
         and result["original_F32_mismatch_reclassified"] is False
         and result["thetaF"] is None,
         "actual F64 common-chain validation, not original F32 or quality success")
    need(result["counters"]["scalar_direction_comparisons"] == 216
         and result["counters"]["actor_coordinate_comparisons"] == 960
         and result["counters"]["original_value_comparisons"] == 24,
         "same full original numerical validation menu")
    need(manifest["publication_complete"] is True, "complete prior scientific publication")
    files = {row["name"]:row for row in manifest["files"]}
    need(files["RESULT.json"]["bytes"] == len(raw["scientific_result"])
         and files["RESULT.json"]["sha256"] == sha(raw["scientific_result"]),
         "same full published actual science result")
    need(independent["schema"] == "joint-f64-adjoint-independent-reception.v2"
         and independent["accepted_complete"] is True
         and independent["scientific_functional_passed"] is True
         and independent["scientific_exit_code"] == 0
         and independent["scientific_job"] == "1a2982e7dd8-d253-3311"
         and independent["failures"] == []
         and independent["original_v1"]["reclassified"] is False
         and len(independent["original_v1"]["failures_preserved"]) == 13
         and independent["thetaF"] is None,
         "normal independent v3 data receipt retains original thirteen failures")
    counts = independent["counts"]
    for key, value in {"direction_records":216,"actor_records":960,"value_records":24,
                       "original_forward_container_links":16,"finite_forward_words":14580704,
                       "segments":3392,"exact_F32_RNE_words":480,
                       "native_policy_contrast_links":72}.items():
        need(counts[key] == value,"complete received original data scope")
    need(received_manifest["publication_complete"] is True
         and received_manifest["accepted_complete"] is True
         and received_manifest["files"] == [{"name":"RESULT.json",
             "bytes":len(raw["independent_result"]),"sha256":sha(raw["independent_result"])}],
         "complete independent result manifest")
    identity = independent["forward_identity"]
    need(identity["passed"] is True and identity["files"] == 16
         and identity["bytes_read"] == 58365696 and len(identity["records"]) == 16
         and identity["original_receiver_full_binary_read"] is True
         and identity["tolerance_used"] is False, "all prior primal containers received as bytes")
    quality_pins = {}
    for row in identity["records"]:
        actual, original = row["actual"],row["original"]
        need(row["passed"] is True and actual == original and actual["bytes"] == 3647856
             and files[actual["name"]]["bytes"] == actual["bytes"]
             and files[actual["name"]]["sha256"] == actual["sha256"],
             "exact old/new complete forward identity")
        if actual["name"].startswith("quality/"):
            quality_pins[actual["name"]] = dict(actual)
    need(set(quality_pins) == {f"quality/context_{i:02d}/FORWARD.bin" for i in range(8)},
         "all eight quality-only forward containers")
    RUNTIME["joint_quality_forward_pins"] = quality_pins
    WRITER.json("FUNCTIONAL_ACCEPTANCE.json", {
        "complete_pins":record,"normal_joint64_science_and_v3_reception_checked":True,
        "fixed_comparison_menu":[216,960,24],"quality_forward_pins":quality_pins,
        "original_thirteen_F32_failures_preserved":True,
        "gradient_arrays_or_VJP_independently_recomputed":False,
        "this_task_will_preserve_all_fresh_native_F64_gradient_bytes":True,
        "actual_quality_feasibility_inferred_from_numeric_validation":False,
        "functional_reexecution":False,"thetaF":None,
        "historical_validation_seed_sha256":FUNCTIONAL_SEED,
        "new_proposal_anchor_sha256":current_anchor_sha256(),
        "old_full_containers_used_as_new_anchor_primal_gate":False})


def validate_current_anchor(spec, baseline, anchor, floors, layout, anchor_layout, raw, original_raw, modules):
    assessment, finite = modules["actual_ndu_assessment"], modules["anchored_norm_matrix"]
    need({**layout, "sha256": current_anchor_sha256()} == anchor_layout
         and sha(raw) == current_anchor_sha256() and sha(original_raw) == EXPECTED_BASELINE,
         "complete current and original layouts/bytes remain distinct")
    original_status = quality_status(baseline, baseline, floors, modules)
    reference = admitted_previous_partial(spec, original_status, modules)
    status = quality_status(anchor, baseline, floors, modules)
    state = modules["round_state"]
    need(status == state["endpoint"]["quality"]
         and status["all_laws_available"] is True
         and len(status["rows"]) == 96
         and [status["max_deficit"], status["sum_deficit"]] == reference["proposal_origin_residual"]
         and sum(row["original_kappa_pass"] for row in status["rows"]) == reference["proposal_origin_kappa_pass_count"],
         "full93 current quantities equal cold and ROOT data; reference remains quarter")
    with OBSERVATIONS.phase("radius", "received_exact_theta0_to_anchor"):
        rho_numerator, radius = finite.remaining_radius(
            state["norm_receipt"], original_raw, raw, layout, state["identity"])
    radius_pin = WRITER.json("RADIUS_ALLOWANCE.json", radius)
    need(rho_numerator > 0, "NO_POSITIVE_ALLOWANCE_UNDER_FIXED_RADIUS_RULE")
    qualities = []
    for context in range(8):
        current_values = []
        for mode in (1, 2, 3):
            for law in ("continuous_q", "legacy_hamilton16"):
                row = anchor["laws"][law]["quality"][4*context+mode]
                value = assessment.fraction(row["expected"])
                current_values.append([value.numerator, value.denominator])
        qualities.append(current_values)
    WRITER.json("CURRENT_ANCHOR_STATUS.json", {
        "checkpoint": spec["anchor_checkpoint"], "original_theta0": spec["checkpoint"],
        "actual_quality": status, "previous_received_reference": reference, "radius": radius_pin,
        "all96_original_kappa_feasible": False, "thetaF": None,
        "new_quality_proxy_anchor_is_this_point": True, "total_distance_origin_changed": False,
        "proposal_origin_is_retained_reference": False, "filter_reference_checkpoint_sha256": filter_reference_sha256(),
        "raw_archive_or_model_replay_here": False})
    return reference, status, qualities, rho_numerator, radius, radius_pin


def admit(spec, input_raw, input_sha):
    need(spec["schema"] == SCHEMA and spec["task_root"] == TASK
         and spec["science_output"] == TASK + "/actual_one", "fixed new anchored task identity")
    need(spec["bank_root"] == "/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-natural-bank-assembly-20261218-v11/bank_01"
         and spec["bank_manifest"]["sha256"] == BANK_SHA, "same original bank identity")
    need(spec["menu"] == MENU and tuple(spec["train_ids"]) == TRAIN_IDS
         and spec["eval_ids"] == [], "complete new fixed train-only menu")
    need(spec["implementation"] == IMPLEMENTATION and spec["selection"] == SELECTION,
         "fixed anchored method and unchanged original science gates")
    affinity = spec["budget"]["cpu_affinity"]
    need(type(affinity) is list and len(affinity) == 1 and type(affinity[0]) is int
         and 0 <= affinity[0] < 48, "one explicit ROOT-frozen CPU; source does not choose placement")
    need(spec["budget"] == {"work_cpu_seconds": WORK_CPU, "work_wall_seconds": WORK_WALL,
         "publication_cpu_deadline": FINAL_CPU, "publication_wall_deadline": FINAL_WALL,
         "rlimit_cpu_soft": 189, "rlimit_cpu_hard": 190, "service_runtime_max_seconds": 255,
         "memory_max_bytes": 1 << 30, "memory_swap_max_bytes": 0, "cpu_quota_percent": 100,
         "cpu_affinity": affinity, "nice": 15, "file_cap_bytes": FILE_CAP, "total_output_cap_bytes": TOTAL_CAP,
         "source_file_cap_bytes": 131072, "no_rlimit_as_override": True}, "same total bounded experiment")
    source_root = Path(TASK) / "source"
    expected_sources = set(EXPECTED_SOURCE_PINS) | {"run_anchored_restoration.py"}
    need(set(spec["sources"]) == expected_sources, "twenty complete source files including radius, fixed-mass quality, three-origin and invariance helpers")
    for name in sorted(expected_sources):
        pin = spec["sources"][name]
        need(pin["path"] == str(source_root / name) and pin["bytes"] <= 131072, "canonical bounded source")
        if name in EXPECTED_SOURCE_PINS:
            need((pin["bytes"], pin["sha256"]) == tuple(EXPECTED_SOURCE_PINS[name]), "fixed original/new helper identity")
        read_pin(pin)
    need(Path(__file__).resolve() == source_root / "run_anchored_restoration.py", "pinned coordinator")
    for role in ("bank_manifest", "bank_root_normal", "checkpoint", "original_bundle", "baseline_assessment",
                 "anchor_checkpoint", "anchor_layout", "anchor_assessment", "retained_manifest"):
        read_pin(spec[role])
    sys.path.insert(0, str(source_root))
    need("round_context" not in sys.modules, "no preloaded unpinned RoundContext helper")
    round_module = importlib.import_module("round_context")
    need(Path(round_module.__file__).resolve() == source_root / "round_context.py",
         "actual pure-data RoundContext source")
    round_state = round_module.admit(spec, read_pin, parse, need)
    RUNTIME["round_identity"] = dict(round_state["identity"])
    need(round_state["identity"]["functional_validation_seed_sha256"] == FUNCTIONAL_SEED,
         "historical implementation validation identity remains fixed")
    for pin in spec["anchor_trees"]:
        read_pin(pin)
    WRITER.json("ROUND_CONTEXT_ADMISSION.json", {
        "round_context": spec["round_context"], "identity": round_state["identity"],
        "complete_source_evidence": spec["previous_partial"],
        "normal_ROOT_and_all_three_cold_received": True,
        "candidate_generation_RNE_independently_recomputed": False,
        "old_functional_seed_is_not_the_new_primal_anchor": True, "thetaF": None})
    admit_functional(spec["functional_acceptance"])
    need(spec["lp_child"]["source"] == spec["sources"]["solve_anchored_lp.py"]
         and spec["lp_child"]["python_executable"] ==
         "/home/qian-qi/HeptaRuntimeTasks/ndu-signed-kappa-lp-deps-v1/venv/bin/python",
         "one existing isolated child interpreter/source")
    need(spec["lp_child"]["options"] == LP_OPTIONS and spec["lp_child"]["caps"] == LP_CAPS,
         "complete fixed one-LP child options and envelope")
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
                   python_binary_sha256=sha(executable_bytes), cgroup=cgroup_admission(affinity))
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
    modules = {"torch": torch, "round_context": round_module, "round_state": round_state}
    ordered = ("neural_media_codecs", "neural_media_model", "neural_media_tree", "recursive_ndu_adjoint",
               "neural_ndu_bridge", "worker_helpers", "empirical_entropic_interval",
               "actual_ndu_assessment", "shared_ndu_step", "anchored_feedback", "primal32_adjoint64",
               "joint_ndu_bundle", "fixed_cell_quality", "anchored_restoration_proxy",
               "anchored_radius", "anchored_norm_matrix", "video_invariance")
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


def full_identity(raw):
    return {"bytes": len(raw), "sha256": sha(raw),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()}


def isolated_lp(spec, model_pin):
    """One bounded child, same scientific cgroup; no H or provider call."""
    check()
    need(PROPOSAL_PROGRESS.get("lp_dispatch_attempts", 0) == 0, "single actual LP child dispatch")
    need(WORK_WALL-(time.monotonic()-START) >= 27 and WORK_CPU-whole_cpu_seconds() >= 17,
         "reserve whole fixed child envelope before its sole start")
    lp = spec["lp_child"]
    cfg = {"schema": "single-highs-ds-video-top8-kappa-child.v1.input", "task_root": TASK,
           "round_context_sha256": spec["round_context"]["sha256"],
           "anchor_checkpoint_sha256": current_anchor_sha256(),
           "filter_reference_checkpoint_sha256": filter_reference_sha256(),
           "source": {k: lp["source"][k] for k in ("bytes", "sha256", "git_blob")},
           "model": {"relative_path": "actual_one/" + model_pin["name"], **full_identity(read_created(model_pin))},
           "method": "highs-ds", "required_scipy_version": "1.17.0",
           "options": lp["options"], "caps": lp["caps"],
           "future_actual_endpoint_lambdas": [["1", "1"], ["1", "2"], ["1", "4"]],
           "parent_cgroup_directory": RUNTIME["cgroup"]["path"], "cpu_affinity": list(spec["budget"]["cpu_affinity"])}
    request_pin = WRITER.json("lp_request/INPUT.json", cfg)
    request_path = WRITER.root / request_pin["name"]
    argv = [lp["python_executable"], "-I", "-B", lp["source"]["path"],
            "--input", str(request_path), "--input-sha256", request_pin["sha256"]]
    process_directory = WRITER.root / "lp_process"
    process_directory.mkdir(exist_ok=False)
    stdout_path, stderr_path = process_directory / "stdout.txt", process_directory / "stderr.txt"
    before = {"cgroup": cgroup_cpu_snapshot(), "whole_cpu_seconds": whole_cpu_seconds(),
              "monotonic_seconds": time.monotonic()}
    PROPOSAL_PROGRESS["lp_dispatch_attempts"] = 1
    observations, child, returncode, interrupted = [], None, None, None
    launch_wall = time.monotonic()
    stdout_stream = stdout_path.open("xb")
    stderr_stream = stderr_path.open("xb")
    try:
        child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout_stream,
                                 stderr=stderr_stream, cwd=TASK, env=dict(os.environ),
                                 close_fds=True, start_new_session=True)
        PROPOSAL_PROGRESS["lp_child_pid"] = child.pid
        while True:
            returncode = child.poll()
            current = cgroup_cpu_snapshot()
            observations.append({"monotonic_seconds": time.monotonic(),
                                 "cgroup_usage_usec": current["usage_usec"],
                                 "returncode": returncode})
            need(len(observations) <= 256, "fixed bounded child observation menu")
            if returncode is not None:
                break
            check()
            need(stdout_path.stat().st_size <= 1 << 20 and stderr_path.stat().st_size <= 1 << 20,
                 "complete bounded child stdout and stderr")
            if time.monotonic()-launch_wall >= 25:
                raise Limited("fixed child wall publication envelope")
            time.sleep(0.125)
        returncode = child.wait(timeout=1)
    except BaseException as error:
        interrupted = type(error).__name__ + ": " + str(error)
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            returncode = child.wait(timeout=2)
        raise
    finally:
        stdout_stream.close()
        stderr_stream.close()
        after = {"cgroup": cgroup_cpu_snapshot(), "whole_cpu_seconds": whole_cpu_seconds(),
                 "monotonic_seconds": time.monotonic()}
        if child is not None and child.poll() is None:
            # No normal publication is possible while a child remains alive.
            raise Limited("child process terminal not observed")
        known = []
        child_directory = WRITER.root / "lp_child"
        allowed = {"ADMISSION.json", "LP_SYSTEM.json", "NUMERICAL.json", "CERTIFICATE.json",
                   "COEFFICIENTS.f64le", "RESULT.json", "RUNTIME.json", "FAILURE.json", "ARTIFACT_MANIFEST.json"}
        if child_directory.exists():
            need(child_directory.is_dir() and not child_directory.is_symlink(), "regular child output directory")
            for path in sorted(child_directory.iterdir(), key=lambda x: x.name):
                need(path.name in allowed and path.is_file() and not path.is_symlink()
                     and path.stat().st_size <= 1 << 20, "bounded actual child file, including failure prefix")
                known.append(WRITER.adopt_external("lp_child/" + path.name, final=True)[0])
        need(stdout_path.stat().st_size <= 1 << 20 and stderr_path.stat().st_size <= 1 << 20,
             "complete terminal child stdout and stderr within one MiB each")
        logs = [WRITER.adopt_external("lp_process/" + name, final=True)[0]
                for name in ("stdout.txt", "stderr.txt")]
        process = {"schema": "one-isolated-LP-child-process-reception.v1", "argv": argv,
                   "dispatch_attempts": 1, "pid": None if child is None else child.pid,
                   "returncode": returncode, "terminal_observed": child is not None and returncode is not None,
                   "interruption": interrupted, "same_parent_cgroup_directory": RUNTIME["cgroup"]["path"],
                   "before": before, "after": after, "polls": observations,
                   "cgroup_usage_delta_usec": after["cgroup"]["usage_usec"]-before["cgroup"]["usage_usec"],
                   "stdout_stderr": logs, "actual_child_prefix_files": known,
                   "child_files_are_original_bytes_not_rewritten": True,
                   "normal_result_not_inferred_from_process_exit_alone": True}
        WRITER.json("LP_CHILD_PROCESS.json", process, final=True)
        PROPOSAL_PROGRESS["lp_process"] = process
    need(returncode == 0 and interrupted is None, "one LP child actually exited zero")
    files = {row["name"].removeprefix("lp_child/"): row for row in known}
    expected = {"ADMISSION.json", "LP_SYSTEM.json", "NUMERICAL.json", "CERTIFICATE.json",
                "COEFFICIENTS.f64le", "RESULT.json", "RUNTIME.json", "ARTIFACT_MANIFEST.json"}
    need(set(files) == expected, "whole normal eight-file LP child publication")
    raw = {name: read_created(pin) for name, pin in files.items()}
    data = {name: parse(body) for name, body in raw.items() if name.endswith(".json")}
    manifest, result = data["ARTIFACT_MANIFEST.json"], data["RESULT.json"]
    need(manifest["publication_complete"] is True and len(manifest["files"]) == 7
         and {r["name"] for r in manifest["files"]} == expected-{"ARTIFACT_MANIFEST.json"},
         "complete exact child manifest positions")
    for row in manifest["files"]:
        need(full_identity(raw[row["name"]]) == {k: row[k] for k in ("bytes", "sha256", "git_blob")},
             "every complete child payload identity")
    need(data["ADMISSION.json"]["model"] == cfg["model"]
         and data["ADMISSION.json"]["source"] == cfg["source"]
         and data["ADMISSION.json"]["runtime"]["cgroup_directory"] == cfg["parent_cgroup_directory"],
         "same supplied current matrix/source/cgroup")
    need(result["data_task_normal"] is True and result["fixed_menu_completed"] is True
         and result["work"]["solver_calls"] == 1, "complete single LP result, not a prefix")
    need(result["numerical_candidate_available"] is True
         and result["coefficient_artifact"]["bytes"] == 384,
         "no finite numerical coefficient candidate: preserve current model and no fabricated endpoint")
    return raw, data, files, request_pin


def accept_lp_coefficients(model, child_raw, child, modules):
    """Recheck all current primal coordinates; do not rerun HiGHS or infer codec quality."""
    assessment = modules["actual_ndu_assessment"]
    system, certificate, numeric = (child[k] for k in ("LP_SYSTEM.json", "CERTIFICATE.json", "NUMERICAL.json"))
    need(system["unique_A_f64_hex"] == model["unique_A_f64_hex"]
         and len(model["scientific_quality_rows"]) == 96
         and system["variables"] == 98 and system["rows"] == 244
         and model["coefficient_geometry"] == system["coefficient_geometry"]
             == certificate["coefficient_geometry"] == IMPLEMENTATION["coefficient_geometry"],
         "same complete fresh matrix and exact top8 coefficient contract")
    need(numeric["status"] == 0 and numeric["success"] is True
         and numeric["only_expected_option_forwarding_warning"] is True
         and numeric["eligible_finite_numerical_primal"] is True
         and numeric["solver_calls"] == 1, "one actual eligible numerical primal")
    raw = child_raw["COEFFICIENTS.f64le"]
    need(len(raw) == 384 and raw.hex() == certificate["cleanup"]["coefficients_f64_hex"],
         "complete cleaned coefficient artifact and certificate")
    coefficients = list(struct.unpack("<48d", raw))
    need(all(math.isfinite(v) for v in coefficients), "all coefficient words finite")
    represented = [F.from_float(v) for v in coefficients]
    coefficient_l1 = sum(map(abs, represented), F(0))
    coefficient_top8 = sum(sorted(map(abs, represented), reverse=True)[:8], F(0))
    coefficient_norm2 = sum((v*v for v in represented), F(0))
    cleaned = certificate["cleanup"]
    need(cleaned["coefficient_geometry"] == IMPLEMENTATION["coefficient_geometry"]
         and coefficient_top8 <= 1 and coefficient_norm2 <= 1
         and coefficient_top8 == assessment.fraction(cleaned["exact_coefficient_top8"])
         and coefficient_norm2 == assessment.fraction(cleaned["exact_coefficient_l2_squared"])
         and coefficient_l1 == assessment.fraction(cleaned["exact_coefficient_l1_diagnostic"]),
         "exact signed top8 and squared norm; L1 is diagnostic only")
    values = struct.unpack("<2304d", bytes.fromhex(model["unique_A_f64_hex"]))
    need(all(math.isfinite(v) for v in values), "finite complete matrix")
    rows = [[F.from_float(v) for v in values[48*i:48*(i+1)]] for i in range(48)]
    changes, deficits, upper_deficits, products = [], [], [], 0
    for ordinal, row in enumerate(model["scientific_quality_rows"]):
        check()
        index = row["unique_gradient_row"]
        a = [F(0)]*48 if index is None else rows[index]
        value = F(0)
        for left, right in zip(a, represented):
            value += left*right
            products += 1
        changes.append(value)
        deficit = assessment.fraction(row["signed_exact_target_deficit"])
        upper = struct.unpack("<d", bytes.fromhex(row["represented_deficit_f64_hex"]))[0]
        need(math.isfinite(upper), "finite signed deficit enclosure")
        deficits.append(deficit); upper_deficits.append(F.from_float(upper))
        need(system["exact_signed_d"][ordinal] == assessment.pair(deficit)
             and system["upper_F64_d"][ordinal] == assessment.pair(F.from_float(upper)),
             "current exact and upper-F64 RHS identity")
    need(products == 4608 and certificate["candidate"] is not None,
         "complete fixed parent primal recheck")
    required = max(F(0), max(d-v for d, v in zip(deficits, changes)))
    bar_required = max(F(0), max(d-v for d, v in zip(upper_deficits, changes)))
    t0, bar_t0 = max(F(0), max(deficits)), max(F(0), max(upper_deficits))
    saved = certificate["candidate"]
    need(saved["quality_changes_exact"] == [assessment.pair(v) for v in changes]
         and assessment.fraction(saved["t_required_exact_rhs"]) == required
         and assessment.fraction(saved["t_required_upper_F64_rhs"]) == bar_required
         and assessment.fraction(system["original_t0_exact"]) == t0
         and assessment.fraction(system["original_t0_upper_F64"]) == bar_t0,
         "new whole original-unit primal agrees with actual child result")
    exact_pass, upper_pass = required <= t0, bar_required <= bar_t0
    need(saved["exact_rhs_original_t_bound_pass"] == exact_pass
         and saved["upper_F64_rhs_original_t_bound_pass"] == upper_pass,
         "both actual proxy predicates preserved without veto")
    result = {"schema": "current-anchored-parent-exact-primal-recheck.v1",
              "rational_multiply_terms": products, "coefficient_square_terms": 48,
               "coefficient_geometry": dict(IMPLEMENTATION["coefficient_geometry"]),
               "coefficient_top8": assessment.pair(coefficient_top8),
               "coefficient_l2_squared": assessment.pair(coefficient_norm2),
               "coefficient_l1_diagnostic": assessment.pair(coefficient_l1),
              "quality_changes_exact": [assessment.pair(v) for v in changes],
              "signed_deficits_exact": [assessment.pair(v) for v in deficits],
              "upper_F64_deficits_exact": [assessment.pair(v) for v in upper_deficits],
              "t_required_exact_rhs": assessment.pair(required), "t0_exact_rhs": assessment.pair(t0),
              "t_required_upper_F64_rhs": assessment.pair(bar_required), "t0_upper_F64_rhs": assessment.pair(bar_t0),
              "exact_rhs_candidate_satisfies_original_t_bound": exact_pass,
              "upper_F64_rhs_candidate_satisfies_original_t_bound": upper_pass,
              "actual_endpoints_run_even_if_either_proxy_flag_is_false": True,
              "weak_dual_is_child_exact_certificate_not_parent_recomputed": True,
              "neural_derivative_and_actual_feasibility_claimed": False}
    return coefficients, result


def freeze_endpoints(anchor_raw, original_raw, anchor_layout, direction, support_indices, modules):
    media, step, torch, finite = (
        modules[k] for k in ("neural_media_model", "shared_ndu_step", "torch", "anchored_norm_matrix"))
    need(direction.dtype == torch.float64 and tuple(direction.shape) == (827123,)
         and bool(torch.isfinite(direction).all()), "one shared finite complete sparse direction")
    finite.validate_layout(anchor_layout)
    protection = finite.validate_protected_layout(anchor_layout)
    need(type(support_indices) is list and support_indices == sorted(set(support_indices))
         and len(support_indices) == 816 and all(type(k) is int and 618227 <= k < 827123 for k in support_indices),
         "all48 disjoint head3 weight/bias row supports")
    nonzero = torch.nonzero(direction != 0, as_tuple=False).reshape(-1).tolist()
    need(set(nonzero) <= set(support_indices)
         and all(bool((direction[a:b] == 0).all()) for a,b,_ in finite.PROTECTED_RANGES),
         "only declared video support can be written; protected directions exactly zero")
    saved = {}
    for label, scale in LAMBDAS:
        check()
        PROGRESS.update(stage="freeze_F32_endpoint", label=label)
        candidate = media.from_checkpoint(anchor_raw, anchor_layout)
        offset, arithmetic = 0, []
        with torch.no_grad():
            for name, shape in media.SHAPES:
                check()
                parameter = candidate.weights[name]
                size = math.prod(shape)
                local = [k-offset for k in nonzero if offset <= k < offset+size]
                before = anchor_raw[4*offset:4*(offset+size)]
                need(media.tensor_words(parameter) == before, "block loaded from full93 exact original words")
                if not local:
                    arithmetic.append({"name":name,"offset_words":offset,"parameter_words":size,
                        "updated_indices_within_block":[],"box_projected_coordinates":0,
                        "full_block_copied_from_proposal_origin":True,
                        "protected_original_bytes":name in finite.PROTECTED_NAMES,
                        "separate_F64_multiply_add_then_box_then_F32_RNE":False})
                else:
                    need(name in ("head3_w","head3_b"), "algorithm freezes all other fourteen blocks")
                    index = torch.tensor(local,dtype=torch.int64)
                    base = parameter.detach().reshape(-1)[index].double()
                    product = direction[offset+index]*scale
                    proposal = base+product
                    need(bool(torch.isfinite(product).all()) and bool(torch.isfinite(proposal).all()),
                         "separate finite F64 multiply/add on selected nonzero support only")
                    bounded = torch.clamp(proposal,-4,4)
                    rounded = bounded.to(dtype=torch.float32)
                    need(bool(torch.isfinite(rounded).all()),"finite F32 endpoint words")
                    parameter.reshape(-1)[index] = rounded
                    arithmetic.append({"name":name,"offset_words":offset,"parameter_words":size,
                        "updated_indices_within_block":local,"box_projected_coordinates":int((bounded!=proposal).sum()),
                        "full_block_copied_from_proposal_origin":False,"protected_original_bytes":False,
                        "separate_F64_multiply_add_then_box_then_F32_RNE":True})
                offset += size
        need(offset == 827123,"all sixteen complete blocks")
        raw,candidate_layout = candidate.checkpoint()
        cursor = 0
        for index in nonzero+[827123]:
            need(raw[4*cursor:4*index] == anchor_raw[4*cursor:4*index],
                 "every nonupdated word copied literally, including nonselected head3 signed zero")
            cursor = index+1
        protected_records = []
        for left,right,name in finite.PROTECTED_RANGES:
            original = original_raw[4*left:4*right]
            need(raw[4*left:4*right] == original == anchor_raw[4*left:4*right],
                 "all four protected blocks remain original theta0 bytes")
            protected_records.append({"name":name,"offset_words":left,"parameter_words":right-left,
                "original_sha256":sha(original),"byte_identical":True})
        need(sha(raw) == candidate_layout["sha256"],"whole final checkpoint identity")
        edit = step.exact_parameter_edit(original_raw,raw)
        squared = int(edit["squared_edit_units_2pow_minus298"])
        edit.update(actual_L2_at_most_one_eighth=squared*64 <= (1<<298),
            actual_L2_squared=modules["actual_ndu_assessment"].pair(F(squared,1<<298)),
            actual_post_F32_edit_checked=True,nominal_step_radius_is_pre_F32=True,
            protected_parameter_blocks_byte_identical=True,protected_parameter_words=291920,
            free_parameter_words=535203,algorithm_support_words=816,
            algorithm_nonupdated_words_copied_from_proposal=True,
            algorithm_actual_write_words=len(nonzero))
        checkpoint_pin = WRITER.write("checkpoints/"+label+".f32le",raw)
        layout_pin = WRITER.json("checkpoints/"+label+".layout.json",candidate_layout)
        edit_pin = WRITER.json("checkpoints/"+label+".edit.json",{
            "baseline_sha256":EXPECTED_BASELINE,"proposal_anchor_sha256":current_anchor_sha256(),
            "filter_reference_sha256":filter_reference_sha256(),"candidate_sha256":sha(raw),
            "lambda_f64_hex":struct.pack("<d",scale).hex(),"arithmetic":arithmetic,
            "selected_support_indices":support_indices,"nonzero_direction_write_indices":nonzero,
            "exact_zero_direction_copy_including_negative_zero":True,
            "text_protection":protection,"protected_blocks":protected_records,"edit":edit})
        saved[label] = {"checkpoint":checkpoint_pin,"layout":layout_pin,"edit_file":edit_pin,"edit":edit}
        del candidate,raw,candidate_layout
        gc.collect()
    return saved


def run(spec, modules):
    assessment, media, step, proxy, finite, torch = (
        modules[name] for name in ("actual_ndu_assessment", "neural_media_model", "shared_ndu_step",
                                  "anchored_restoration_proxy", "anchored_norm_matrix", "torch"))
    initial_rng = bytes(torch.get_rng_state().tolist())
    original_raw, bundle_raw = read_pin(spec["checkpoint"]), read_pin(spec["original_bundle"])
    layout, floors, _originals = original_bundle(bundle_raw, assessment)
    baseline = parse(read_pin(spec["baseline_assessment"]))
    anchor_raw = read_pin(spec["anchor_checkpoint"])
    anchor_layout = parse(read_pin(spec["anchor_layout"]))
    anchor = parse(read_pin(spec["anchor_assessment"]))
    floors_pairs = [[assessment.pair(v) for v in row] for row in floors]
    WRITER.json("ORIGINAL_TRAIN_FLOORS.json", {
        "mapping_sha256": "f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5",
        "context_ids": list(TRAIN_IDS), "floors": floors_pairs, "threshold_changes": False})
    with OBSERVATIONS.phase("data_load", "train_bank_and_received_anchor_archives"):
        train, train_inputs = load_training_packets(spec, modules)
        anchors = load_anchors(spec, train, anchor, modules)
        joint_anchors = load_joint_anchors(spec, train, anchor, anchors, modules)
    reference, anchor_status, quality_pairs, rho_numerator, radius, radius_pin = validate_current_anchor(
        spec, baseline, anchor, floors, layout, anchor_layout, anchor_raw, original_raw, modules)
    reference_pin = WRITER.json("PRIOR_PARTIAL_REFERENCE.json", reference)
    model = media.from_checkpoint(anchor_raw, anchor_layout)
    trainable = []
    for name, shape in media.SHAPES:
        parameter = model.weights[name]
        parameter.requires_grad_(True)  # from_checkpoint deliberately freezes policy; this new task enables its VJP.
        need(parameter.is_leaf and parameter.dtype == torch.float32 and parameter.device.type == "cpu"
             and tuple(parameter.shape) == tuple(shape), "same F32 primal parameters; joint API builds all sixteen F64 adjoint leaves")
        trainable.append({"name": name, "shape": list(shape), "autograd_enabled": True,
                          "actual_update_protected": name in finite.PROTECTED_NAMES})
    need(model.checkpoint() == (anchor_raw, anchor_layout), "new trainable factory preserves complete anchor bytes")
    WRITER.json("TRAINABLE_SHARED_PARAMETERS.json", {
        "anchor_sha256": current_anchor_sha256(), "original_theta0_sha256": EXPECTED_BASELINE,
        "blocks": trainable, "parameters": 827123, "policy_parameters": 115,
        "fresh_graph_not_old_factory_with_hardcoded_theta0": True,
        "four_protected_blocks_only_differentiated_not_updated": True,
        "full_native_adjoint_dtype": "F64", "primal_checkpoint_dtype": "F32",
        "old_F32_gradient_exports_not_used": True,
        "foundation_encoder_forward_or_train": False})
    def write_gradient(ordinal, raw):
        need(type(ordinal) is int and 0 <= ordinal < 48 and len(raw) == 6616984,
             "complete fixed fresh native F64 gradient")
        return WRITER.write(f"gradients/{ordinal:02d}.f64le", raw)
    def write_forward(context, raw):
        need(type(context) is int and 0 <= context < 8 and len(raw) == 3647856,
             "complete fixed quality primal forward container")
        return WRITER.write(f"proxy_forward/quality/context_{context:02d}/FORWARD.bin", raw)
    first_views = finite.FirstViewCapture(check)
    with OBSERVATIONS.phase("proxy", "fresh_shared8_graphs_48_native_VJPs"):
        gradient_report = proxy.collect_native_gradients(
            model, train, joint_anchors, quality_pairs, original_raw, write_gradient, write_forward,
            modules["round_state"]["identity"], first_views, check, PROPOSAL_PROGRESS)
    need(gradient_report["totals"]["VJP_entered"] == gradient_report["totals"]["VJP_returned"] == 48
         and gradient_report["feedback_forward_calls"] == 48
         and gradient_report["feedback_backward_calls"] == 288
         and model.checkpoint() == (anchor_raw, anchor_layout), "complete actual fresh proxy VJP menu")
    need(gradient_report["totals"]["native_bytes"] == 317615232
         and gradient_report["totals"]["forward_bytes"] == 29182848
         and gradient_report["totals"]["forward_segments"] == 1696,
         "all fresh native F64 words and complete current primal forward containers saved")
    gradient_pin = WRITER.json("NATIVE_ANCHORED_GRADIENTS.json", gradient_report)
    gradient_records = gradient_report["records"]
    del model
    gc.collect()
    def read_gradient(pin):
        with OBSERVATIONS.phase("native_read", pin["sha256"]):
            return read_created(pin)
    with OBSERVATIONS.phase("proposal", "same_current_proxy_basis_one_LP_and_direction"):
        functional = finite.fixed_norm_functional_contract(check, OBSERVATIONS)
        PROPOSAL_PROGRESS["fixed_norm_functional_contract"] = functional
        unique, scales, basis_report = finite.build_coefficients(
            anchor_raw, gradient_records, read_gradient, check,
            PROPOSAL_PROGRESS, OBSERVATIONS, rho_numerator, first_views)
        basis_pin = WRITER.json("FRESH_BASIS_AND_MATRIX.json", basis_report)
        with OBSERVATIONS.phase("model_build", "same_current96_signed_rows"):
            current_model = finite.make_fresh_lp_input(
                unique, basis_report, anchor, floors_pairs, radius,
                {"fresh_gradients": gradient_pin, "fresh_basis_file": basis_pin, "anchor_checkpoint": spec["anchor_checkpoint"],
                 "anchor_assessment": spec["anchor_assessment"], "original_kappa_bundle": spec["original_bundle"],
                 "current_proxy_sources": {name: spec["sources"][name] for name in (
                     "primal32_adjoint64.py", "joint_ndu_bundle.py", "anchored_restoration_proxy.py", "anchored_norm_matrix.py")}},
                check)
            model_pin = WRITER.json("ANCHORED_MODEL.json", current_model)
        with OBSERVATIONS.phase("lp_child", "single_existing_isolated_HiGHS"):
            child_raw, child, child_files, child_request = isolated_lp(spec, model_pin)
        with OBSERVATIONS.phase("model_check", "full96_exact_current_primal"):
            coefficients, model_check = accept_lp_coefficients(current_model, child_raw, child, modules)
        with OBSERVATIONS.phase("direction_composition", "all48_fresh_anchored_columns"):
            direction, composition = finite.compose_direction(
                anchor_raw, gradient_records, scales, coefficients, read_gradient, check,
                PROPOSAL_PROGRESS, rho_numerator)
    model_check_pin = WRITER.json("PARENT_EXACT_MODEL_CHECK.json", model_check)
    direction_raw = step.float64_words(direction)
    need(len(direction_raw) == 6616984, "complete P-word F64 direction")
    direction_pin = WRITER.write("DIRECTION.f64le", direction_raw)
    report_pin = WRITER.json("ANCHORED_PROPOSAL.json", {
        "schema": "fresh-joint-F64-single-LP-restoration-proposal.v1", "anchor_checkpoint": spec["anchor_checkpoint"],
        "original_theta0": spec["checkpoint"], "radius": radius_pin, "gradient_report": gradient_pin,
        "basis_report": basis_pin, "current_model": model_pin, "single_LP_files": child_files,
        "single_LP_request": child_request, "parent_exact_model_check": model_check_pin,
        "composition": composition, "direction": direction_pin, "fixed_norm_functional_contract": functional,
        "fresh_VJP_rows": 48, "all_new_Gram_entries": 2304, "one_LP": True,
        "proxy_certificate_does_not_replace_actual_endpoints": True})
    PROPOSAL_PROGRESS["stage"] = "coefficient_composition_complete_pending_actual_acceptance"
    with OBSERVATIONS.phase("endpoint_freeze", "all_three_new_F32_checkpoints"):
        saved = freeze_endpoints(anchor_raw, original_raw, anchor_layout, direction, composition["support_indices"], modules)
    frozen_pin = WRITER.json("CANDIDATES_FROZEN.json", {
        "schema": "three-anchored-LP-F32-endpoints-before-actual-selection.v1",
        "original_theta0": spec["checkpoint"], "proposal_anchor": spec["anchor_checkpoint"],
        "anchor_assessment": spec["anchor_assessment"], "radius": radius_pin,
        "new_native_gradients": gradient_pin, "direction": direction_pin, "proposal": report_pin,
        "prior_received_partial_reference": reference_pin,
        "candidates": saved, "all_three_checkpoints_frozen_before_first_new_actual_tree": True,
        "train_context_ids": list(TRAIN_IDS), "eval_loaded": False,
        "quality_targets": "original_kappa", "protected_parameter_names": list(finite.PROTECTED_NAMES),
        "exact_model_check": model_check, "proxy_model_failure_does_not_skip_actual_endpoints": True,
        "fixed_menu": MENU, "automatic_additional_rounds": 0})
    PROGRESS["candidates_frozen"] = frozen_pin
    del direction, direction_raw, gradient_report, unique, scales, basis_report, current_model
    del child_raw, child, _originals, bundle_raw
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
                cohort, _, archives = actual_cohort(label, "train", candidate, train, modules, sha(raw), historical=anchors)
            structure = structural_report(cohort, anchors, modules)
            structure_pin = WRITER.json("structures/" + label + ".json", structure)
            # This follows the full tree law/partition receipt, including domain
            # failures. Unavailable profile values are kept as unavailable.
            actual = assess_endpoint(label, cohort, modules, floors)
            status = quality_status(actual, baseline, floors, modules)
            invariance = modules["video_invariance"].finish(label,cohort,actual,anchor)
            invariance.update(proposal_origin_sha256=current_anchor_sha256(),
                              filter_reference_sha256=filter_reference_sha256())
            invariance_pin = WRITER.json("invariance/"+label+".json",invariance)
            comparison = assessment.comparison(baseline, actual)
            anchor_comparison = assessment.comparison(anchor, actual)
            endpoint = {"checkpoint": row["checkpoint"], "layout": row["layout"],
                        "edit": row["edit"], "quality": status, "structure": structure,
                        "comparison": comparison, "comparison_to_current_anchor": anchor_comparison,
                         "archives": archives, "structure_file": structure_pin,
                        "video_invariance_file": invariance_pin,
                        "video_invariance_condition_pass": invariance["all_conditional_invariance_checks_pass"]}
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
    need(positions == 288 and COUNTS.get("exact_quality_rows", 0) == available_positions,
         "all 288 quality gate positions, exact values or explicit unavailable law")
    for name, expected in {"initial": 24, "advance": 192, "policy": 216, "head": 1824}.items():
        need(COUNTS["model_" + name + "_entered"] == COUNTS["model_" + name + "_returned"] == expected,
             "complete actual model menu")
    for name in ("emit", "decode", "feedback", "quality"):
        need(COUNTS["codec_" + name + "_entered"] == COUNTS["codec_" + name + "_returned"] == 1824,
             "complete actual codec menu")
    decision = restoration_decision(modules["round_state"]["filter_endpoint"]["quality"], endpoints, modules, model_check)
    decision["all_candidates_frozen"] = frozen_pin
    decision_pin = WRITER.json("TRAIN_DECISION_FROZEN.json", decision)
    historical_comparison = compare_previous_partial(reference, endpoints, decision, modules)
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
            "baseline_unchanged": True, "received_anchor_unchanged": sha(read_pin(spec["anchor_checkpoint"])) == current_anchor_sha256(),
            "all16_shared_blocks_present_in_every_checkpoint": True})
    return {"status": "COMPLETE_FIXED_VIDEO_TOP8_ONE_LP_THREE_ENDPOINTS",
             "fixed_menu_completed": True, "restoration_status": decision["restoration_status"],
             "candidates_frozen": frozen_pin, "training_decision_frozen": decision_pin,
             "prior_partial_reference": reference_pin, "prior_partial_comparison": historical_pin,
             "historically_retained_progress_origin": historical_comparison["historically_retained_progress_origin"],
             "historically_retained_label": historical_comparison["historically_retained_label"],
             "selected_restoration_label": decision["selected_restoration_label"],
             "thetaF_label": None, "checkpoint_pins": saved,
             "selected_common_feasible_label_pending_cold": decision["selected_common_feasible_label_pending_cold"],
             "separate_complete_three_checkpoint_cold_reception_required": True,
             "all_quality_gate_positions": positions, "exact_available_quality_positions": available_positions,
             "new_VJP_calls": 48, "new_shared_proxy_graphs": 8, "reused_native_rows": 0,
             "new_sparse_basis_norm_families": 48, "fixed_norm_fixtures": 8,
             "support_words":816,"actual_video_invariance_sidecars":3,
             "new_Gram_contractions": 2304, "new_solver_calls": 1,
             "feedback_forward_calls": 48, "feedback_backward_calls": 288,
             "all_current_model_rows_use_same_new_anchored_proxy": True,
             "legacy_fixed_origin_leaf_mass_proxy_does_not_predict_Hamilton_jumps": True,
             "full_F64_native_gradient_files_preserved": True,
             "original_primal_forward_containers_bitwise_equal": False,
              "historical_full_container_comparison_performed": False,
              "current_cold_archive_head_state_policy_commitments_checked": True,
              "new_quality_intermediate_words_saved_not_independently_reconstructed": True,
              "round_context": spec["round_context"],
             "prior_functional_success_does_not_imply_actual_kappa_success": True,
             "actual_serialized_or_hard_codec_gradient_claimed": False,
             "signed_original_kappa_with_no_added_baseline_nonregression_gate": True,
             "proxy_checks_separate_from_actual_endpoint_selection": True,
             "original_theta0_and_total_actual_F32_radius_remain_unchanged": True,
             "proposal_origin_is_cold_verified_rejected_full93": True,
             "proposal_origin_is_retained_reference":False,"filter_reference_checkpoint_sha256":filter_reference_sha256(),
             "actual_cpu_rng_state_unchanged_sha256": sha(initial_rng),
             "objective_arms_started": 0, "heldout_contexts_loaded": 0, "cold_reloads_performed": 0,
             "encoder_forward_or_training": False, "actual_sampling_calls": 0,
             "normal_completion_does_not_imply_a_feasible_thetaF": True,
             "next_paired_objective_task_requires_ROOT_received_common_feasible_checkpoint": True,
             "global_optimality_claimed": False, "deployment_accepted": False}


def main():
    global WRITER, OBSERVATIONS
    OBSERVATIONS = PhaseObservations()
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
            "cpu_seconds": whole_cpu_seconds(),
            "parent_cpu_seconds": time.process_time() - CPU_START,
            "reaped_children_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
            "whole_cgroup_cpu_stat": cgroup_cpu_snapshot(),
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "scope": "whole unique scientific cgroup, parent and child; self RSS is not combined cgroup peak; before final RESULT/manifest serialization"}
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

