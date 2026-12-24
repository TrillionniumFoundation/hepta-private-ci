"""One process per private EPIC stage, with no retrieval of media or model weights."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

STAGES = (
    "forward_data_prepare",
    "forward_opt_train",
    "forward_eval_evaluate",
    "stop_price_train",
    "wealth_train",
    "stop_eval_run",
    "guard_study_prepare",
    "guard_study_train",
    "guard_study_score",
    "balance_study_train",
    "balance_study_score",
    "tie_train_train",
    "tie_eval_score",
    "refit_data_prepare",
    "refit_train_fit",
    "refit_polish_polish",
    "refit_eval_score",
    "endo_train_train",
    "endo_eval_test",
    "fill_opt_fit",
    "fill_price_run",
    "fill_eval_evaluate",
    "fill_trace_run",
)


def run(stage, w, source, model):
    os.environ["HEPTA_CACHED_SUFFIX"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"
    args = (w, source / "bank_01", model, w / "action-set.json", w / "action-panel",
            w / "action_features", w / "join", w / "join-freeze.json")
    if stage == "forward_data_prepare":
        from forward_data import prepare
        return prepare(
            *args,
            w / 'f19src',
            w / 'f19data',
            w / 'forward-inputs.json',
        )
    if stage == "forward_opt_train":
        from forward_opt import train
        return train(
            w / 'f19data',
            w / 'forward-inputs.json',
            w / 'zbuild/target/release/ndu-downside',
            w / 'downside-build.json',
            w / 'f19models',
            w / 'forward-freeze.json',
        )
    if stage == "forward_eval_evaluate":
        from forward_eval import evaluate
        return evaluate(
            *args,
            w / 'f19r2src',
            w / 'f19data',
            w / 'forward-inputs.json',
            w / 'zbuild/target/release/ndu-downside',
            w / 'downside-build.json',
            w / 'f19models',
            w / 'forward-freeze.json',
            w / 'f19-private.dat',
            w / 'forward-results.json',
        )
    if stage == "stop_price_train":
        from stop_price import train
        return train(
            w / 'f19data',
            w / 'forward-inputs.json',
            w / 'fee20',
            w / 'stop-freeze.json',
        )
    if stage == "wealth_train":
        from wealth import train
        return train(
            w / 'f19data',
            w / 'forward-inputs.json',
            w / 'zbuild/target/release/ndu-downside',
            w / 'downside-build.json',
            w / 'w20models',
            w / 'wealth-freeze.json',
        )
    if stage == "stop_eval_run":
        from stop_eval import run
        return run(
            *args,
            w / 'fs20src',
            w / 'f19data',
            w / 'forward-inputs.json',
            w / 'forward-results.json',
            w / 'zbuild/target/release/ndu-downside',
            w / 'downside-build.json',
            w / 'fee20',
            w / 'stop-freeze.json',
            w / 'w20models',
            w / 'wealth-freeze.json',
            w / 'fs20-private.dat',
            w / 'stop-results.json',
        )
    if stage == "guard_study_prepare":
        from guard_study import prepare
        return prepare(
            args,
            w / 'g21src',
            w / 'f19data',
            w / 'forward-inputs.json',
            w / 'forward-results.json',
            w / 'g21train',
            w / 'guard-inputs.json',
        )
    if stage == "guard_study_train":
        from guard_study import train
        return train(
            w / 'g21models',
            w / 'g21train',
            w / 'guard-inputs.json',
            w / 'f19models',
            w / 'forward-freeze.json',
            w / 'guard-freeze.json',
        )
    if stage == "guard_study_score":
        from guard_study import score
        return score(
            args,
            w / 'g21test',
            w / 'f19data',
            w / 'forward-inputs.json',
            w / 'forward-results.json',
            w / 'g21train',
            w / 'guard-inputs.json',
            w / 'f19models',
            w / 'forward-freeze.json',
            w / 'g21models',
            w / 'guard-freeze.json',
            w / 'guard-results.json',
        )
    if stage == "balance_study_train":
        from balance_study import train
        return train(
            w / 'g21train',
            w / 'guard-inputs.json',
            w / 'f19models',
            w / 'forward-freeze.json',
            w / 'b22models',
            w / 'balance-freeze.json',
        )
    if stage == "balance_study_score":
        from balance_study import score
        return score(
            args,
            w / 'b22test',
            w / 'f19data',
            w / 'forward-inputs.json',
            w / 'forward-results.json',
            w / 'g21train',
            w / 'guard-inputs.json',
            w / 'f19models',
            w / 'forward-freeze.json',
            w / 'b22models',
            w / 'balance-freeze.json',
            w / 'balance-results.json',
            w / 'b22eval.npz',
        )
    if stage == "tie_train_train":
        from tie_train import train
        return train(
            w / 'g21train',
            w / 'guard-inputs.json',
            w / 'f19models',
            w / 'forward-freeze.json',
            w / 'b22models',
            w / 'balance-freeze.json',
            w / 't23models',
            w / 'tie-freeze.json',
        )
    if stage == "tie_eval_score":
        from tie_eval import score
        return score(
            w / 'b22eval.npz',
            w / 'f19models',
            w / 'forward-freeze.json',
            w / 'b22models',
            w / 'balance-freeze.json',
            w / 'balance-results.json',
            w / 't23models',
            w / 'tie-freeze.json',
            w / 'tie-results.json',
        )
    if stage == "refit_data_prepare":
        from refit_data import prepare
        return prepare(
            args,
            w / 'r24src',
            w / 'forward-inputs.json',
            w / 'g21train',
            w / 'r24prep',
            w / 'refit-inputs.json',
        )
    if stage == "refit_train_fit":
        from refit_train import fit
        return fit(
            w / 'r24prep',
            w / 'refit-inputs.json',
            w / 'r24models2',
            w / 'refit-initial.json',
        )
    if stage == "refit_polish_polish":
        from refit_polish import polish
        return polish(
            w / 'r24prep',
            w / 'refit-inputs.json',
            w / 'r24models2',
            w / 'refit-initial.json',
            w / 'r24final2',
            w / 'refit-freeze.json',
        )
    if stage == "refit_eval_score":
        from refit_eval import score
        return score(
            args,
            w / 'r24test',
            w / 'forward-inputs.json',
            w / 'r24prep',
            w / 'refit-inputs.json',
            w / 'r24final2',
            w / 'refit-freeze.json',
            w / 'refit-results.json',
        )
    if stage == "endo_train_train":
        from endo_train import train
        return train(
            args,
            w / 'e25fit',
            w / 'forward-inputs.json',
            w / 'guard-inputs.json',
            w / 'f19models',
            w / 'forward-freeze.json',
            w / 'g21train/training.npz',
            w / 'zbuild/target/release/ndu-downside',
            w / 'downside-build.json',
            w / 'e25models',
            w / 'endo-freeze.json',
        )
    if stage == "endo_eval_test":
        from endo_eval import test
        return test(
            args,
            w / 'e25test',
            w / 'forward-inputs.json',
            w / 'guard-inputs.json',
            w / 'f19models',
            w / 'forward-freeze.json',
            w / 'b22eval.npz',
            w / 'balance-results.json',
            w / 'zbuild/target/release/ndu-downside',
            w / 'downside-build.json',
            w / 'e25models',
            w / 'endo-freeze.json',
            w / 'e25-private.dat',
            w / 'endo-results.json',
        )
    if stage == "fill_opt_fit":
        from fill_opt import fit
        return fit(
            w / 'g21train',
            w / 'guard-inputs.json',
            w / 'f26models',
            w / 'fill-freeze.json',
        )
    if stage == "fill_price_run":
        from fill_price import run
        return run(
            w / 'g21train',
            w / 'guard-inputs.json',
            w / 'f26models',
            w / 'fill-freeze.json',
            w / 'fill-price.json',
        )
    if stage == "fill_eval_evaluate":
        from fill_eval import evaluate
        return evaluate(
            args,
            w / 'f26eval',
            w / 'forward-inputs.json',
            w / 'balance-results.json',
            w / 'forward-freeze.json',
            w / 'f19models',
            w / 'b22eval.npz',
            w / 'endo-freeze.json',
            w / 'e25models',
            w / 'zbuild/target/release/ndu-downside',
            w / 'downside-build.json',
            w / 'guard-inputs.json',
            w / 'f26models',
            w / 'fill-freeze.json',
            w / 'fill-results.json',
        )
    if stage == "fill_trace_run":
        from fill_trace import run
        return run(
            w / 'g21train/training.npz',
            w / 'guard-inputs.json',
            w / 'b22eval.npz',
            w / 'balance-results.json',
            w / 'f26models',
            w / 'fill-freeze.json',
            w / 's27-private.dat',
            w / 'fill-trace.json',
        )
    raise ValueError(stage)


if __name__ == "__main__":
    os.umask(0o077)
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=("all", *STAGES))
    for label in ("store", "source", "model"):
        ap.add_argument(label, type=Path)
    a = ap.parse_args()
    if a.stage == "all":
        for stage in STAGES:
            subprocess.run([sys.executable, __file__, stage, a.store, a.source, a.model], check=True)
    else:
        run(a.stage, a.store, a.source, a.model)
