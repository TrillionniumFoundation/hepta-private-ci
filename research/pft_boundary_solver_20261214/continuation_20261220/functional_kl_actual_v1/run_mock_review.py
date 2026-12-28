"""Fixed fault-injection mocks; no Torch, actual solver, checkpoint, or real panel."""
import argparse
from contextlib import nullcontext
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time
import traceback
from types import SimpleNamespace

import numpy as np

SUPPORT = HELPERS = INHERITED = METRICS = ARM = RUNNER = None
ACTUAL_PROTOCOL = None


def require(condition, message):
    if not condition:
        raise AssertionError(message)


class FakeTensor:
    def __init__(self, array, owner=None, head=False):
        self.array = np.asarray(array).copy()
        self.owner, self.head = owner, head

    @property
    def shape(self):
        return self.array.shape

    @property
    def dtype(self):
        return self.array.dtype

    def detach(self):
        return self

    def cpu(self):
        return self

    def contiguous(self):
        return self

    def numpy(self):
        if self.head and self.owner is not None and getattr(self.owner, "fail_next_head_read", False):
            self.owner.fail_next_head_read = False
            raise OSError("injected actual writable-row readback failure")
        return self.array

    def clone(self):
        return FakeTensor(self.array)

    def copy_(self, original):
        if self.head and self.owner is not None and self.owner.fault == "restoration_failure":
            raise OSError("injected complete-state copy failure")
        self.array[...] = original.array
        return self

    def index_copy_(self, dimension, indices, values):
        require(dimension == 0 and self.head, "mock only supports registered head-row installation")
        self.owner.installations += 1
        self.owner.events.append("install:%d" % self.owner.installations)
        if self.owner.fault in ("partial_install", "partial_install_readback_failure") and not self.owner.fired:
            # Write only the first coordinate of the planned nonzero-tail row.
            self.array[indices.array.astype(np.int64), 0] = values.array[:, 0]
            self.owner.fired = True
            self.owner.fail_next_head_read = self.owner.fault == "partial_install_readback_failure"
            raise RuntimeError("injected error after partial head installation")
        self.array[indices.array.astype(np.int64)] = values.array
        return self


class FakeTorch:
    @staticmethod
    def no_grad():
        return nullcontext()

    @staticmethod
    def from_numpy(array):
        return FakeTensor(array)


class FakeModel:
    def __init__(self, runtime):
        self.embed_out = SimpleNamespace(weight=FakeTensor(np.zeros((5, 3), dtype=np.float32),
                                                          runtime, True))
        self.backbone = FakeTensor(np.asarray([[2., -1.]], dtype=np.float32))
        self.mask = FakeTensor(np.asarray([True, False], dtype=np.bool_))

    def named_parameters(self):
        return iter((("embed_out.weight", self.embed_out.weight),
                     ("backbone.weight", self.backbone)))

    def named_buffers(self):
        return iter((("causal_mask", self.mask),))


class FakeRuntime:
    def __init__(self, fault=None):
        self.fault, self.fired = fault, False
        self.torch, self.np = FakeTorch(), np
        self.deadline = float("inf")
        self.counter = dict(backbone_calls=0, head_calls=0, prompts=0, input_tokens=0)
        self.events, self.parent_teacher_calls, self.parent_transfer_calls = [], 0, 0
        self.installations = 0
        self.model = FakeModel(self)

    def state_digest(self):
        return INHERITED.ActualModel.state_digest(self)

    def _pair(self, name, rows, tokens):
        installed = bool(np.any(self.model.embed_out.weight.array))
        self.events.append(("candidate:" if installed else "parent:") + name)
        self.counter["backbone_calls"] += 1
        self.counter["head_calls"] += 1
        self.counter["prompts"] += rows
        self.counter["input_tokens"] += tokens
        vectors = {"teacher":[1, 0, 0], "protection":[0, 1, 0],
                   "calibration":[1, 0, 1], "transfer":[0, 0, 1]}
        hidden = np.tile(np.asarray(vectors[name], dtype=np.float32), (rows, 1))
        if not installed and name == "teacher":
            self.parent_teacher_calls += 1
            if self.fault == "independent_parent_drift" and self.parent_teacher_calls == 2:
                hidden[0, 2] = .25
        if not installed and name == "transfer":
            self.parent_transfer_calls += 1
        if installed and name == "teacher" and not self.fired:
            if self.fault in ("timeout", "keyboard_interrupt", "system_exit"):
                self.fired = True
                kind = {"timeout":TimeoutError, "keyboard_interrupt":KeyboardInterrupt,
                        "system_exit":SystemExit}[self.fault]
                raise kind("injected interrupted candidate forward")
            if self.fault == "nonhead_mutation":
                self.fired = True
                self.model.backbone.array[...] += 7
                self.model.mask.array[...] = ~self.model.mask.array
            if self.fault == "candidate_feature_drift":
                self.fired = True
                hidden[0, 2] = .25
        logits = (hidden @ self.model.embed_out.weight.array.T).astype(np.float32)
        if installed and name == "transfer" and self.fault == "frozen_word_drift" and not self.fired:
            self.fired = True
            logits[:, 1] = np.float32(-0.0)
        return hidden.copy(), logits.copy()

    def teacher(self, prompt, targets):
        return self._pair("teacher", len(targets), len(prompt) * len(targets))

    def panel(self, contexts):
        name = {1:"protection", 2:"calibration", 3:"transfer"}[int(contexts[0, 0])]
        return self._pair(name, len(contexts), contexts.size)

    def greedy(self, prompt, targets, eos):
        _, logits = self._pair("teacher", len(targets), len(prompt))
        generated = logits.argmax(1).tolist()
        return {"generated_tokens":generated,
                "exact_sequence_including_eos":generated == targets.tolist() and targets[-1] == eos}


