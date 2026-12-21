"""Read saved path journals and call ledgers; do not execute a generator."""
import gzip
import json
import numpy as np
from audit_common import COSTS, ROUTES, need
from audit_laws import close

LAYERS = {"encoder.0": (128, 32), "encoder.2": (32, 16), "text_head": (16, 10),
    "image_head": (16, 64), "text_refiner.0": (90, 32), "text_refiner.2": (32, 10),
    "image_refiner.0": (90, 32), "image_refiner.2": (32, 64), "linear_actor": (96, 3)}


def decode(value, n):
    array = np.frombuffer(bytes.fromhex(value), dtype="<f8")
    need(array.shape == (n,) and np.isfinite(array).all(), "Packed F64 length/finite")
    return array


def check_record(record, samples, index, packed, row, seed, static):
    route = ROUTES[int(samples["route"][index])]
    need(record["seed"] == seed and record["input_id"] == int(samples["id"][index])
         and record["static"] is static and record["route"] == route
         and record["token"] == int(samples["token"][index]) and record["macs"] == int(samples["macs"][index])
         and record["terminal_tree_enumerated"] is False, "Returned trace/sample fields")
    image = decode(record["image_f64_le_hex"], 64)
    need(image.tobytes() == samples["image"][index].astype("<f8", copy=False).tobytes(), "Trace/sample image bytes")
    draws = record["draws"]
    need(len(draws) == (2 if route in ("T", "TI", "IT") else 1)
         and draws[0]["kind"] == "draft" and record["initial_rng"] == draws[0]["rng_before"]
         and record["final_rng"] == draws[-1]["rng_after"], "Draw inventory/endpoints")
    initial = draws[0]["token"]
    need(type(initial) is int and 0 <= initial < 10, "Initial token")
    for position, draw in enumerate(draws):
        p = decode(draw["probabilities_f64_le_hex"], 10)
        expected = packed["p0"][row] if position == 0 else packed["pit" if route == "IT" else "pt"][row, initial]
        need(np.array_equal(p, draw["probabilities"]) and (p >= 0).all()
             and type(draw["token"]) is int and 0 <= draw["token"] < 10 and p[draw["token"]] > 0, "Draw law/token")
        close(p, expected, "trace_text_probability", 2e-10)
        close(p.sum(), 1.0, "trace_draw_mass", 2e-13)
        if position:
            need(draw["kind"] == "T" and draw["rng_before"] == draws[position-1]["rng_after"], "RNG chain")
    need(record["token"] == draws[-1]["token"], "Terminal token")
    expected = (packed["image_ti"][row, record["token"]] if route == "TI" else
                packed["image_i"][row, initial] if route in ("I", "IT") else packed["image0"][row])
    close(image, expected, "trace_image", 2e-11)
    layers = ["encoder.0", "encoder.2", "text_head", "image_head"]
    traveled, token, spent, used = "", initial, 5792, [False, False]
    decisions = record["decisions"]
    if static:
        need(route == "T" and decisions == [], "Static has no actor")
        layers += ["text_refiner.0", "text_refiner.2"]
        traveled, token, spent, used = "T", draws[-1]["token"], 8992, [True, False]
    else:
        need(len(decisions) == (1 if route == "STOP" else 2), "Decision count")
        for number, decision in enumerate(decisions):
            legal = [True, not used[0], not used[1]]
            need(not all(used) and decision["state"] == (traveled or "root") and decision["used"] == used
                 and decision["legal"] == legal and decision["token"] == token
                 and decision["spent_before"] == spent and decision["spent_after"] == spent + 288
                 and decision["actor_macs"] == 288, "Actor state/cost")
            p = decode(decision["probabilities_f64_le_hex"], 3)
            expected = (packed["a0"][row, initial] if not traveled else
                        packed["at"][row, initial, token] if traveled == "T" else packed["ai"][row, initial])
            need(np.array_equal(p, decision["probabilities"]) and (p >= 0).all()
                 and (p[np.logical_not(legal)] == 0).all(), "Actor saved law")
            close(p.sum(), 1.0, "trace_actor_mass", 2e-13)
            close(p, expected, "trace_actor_probability", 2e-10)
            action = decision["action"]
            need(type(action) is int and action == int(np.argmax(p)) == int(np.argmax(expected)) and legal[action], "Greedy action")
            feature = decode(decision["feature_f64_le_hex"], 96)
            close(feature[90:93], [*used, (18000-spent)/18000], "trace_budget_features", 2e-11)
            close(feature[26:90], decode(decision["image_before_f64_le_hex"], 64), "trace_image_features", 2e-11)
            close(feature[16:26], np.eye(10)[token], "trace_token_features", 2e-11)
            spent += 288
            layers.append("linear_actor")
            if action == 0:
                need(number == len(decisions)-1 and decision["image_before_f64_le_hex"] == record["image_f64_le_hex"], "STOP payload")
                break
            letter, prefix, cost = ("T", "text_refiner", 3200) if action == 1 else ("I", "image_refiner", 4928)
            layers += [prefix + ".0", prefix + ".2"]
            traveled += letter
            used[action-1], spent = True, spent + cost
            if action == 1:
                token = draws[-1]["token"]
        need(all(used) or decisions[-1]["action"] == 0, "Final STOP absent")
    need((traveled or "STOP") == route and token == record["token"] and spent == record["macs"]
         and spent == (8992 if static else COSTS[ROUTES.index(route)]) and spent <= 18000
         and record["forced_stop"] is all(used), "Final route/cost/forced STOP")
    expected_stop = None if all(used) else dict(token=token, image_f64_le_hex=record["image_f64_le_hex"])
    need(record["stop_payload"] == expected_stop, "STOP candidate preservation")
    need([call["layer"] for call in record["linear_calls"]] == layers, "Ordered Linear inventory")
    for call in record["linear_calls"]:
        width, height = LAYERS[call["layer"]]
        actor = call["layer"] == "linear_actor"
        need(call["input_shape"] == [1, width] and call["output_shape"] == [1, height]
             and call["weight_shape"] == ([width, height] if actor else [height, width])
             and call["weight_layout"] == ("in_out" if actor else "out_in") and call["macs"] == width*height, "Linear dimensions/MAC")
    need(sum(c["macs"] for c in record["linear_calls"]) == spent and record["actor_macs"] == 288*len(decisions)
         and record["generator_macs"] == spent-record["actor_macs"], "Complete Linear ledger")
    return len(record["linear_calls"]), len(decisions)


