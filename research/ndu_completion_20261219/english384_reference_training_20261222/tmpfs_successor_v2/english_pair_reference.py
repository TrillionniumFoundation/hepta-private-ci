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


def critic_fit(np, rows, cache, targets, preference_states, bindings, persist, state, tick):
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
    W, B = fit_matrix(np, X, Y, M,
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
    for row in rows:
        episode = row["episode_id"]
        table[episode] = {}
        for history in HISTORIES:
            tick()
            x = features(cache, episode, history)
            table[episode][key(history)] = {
                "feature_pin": pin(canonical(x)), "scores": critic_projections(model, x, work)}
    return table


def rollout(row, row_index, split, policy, task_model, pref_model, critic_model,
            encode, cache, task_cache, projection_cache, state, tick):
    """A reference episode; cached calibration is never labelled a live model run."""
    need(policy in ("baseline", "learned", "P0"), "fixed policy menu")
    episode = row["episode_id"]
    b = new_budget()
    trace = {"episode_id": episode, "policy": policy, "split": split,
             "mode": "saved-calibration" if cache is not None else "live-reference",
             "budget": b, "history": [], "P_q32": [0, 0], "paid_mask": [0, 0],
             "outputs": [None, None], "events": [], "decisions": 0,
             "abstained": False, "complete": False, "original_native_Emit_executed": False}
    state.setdefault("episodes", []).append(trace)
    current = [None, None]
    def get(side, level):
        reserve(b, {"encoder": 1})
        event = {"kind": "encode", "side": side, "level": level, "returned": False,
                 "physical": cache is None}
        trace["events"].append(event)
        if cache is None:
            packet = encode(split, policy, row_index, side, level,
                row["sides"][side]["full" if level else "prefix"])
        else:
            packet = cache[episode][side][level]
        settle(b, {"encoder": 1})
        event.update(returned=True, packet_pin=packet["packet_pin"])
        current[side] = packet
    get(0, 0)
    get(1, 0)
    history, preference = (), [0, 0]
    for decision in range(3):
        tick()
        if policy == "baseline":
            action = 1 if 0 not in history else (2 if 1 not in history else 0)
        else:
            control = controls(history, preference, b, trace["decisions"])
            reserve(b, {"critic_reader": 8, "control": 4})
            event = {"kind": "critic", "history": list(history), "returned": False}
            trace["events"].append(event)
            x = [p["feature_q24"] for p in current]
            if projection_cache is None:
                projection = critic_projections(critic_model, x, state["reference_work"])
            else:
                saved = projection_cache[episode][key(history)]
                need(pin(canonical(x)) == saved["feature_pin"], "saved projections only for visible features")
                projection = saved["scores"]
            scores = critic_scores(critic_model, projection, control, state["reference_work"])
            settle(b, {"critic_reader": 8, "control": 4})
            trace["decisions"] += 1
            candidates = [a for a, allowed in enumerate(legal(history)) if allowed]
            maximum = max(scores[a] for a in candidates)
            ties = [a for a in candidates if scores[a] == maximum]
            # No arbitrary argmax: retain the explicit reference abstain on tie.
            action = ties[0] if len(ties) == 1 else 3
            event.update(returned=True, q32_scores=scores, legal=legal(history),
                         ties=ties, selected=ACTIONS[action],
                         disposition="reference_unique" if len(ties) == 1 else "reference_tie_abstain")
        if action in (1, 2):
            side = action - 1
            need(side not in history, "once per side real continuation")
            get(side, 1)
            history = history + (side,)
            trace["history"] = list(history)
            if policy != "baseline":
                reserve(b, {"preference": 1})
                event = {"kind": "preference", "returned": False}
                trace["events"].append(event)
                preference, observed = preference_step(pref_model, history, preference, b,
                    trace["decisions"], state["reference_work"], keep_P0=policy == "P0")
                settle(b, {"preference": 1})
                event.update(returned=True, observed=observed)
                trace["P_q32"] = preference
            continue
        if action == 3:
