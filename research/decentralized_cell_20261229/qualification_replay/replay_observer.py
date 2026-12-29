#!/usr/bin/env python3
"""Observe the pinned study without modifying its source or decision function."""
import argparse
import copy
import hashlib
import importlib.util
import inspect
import io
import json
import math
import os
from pathlib import Path
import platform
import sys
import traceback
from contextlib import redirect_stdout

import numpy as np

SOURCE_SHA256 = "03cf5c75d4b2c3fd936f0ab7934cd9b0aa20afc54be03f05e9966fedcbf9e05a"
REFERENCE_SHA256 = "18b8a3c942e6256028e4dde7d5dc40d5a55a4f23bf7fb15feeabb17f48deb86b"
REQUEST_ID = "ce99-cell-qualification-replay-20261229-v1"
CONTROLS = ("observed_route", "best_fixed", "pooled_head", "dense_compatible")
METHODS = ("composed_sparse",) + CONTROLS
CONTEXTS = ("factor_cues", "opaque_pair_cues")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_sha256(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def differences(expected, actual, path=""):
    """Retain every mismatch; float equality means identical binary64 bits."""
    result = []
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(set(expected) | set(actual)):
            if key not in expected or key not in actual:
                result.append(dict(path=path + "/" + key, expected=expected.get(key),
                                   actual=actual.get(key), kind="missing_key"))
            else:
                result.extend(differences(expected[key], actual[key], path + "/" + key))
    elif isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            result.append(dict(path=path, expected_length=len(expected), actual_length=len(actual)))
        for i, (left, right) in enumerate(zip(expected, actual)):
            result.extend(differences(left, right, path + "/" + str(i)))
    elif isinstance(expected, float) and isinstance(actual, float):
        if expected.hex() != actual.hex():
            result.append(dict(path=path, expected=expected, actual=actual,
                               expected_hex=expected.hex(), actual_hex=actual.hex(), kind="float_bits"))
    elif type(expected) is not type(actual) or expected != actual:
        result.append(dict(path=path, expected=expected, actual=actual, kind="value_or_type"))
    return result


def compare_results(reference, replay):
    checked = ("rows", "details", "summary", "arguments", "source_sha256", "schema",
               "synthetic_only", "new_external_teacher_requests", "claimed_independent_users",
               "topology_scope", "training_algorithm", "bp_steps", "campaign_alpha",
               "adopted_in_production", "cost_scope", "unmodeled_costs")
    mismatches = []
    for key in checked:
        mismatches.extend(differences(reference[key], replay[key], "/" + key))
    return dict(exact=not mismatches, mismatch_count=len(mismatches), mismatches=mismatches,
                checked_fields=list(checked), rows=len(replay["rows"]), candidates=len(replay["details"]),
                runtime_fields_excluded=["python", "numpy", "elapsed_seconds"],
                reference_runtime={k: reference[k] for k in ("python", "numpy", "elapsed_seconds")},
                replay_runtime={k: replay[k] for k in ("python", "numpy", "elapsed_seconds")})


class QualificationObserver:
    def __init__(self, study, output):
        self.study, self.output = study, Path(output)
        self.original = study.qualify
        source, start = inspect.getsourcelines(self.original)
        anchors = [start + i for i, line in enumerate(source)
                   if line.strip() == "if np.any(np.abs(gain) > 1 + 1e-14):"]
        require(len(anchors) == 1, "pinned qualification observation anchor changed")
        self.anchor, self.records = anchors[0], []

    def __call__(self, predictions, target, cost, alpha):
        caller = inspect.currentframe().f_back
        require(caller.f_code is self.study.run_seed.__code__, "unexpected qualification caller")
        seed, context = caller.f_locals["seed"], caller.f_locals["context_kind"]
        data = caller.f_locals["qualification"]
        require(context in CONTEXTS and 29122026 <= seed < 29122050, "unfrozen candidate")
        require(target is data["target"], "qualification target binding")
        key = f"{context}-{seed}"
        capture = dict(gain={}, loss={})
        old_trace = sys.gettrace()
        require(old_trace is None, "refuse to replace an existing tracing owner")

        def trace(frame, event, arg):
            if frame.f_code is not self.original.__code__:
                return None
            local = frame.f_locals
            if event == "line" and frame.f_lineno == self.anchor:
                control = local["control"]
                require(control in CONTROLS and control not in capture["gain"], "duplicate observation")
                capture["gain"][control] = np.array(local["gain"], dtype="<f8", copy=True)
                capture["loss"][control] = np.array(local["loss"], dtype="<f8", copy=True)
                capture["candidate"] = np.array(local["candidate"], dtype="<f8", copy=True)
                capture["bound"] = float(local["bound"])
            if event == "return" and isinstance(arg, dict):
                capture["evidence"] = {name: np.array(value, dtype="<f8", copy=True)
                                       for name, value in local["evidence"].items()}
            return trace

        try:
            sys.settrace(trace)
            decision = self.original(predictions, target, cost, alpha)
        except BaseException as error:
            partial = {"gain_" + c: a for c, a in capture["gain"].items()}
            if partial:
                np.savez_compressed(self.output / (key + ".partial.npz"), **partial)
            write_json(self.output / (key + ".failure.json"),
                       dict(seed=seed, context=context, error=repr(error), traceback=traceback.format_exc()))
            raise
        finally:
            sys.settrace(old_trace)

        require(set(capture["gain"]) == set(CONTROLS), "incomplete qualification observation")
        gain = np.column_stack([capture["gain"][c] for c in CONTROLS]).astype("<f8")
        loss = np.column_stack([capture["candidate"]] + [capture["loss"][c] for c in CONTROLS]).astype("<f8")
        evidence = np.column_stack([capture["evidence"][c] for c in CONTROLS]).astype("<f8")
        threshold = math.log(1 / alpha)
        mask = np.zeros(len(target), dtype="u1")
        for i in range(4):
            mask |= ((evidence[:, i] >= threshold).astype("u1") << i)
        hits = np.flatnonzero(mask == 15)
        require(decision["first_all_crossing"] == (int(hits[0] + 1) if len(hits) else None),
                "observed float prefix disagrees with original return")
        filename = key + ".npz"
        np.savez_compressed(self.output / filename, gain=gain, normalized_loss=loss,
                            declared_cost=np.asarray([cost[m]["declared_cost"] for m in METHODS], dtype="<f8"),
                            gain_bound=np.asarray(capture["bound"], dtype="<f8"),
                            alpha=np.asarray(alpha, dtype="<f8"),
                            truth_pair=np.column_stack((data["left"], data["right"])).astype("u1"),
                            binary_control_cross_mask=mask)
        record = dict(seed=seed, context=context, file=filename, sha256=sha256(self.output / filename),
                      samples=len(target), controls=list(CONTROLS), loss_methods=list(METHODS),
                      gain_sha256=array_sha256(gain), normalized_loss_sha256=array_sha256(loss),
                      binary_log_evidence_sha256=array_sha256(evidence),
                      qualification_target_sha256=array_sha256(np.asarray(target, dtype="<f8")),
                      prediction_sha256={m: array_sha256(np.asarray(v, dtype="<f8"))
                                         for m, v in predictions.items()},
                      stake_float_hex=[float(s).hex() for s in self.study.STAKES],
                      float_log_threshold_hex=threshold.hex(), decision=copy.deepcopy(decision),
                      qualification_seen_count=sum((int(a), int(b)) in self.study.OBSERVED
                                                   for a, b in zip(data["left"], data["right"])))
        self.records.append(record)
        write_json(self.output / "WITNESS_INDEX.json", self.index(False))
        return decision

    def index(self, complete):
        return dict(schema="hepta.qualification-observation.v1", request_id=REQUEST_ID,
                    source_sha256=SOURCE_SHA256, reference_sha256=REFERENCE_SHA256,
                    complete=complete, candidates=self.records,
                    interpretation="new deterministic replay observations; not recovered historical arrays")


def run_replay(source, reference_path, output):
    source, reference_path, output = Path(source), Path(reference_path), Path(output)
    require(sha256(source) == SOURCE_SHA256, "frozen source identity mismatch")
    require(sha256(reference_path) == REFERENCE_SHA256, "original result identity mismatch")
    require(not output.exists(), "refusing to overwrite replay output")
    reference = json.loads(reference_path.read_text())
    require(len(reference["rows"]) == 576 and len(reference["details"]) == 48, "original grid size")
    require({k: reference["arguments"][k] for k in ("seeds", "train", "selection", "qualification", "test")} ==
            dict(seeds=24, train=2048, selection=512, qualification=8192, test=2048), "original sizes changed")
    output.mkdir(parents=True)
    spec = importlib.util.spec_from_file_location("hepta_frozen_topology_replay_v1", source)
    study = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = study
    spec.loader.exec_module(study)
    observer = QualificationObserver(study, output)
    config = io.StringIO()
    with redirect_stdout(config):
        np.show_config()
    write_json(output / "ENVIRONMENT.json", dict(python=platform.python_version(), numpy=np.__version__,
               platform=platform.platform(), byteorder=sys.byteorder, numpy_config=config.getvalue(),
               thread_limits={k: os.environ.get(k) for k in
                              ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}))
    status = dict(completed=False, exact_reference_reproduction=False,
                  request_id=REQUEST_ID, original_history_recovered=False, new_worlds=0,
                  new_alpha=0, adoption_changed=False)
    try:
        study.qualify = observer
        replay = study.run(argparse.Namespace(**reference["arguments"]))
        write_json(output / "REPLAY_RESULT.json", replay)
        comparison = compare_results(reference, replay)
        write_json(output / "REFERENCE_COMPARISON.json", comparison)
        require(len(observer.records) == 48, "not all original candidates observed")
        status.update(completed=True, exact_reference_reproduction=comparison["exact"],
                      mismatch_count=comparison["mismatch_count"])
    except BaseException as error:
        status["failure"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    finally:
        study.qualify = observer.original
        status["source_bytes_unchanged"] = sha256(source) == SOURCE_SHA256
        write_json(output / "WITNESS_INDEX.json", observer.index(status["completed"]))
        write_json(output / "REPLAY_STATUS.json", status)
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    status = run_replay(args.source, args.reference, args.output)
    print(json.dumps(status, ensure_ascii=False))
    raise SystemExit(0 if status["completed"] and status["exact_reference_reproduction"] else 1)