class FakeSolver:
    def __init__(self, modes=None):
        self.modes, self.calls = modes or {}, []
        self.__file__ = __file__

    def solve_functional_kl_floor(self, hidden, logits, targets, writable, **kwargs):
        report = {"accepted":True, "status":"fixed_mock_candidate", "counts":{"mock_calls":1},
                  "inner_trace":[{"complete":False, "already_created_evaluations":7}]}
        index = len(self.calls)
        require(set(kwargs) == {"calibration_features", "calibration_logits", "protection",
                                "metric", "kappa", "rho"} | set(ACTUAL_PROTOCOL["solver_options"]),
                "solver interface received labels, warm starts, or another unregistered field")
        require(kwargs["metric"] is None and kwargs["retain_candidate"] is True,
                "fixed identity objective and retained evidence required")
        self.calls.append({"index":index, "kappa":kwargs["kappa"], "keyword_names":sorted(kwargs),
                           "hidden":SUPPORT.array_record(hidden),
                           "calibration":SUPPORT.array_record(kwargs["calibration_features"]),
                           "target_proxy":SUPPORT.array_record(logits),
                           "calibration_proxy":SUPPORT.array_record(kwargs["calibration_logits"])})
        mode = self.modes.get(index, "accepted")
        if mode == "interrupt":
            raise TimeoutError("injected numerical interruption with partial report")
        if mode == "exception":
            raise ArithmeticError("injected ordinary numerical exception")
        if mode == "reject":
            report.update(accepted=False, status="fixed_mock_rejection")
            return None, report
        if mode == "accepted_missing":
            return None, report
        update = np.asarray([[3.], [0.], [0.]], dtype=np.float64)
        if mode == "two_coordinate_update":
            update[2, 0] = 2.
        if mode == "bad_dtype":
            update = update.astype(np.float32)
        report["inner_trace"][0]["complete"] = True
        return update, report


def make_fixture(directory):
    source, output = directory / "mock_source", directory / "run"
    source.mkdir(parents=True)
    output.mkdir()
    protocol = copy.deepcopy(ACTUAL_PROTOCOL)
    protocol.update(vocabulary=5, hidden_width=3, rho=.6, eos_token=0, transfer_rows=2,
                    transfer_context_length=2, calibration_rows=2, transfer_archive="transfer.npz")
    protocol["case"] = {"id":"mock", "prompt_key":"prompt", "target_key":"targets"}
    protocol["protection"] = {**protocol["protection"], "rows":1, "vocabulary":5}
    protocol["resource_limit"]["output_bytes"] = 8 * 1024**2
    inputs = {"prompt":np.asarray([4, 4], dtype=np.int64),
              "targets":np.asarray([0], dtype=np.int64),
              "protection_contexts":np.asarray([[1, 1]], dtype=np.int64),
              "protection_labels":np.asarray([1], dtype=np.int64),
              "holdout_contexts":np.asarray([[2, 2], [2, 2]], dtype=np.int64),
              "holdout_labels":np.asarray([2, 3], dtype=np.int64)}
    transfer = {"contexts":np.asarray([[3, 3], [3, 3]], dtype=np.int64),
                "labels":np.asarray([1, 2], dtype=np.int64),
                "token_starts":np.asarray([4, 6], dtype=np.int64)}
    with (source / "transfer.npz").open("xb") as stream:
        np.savez_compressed(stream, **transfer)
    protocol["transfer_arrays"] = {key:SUPPORT.array_record(value) for key, value in transfer.items()}
    protocol["transfer_archive_sha256"] = SUPPORT.digest(source / "transfer.npz")
    SUPPORT.write_new(source / "MOCK_PROTOCOL.json", protocol)
    for value in inputs.values():
        value.flags.writeable = False
    return source, output, protocol, inputs