def journal(path, samples, batches, seed, policy, info):
    count, calls, actors, costs = 0, 0, 0, 0
    routes = {route: 0 for route in ROUTES}
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for index in range(359):
            start, returned, verified = (json.loads(stream.readline()) for _ in range(3))
            need(start == dict(event="path_started", seed=seed, policy=policy, input_id=int(samples["id"][index]), index=index)
                 and returned["event"] == "path_returned" and returned["index"] == index
                 and verified["event"] == "path_verified" and verified["index"] == index
                 and verified["parity"]["passed"] is True and verified["parity"]["model_rerun"] is False, "Path event order")
            record = returned["observation"]
            offset = (index // 64)*64
            ncall, nactor = check_record(record, samples, index, batches[offset], index-offset, seed, info["static"])
            count, calls, actors, costs = count+1, calls+ncall, actors+nactor, costs+record["macs"]
            routes[record["route"]] += 1
        need(stream.read() == "", "Extra journal events")
    need((count, calls, actors, costs, routes) == (info["actual_paths"], info["recorded_linear_calls"],
         info["actor_decisions"], info["policy_macs"], info["route_counts"]), "Path aggregate counters")
    return dict(paths=count, linear_calls=calls, actor_decisions=actors, macs=costs, routes=routes,
                rng_scope="Recorded law and endpoint/chain; no independent SeedSequence or random-draw replay")
