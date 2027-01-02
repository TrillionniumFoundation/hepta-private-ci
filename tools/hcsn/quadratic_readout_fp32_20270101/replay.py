"""Replay the original numeric32 trajectories through the unchanged HCSN producer."""
import json
from pathlib import Path
import sys
import time
import traceback
import numpy as np

from consumer import PAIRS, QuadraticStem, sha, write_json

PANEL_SHA = "5e84a9af37e05a9c4f82db3b493798d19d674758ff18d3a46296260466300b7e"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def recover_panel(root, output, data):
    sys.path.insert(0, str(root / "frozen_source"))
    from tools.hcsn.evidence_cell_20261230.qualify import episode_pair, array_hash
    episodes = [episode for family in ("static", "markov", "forced_switch")
                for pair in range(128, 256) for episode in episode_pair(family, pair)]
    path = output / "RECOVERED_FIXED_INPUTS.npz"
    np.savez_compressed(path, inputs=np.stack([e["inputs"] for e in episodes]),
                        truth=np.stack([e["truth"] for e in episodes]),
                        observations=np.stack([e["observations"] for e in episodes]))
    require(sha(path.read_bytes()) == PANEL_SHA, "regenerated input NPZ differs from frozen bytes")
    require([int(e["truth"][-1]) for e in episodes] ==
            data["LP_INPUT_ARRAYS"]["all_terminal_truth"].tolist(), "terminal truth identity")
    for row in data["rows"][:-1]:
        episode = row["episode"]
        require(array_hash(episodes[episode["index"]]["inputs"]) == episode["input_hash"],
                "original constrained trajectory input identity")
    write_json(output / "INPUT_RECOVERY.json",
               dict(sha256=PANEL_SHA, bytes=path.stat().st_size, episodes=768, model_steps=0))
    return episodes


def run_replay(root, output, kernel, data, frozen_outputs, mode):
    started, model, recorded = time.perf_counter(), None, 0
    error, passed = None, False
    n = 49985 if mode == "full" else 65
    saved = dict(features=np.empty((n, 11)), outputs=np.empty((n, 28)),
                 parent_outputs=np.empty((n, 28)), boundary=np.empty((n, 1, 4)),
                 ready=np.empty((n, 1, 4)), memory=np.empty((n, 4, 1)),
                 physical_time=np.empty(n), cursor=np.empty(n, dtype=np.int64),
                 reference_row=np.empty(n, dtype=np.int64))
    try:
        model = QuadraticStem(root / "frozen_source", root / "frozen_inputs/PARENT.npz", kernel)
        retained, p = data["RETENTION_INPUTS"], data["LP_INPUT_ARRAYS"]
        ids = retained["retention_row_ids"]
        reference_h = np.empty((49985, 11))
        reference_h[ids], reference_h[64] = retained["retention_h"], p["all_terminal_features"][0]
        reference_y = np.empty((49985, 2))
        reference_y[ids] = retained["actual_retention_teacher"]
        expected_score = np.empty(49985, dtype="<f4")
        expected_score[ids] = frozen_outputs["two_word_retention"]
        expected_score[64] = frozen_outputs["two_word_terminal"][0]
        cold = np.load(root / "frozen_source/tools/hcsn/evidence_cell_20261230/results/COLD_INPUTS.npy",
                       allow_pickle=False)
        require(cold.shape == (65, 32), "original COLD shape")
        episodes = recover_panel(root, output, data) if mode == "full" else []
        trajectories = [(i * 65, e["inputs"]) for i, e in enumerate(episodes)] + [(49920, cold)]
        inactive = [i for i in range(28) if i not in (8, 9, 12, 13, 20, 21)]
        for number, (start, inputs) in enumerate(trajectories):
            state = model.initial()
            for event, inputs_row in enumerate(inputs):
                row_id = start + event
                y, state, h, old = model.step_with_receipt(inputs_row, state, elapsed=1.)
                values = dict(features=h, outputs=y, parent_outputs=old, boundary=state.boundary,
                              ready=state.ready, memory=state.memory, physical_time=state.physical_time,
                              cursor=state.cursor, reference_row=row_id)
                for key, value in values.items():
                    saved[key][recorded] = value
                recorded += 1
                require(h.tobytes() == reference_h[row_id].tobytes(),
                        "producer feature bytes differ at event " + str(row_id))
                if row_id != 64:
                    require(old[8:10].tobytes() == reference_y[row_id].tobytes(),
                            "actual parent teacher bytes differ at event " + str(row_id))
                else:
                    require(old[9] - old[8] == p["all_terminal_native_margin"][0],
                            "target parent margin differs")
                require(y[9] - y[8] == float(expected_score[row_id]), "live / frozen readout disagreement")
                require(y[inactive].tobytes() == old[inactive].tobytes()
                        and all(np.array_equal(y[a:b+1], y[8:10]) for a, b in PAIRS),
                        "head interface or inactive channel drift")
                require(state.cursor == event + 1 and state.physical_time == event + 1.,
                        "producer event/time frontier")
            if number % 128 == 0:
                print(json.dumps(dict(replay_mode=mode, completed_steps=model.steps)), flush=True)
        require(recorded == n and model.steps == n and model.step_attempts == n, "step accounting")
        passed = True
    except BaseException as exc:
        error = dict(type=type(exc).__name__, detail=str(exc), traceback=traceback.format_exc())
    finally:
        np.savez_compressed(output / "ACTUAL_CONSUMER_ARRAYS.npz",
                            **{k: v[:recorded] for k, v in saved.items()})
        result = dict(status=("ACTUAL_PRODUCER_REPLAY_PASSED" if passed else "ACTUAL_PRODUCER_REPLAY_FAILED"),
            mode=mode, passed=passed, new_model_steps=0 if model is None else model.step_attempts,
            producer_step_returns=0 if model is None else model.steps, saved_receipts=recorded,
            feature_reference_rows=recorded, stored_teacher_reference_rows=recorded - int(mode == "full" and recorded > 64),
            unchanged_producer_F64_state=True, readout_arithmetic="binary32 two-word",
            full_model_FP32=False, original_runtime_guard_preserved=True, error=error,
            source_parent_sha256="53a6d90aed6aceca8b24a690330bc03b2a8bf217e13b84e7818d942df98972be",
            seconds=time.perf_counter() - started)
        write_json(output / "REPLAY_RESULT.json", result)
    return result