def run_scenario(directory, fault=None, modes=None, metrics_failure=False, evidence_failure=False):
    source, output, protocol, inputs = make_fixture(directory)
    runtime, solver = FakeRuntime(fault), FakeSolver(modes)
    snapshot = HELPERS.snapshot_all(runtime.model)
    parent_state = runtime.state_digest()
    parent_head = runtime.model.embed_out.weight.array.copy()
    parent_head.flags.writeable = False
    readonly = HELPERS.readonly_model_digest(runtime.model)
    writable = np.asarray([0], dtype=np.int64)
    writable.flags.writeable = False
    result = {"phases":{}, "integrity_errors":[], "numerical_records":[], "arms":[],
              "transfer_members_read":0, "parent_transfer_baseline_evaluations":0}
    evidence = {"design":{}, "parent":{}, "shared_saved":False}
    events, transfer_opens = [], []
    original_load, original_save = np.load, ARM.save_npz
    metric_calls = [0]

    def guarded_load(path, *args, **kwargs):
        if Path(path).resolve() == (source / "transfer.npz").resolve():
            require(len(solver.calls) == 4 and len(result["numerical_records"]) == 4,
                    "transfer opened before all four independent fits terminated")
            require((output / "ALL_CANDIDATES_SEALED.json").exists(),
                    "transfer opened without a disk seal")
            SUPPORT.require_seal(output, result["all_candidates_seal_sha256"],
                                 result["numerical_records"])
            transfer_opens.append({"numerical_calls":len(solver.calls), "installs":runtime.installations})
        return original_load(path, *args, **kwargs)

    def instrumented_metrics(parent, candidate, labels):
        metric_calls[0] += 1
        if metrics_failure and metric_calls[0] == 2:
            raise ArithmeticError("injected later metric failure")
        return METRICS.panel_metrics(parent, candidate, labels)

    def failing_evidence(*args, **kwargs):
        raise OSError("injected evidence write failure after restoration")

    modules = dict(support=SUPPORT, helpers=HELPERS, inherited=INHERITED,
                   metrics=SimpleNamespace(panel_metrics=instrumented_metrics),
                   solver=solver, arm=ARM)
    error = None
    np.load = guarded_load
    if evidence_failure:
        ARM.save_npz = failing_evidence
    try:
        RUNNER.conduct_study(runtime, snapshot, parent_state, parent_head, readonly,
                             inputs, writable, modules, protocol, source, output,
                             result, evidence, events.append)
    except BaseException as caught:
        error = caught
    finally:
        np.load, ARM.save_npz = original_load, original_save
        RUNNER.finalize_parent(runtime, snapshot, parent_state, parent_head,
                               HELPERS, SUPPORT, result)
    receipt = {"error":None if error is None else {"type":type(error).__name__, "repr":repr(error)},
               "result":result, "solver_calls":solver.calls, "progress":events,
               "runtime_events":runtime.events, "installations":runtime.installations,
               "parent_transfer_calls":runtime.parent_transfer_calls,
               "guarded_transfer_open_events":transfer_opens,
               "complete_state_matches_parent":runtime.state_digest() == parent_state,
               "real_model_calls":0, "actual_solver_calls":0, "real_transfer_panel_reads":0}
    SUPPORT.write_new(directory / "SCENARIO.json", receipt)
    return SimpleNamespace(runtime=runtime, solver=solver, result=result, error=error, output=output,
                           source=source, protocol=protocol, snapshot=snapshot, parent_state=parent_state,
                           parent_head=parent_head, transfer_opens=transfer_opens, receipt=receipt)


def restored(scenario):
    require(scenario.result["final_parent_restored"] is True, "outer restoration did not succeed")
    require(scenario.runtime.state_digest() == scenario.parent_state, "complete bytes were not restored")


def ordering_success(directory):
    s = run_scenario(directory)
    require(s.error is None, repr(s.error))
    require([call["kappa"] for call in s.solver.calls] == [0, .1, 1, 10], "arm order differs")
    require(all(record["accepted"] for record in s.result["numerical_records"]), "fixed mocks rejected")
    require(all(arm["scientific_success"] for arm in s.result["arms"]), "positive controls did not pass")
    require(s.runtime.installations == 4 and len(s.transfer_opens) == 1, "install or transfer-open count differs")
    require(s.transfer_opens[0] == {"numerical_calls":4, "installs":0}, "transfer ordering differs")
    require(s.runtime.parent_transfer_calls == 1 and s.result["transfer_members_read"] == 3,
            "new parent transfer baseline or member count differs")
    for arm in s.result["arms"]:
        require(all(x["reconstructed_sha256"] == x["full_candidate"]["sha256"]
                    for x in arm["encoding"].values()), "complete reconstruction hash differs")
    restored(s)
    return {"fixed_kappa":[0, .1, 1, 10], "independent_fits":4, "first_transfer_open_after_fits":True,
            "new_parent_transfer_baselines":1, "installations":4, "complete_parent_restored":True}


