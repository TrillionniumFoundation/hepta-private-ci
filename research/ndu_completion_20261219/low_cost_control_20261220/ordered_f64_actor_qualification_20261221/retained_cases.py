"""Decode only previously saved features after byte/exit closure; never generate a path."""
from collections import Counter
from fractions import Fraction as Q
import gzip
import json
import re

from ieee_reference import SIGN, bytes_of, exact, finite, first_argmax, rne64, words
from retained_gate import PROFILES, SEEDS, read_json, require, verify

GROUPS = dict(anchors=4, onehot=10, midpoints=24, magnitudes=20, remaining=8, invalid=14)
STATUSES = {0: 62, 12: 4, 13: 4, 14: 3, 15: 3, 16: 4}
INPUT_IDS = (1059, 205)
ROUTES = ("STOP", "T", "TI", "I", "IT")
HEX = re.compile(r"([+-]?)0x([0-9a-f]+)\.([0-9a-f]+)p([+-][0-9]+)\Z")
KINDS = {"vector_attempt", "vector_return", "abi_attempt", "abi_return", "strict_logic",
         "remaining_attempt", "remaining_return", "checkpoint_decoded", "admission_refused",
         "path_attempt", "path_return", "old_reference", "route_fixture_attempt", "route_fixture_return", "menu"}


def hex_word(text):
    """Parse exact finite hexadecimal dyadics; no host float or BLAS operation."""
    match = HEX.fullmatch(text)
    require(match is not None, "Retained parameter uses a finite hexadecimal representation")
    sign, whole, fraction, exponent = match.groups()
    power = int(exponent) - 4 * len(fraction)
    magnitude = int(whole + fraction, 16)
    value = Q(magnitude << power) if power >= 0 else Q(magnitude, 1 << -power)
    if sign == "-":
        value = -value
    word = rne64(value, negative_zero=sign == "-" and magnitude == 0)
    require(finite(word) and exact(word) == value, "Retained raw F64 parameter is exactly representable")
    require(magnitude != 0 or bool(word & SIGN) == (sign == "-"), "Preserve signed zero")
    return word


def parameter_bytes(path, seed):
    value = read_json(path)
    require(value["schema"] == "hepta.quantized-actor.profile.v1"
            and value["actor_id"] == f"pre_{seed}_confidence" and value["arm"] == "confidence",
            "Retain the exact existing pre-confidence actor")
    weight, bias = value["raw_weight_hex"], value["raw_bias_hex"]
    require(len(weight) == 96 and all(len(row) == 3 for row in weight) and len(bias) == 3,
            "Complete 96 by 3 raw weights and three biases")
    return bytes_of([hex_word(v) for row in weight for v in row] + [hex_word(v) for v in bias])


def raw_hex(text, length):
    require(type(text) is str and len(text) == 2 * length, "Exact saved byte extent")
    raw = bytes.fromhex(text)
    require(len(raw) == length and raw.hex() == text, "Canonical original little-endian bytes")
    return raw


def decision_info(value, seed, forced):
    require(value["profile_sha256"] == PROFILES[seed]["sha256"]
            and value["integer_dot_calls"] == 0 and value["f64_dot_calls"] == 1
            and value["actual_actor_macs"] == 288
            and value["spent_after"] == value["spent_before"] + 288
            and value["spent_after"] <= value["budget"], "Saved executed F64 decision and fee")
    legal = value["legal"]
    require(len(legal) == 3 and all(type(v) is bool for v in legal) and legal[0], "Saved physical menu")
    mask = sum((1 << i) for i, allowed in enumerate(legal) if allowed)
    logits = words(raw_hex(value["f64_logits_f64_le_hex"], 24))
    probability = words(raw_hex(value["f64_probabilities_f64_le_hex"], 24))
    require(all(finite(v) for v in logits + probability), "Saved finite logits and probability words")
    action = value["qualification_route_override"]["original_action"] if forced else value["action"]
    require(type(action) is int and 0 <= action < 3 and legal[action]
            and first_argmax(probability, 7) == action, "Original rounded-softmax action, before route override")
    return mask, dict(saved_decision=value, original_softmax_action=action,
                      original_logit_argmax=first_argmax(logits, mask))


