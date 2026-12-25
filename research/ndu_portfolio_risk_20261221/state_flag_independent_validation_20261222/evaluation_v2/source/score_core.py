"""Target decoding begins only after the entry's complete export/actual-exit gate."""
import json
import time
import traceback
import numpy as np
from score_math import COLUMNS, array, masses, metrics, need, terminal_quality
from score_tables import build

SEEDS, EDIT = (7103, 8207, 9301), {7103: -10, 8207: -8, 9301: -8}


def load(path):
    with np.load(path, allow_pickle=False) as source:
        return {k: source[k].copy() for k in source.files}


def run(export, target_path, output, emit, checkpoint, write_json, write_arrays):
    started = time.perf_counter_ns()
    target = load(target_path)
    need(set(target) == {"target", "label", "id"}, "target_inventory")
    array(target["target"], (10000, 64), np.float32, "all_targets")
    array(target["label"], (10000,), np.int64, "all_labels")
    array(target["id"], (10000,), np.int64, "all_ids")
    need(np.array_equal(target["id"], np.arange(2000000, 2010000)), "all_target_order")
    need(((target["label"] >= 0) & (target["label"] < 10)).all()
         and ((target["target"] >= 0) & (target["target"] <= 1)).all(), "all_target_ranges")
    values = np.full((3, 2, 2, 10000, len(COLUMNS)), np.nan, dtype=np.float64)
    valid = np.zeros((3, 2, 2, 10000), dtype=bool)
    diagnostics, result = [], dict(complete=False)
    try:
        for si, seed in enumerate(SEEDS):
            root = export / str(seed)
            saved = json.loads((root / "RESULT.json").read_text())
            rows = json.loads((root / "BATCH_EVIDENCE.json").read_text())
            need(saved["seed"] == seed and saved["complete"] is True
                 and saved["before_after_equal"] is True and saved["completed_batches"] == 313
                 and len(saved["batch_files"]) == len(rows) == 313, "complete_seed_export")
            for start, file, row in zip(range(0, 10000, 32), saved["batch_files"], rows):
                checkpoint()
                stop = min(start+32, 10000)
                need(file["start"] == row["start"] == start and file["stop"] == row["stop"] == stop
                     and file["path"] == "BATCH_"+str(start).zfill(5)+".npz", "batch_order")
                data = load(root / file["path"])
                need(data["id"].dtype == np.int64 and np.array_equal(data["id"], target["id"][start:stop]),
                     "batch_target_alignment")
                quality, correct, error = terminal_quality(data, target["target"][start:stop].astype(np.float64),
                                                           target["label"][start:stop])
                need([x["arm"] for x in row["evidence"]] == ["baseline", "edited"], "arm_order")
                for ai, (arm, evidence) in enumerate(zip(("baseline", "edited"), row["evidence"])):
                    p, q, diagnosis = masses(data, arm)
                    need(evidence["q_valid"] is (q is not None) and evidence["c"] == (0 if ai == 0 else EDIT[seed])
                         and evidence["exact_q_rows"] == (stop-start if q is not None else 0), "q_evidence_binding")
                    need(bool(evidence["q_failures"]) == (q is None), "q_failure_presence")
                    for li, law in enumerate((p, q)):
                        if law is not None:
                            values[si, ai, li, start:stop] = metrics(law, quality, correct, error)
                            valid[si, ai, li, start:stop] = True
                    diagnostics.append(dict(seed=seed, start=start, stop=stop, arm=arm, **diagnosis))
                emit(dict(event="batch_scored", seed=seed, start=start, stop=stop))
        need(valid[:, :, 0].all(), "all_fixed_P_rows")
        tables = build(values, valid, target["label"])
        for name, table in tables.items():
            write_json(output / (name.upper()+".json"), table)
        result.update(complete=True, schema="hepta.stateflag.mnist-score.v1", columns=list(COLUMNS),
            counts={k: len(v) for k, v in tables.items()}, inputs=10000, seeds=list(SEEDS),
            q_available_rows=valid[:, :, 1].sum(-1).tolist(), model_forward_calls=0, optimizer_updates=0,
            pooling="three seeds first averaged per input and metric, then paired; not CE of seed mixture",
            numerical_scope="independent F64 saved-array scoring; not bitwise Torch logsumexp reproduction")
    except BaseException as error:
        result.update(failure_type=type(error).__name__, failure=str(error), traceback=traceback.format_exc())
        raise
    finally:
        result["elapsed_before_final_files_ns"] = time.perf_counter_ns()-started
        write_arrays(output / "PER_INPUT.npz", dict(values=values, valid=valid, id=target["id"], label=target["label"]))
        write_json(output / "DIAGNOSTICS.json", diagnostics)
        write_json(output / "SCORE_RESULT.json", result)
    return result