def all_rejected(directory):
    s = run_scenario(directory, modes={i:"reject" for i in range(4)})
    require(s.error is None and len(s.result["arms"]) == 4, "rejection reporting incomplete")
    require(s.runtime.installations == 0 and len(s.transfer_opens) == 0, "rejection caused installation/exposure")
    require(s.result["transfer_members_read"] == 0, "rejected study read transfer members")
    require((s.output / "PARENT_DESIGN_ONLY.npz").exists(), "design evidence not retained")
    require((s.output / "ALL_CANDIDATES_SEALED.json").exists(), "rejected reports not sealed")
    restored(s)
    return {"all_four_rejections_sealed":True, "transfer_member_reads":0, "installations":0}


def mixed_rejections(directory):
    s = run_scenario(directory, modes={0:"reject", 1:"accepted_missing", 2:"bad_dtype"})
    require(s.error is None, repr(s.error))
    require([r["accepted"] for r in s.result["numerical_records"]] == [False, False, False, True],
            "invalid/missing proposals were installable")
    require(s.runtime.installations == 1, "more than one valid proposal installed")
    require((s.output / "arm_02/INVALID_RETURNED_UPDATE.npz").exists(), "invalid array discarded")
    require(s.result["numerical_records"][1]["rejection"] == "solver_accepted_without_update",
            "missing accepted proposal not recorded")
    restored(s)
    return {"caller_acceptance":[False, False, False, True], "invalid_proposal_retained":True}


def interruption_after_install(directory):
    receipts = []
    for fault, expected in (("timeout", TimeoutError), ("keyboard_interrupt", KeyboardInterrupt),
                            ("system_exit", SystemExit)):
        s = run_scenario(directory / fault, fault=fault)
        require(isinstance(s.error, expected), "interruption did not propagate: " + repr(s.error))
        require(s.runtime.installations == 1 and len(s.result["arms"]) == 1,
                "a later arm ran after interruption")
        arm = json.loads((s.output / "arm_00/RESULTS.json").read_text())
        require(arm["parent_restored"] and not arm["scientific_success"], "interrupted arm restoration differs")
        require((s.output / "arm_00/ACTUAL_EVIDENCE.npz").exists(), "interrupted installation evidence missing")
        require(not (s.output / "arm_01/RESULTS.json").exists(), "later actual result exists after interruption")
        restored(s)
        receipts.append({"type":expected.__name__, "installations":1, "full_restore":True})
    return {"interruptions":receipts}


def partial_installation(directory):
    s = run_scenario(directory, fault="partial_install", modes={0:"two_coordinate_update"})
    require(s.error is None, repr(s.error))
    first = s.result["arms"][0]
    require(first["installation_started"] and first["parent_restored"] and not first["evaluated"],
            "partial installation rollback differs")
    require(not first["scientific_success"] and s.runtime.installations == 4,
            "recoverable install failure handling differs")
    require("installed_rows" in first["evidence"]["arrays"], "planned installation rows were not retained")
    require(first["observed_writable_rows_before_restore_recorded"] is True,
            "actual partly installed head rows were not read before restoration")
    with np.load(s.output / first["evidence"]["path"], allow_pickle=False) as evidence:
        observed = evidence["observed_writable_rows_before_restore"]
        planned, parent = evidence["installed_rows"], evidence["parent_rows"]
        require(not SUPPORT.exact_words(observed, planned), "partial install evidence equals the full plan")
        require(not SUPPORT.exact_words(observed, parent), "partial install never changed actual model bytes")
        require(np.array_equal(observed[:, 0], planned[:, 0])
                and np.array_equal(observed[:, 1:], parent[:, 1:]),
                "actual readback is not the injected partly written row")
    restored(s)
    failure = run_scenario(directory / "readback_failure", fault="partial_install_readback_failure",
                           modes={0:"two_coordinate_update"})
    require(failure.error is None, repr(failure.error))
    failed_arm = failure.result["arms"][0]
    require(failed_arm["observed_writable_rows_before_restore_recorded"] is False,
            "failed readback was reported as recorded")
    require(any("pre-restoration writable-row readback" in error for error in failed_arm["errors"]),
            "actual readback error missing")
    require(failed_arm["parent_restored"] and not failed_arm["scientific_success"],
            "readback failure prevented rollback or was accepted")
    restored(failure)
    return {"planned_and_observed_rows_distinguished":True,
            "actual_partial_write_differs_from_both_plan_and_parent":True,
            "readback_failure_recorded_without_blocking_full_restore":True,
            "all_parameter_and_buffer_bytes_restored":True}


