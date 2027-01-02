"""Finite qualification of a separate terminal projection policy and fixed new panel."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(name, "1")
import numpy as np
import scipy

from projection import BASELINE, BUDGET_MARGIN, RADIUS, TAU, ProjectedStem, project_margin
from consumer import Kernel, build_kernel, prepare_words, sha, witness, write_json
from driver import accuracy, counters, owner_refusals, require, run_panel
from reference import bits, exact_score, rational, software_scores
from replay import recover_panel

ROOT = Path(__file__).resolve().parent
NEW_SHA = "b024720e2a2dc8a25bc8bb828aee0cd4df5ee22cc84a3b5e40dc2a281676965f"
BASE_BINDING_BLOB = "aeab0c3d9c3e35cee7d15787a8db3842dba6a776"


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def source_check():
    receipts = []
    for namespace, root in (("baseline", BASELINE), ("projection", ROOT)):
        raw = (root / "SOURCE_BINDING.json").read_bytes()
        if namespace == "baseline":
            require(git_blob(raw) == BASE_BINDING_BLOB, "baseline source binding changed")
        binding = json.loads(raw)
        require(binding["schema"] == "hepta.hcsn.q77.source-binding.v1", "source binding schema")
        receipts.append(dict(path=namespace + "/SOURCE_BINDING.json", sha256=sha(raw), git_blob=git_blob(raw)))
        for row in binding["files"]:
            path = root / row["path"]
            require(path.resolve().is_relative_to(root), "binding path escapes capsule")
            raw = path.read_bytes()
            require(git_blob(raw) == row["git_blob"], "source/input identity: " + row["path"])
            receipts.append(dict(path=namespace + "/" + row["path"], bytes=len(raw),
                                 sha256=sha(raw), git_blob=row["git_blob"]))
    return receipts


def load_old():
    spec = importlib.util.spec_from_file_location("fixed_q77_qualification", BASELINE / "qualify.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.load_data(), module.margin_report


def freeze_inputs(output, data, source_receipts):
    episodes = recover_panel(BASELINE, output, data)
    raw = (ROOT / "frozen_inputs/NEW192_INPUTS.npz").read_bytes()
    require(sha(raw) == NEW_SHA, "new panel pre-registration hash")
    with np.load(ROOT / "frozen_inputs/NEW192_INPUTS.npz", allow_pickle=False) as a:
        new = {key: a[key].copy() for key in a.files}
    require(new["inputs"].shape == (192, 65, 32) and new["truth"].shape == (192, 64),
            "pre-registered 192 episode shapes")
    manifest = json.loads((ROOT / "frozen_inputs/NEW192_EPISODES.json").read_text())
    from tools.hcsn.evidence_cell_20261230.qualify import array_hash
    old_hashes = {array_hash(e["inputs"]) for e in episodes}
    cold = np.load(BASELINE / "frozen_source/tools/hcsn/evidence_cell_20261230/results/COLD_INPUTS.npy",
                   allow_pickle=False)
    old_hashes.add(array_hash(cold))
    expected = [(family, pair, mirror) for family in ("static", "markov", "forced_switch")
                for pair in range(384, 416) for mirror in (1, -1)]
    require([(m["family"], m["pair"], m["mirror"]) for m in manifest] == expected
            and [m["index"] for m in manifest] == list(range(192)), "new panel generator order")
    require(len(manifest) == 192 and all(array_hash(row) == meta["input_hash"]
            for row, meta in zip(new["inputs"], manifest)), "new input manifest identity")
    require(not old_hashes.intersection(meta["input_hash"] for meta in manifest), "new input equals old panel")
    old_inputs = np.stack([e["inputs"] for e in episodes] + [cold])
    old_truth = np.r_[[int(e["truth"][-1]) for e in episodes], 1]
    write_json(output / "PRE_EVALUATION_FREEZE.json",
               dict(created_utc=datetime.now(timezone.utc).isoformat(), source_files=source_receipts,
                    protocol_sha256=sha((ROOT / "PROTOCOL.json").read_bytes()),
                    old_panel_sha256=sha((output / "RECOVERED_FIXED_INPUTS.npz").read_bytes()),
                    new192_input_sha256=NEW_SHA, parent_model_calls=0, candidate_readout_calls=0,
                    tau_hex=TAU.hex(), radius_hex=RADIUS.hex(),
                    scope="New pre-frozen same-family inputs relative to P3; not a claim of global repository non-use"))
    return old_inputs, old_truth, new["inputs"], new["truth"][:, -1]


def finite_stage(kernel, data, margin_report, output):
    p = data["LP_INPUT_ARRAYS"]
    h = np.vstack((p["all_terminal_features"], p["cold_terminal_h"]))
    native = np.r_[p["all_terminal_native_margin"], p["cold_native_margin"]]
    proposal = kernel.predict(h)
    rows = [project_margin(m, q) for m, q in zip(native, proposal)]
    projected = np.array([row[0] for row in rows], dtype=np.float64)
    reasons = [row[1] for row in rows]
    indices = np.r_[0, p["selected_old_correct_indices"], 768]
    component, mismatches = [], []
    coefficients = witness(BASELINE / "frozen_inputs/EXACT_WITNESS_ARRAYS.npz")
    for i, (feature, label, bound) in enumerate(zip(data["h"], data["labels"], p["b"])):
        exact = exact_score(feature, coefficients)
        slack = int(label) * exact - Fraction(float(bound))
        value = Fraction(float(proposal[indices[i]]))
        error = abs(value - exact)
        software = software_scores(feature, kernel.hi, kernel.lo)[1]
        if bits(software) != bits(proposal[indices[i]]):
            mismatches.append(i)
        component.append(dict(row=i, error=rational(error), original_exact_slack=rational(slack),
                              precision_reserve_pass=slack > 0 and 4 * error <= slack))
    parent_strict = bool(np.all(native[indices[1:]] * data["labels"][1:] >= p["b"][1:]))
    proposal_strict = margin_report(proposal[indices], data)
    projected_strict = margin_report(projected[indices], data)
    deltas = [Fraction(float(z)) - Fraction(float(m)) for z, m in zip(projected, native)]
    other_mse = sum((d*d for d in deltas[1:768]), Fraction(0)) / (767 * 65)
    cold_mse = deltas[768]**2 / 65
    budget = Fraction(130) * Fraction(RADIUS)**2 / (767 * 65)
    arithmetic = (Fraction(BUDGET_MARGIN) == Fraction(RADIUS) - Fraction(TAU)
                  and Fraction(TAU) >= Fraction(.020001)
                  and np.float32(TAU).item() == TAU
                  and float(np.nextafter(np.float32(TAU), np.float32(-np.inf))) < .020001)
    target_admitted = abs(Fraction(float(native[0]))) + Fraction(TAU) <= Fraction(RADIUS)
    qualified = (parent_strict and proposal_strict["strict_639"] and projected_strict["strict_639"]
                 and arithmetic and target_admitted and not mismatches
                 and all(row["precision_reserve_pass"] for row in component)
                 and all(abs(d) <= Fraction(RADIUS) for d in deltas)
                 and other_mse <= budget < Fraction(1, 10000) and cold_mse == 0)
    result = dict(qualified=qualified, parent_strict_retained_rows=parent_strict,
                  component_terminal_gate=proposal_strict, projected_terminal_gate=projected_strict,
                  exact_budget_arithmetic=arithmetic, target_admitted_exactly=target_admitted,
                  max_radius_exact=rational(max(abs(d) for d in deltas)),
                  exact_other767_mse=rational(other_mse), exact_cold_mse=rational(cold_mse),
                  exact_other767_mse_bound=rational(budget), target_nonterminal_change=0,
                  original_parent_min_signed_margin=float(np.min(
                      native[p["selected_old_correct_indices"]] * p["all_terminal_truth"][p["selected_old_correct_indices"]])),
                  cold_parent_margin=float(native[-1]), target_parent_margin=float(native[0]),
                  tau=TAU, radius=RADIUS, reason_counts={r: reasons.count(r) for r in sorted(set(reasons))},
                  accuracy=accuracy(native[:768], projected[:768], p["all_terminal_truth"]),
                  software_bit_mismatches=mismatches, new_model_calls=0, new_optimizer_calls=0)
    np.savez_compressed(output / "FINITE_PROJECTION_ARRAYS.npz", proposal=proposal, projected=projected,
                        parent_margin=native, constraint_indices=indices)
    write_json(output / "COMPONENT_REFERENCE_639.json", component)
    write_json(output / "FINITE_PROJECTION_RESULT.json", result)
    return result, dict(projected=projected, proposal=proposal)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, model = time.perf_counter(), None
    try:
        sources = source_check()
        write_json(args.output / "SOURCE_FREEZE.json", dict(files=sources))
        require(np.__version__ == "2.3.5" and scipy.__version__ == "1.17.0"
                and sys.byteorder == "little" and platform.machine() == "x86_64", "frozen runtime")
        write_json(args.output / "ENVIRONMENT.json", dict(python=sys.version, numpy=np.__version__,
                   scipy=scipy.__version__, platform=platform.platform(), machine=platform.machine()))
        data, margin_report = load_old()
        old_inputs, old_truth, new_inputs, new_truth = freeze_inputs(args.output, data, sources)
        witness_path = BASELINE / "frozen_inputs/EXACT_WITNESS_ARRAYS.npz"
        artifact = args.output / "READOUT_WORDS.npz"
        prepare_words(witness_path, artifact)
        library = build_kernel(args.output / "build")
        kernel = Kernel(library, artifact, witness_path)
        finite, arrays = finite_stage(kernel, data, margin_report, args.output)
        model = ProjectedStem(kernel)
        old, last, prequery = run_panel(model, args.output / "old_panel", "frozen_old768_plus_cold",
                                        old_inputs, old_truth, data=data, finite=arrays)
        refusals = owner_refusals(model, last, prequery) if old["passed"] else []
        write_json(args.output / "OWNER_REFUSALS.json", refusals)
        new, _, _ = run_panel(model, args.output / "new192_panel", "preregistered_same_family_new192",
                              new_inputs, new_truth)
        source_unchanged = source_check() == sources
        old_qualified = (finite["qualified"] and old["passed"] and len(refusals) == 10
                         and all(row["rejected"] for row in refusals)
                         and all(old.get("event_margin_rmse", {}).get(k, float("inf")) <= .01
                                 for k in ("cold", "other767")))
        new_accuracy = new.get("new192_accuracy", {})
        new_retention = new.get("event_margin_rmse", {}).get("all", float("inf")) <= .01
        new_no_regression = new["passed"] and not new_accuracy.get("regression_indices", [None])
        new_gain = new_no_regression and new_retention and new_accuracy.get("net_correct_change", 0) > 0
        result = dict(schema="hepta.hcsn.terminal-projection.qualification.v1",
                      execution_complete=old["passed"] and new["passed"], old_panel_qualified=old_qualified,
                      new192_no_classification_regression=new_no_regression,
                      new192_event_rmse_le_001=new_retention, new192_strict_same_family_gain=new_gain,
                      finite=finite, old_panel=old, new192_panel=new, counters=counters(model),
                      source_and_inputs_unchanged=source_unchanged,
                      new_LP_calls=0, new_QP_calls=0, new_training_calls=0, fitted_on_new192=False,
                      full_model_FP32=False, live_adopted=False, device_or_HIA_qualified=False,
                      scope="Finite old panel plus pre-frozen same-family new inputs; no cross-task/general capability claim",
                      seconds=time.perf_counter() - started)
        write_json(args.output / "RESULT.json", result)
        print(json.dumps(dict(old_panel_qualified=old_qualified, new192_gain=new_gain,
                              actual_model_calls=model.step_attempts), sort_keys=True))
        return 0 if old_qualified and new["passed"] and new_no_regression and new_retention and source_unchanged else 2
    except BaseException as error:
        write_json(args.output / "FAILURE.json", dict(type=type(error).__name__, detail=str(error),
                   traceback=traceback.format_exc(), counters=None if model is None else counters(model),
                   seconds=time.perf_counter() - started))
        raise


if __name__ == "__main__":
    raise SystemExit(main())
