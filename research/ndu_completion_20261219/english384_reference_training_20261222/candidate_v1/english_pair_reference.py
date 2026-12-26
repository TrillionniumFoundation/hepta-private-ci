"""One finite reference experiment. The injected boundary owns all reads/writes.
Real MiniLM calls occur only through encode; saved calibration is labelled replay.
No Rust/Cell/NativeGeneration execution or production authority is asserted.
"""
import json
from english384_head_export import export_head
from english_pair_math import (ACTIONS, HISTORIES, Q24, Q32, add, canonical, controls,
    f64words, head, invariant, legal, mean, need, neg, new_budget, nominal_budget,
    pin, r, real, reserve, rnd, settle, sub, terminal_utility)
from english_pair_fit import (all_preferences, critic_projections, critic_scores,
    fit_matrix, preference_step, quantized_critic, quantized_preference, teacher)


def save_artifact(name, value, persist, state):
    receipt = persist(name, value)
    artifacts = state.setdefault("trained_artifacts", {})
    need(name not in artifacts, "one immutable trained artifact")
    artifacts[name] = receipt
    return receipt


def key(history):
    return str(tuple(history))


def features(cache, episode, history):
    return [cache[episode][side][int(side in history)]["feature_q24"] for side in (0, 1)]


def acquire(rows, split, encode, persist, state, tick):
    cache, references = {}, []
    need(len(rows) == (64 if split == "fit" else 32), "fixed split acquisition")
    for row_index, row in enumerate(rows):
        episode = row["episode_id"]
        cache[episode] = [[None, None], [None, None]]
        for side in (0, 1):
            for level in (0, 1):
                tick()
                text = row["sides"][side]["full" if level else "prefix"]
                packet = encode(split, "catalogue", row_index, side, level, text)
                cache[episode][side][level] = packet
                references.append({"episode_id": episode, "side": side, "level": level,
                                   "packet_pin": packet["packet_pin"]})
    receipt = persist(split.upper() + "_ACQUISITION.json",
        {"complete": True, "packets": references, "rows": len(rows),
         "source_labels_opened": False, "forwards": len(references)})
    state[split + "_acquisition"] = receipt
    return cache


def task_fit(np, rows, cache, labels, bindings, persist, state, tick):
    X, Y = [], []
    for row in rows:
        episode = row["episode_id"]
        for side in (0, 1):
            for level in (0, 1):
                X.append([q / Q24 for q in cache[episode][side][level]["feature_q24"]])
                Y.append([(1 if labels[episode][side] else -1) / 16])
    trace = state.setdefault("fits", {}).setdefault("task", {})
    W, B = fit_matrix(np, X, Y, [[1] for _ in X],
                     [(0, 384, "l2", 1 / 8)], 1 / 8, trace, tick)
    record = save_artifact("TRAIN_TASK.json", trace, persist, state)
    provenance = dict(bindings["provenance"])
    provenance["training_result_sha256"] = record["sha256"]
    master = {"schema": "hepta.english384.linear-master.v1", "role": "task",
              "weights_f64_le": f64words(W[:, 0]), "bias_f64_le": f64words(B)[0],
              "provenance": provenance}
    save_artifact("TASK_MASTER.json", master, persist, state)
    heads = []
    for side in ("left", "right"):
        raw, evidence = export_head(master, bindings["head_identity"], "english-" + side + "-task")