def nonhead_and_buffer(directory):
    s = run_scenario(directory, fault="nonhead_mutation")
    require(s.error is None, repr(s.error))
    first = s.result["arms"][0]
    require(not first["scientific_success"] and first["parent_restored"], "nonhead mutation passed")
    require(any("non-head" in error for error in first["errors"]), "nonhead check did not detect mutation")
    restored(s)
    return {"nonhead_parameter_and_boolean_buffer_mutation_detected":True, "full_restore":True}


def candidate_feature_mismatch(directory):
    s = run_scenario(directory, fault="candidate_feature_drift")
    require(s.error is None, repr(s.error))
    first = s.result["arms"][0]
    require(first["candidate_features_exactly_equal_parent"]["teacher"] is False,
            "candidate feature mismatch missed")
    require(not first["scientific_success"], "feature mismatch was accepted")
    require("teacher_changed_hidden" in first["evidence"]["arrays"], "changed features discarded")
    restored(s)
    return {"changed_hidden_retained":True, "scientific_rejection":True}


def frozen_word_mismatch(directory):
    s = run_scenario(directory, fault="frozen_word_drift")
    require(s.error is None, repr(s.error))
    first = s.result["arms"][0]
    encoding = first["encoding"]["transfer"]
    require(encoding["frozen_column_word_differences"] == 2, "signed-zero word differences missed")
    require(not encoding["exact_reconstruction"] and not first["scientific_success"], "word drift accepted")
    require("transfer_full_logits" in first["evidence"]["arrays"], "full fallback not retained")
    restored(s)
    return {"numerically_equal_signed_zero_word_changes_detected":2, "complete_fallback_retained":True}


def partial_metrics_evidence(directory):
    s = run_scenario(directory, metrics_failure=True)
    require(s.error is None, repr(s.error))
    first = s.result["arms"][0]
    require(not first["evaluated"] and first["parent_restored"], "metric error handling differs")
    require(set(first["encoding"]) == {"teacher", "protection"}, "partial encoding receipts lost")
    arrays = first["evidence"]["arrays"]
    require(all(name + "_full_logits_before_failure" in arrays for name in ("calibration", "transfer")),
            "completed but unprocessed forward arrays lost")
    require(all(name + "_writable_logits" in arrays for name in ("teacher", "protection")),
            "already encoded forward arrays lost")
    restored(s)
    return {"partial_encoding_receipts_retained":True, "all_four_completed_forward_arrays_retained":True}


def restoration_failure_stops(directory):
    s = run_scenario(directory, fault="restoration_failure")
    require(isinstance(s.error, RuntimeError), "restoration failure did not stop study")
    require(s.runtime.installations == 1 and len(s.result["arms"]) == 1, "later arm installed after failed restore")
    require(s.result["final_parent_restored"] is False, "failed outer restoration reported success")
    first = json.loads((s.output / "arm_00/RESULTS.json").read_text())
    require(not first["parent_restored"] and not first["scientific_success"], "failed restoration accepted")
    require(not (s.output / "arm_01/RESULTS.json").exists(), "later arm observed after failed restore")
    return {"fatal_restore_failure_recorded":True, "later_arms":0, "no_false_parent_restore_claim":True}


def sealed_fixture(directory):
    source, output, protocol, _ = make_fixture(directory)
    records = []
    for index, kappa in enumerate([0, .1, 1, 10]):
        arm = output / ("arm_%02d" % index)
        arm.mkdir()
        report = arm / "SOLVER.json"
        SUPPORT.write_new(report, {"accepted":False, "mock":True})
        candidate = SUPPORT.save_npz(output, "arm_%02d/PROPOSAL.npz" % index,
                                     {"update":np.asarray([[index]], dtype=np.float64)}, 8 * 1024**2)
        records.append({"index":index, "kappa":kappa, "accepted":False,
                        "solver_report":{"path":str(report.relative_to(output)),
                                         "sha256":SUPPORT.digest(report)},
                        "candidate":candidate})
    seal_sha = SUPPORT.seal_candidates(output, records, [0, .1, 1, 10])
    return source, output, protocol, records, seal_sha


