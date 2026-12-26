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
        save_artifact("TASK_HEAD_" + side + ".json", raw, persist, state)
        save_artifact("TASK_EXPORT_" + side + ".json", evidence, persist, state)
        heads.append(json.loads(raw))
    need(heads[0]["value_q24"] == heads[1]["value_q24"]
         and heads[0]["bias_q24"] == heads[1]["bias_q24"], "one shared learned classifier")
    return heads[0]["value_q24"], heads[0]["bias_q24"]


def task_catalogue(rows, cache, model, work, tick):
    scores = {}
    for row in rows:
        episode = row["episode_id"]
        scores[episode] = [[], []]
        for side in (0, 1):
            for level in (0, 1):
                tick()
                scores[episode][side].append(head(model[0], model[1],
                    cache[episode][side][level]["feature_q24"], work))
    return scores


def preference_fit(np, rows, target, persist, state, tick):
    X, Y = [], []
    for row in rows:
        episode = row["episode_id"]
        for previous in HISTORIES:
            for side in (0, 1):
                if side in previous:
                    continue
                history = previous + (side,)
                c = controls(history, [0, 0], nominal_budget(history), len(history))
                q = target[episode][key(history)]["q"]
                gain = [0.0 if q[1 + j] is None else
                        max(-1.0, min(1.0, real(sub(q[1 + j], q[0])))) for j in (0, 1)]
                X.append([x / Q24 for x in c])
                Y.append(gain)
    need(len(X) == 256, "four fit refinement transitions per episode")
    trace = state["fits"].setdefault("preference", {})
    W, B = fit_matrix(np, X, Y, [[1, 1] for _ in X],
                     [(0, 32, "l1", 1 / 8)], 1 / 16, trace, tick)
    trace["inactive_gain_target"] = "declared auxiliary zero for completed-side effort; not an unavailable Q label"
    trace["reference_P"] = "zero-drift P0 for this supervised fit only"
    record = save_artifact("TRAIN_PREFERENCE.json", trace, persist, state)
    model = quantized_preference(W, B)
    model.update(schema="hepta.english-pair.preference-q32.v1", dimension=2,
        input_layout="NORMALIZATION.json:32-controls", logical_dt_us=1000000,
        drift_abs_q32=Q32 // 8, P_abs_q32=Q32, diffusion="zero",
        training_result=record, teacher=state["teacher_P0_pin"],
        task_master=state["trained_artifacts"]["TASK_MASTER.json"])
    save_artifact("PREFERENCE_Q32.json", model, persist, state)
    return model


def critic_fit(np, rows, cache, targets, preference_states, bindings, persist, state, tick,
               *, fit_kernel=fit_matrix):
    X, Y, M = [], [], []
    for row in rows:
        episode = row["episode_id"]
        for history in HISTORIES:
            current = features(cache, episode, history)
            c = controls(history, preference_states[episode][key(history)],
                         nominal_budget(history), len(history))
            X.append([x / Q24 for x in current[0] + current[1] + c])
            q = targets[episode][key(history)]["q"]
            need(all(x is None or abs(real(x) / 64) <= 1 / 16 for x in q),
                 "registered utility target range; no target clipping")
            Y.append([0.0 if x is None else real(x) / 64 for x in q])
            M.append([0 if x is None else 1 for x in q])
    need(len(X) == 320 and sum(map(sum, M)) == 896, "320 Ready/896 legal labels")
    trace = state["fits"].setdefault("critic", {})
    W, B = fit_kernel(np, X, Y, M,
        [(0, 384, "l2", 1 / 8), (384, 768, "l2", 1 / 8), (768, 800, "l1", 1 / 2)],
        1 / 8, trace, tick)
    record = save_artifact("TRAIN_CRITIC.json", trace, persist, state)
    model = quantized_critic(W, B)
    provenance = dict(bindings["provenance"])
    provenance["training_result_sha256"] = record["sha256"]
    for action, action_name in enumerate(("emit", "left", "right", "abstain")):
        for side, side_name in enumerate(("left", "right")):
            master = {"schema": "hepta.english384.linear-master.v1",
                      "role": "critic-" + action_name + "-" + side_name,
                      "weights_f64_le": f64words(W[side * 384:(side + 1) * 384, action]),
                      "bias_f64_le": "0000000000000000", "provenance": provenance}
            name = "CRITIC_" + action_name + "_" + side_name
            raw, receipt = export_head(master, bindings["head_identity"],
                                       "english-" + action_name + "-" + side_name)
            persisted = json.loads(raw)
            need(persisted["value_q24"] == model["heads_q24"][action][side],
                 "typed critic artifact equals executing reference coefficients")
            save_artifact(name + "_MASTER.json", master, persist, state)
            save_artifact(name + "_HEAD.json", raw, persist, state)
            save_artifact(name + "_EXPORT.json", receipt, persist, state)
    model.update(schema="hepta.english-pair.critic-q24.v1",
        input_layout="two full384 plus NORMALIZATION.json:32-controls",
        training_result=record, teacher=state["teacher_learned_P_pin"],
        preference=state["trained_artifacts"]["PREFERENCE_Q32.json"])
    save_artifact("CRITIC_Q24.json", model, persist, state)
    return model


def projection_catalogue(rows, cache, model, work, tick):
    table = {}
