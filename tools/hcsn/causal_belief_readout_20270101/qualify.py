"""One finite qualification of the fixed causal candidate; preserve every failure."""
import argparse
from datetime import datetime, timezone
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

from projection import BASELINE, BUDGET_MARGIN, RADIUS, TAU, ProjectedStem
from consumer import Kernel, build_kernel, prepare_words, sha, write_json
import belief_reference
from unit_checks import run_checks
from qualification import PRIOR, driver, require, finite_stage, verify_actual_auxiliary, extra_refusals
counters, owner_refusals, run_panel = driver.counters, driver.owner_refusals, driver.run_panel
from artifact_io import recover_panel

ROOT = Path(__file__).resolve().parent
NEW_SHA = "f3b941d27c60d37cc2753664c71c2c634b43bc8b3680444b12715b532f1b1136"
PRIOR_FILES = {"driver.py": "0d9a6cc63907e1f8192d5c4d7e4add461388e94d",
               "frozen_inputs/NEW192_EPISODES.json": "103e4a40064e4e6878a2daabc8c24bac25b4e2bf"}
BASE_BINDING_BLOB = "aeab0c3d9c3e35cee7d15787a8db3842dba6a776"


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def source_check():
    receipts = []
    for namespace, root in (("baseline", BASELINE), ("candidate", ROOT)):
        raw = (root / "SOURCE_BINDING.json").read_bytes()
        if namespace == "baseline":
            require(git_blob(raw) == BASE_BINDING_BLOB, "baseline source binding changed")
        binding = json.loads(raw)
        require(binding["schema"] in ("hepta.hcsn.q77.source-binding.v1",
                "hepta.hcsn.causal-belief.source-binding.v1"), "source binding schema")
        receipts.append(dict(path=namespace + "/SOURCE_BINDING.json", sha256=sha(raw), git_blob=git_blob(raw)))
        for row in binding["files"]:
            path = root / row["path"]
            require(path.resolve().is_relative_to(root), "binding path escapes capsule")
            raw = path.read_bytes()
            require(len(raw) == row["bytes"] and sha(raw) == row["sha256"]
                    and git_blob(raw) == row["git_blob"], "source/input identity: " + row["path"])
            receipts.append(dict(path=namespace + "/" + row["path"], bytes=len(raw),
                                 sha256=sha(raw), git_blob=row["git_blob"]))
    for name, expected in PRIOR_FILES.items():
        raw = (PRIOR / name).read_bytes()
        require(git_blob(raw) == expected, "prior replay/input-manifest identity")
        receipts.append(dict(path="prior/" + name, sha256=sha(raw), git_blob=expected))
    return receipts