def expect_read_rejection(source, output, protocol, records, seal_sha, contains):
    original = np.load
    calls = []
    result = {"transfer_members_read":0}
    def forbidden(*args, **kwargs):
        calls.append(True)
        raise AssertionError("NPZ was opened despite invalid seal/input")
    np.load = forbidden
    try:
        try:
            RUNNER.read_transfer_after_seal(source, protocol, output, records, seal_sha, result, SUPPORT)
        except ValueError as error:
            require(contains in str(error), "unexpected seal rejection: " + repr(error))
        else:
            raise AssertionError("invalid seal/input was accepted")
    finally:
        np.load = original
    require(not calls and result["transfer_members_read"] == 0, "rejection occurred after data exposure")


def in_memory_seal_mutation(directory):
    source, output, protocol, records, seal_sha = sealed_fixture(directory)
    records[0]["accepted"] = True
    expect_read_rejection(source, output, protocol, records, seal_sha, "in-memory numerical records")
    return {"mutated_caller_acceptance_rejected_before_member_read":True}


def sealed_file_mutations(directory):
    for key in ("solver_report", "candidate"):
        source, output, protocol, records, seal_sha = sealed_fixture(directory / key)
        path = output / records[0][key]["path"]
        with path.open("ab") as stream:
            stream.write(b"mock mutation")
        expect_read_rejection(source, output, protocol, records, seal_sha, "sealed numerical candidate/report")
    return {"changed_solver_report_rejected":True, "changed_proposal_bytes_rejected":True}


def compact_roundtrip(directory):
    parent = np.zeros((2, 5), dtype=np.float32)
    candidate = parent.copy()
    candidate[:, 0] = [1., 2.]
    writable = np.asarray([0], dtype=np.int64)
    encoded, detail = SUPPORT.compact_actual(parent, candidate, writable)
    restored_logits = parent.copy()
    restored_logits[:, writable] = encoded["writable_logits"]
    require(SUPPORT.exact_words(restored_logits, candidate), "F32 roundtrip differs")
    require(detail["reconstructed_sha256"] == detail["full_candidate"]["sha256"],
            "complete roundtrip SHA differs")
    candidate[0, 2] = np.float32(-0.0)
    fallback, changed = SUPPORT.compact_actual(parent, candidate, writable)
    require(changed["frozen_column_word_differences"] == 1 and not changed["exact_reconstruction"],
            "signed-zero encoding check used value equality")
    require(SUPPORT.exact_words(fallback["full_logits"], candidate), "failed encoding did not preserve exact full bytes")
    SUPPORT.save_npz(directory, "ENCODING_ARRAYS.npz",
                     {"parent":parent, "candidate":candidate, "writable":writable}, 8 * 1024**2)
    SUPPORT.write_new(directory / "ENCODING_RECEIPTS.json", {"positive":detail, "signed_zero":changed})
    return {"complete_reconstructed_sha_verified":True, "signed_zero_full_fallback_verified":True}


def phase_failure_cost(directory):
    runtime, phases = FakeRuntime(), {}
    try:
        with SUPPORT.phase(phases, "interrupted_stage", runtime):
            runtime.counter["head_calls"] += 1
            raise RuntimeError("injected phase failure")
    except RuntimeError:
        pass
    require(not phases["interrupted_stage"]["complete"], "failed phase marked complete")
    require(phases["interrupted_stage"]["model_counts"]["head_calls"] == 1, "failed phase lost model cost")
    require(phases["interrupted_stage"]["wall_seconds"] >= 0
            and phases["interrupted_stage"]["cpu_seconds"] >= 0, "failed phase lost timing")
    try:
        with SUPPORT.phase(phases, "interrupted_stage", runtime):
            raise AssertionError("duplicate phase ran")
    except ValueError:
        pass
    else:
        raise AssertionError("same named phase silently replayed")
    SUPPORT.write_new(directory / "PHASE_RECEIPT.json", phases)
    return {"failure_costs_retained":True, "silent_named_stage_replay_rejected":True}


def independent_parent_mismatch(directory):
    s = run_scenario(directory, fault="independent_parent_drift")
    require(isinstance(s.error, ValueError) and "fresh parent features" in str(s.error),
            "independent parent feature mismatch missed")
    require(len(s.solver.calls) == 4 and s.runtime.installations == 0, "unexpected fit/install count")
    require(not s.transfer_opens and s.result["transfer_members_read"] == 0,
            "parent mismatch exposed transfer panel")
    restored(s)
    return {"four_candidates_sealed":True, "parent_mismatch_rejected_before_transfer":True}


