from collections import Counter
from fractions import Fraction
import hashlib
import io
import json
import os

import numpy as np


def sample(protocol, known, interfaces, wrapper, output, save, counts):
    save(output / "ENTROPY_INTENT.json", {"exactly_one_call": True, "bytes": protocol["entropy"]["bytes"],
         "redraw_forbidden": True, "new_worlds": 0})
    tape = os.urandom(protocol["entropy"]["bytes"])
    counts["entropy_calls"] += 1
    tape_pin = save(output / "ENTROPY_TAPE.private.bin", tape, binary=True)
    save(output / "ENTROPY_RECEIPT.json", {"entropy_calls": 1, "tape": tape_pin})
    definition = {"namespace": protocol["namespace"], "prior_distances": interfaces.ctx.protocol["prior_distances"]}
    random_counts = {"rng_choice_calls": 0}
    rows = []
    for domain_index, domain_name in enumerate(protocol["domains"]):
        domain = interfaces.ctx.protocol["train_domain" if domain_name == "iid" else "ood_domain"]
        accepted = 0
        for slot in range(protocol["entropy"]["slots_per_domain"]):
            offset = 16 * (domain_index * protocol["entropy"]["slots_per_domain"] + slot)
            generator = np.random.default_rng(int.from_bytes(tape[offset:offset + 16], "big"))
            assert type(generator.bit_generator) is np.random.PCG64
            before = random_counts["rng_choice_calls"]
            public = interfaces.draw(definition, interfaces.ctx, domain, wrapper._CountedRng(generator, random_counts), domain_name, slot)
            assert random_counts["rng_choice_calls"] - before == 6
            signature = interfaces.signature(public)
            historical_match = hashlib.sha256(signature.encode()).digest() in known
            proposal = {"split": domain_name, "slot": slot, "public": public, "signature": signature, "historical_match": historical_match}
            save(output / "proposals" / (domain_name + "_%04d.json" % slot), proposal)
            counts["proposal_calls"] += 1
            if historical_match:
                counts["historical_rejections"] += 1
                continue
            rows.append({"name": "fresh_%04d" % len(rows), "split": domain_name, "slot": slot, "signature": signature, "public": public})
            accepted += 1
            counts["accepted_worlds"] += 1
            if accepted == protocol["per_domain"]:
                break
        assert accepted == protocol["per_domain"], "fixed tape exhausted; no redraw"
    assert len(rows) == protocol["worlds"]
    counts["retained_peer_duplicates"] = len(rows) - len({row["signature"] for row in rows})
    counts.update(random_counts)
    save(output / "ALL_PUBLICS_BEFORE_GRAPHS.json", rows)
    return rows


def generate(interfaces, model, rows, output, save, counts):
    actor = interfaces.Actor(model)
    own = interfaces.planning["OwnTableLaw"](actor, interfaces.ctx)
    cases = []
    for row in rows:
        public = row["public"]
        mapping = interfaces.planning["enumerate_states"](interfaces.ctx, public, True, 5461)
        states = sorted(mapping.values(), key=lambda state: state["tick"])
        canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
        indices = {canonical(state): position for position, state in enumerate(states)}
        assert indices[canonical(interfaces.ctx.initial(public))] == 0
        masks = [interfaces.ctx.legal(public, state) for state in states]
        laws = {}
        for law_name, law in (("learned", own), ("independent", interfaces.ctx.law)):
            oracle = interfaces.ctx.Oracle(public, law, model["confusion"])
            raw = interfaces.law_graph(interfaces.ctx, public, states, indices, oracle)
            laws[law_name] = {key: value.tolist() if isinstance(value, np.ndarray) else value for key, value in raw.items()}
            counts["graph_calls"] += 1
        world = {"public": public, "states": states, "masks": masks, "root": 0, "raw_laws": laws}
        world_pin = save(output / "worlds" / (row["name"] + ".json.gz"), world)
        cases.append({"name": row["name"], "split": row["split"], "signature": row["signature"], "states": len(states), "world": world_pin})
        counts["graph_states"] += len(states)
        if len(cases) % 32 == 0:
            print(json.dumps({"phase": "new_graphs", "completed_worlds": len(cases)}), flush=True)
    save(output / "ALL_GRAPHS_BEFORE_EDITED_POLICY.json", {"cases": cases, "complete": True, "fresh_Actor_predict_calls": 0})
    return cases, actor