def load(root, profile_paths):
    """Future authorized qualification entry: exactly 300 old component inputs."""
    from pathlib import Path
    root = Path(root)
    gate = verify(root, profile_paths)
    parameters = {seed: parameter_bytes(profile_paths[seed], seed) for seed in SEEDS}
    rows, total_bytes = [], 0
    with gzip.open(root / "run/inner/records.jsonl.gz", "rb") as stream:
        while raw := stream.readline((1 << 20) + 1):
            total_bytes += len(raw)
            require(len(raw) <= 1 << 20 and total_bytes <= 64 << 20 and raw.endswith(b"\n"),
                    "Bounded complete saved JSONL records")
            value = json.loads(raw)
            require(value["kind"] in KINDS, "Only the fixed old qualification trace vocabulary")
            rows.append(value)
    require(len(rows) == 820, "All original trace rows, without creating any new row")
    cases, route_keys, remaining_keys = [], set(), set()
    vector_keys, groups, statuses = set(), {s: Counter() for s in SEEDS}, {s: Counter() for s in SEEDS}
    for index, value in enumerate(rows):
        kind = value["kind"]
        if kind == "vector_attempt":
            seed, name = value["seed"], value["name"]
            require(seed in SEEDS and (seed, name) not in vector_keys, "Unique saved vector identity")
            vector_keys.add((seed, name))
            following = rows[index + 1]
            require(following["kind"] == "vector_return" and following["seed"] == seed
                    and following["name"] == name
                    and following["numpy_status"] == following["native_status"] == value["expected_status"]
                    and following["numpy_scores"] == following["native_scores"] == value["expected_scores"],
                    "Adjacent completed old vector return")
            groups[seed][value["group"]] += 1
            statuses[seed][value["expected_status"]] += 1
            cases.append(dict(name=f"vector/{seed}/{name}", group="retained_vector", seed=seed,
                x=raw_hex(value["features_hex"], 768), parameters=parameters[seed], mask=7,
                source_rows=[index + 1, index + 2],
                legacy=dict(group=value["group"], status=value["expected_status"],
                            integer_scores=value["expected_scores"], menu_scope="new component mask 7")))
        elif kind == "remaining_attempt":
            seed, config = value["seed"], value["config"]
            require(seed in SEEDS and config in ("guarded_NumPy", "guarded_HIA_fused")
                    and (seed, config) not in remaining_keys, "Fixed two saved fallbacks per profile")
            remaining_keys.add((seed, config))
            following = rows[index + 1]
            require(following["kind"] == "remaining_return" and following["seed"] == seed,
                    "Adjacent completed old fallback")
            decision = following["result"]
            require(decision["implementation"]["config"] == config and decision["mode"] == "f64_remaining"
                    and decision["source_status"] == 16 and decision["budget"] == value["budget"]
                    and decision["decision_reserve"] == 576, "Saved fallback contract is preserved")
            mask, legacy = decision_info(decision, seed, False)
            cases.append(dict(name=f"remaining/{seed}/{config}", group="retained_remaining", seed=seed,
                x=raw_hex(value["features_hex"], 768), parameters=parameters[seed], mask=mask,
                source_rows=[index + 1, index + 2], legacy=legacy))
        elif kind == "route_fixture_return":
            record = value["record"]
            seed, sample, route = record["seed"], record["input_id"], record["route"]
            key = seed, sample, route
            require(seed in SEEDS and sample in INPUT_IDS and route in ROUTES and key not in route_keys,
                    "Exactly the previously saved five routes and two training inputs")
            route_keys.add(key)
            require(record["source_profile_sha256"] == PROFILES[seed]["sha256"]
                    and record["implementation"]["config"] == "legacy_F64_softmax"
                    and record["budget"] == 18000, "Original route/profile/budget identity")
            decisions = record["decisions"]
            require(len(decisions) == (1 if route == "STOP" else 2), "Saved decision count including explicit STOP")
            for decision_index, decision in enumerate(decisions):
                require(decision["mode"] == "qualification_route_override"
                        and decision["action"] == decision["qualification_route_override"]["prescribed_action"],
                        "Do not confuse overridden action with the genuinely computed old action")
                mask, legacy = decision_info(decision, seed, True)
                cases.append(dict(name=f"route/{seed}/{sample}/{route}/{decision_index}",
                    group="retained_route", seed=seed, x=raw_hex(decision["features_f64_le_hex"], 768),
                    parameters=parameters[seed], mask=mask, source_rows=[index + 1],
                    legacy=dict(**legacy, input_id=sample, route=route, decision_index=decision_index,
                                path_macs=record["macs"], path_actor_macs=record["actor_macs"])))
    require(all(groups[s] == GROUPS and statuses[s] == STATUSES for s in SEEDS), "All 240 old vectors")
    require(route_keys == {(s, i, r) for s in SEEDS for i in INPUT_IDS for r in ROUTES}
            and remaining_keys == {(s, c) for s in SEEDS for c in ("guarded_NumPy", "guarded_HIA_fused")},
            "Complete fixed old route/fallback inventory")
    require(Counter(c["group"] for c in cases) ==
            {"retained_vector": 240, "retained_route": 54, "retained_remaining": 6}
            and len({c["name"] for c in cases}) == 300, "Exactly 300 retained actor component calls")
    require(verify(root, profile_paths) == gate, "Byte/exit closure still identical after decoding")
    return cases, gate