def interrupted_numerical_trace(directory):
    s = run_scenario(directory, modes={1:"interrupt"})
    require(isinstance(s.error, TimeoutError), "numeric interruption did not propagate")
    require(len(s.solver.calls) == 2 and len(s.result["numerical_records"]) == 2,
            "later numerical arm ran after timeout")
    partial = json.loads((s.output / "arm_01/SOLVER_INTERRUPTED.json").read_text())
    require(partial["partial_solver_trace"]["available"] is True, "already-created inner trace was lost")
    require(partial["partial_solver_trace"]["report"]["inner_trace"][0]["already_created_evaluations"] == 7,
            "retained trace differs")
    require(not s.result["phases"]["numerical_solve_01"]["complete"], "interrupted solve marked complete")
    require(not (s.output / "ALL_CANDIDATES_SEALED.json").exists(), "incomplete four-arm batch sealed")
    require(not s.transfer_opens and s.runtime.installations == 0, "interrupted fitting caused exposure/install")
    restored(s)
    return {"partial_solver_trace_retained":True, "later_numerical_calls":0, "transfer_member_reads":0}


def ordinary_numeric_exception(directory):
    s = run_scenario(directory, modes={1:"exception"})
    require(s.error is None and len(s.solver.calls) == 4, "ordinary numeric failure retried or halted fixed batch")
    record = s.result["numerical_records"][1]
    require(not record["accepted"] and record["status"] == "unexpected_solver_exception",
            "numeric exception not preserved as rejection")
    report = json.loads((s.output / record["solver_report"]["path"]).read_text())
    require("ArithmeticError" in report["traceback"] and report["counts"] is None,
            "numeric exception evidence or unknown-cost disclosure lost")
    require(report["partial_solver_trace"]["available"] is True,
            "already-created trace of ordinary solver exception was lost")
    require(s.runtime.installations == 3, "rejected exception arm installed")
    restored(s)
    return {"all_registered_arms_reported_once":True, "exception_arm_not_installed":True}


def evidence_failure_stops(directory):
    s = run_scenario(directory, evidence_failure=True)
    require(isinstance(s.error, RuntimeError) and "evidence persistence" in str(s.error),
            "evidence write failure did not stop later arms")
    require(s.runtime.installations == 1 and len(s.result["arms"]) == 1,
            "later arm installed after evidence failure")
    first = json.loads((s.output / "arm_00/RESULTS.json").read_text())
    require(first["parent_restored"] and not first["scientific_success"], "failure was not rejected after restore")
    require(any("evidence:" in item for item in first["errors"]), "evidence failure receipt missing")
    restored(s)
    return {"evidence_failure_recorded_after_full_restore":True, "later_installs":0}


def incomplete_snapshot_rejection(directory):
    runtime = FakeRuntime()
    parent_state = runtime.state_digest()
    parent_head = runtime.model.embed_out.weight.array.copy()
    runtime.model.backbone.array[...] += 1
    result = {"phases":{}, "integrity_errors":[]}
    RUNNER.finalize_parent(runtime, None, parent_state, parent_head, HELPERS, SUPPORT, result)
    require(result["final_parent_restored"] is False and result["integrity_errors"],
            "missing snapshot falsely claimed restoration")
    SUPPORT.write_new(directory / "RESTORATION_RECEIPT.json", result)
    return {"missing_complete_snapshot_not_reported_restored":True}


def transfer_bytes_changed(directory):
    source, output, protocol, records, seal_sha = sealed_fixture(directory)
    with (source / "transfer.npz").open("ab") as stream:
        stream.write(b"mock changed transfer archive")
    expect_read_rejection(source, output, protocol, records, seal_sha, "transfer archive changed")
    return {"changed_transfer_archive_rejected_before_member_read":True}


TESTS = [
    ("ordering_success", ordering_success),
    ("all_numeric_rejected", all_rejected),
    ("mixed_numeric_rejections", mixed_rejections),
    ("interruptions_after_install", interruption_after_install),
    ("partial_installation", partial_installation),
    ("nonhead_and_buffer_mutation", nonhead_and_buffer),
    ("candidate_feature_mismatch", candidate_feature_mismatch),
    ("frozen_word_mismatch", frozen_word_mismatch),
    ("partial_metrics_evidence", partial_metrics_evidence),
    ("restoration_failure_stops", restoration_failure_stops),
    ("in_memory_seal_mutation", in_memory_seal_mutation),
    ("sealed_file_mutations", sealed_file_mutations),
    ("compact_roundtrip_signed_zero", compact_roundtrip),
    ("phase_failure_cost", phase_failure_cost),
    ("independent_parent_mismatch", independent_parent_mismatch),
    ("interrupted_numerical_trace", interrupted_numerical_trace),
    ("ordinary_numeric_exception", ordinary_numeric_exception),
    ("evidence_failure_stops", evidence_failure_stops),
    ("incomplete_snapshot_rejection", incomplete_snapshot_rejection),
    ("transfer_bytes_changed", transfer_bytes_changed),
]