def actions(reference, actor, parameters, cases, output, save, load, counts):
    prepared = []
    for case in cases:
        world = load(output, case["world"])
        hidden, parent, e6_actions = [], [], []
        for state, mask in zip(world["states"], world["masks"], strict=True):
            mass, bank, public = actor.represent(world["public"], state)
            layer = np.tanh(actor.network["w1"] @ np.r_[public, mass, bank] + actor.network["b1"])
            out = actor.network["w2"] @ layer + actor.network["b2"]
            prediction = actor.predict(world["public"], state)
            assert np.asarray(prediction["q"][1:4], dtype="<f8").tobytes() == out[:3].astype("<f8").tobytes()
            hidden.append(np.r_[layer, 1.0])
            parent.append(out)
            e6_actions.append(int(np.argmax(np.where(mask, prediction["q"], -np.inf))))
            counts["fresh_original_Actor_predict_calls"] += 1
            counts["fresh_explicit_representation_calls"] += 1
        hidden, parent = np.asarray(hidden, dtype="<f8"), np.asarray(parent, dtype="<f8")
        law = reference["original"].parse_law(world["raw_laws"]["learned"], world["states"], world["masks"])
        posterior = [Fraction(value) for value in world["raw_laws"]["learned"]["posterior"]]
        augmented = reference["risk"].augment(law, world["states"], counts)
        physical, features = reference["teacher"].feature_rows(np, hidden, world, augmented["keys"], reference["eta"])
        teacher_actions, _, _ = reference["risk"].teacher(law, posterior, augmented, reference["eta"], counts)
        recorded = {"e6": bytes(np.asarray(e6_actions, dtype="u1")[physical]), "exact_fixed_eta_teacher": teacher_actions}
        deltas = {"zero159": np.zeros((3, 53)), **parameters}
        for label, delta in deltas.items():
            selected = bytearray(len(physical))
            for row, position in enumerate(physical):
                selected[row], _ = reference["policy"].action(np, parent[position, :3], 0.0, features[row], posterior[position],
                                                             world["masks"][position], "direct159", delta)
                counts["fresh_single_state_residual_forwards"] += 1
            recorded[label] = bytes(selected)
        record = {"name": case["name"], "world": case["world"], "keys": [[position, str(fee)] for position, fee in augmented["keys"]],
                  "actions": {label: value.hex() for label, value in recorded.items()},
                  "hidden49_sha256": hashlib.sha256(hidden.tobytes()).hexdigest(), "parent_output_sha256": hashlib.sha256(parent.tobytes()).hexdigest()}
        action_pin = save(output / "actions" / (case["name"] + ".json.gz"), record)
        prepared.append(dict(case, action=action_pin, augmented_states=len(physical)))
        if len(prepared) % 32 == 0:
            print(json.dumps({"phase": "new_Actor_and_fixed_actions", "completed_worlds": len(prepared)}), flush=True)
    save(output / "ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", {"cases": prepared, "complete": True,
         "parameter_reselection": False, "independent_law_used_for_actions": False})
    return prepared


def pmfs(reference, cases, output, save, load, counts):
    records = []
    for case in cases:
        world = load(output, case["world"])
        saved = load(output, case["action"])
        assert saved["name"] == case["name"] and saved["world"] == case["world"]
        keys = [(position, Fraction(fee)) for position, fee in saved["keys"]]
        augmented = {"keys": keys, "index": {key: number for number, key in enumerate(keys)}}
        assert len(keys) == len(augmented["index"]) and keys[0] == (0, Fraction()) and keys == sorted(keys)
        own = reference["original"].parse_law(world["raw_laws"]["learned"], world["states"], world["masks"])
        result = {"name": case["name"], "split": case["split"], "laws": {}}
        for law_name in ("learned", "independent"):
            law = own if law_name == "learned" else reference["original"].parse_law(world["raw_laws"][law_name], world["states"], world["masks"])
            if law_name == "independent":
                for position, mask in enumerate(world["masks"]):
                    for selected in (1, 2, 3):
                        if mask[selected]:
                            assert sorted((child, fee) for _, child, fee in law["edges"][position][selected]) == sorted((child, fee) for _, child, fee in own["edges"][position][selected])
            posterior = [Fraction(value) for value in world["raw_laws"][law_name]["posterior"]]
            cache, outcomes = {}, {}
            for label, encoded in saved["actions"].items():
                action = bytes.fromhex(encoded)
                if action not in cache:
                    cache[action] = reference["risk"].policy_pmf(law, posterior, augmented, action, counts)
                distribution = cache[action]
                outcomes[label] = {"payoff": [[str(value), str(mass)] for value, mass in sorted(distribution["payoff"].items())],
                                   **{key: str(distribution[key]) for key in ("mean", "calls", "fees", "completion")}}
            result["laws"][law_name] = outcomes
        records.append(save(output / "pmfs" / (case["name"] + ".json.gz"), result))
    save(output / "ALL_PMFS.json", {"complete": True, "records": records})
    return records