def load_old():
    spec = importlib.util.spec_from_file_location("fixed_q77_qualification", BASELINE / "qualify.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.load_data(), module.margin_report


def freeze_inputs(output, data, source_receipts):
    episodes = recover_panel(BASELINE, output, data)
    raw = (ROOT / "NEW192_INPUTS.npz").read_bytes()
    require(sha(raw) == NEW_SHA, "new panel pre-registration hash")
    with np.load(ROOT / "NEW192_INPUTS.npz", allow_pickle=False) as a:
        new = {key: a[key].copy() for key in a.files}
    require(new["inputs"].shape == (192, 65, 32) and new["truth"].shape == (192, 64),
            "pre-registered 192 episode shapes")
    manifest = json.loads((ROOT / "NEW192_EPISODES.json").read_text())
    from tools.hcsn.evidence_cell_20261230.qualify import array_hash
    old_hashes = {array_hash(e["inputs"]) for e in episodes}
    cold = np.load(BASELINE / "frozen_source/tools/hcsn/evidence_cell_20261230/results/COLD_INPUTS.npy",
                   allow_pickle=False)
    old_hashes.add(array_hash(cold))
    prior = json.loads((PRIOR / "frozen_inputs/NEW192_EPISODES.json").read_text())
    old_hashes.update(row["input_hash"] for row in prior)
    expected = [(family, pair, mirror) for family in ("static", "markov", "forced_switch")
                for pair in range(512, 544) for mirror in (1, -1)]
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
                    old_panel_sha256=json.loads((output / "INPUT_RECOVERY.json").read_text())["sha256"],
                    new192_input_sha256=NEW_SHA, parent_model_calls=0, candidate_readout_calls=0,
                    tau_hex=TAU.hex(), radius_hex=RADIUS.hex(),
                    scope="Pre-frozen pairs512..543, disjoint from audited old and exposed192; not global repository non-use"))
    return old_inputs, old_truth, new["inputs"], new["truth"][:, -1]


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
        unit = run_checks()
        write_json(args.output / "UNIT_CHECKS.json", unit)
        require(unit["passed"], "exact auxiliary arithmetic/domain checks")
        data, margin_report = load_old()
        old_inputs, old_truth, new_inputs, new_truth = freeze_inputs(args.output, data, sources)
        witness_path = BASELINE / "frozen_inputs/EXACT_WITNESS_ARRAYS.npz"
        artifact = args.output / "READOUT_WORDS.npz"
        prepare_words(witness_path, artifact)
        library = build_kernel(args.output / "build")
        kernel = Kernel(library, artifact, witness_path)
        finite, arrays, finite_aux = finite_stage(kernel, data, margin_report, old_inputs, args.output)
        model = ProjectedStem(kernel)
        old, last, prequery = run_panel(model, args.output / "old_panel", "frozen_old768_plus_cold",
                                        old_inputs, old_truth, data=data, finite=arrays)
        old_aux = (verify_actual_auxiliary(model.query_receipts, old_inputs, model.memory, finite_aux)
                   if old["passed"] else dict(passed=False))
        write_json(args.output / "OLD_AUXILIARY_REFERENCE.json", old_aux)
        refusals = (owner_refusals(model, last, prequery) + extra_refusals(model, prequery)
                    if old["passed"] else [])
        write_json(args.output / "OWNER_REFUSALS.json", refusals)
        offset = len(model.query_receipts)
        new, _, _ = run_panel(model, args.output / "new192_panel", "preregistered_pairs512_543",
                              new_inputs, new_truth)
        new_aux = (verify_actual_auxiliary(model.query_receipts[offset:], new_inputs, model.memory)
                   if new["passed"] else dict(passed=False))
        write_json(args.output / "NEW_AUXILIARY_REFERENCE.json", new_aux)
        source_unchanged = source_check() == sources
        old_qualified = (finite["qualified"] and old["passed"] and old_aux["passed"] and len(refusals) == 16
                         and all(row["rejected"] for row in refusals)
                         and all(old.get("event_margin_rmse", {}).get(k, float("inf")) <= .01
                                 for k in ("cold", "other767")))
        new_accuracy = new.get("new192_accuracy", {})
        new_retention = new.get("event_margin_rmse", {}).get("all", float("inf")) <= .01
        new_no_regression = new["passed"] and not new_accuracy.get("regression_indices", [None])
        new_gain = new_no_regression and new_retention and new_accuracy.get("net_correct_change", 0) > 0
        accounting = (model.step_attempts == model.step_returns == 62465 and model.readout_attempts == 961
                      and model.belief_updates == 61504 and len(model.query_receipts) == 961)
        result = dict(schema="hepta.hcsn.causal-belief.qualification.v1",
                      execution_complete=old["passed"] and new["passed"], old_panel_qualified=old_qualified,
                      new192_no_classification_regression=new_no_regression,
                      new192_event_rmse_le_001=new_retention, new192_strict_same_family_gain=new_gain,
                      unit=unit, finite=finite, old_panel=old, new192_panel=new, counters=counters(model),
                      auxiliary=dict(belief_updates=model.belief_updates,
                        distance_coordinates=model.distance_coordinate_updates, pruned=model.distance_pruned,
                        seconds=model.auxiliary_seconds, old=old_aux, new=new_aux),
                      reference_counts=dict(belief_reference.CALLS), actual_call_accounting=accounting,
                      total_candidate_kernel_calls=1 + model.readout_attempts,
                      total_candidate_kernel_rows=769 + model.readout_attempts,
                      source_and_inputs_unchanged=source_unchanged,
                      new_LP_calls=0, new_QP_calls=0, new_training_calls=0,
                      new_supervised_memory_examples=2, fitted_on_new192=False,
                      full_model_FP32=False, live_adopted=False, device_or_HIA_qualified=False,
                      continuous_model_risk_bound_is_not_PRNG_guarantee=True,
                      scope="Finite old panel plus pre-frozen same-family new inputs; no cross-task/general capability claim",
                      seconds=time.perf_counter() - started)
        write_json(args.output / "RESULT.json", result)
        print(json.dumps(dict(old_panel_qualified=old_qualified, new192_gain=new_gain,
                              actual_model_calls=model.step_attempts), sort_keys=True))
        return 0 if (old_qualified and new["passed"] and new_no_regression and new_retention
                     and new_aux["passed"] and source_unchanged and accounting) else 2
    except BaseException as error:
        write_json(args.output / "FAILURE.json", dict(type=type(error).__name__, detail=str(error),
                   traceback=traceback.format_exc(), counters=None if model is None else counters(model),
                   seconds=time.perf_counter() - started))
        raise
    finally:
        if model is not None:
            write_json(args.output / "QUERY_RECEIPTS.json", dict(queries=model.query_receipts,
                       belief_updates=model.belief_updates, distance_coordinates=model.distance_coordinate_updates))


if __name__ == "__main__":
    raise SystemExit(main())