def main():
    global SUPPORT, HELPERS, INHERITED, METRICS, ARM, RUNNER, ACTUAL_PROTOCOL
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-freeze-sha256", required=True)
    args = parser.parse_args()
    source, output = Path(__file__).resolve().parent, args.output.resolve()
    freeze_path = source / "SOURCE_FREEZE.json"
    require(hashlib.sha256(freeze_path.read_bytes()).hexdigest() == args.expected_freeze_sha256,
            "mock source freeze differs")
    freeze = json.loads(freeze_path.read_text())
    before = {name:hashlib.sha256((source / name).read_bytes()).hexdigest() for name in freeze["files"]}
    require(before == freeze["files"], "bound source bytes changed before mocks")
    output.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location("actual_support", source / "actual_support.py")
    SUPPORT = importlib.util.module_from_spec(spec)
    sys.modules["actual_support"] = SUPPORT
    spec.loader.exec_module(SUPPORT)
    HELPERS = SUPPORT.load_module("mock_actual_helpers", source / "../path_probability_actual_v3_fresh_features/runner_helpers.py")
    INHERITED = SUPPORT.load_module("mock_actual_runtime", source / "../probability_resume_v2/run_model_experiment.py")
    METRICS = SUPPORT.load_module("mock_actual_metrics", source / "../probability_resume_v2/bounded_metrics.py")
    ARM = SUPPORT.load_module("actual_arm", source / "actual_arm.py")
    RUNNER = SUPPORT.load_module("mock_actual_runner", source / "run_actual_model.py")
    ACTUAL_PROTOCOL = json.loads((source / "PROTOCOL.json").read_text())
    mock_protocol = json.loads((source / "MOCK_PROTOCOL.json").read_text())
    require(mock_protocol["groups"] == [name for name, _ in TESTS], "frozen mock plan differs")
    import scipy
    from threadpoolctl import threadpool_limits
    versions = {"python":platform.python_version(), "numpy":np.__version__, "scipy":scipy.__version__}
    require(versions["numpy"] == mock_protocol["numpy"] and versions["scipy"] == mock_protocol["scipy"],
            "registered mock numerical libraries differ")
    started, cpu_started = time.monotonic(), time.process_time()
    results = {"schema":"pft.functional-kl-actual-mock-results.v1",
               "source_freeze_sha256":args.expected_freeze_sha256, "versions":versions,
               "groups":[], "actual_solver_calls":0, "real_model_calls":0,
               "real_transfer_panel_reads":0, "scope":"Fault-injection control tests; no scientific fit or model."}
    limits = threadpool_limits(limits=2)
    try:
        for name, function in TESTS:
            directory = output / name
            directory.mkdir()
            beginning, cpu = time.monotonic(), time.process_time()
            receipt = {"name":name, "passed":False}
            try:
                receipt["checks"] = function(directory)
                receipt["passed"] = True
            except BaseException as error:
                receipt.update(error=repr(error), traceback=traceback.format_exc())
            receipt.update(wall_seconds=time.monotonic()-beginning,
                           cpu_seconds=time.process_time()-cpu)
            SUPPORT.write_new(directory / "GROUP_RESULT.json", receipt)
            results["groups"].append(receipt)
            print(json.dumps(receipt, allow_nan=False), flush=True)
    finally:
        limits.restore_original_limits()
    after = {name:SUPPORT.digest(source / name) for name in freeze["files"]}
    results.update(source_bytes_unchanged=after == before,
                   freeze_bytes_unchanged=SUPPORT.digest(freeze_path) == args.expected_freeze_sha256,
                   torch_imported="torch" in sys.modules,
                   wall_seconds=time.monotonic()-started,
                   process_cpu_seconds=time.process_time()-cpu_started)
    results["passed"] = bool(all(item["passed"] for item in results["groups"])
                             and results["source_bytes_unchanged"] and results["freeze_bytes_unchanged"]
                             and not results["torch_imported"])
    results["passed_groups"] = sum(item["passed"] for item in results["groups"])
    results["total_groups"] = len(TESTS)
    results["artifacts"] = [{"path":str(path.relative_to(output)), "bytes":path.stat().st_size,
                             "sha256":SUPPORT.digest(path)}
                            for path in sorted(output.rglob("*")) if path.is_file()]
    SUPPORT.write_new(output / "RESULTS.json", results)
    print(json.dumps({"passed":results["passed"], "passed_groups":results["passed_groups"],
                      "total_groups":len(TESTS), "source_bytes_unchanged":results["source_bytes_unchanged"],
                      "real_model_calls":0, "actual_solver_calls":0}, allow_nan=False), flush=True)
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

