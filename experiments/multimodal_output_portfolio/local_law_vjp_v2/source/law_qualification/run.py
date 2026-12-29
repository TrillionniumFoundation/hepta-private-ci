"""One new local-law qualification entry, with a fixed predeclared menu."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from . import cases, config, reference
from .binding import snapshot
from .evidence import Evidence, encoded

CANDIDATE = None
SCORES = None


def vjp(e, node, value, seed=1.0, rejection=None, tolerance=config.ROOT_TOLERANCE):
    supplied = CANDIDATE.MomentNode(**node, value=value)
    return e.invoke("vjp", lambda: CANDIDATE.node_vjp(
        supplied, seed, root_residual_tolerance=tolerance),
        {"node": node, "value": value, "cotangent": seed, "tolerance": tolerance},
        rejection=rejection)


def proper(e, kind, row, event, rejection=None):
    function = SCORES.log_score if kind == "log" else SCORES.brier_score
    return e.invoke(kind, lambda: function(row, event),
                    {"row": row, "observed_event": event}, rejection=rejection)


def compare(e, name, actual, expected):
    e.compare(name, actual, expected, config.IDENTITY_ABS, config.IDENTITY_REL)


def fd(e, name, observed, expected, endpoints):
    e.bump("fd_coordinates")
    e.record("finite_difference", {"name": name, "h": config.H,
                                   "endpoints": endpoints,
                                   "difference_estimate": observed,
                                   "candidate_partial": expected})
    e.compare(name, observed, expected, config.FD_ABS, config.FD_REL)


def scale_tree(value, multiplier):
    if isinstance(value, dict):
        return {key: scale_tree(item, multiplier) for key, item in value.items()}
    if isinstance(value, tuple):
        return tuple(scale_tree(item, multiplier) for item in value)
    return value*multiplier


def analytic_checks(e, nodes, values, results):
    node, value = nodes["constant_linear"], values["constant_linear"]
    parts = results["constant_linear"]["partials"]
    a = 1.0+node["delta"]*node["rho"]
    compare(e, "analytic:constant_linear:value", value, -9.0/20.0)
    compare(e, "analytic:constant_linear:continuations", parts["continuations"],
            tuple(p/a for p in node["probabilities"]))
    fields = ("additive_reward", "delta", "rho", "lambda", "beta")
    expected = {"additive_reward": 1.0/a,
                "delta": -node["rho"]*value/a,
                "rho": -node["delta"]*value/a,
                "lambda": -node["delta"]*math.log(math.cosh(value))/a,
                "beta": 0.0}
    compare(e, "analytic:constant_linear:direct", {k: parts[k] for k in fields}, expected)
    law = parts["probability_tangent"]
    compare(e, "analytic:constant_linear:law_tangent_differences",
            tuple(x-law[-1] for x in law[:-1]), (0.0,)*3)
    compare(e, "analytic:constant_linear:logits", parts["probability_logits"], (0.0,)*4)
    node = nodes["zero_node"]
    a = 1.0+node["delta"]*node["rho"]
    compare(e, "analytic:zero_node:value", values["zero_node"], 0.0)
    expected = {"continuations": tuple(p/a for p in node["probabilities"]),
                "probability_tangent": (0.0,)*4, "probability_logits": (0.0,)*4,
                "additive_reward": 1.0/a, "delta": 0.0, "rho": 0.0,
                "lambda": 0.0, "beta": 0.0}
    compare(e, "analytic:zero_node:all_partials", results["zero_node"]["partials"], expected)


def central_checks(e, nodes, results):
    h = config.H
    for name in config.CENTRAL_ORDER:
        base = nodes[name]
        partials = results[name]["partials"]
        n = len(base["probabilities"])
        directions = []
        for index in range(n):
            directions.append(("continuation:"+str(index),
                               lambda d, j=index: {**base, "continuations":
                                   cases.shifted_coordinate(base["continuations"], j, d)},
                               partials["continuations"][index]))
        for index in range(n-1):
            directions.append(("probability_tangent:"+str(index),
                               lambda d, j=index: {**base, "probabilities":
                                   cases.tangent_probability(base["probabilities"], j, d)},
                               partials["probability_tangent"][index]
                               -partials["probability_tangent"][-1]))
        for index in range(n):
            directions.append(("logit:"+str(index),
                               lambda d, j=index: {**base, "probabilities":
                                   cases.logit_probability(base["probabilities"], j, d)},
                               partials["probability_logits"][index]))
        for field in config.DIRECT_FIELDS:
            key = "lambda" if field == "lam" else field
            directions.append(("direct:"+field,
                               lambda d, key=field: {**base, key: base[key]+d},
                               partials[key]))
        for label, perturb, derivative in directions:
            check_name = "fd:"+name+":"+label
            minus = reference.value(perturb(-h), e, check_name+":minus")
            plus = reference.value(perturb(h), e, check_name+":plus")
            fd(e, check_name, (plus-minus)/(2.0*h), derivative,
               {"minus": minus, "plus": plus, "rule": "central"})


def boundary_and_cotangents(e, nodes, values, results):
    h = config.H
    base = nodes["zero_atom"]
    partials = results["zero_atom"]["partials"]
    name = "fd:zero_atom:probability_forward2"
    one = reference.value({**base, "probabilities":
                           cases.tangent_probability(base["probabilities"], 0, h)}, e, name+":h")
    two = reference.value({**base, "probabilities":
                           cases.tangent_probability(base["probabilities"], 0, 2*h)}, e, name+":2h")
    observed = (-3*values["zero_atom"]+4*one-two)/(2*h)
    derivative = partials["probability_tangent"][0]-partials["probability_tangent"][-1]
    fd(e, name, observed, derivative,
       {"base": values["zero_atom"], "h": one, "2h": two, "rule": "forward_order2"})
    name = "fd:zero_atom:zero_mass_continuation"
    minus = reference.value({**base, "continuations":
                             cases.shifted_coordinate(base["continuations"], 0, -h)}, e, name+":minus")
    plus = reference.value({**base, "continuations":
                            cases.shifted_coordinate(base["continuations"], 0, h)}, e, name+":plus")
    fd(e, name, (plus-minus)/(2*h), partials["continuations"][0],
       {"minus": minus, "plus": plus, "rule": "central"})
    compare(e, "analytic:zero_atom:zero_mass_continuation", partials["continuations"][0], 0.0)
    for name, seed in zip(config.CENTRAL_ORDER, config.COTANGENTS):
        seeded = vjp(e, nodes[name], values[name], seed)
        compare(e, "cotangent:"+name, seeded["partials"],
                scale_tree(results[name]["partials"], seed))
    zero = vjp(e, nodes["asymmetric4"], values["asymmetric4"], 0.0)
    compare(e, "cotangent:zero", zero["partials"],
            scale_tree(results["asymmetric4"]["partials"], 0.0))


def shared_forward(e, theta, label):
    e.bump("shared_batch_forwards")
    graphs = []
    for slot in (0, 1):
        children = []
        for role in ("left", "right"):
            node, jac = cases.tree_spec(slot, role, theta)
            value = reference.value(node, e, label+":"+str(slot)+":"+role)
            children.append({"node": node, "jacobian": jac, "value": value})
        node, jac = cases.tree_spec(slot, "root", theta,
                                    tuple(item["value"] for item in children))
        value = reference.value(node, e, label+":"+str(slot)+":root")
        graphs.append({"children": children, "root": {"node": node, "jacobian": jac,
                                                      "value": value}})
    return graphs


def direct_chain(partials, jacobian):
    contributions = [0.0, 0.0, 0.0]
    for key, derivative in jacobian.items():
        actual_key = "lambda" if key == "lam" else key
        if key in ("probability_logits", "continuations"):
            for cotangent, row in zip(partials[actual_key], derivative):
                for coordinate in range(3):
                    contributions[coordinate] += cotangent*row[coordinate]
        else:
            for coordinate in range(3):
                contributions[coordinate] += partials[actual_key]*derivative[coordinate]
    return tuple(contributions)


def shared_chain_checks(e):
    base = shared_forward(e, config.CHAIN_POINT, "shared:base")
    per_graph = []
    for slot, graph in enumerate(base):
        root = graph["root"]
        result = vjp(e, root["node"], root["value"], config.COTANGENTS[slot])
        rows = [direct_chain(result["partials"], root["jacobian"])]
        for child_index, child in enumerate(graph["children"]):
            child_seed = result["partials"]["continuations"][child_index+2]
            child_result = vjp(e, child["node"], child["value"], child_seed)
            rows.append(direct_chain(child_result["partials"], child["jacobian"]))
        per_graph.append(tuple(math.fsum(row[k] for row in rows) for k in range(3)))
    gradient = tuple(math.fsum(row[k] for row in per_graph) for k in range(3))
    e.record("shared_chain", {"theta": config.CHAIN_POINT,
                              "root_cotangents": config.COTANGENTS,
                              "per_graph_gradient": per_graph,
                              "total_shared_gradient": gradient})
    for coordinate in range(3):
        values = []
        for sign, suffix in ((-1.0, "minus"), (1.0, "plus")):
            theta = cases.shifted_coordinate(config.CHAIN_POINT, coordinate, sign*config.H)
            graphs = shared_forward(e, theta, "shared:fd:"+str(coordinate)+":"+suffix)
            values.append(math.fsum(seed*graph["root"]["value"]
                                   for seed, graph in zip(config.COTANGENTS, graphs)))
        fd(e, "fd:shared_batch:theta:"+str(coordinate),
           (values[1]-values[0])/(2*config.H), gradient[coordinate],
           {"minus": values[0], "plus": values[1],
            "rule": "central; both public graphs and all child laws recomputed"})


def counterexample_checks(e):
    predicted, log_losses, brier_losses, directions, truth_rows = [], [], [], [], []
    frozen_true_law = (0.5, 0.5)
    frozen_true_values = (0.0, -1.0)
    for index, q in enumerate(config.COUNTER_PROBABILITIES):
        e.bump("counterexample_profiles")
        node = cases.counter_node(q)
        value = reference.value(node, e, "counter:"+str(index))
        result = vjp(e, node, value)
        predicted.append(value)
        s = math.sqrt(1.0+q*(1.0-q))
        analytic_value = (-q-0.5*(s-1.0))/2.0
        analytic_derivative = -0.5-(1.0-2.0*q)/(8.0*s)
        compare(e, "counter:"+str(index)+":predicted_value", value, analytic_value)
        law = result["partials"]["probability_tangent"]
        compare(e, "counter:"+str(index)+":law_derivative",
                law[1]-law[0], analytic_derivative)
        probabilities = (1.0-q, q)
        logits = (math.log1p(-q), math.log(q))
        score_rows = {kind: [] for kind in ("log", "brier")}
        for event in (0, 1):
            log = proper(e, "log", logits, event)
            brier = proper(e, "brier", probabilities, event)
            score_rows["log"].append(log)
            score_rows["brier"].append(brier)
            for coordinate in (0, 1):
                label = "fd:proper:log:"+str(index)+":event"+str(event)+":logit"+str(coordinate)
                minus = reference.score("log", cases.shifted_coordinate(logits, coordinate, -config.H),
                                        event, e, label+":minus")
                plus = reference.score("log", cases.shifted_coordinate(logits, coordinate, config.H),
                                       event, e, label+":plus")
                fd(e, label, (plus-minus)/(2*config.H), log["logits_partial"][coordinate],
                   {"minus": minus, "plus": plus, "rule": "central"})
            label = "fd:proper:brier:"+str(index)+":event"+str(event)
            minus = reference.score("brier", (1.0-q+config.H, q-config.H),
                                    event, e, label+":minus")
            plus = reference.score("brier", (1.0-q-config.H, q+config.H),
                                   event, e, label+":plus")
            derivative = (brier["probability_tangent_partial"][1]
                          -brier["probability_tangent_partial"][0])
            fd(e, label, (plus-minus)/(2*config.H), derivative,
               {"minus": minus, "plus": plus, "rule": "central simplex tangent"})
        expected_log_gradient = tuple(0.5*score_rows["log"][0]["logits_partial"][j]
                                      +0.5*score_rows["log"][1]["logits_partial"][j]
                                      for j in (0, 1))
        expected_brier_gradient = tuple(
            0.5*score_rows["brier"][0]["probability_tangent_partial"][j]
            +0.5*score_rows["brier"][1]["probability_tangent_partial"][j] for j in (0, 1))
        compare(e, "counter:"+str(index)+":log_expected_gradient",
                expected_log_gradient, (0.5-q, q-0.5))
        brier_mean = 0.5*sum(row["loss"] for row in score_rows["brier"])
        compare(e, "counter:"+str(index)+":brier_excess",
                brier_mean-0.5, 2.0*(q-0.5)**2)
        compare(e, "counter:"+str(index)+":brier_expected_gradient",
                expected_brier_gradient, (1.0-2.0*q, 2.0*q-1.0))
        log_mean = 0.5*sum(row["loss"] for row in score_rows["log"])
        log_losses.append(log_mean)
        brier_losses.append(brier_mean)
        if q < 0.5:
            directions.append({"q": q,
                "forecast_value_ascent_bad_logit": result["partials"]["probability_logits"][1],
                "proper_log_descent_bad_logit": -expected_log_gradient[1]})
        truth = {"true_probabilities": frozen_true_law, "true_values": frozen_true_values,
                 "true_value_reference_index": 0,
                 "observed_events": (0, 1), "event_aggregation_weights": (0.5, 0.5)}
        truth_rows.append(truth)
        e.record("counterexample_profile", {"q_reported": q, "predicted_value": value,
                 "log_true_expectation": log_mean, "brier_true_expectation": brier_mean,
                 "truth_binding": truth, "scores": score_rows})
    compare(e, "counter:true_value", predicted[0], -math.sqrt(5.0)/8.0)
    e.truth("counter:predicted_strict_growth",
            all(b > a for a, b in zip(predicted, predicted[1:])), {"values": predicted})
    e.truth("counter:frozen_true_law",
            all(row["true_probabilities"] == (0.5, 0.5)
                and row["true_values"] == (0.0, -1.0)
                and row["event_aggregation_weights"] == (0.5, 0.5)
                and row["true_value_reference_index"] == 0 for row in truth_rows),
            {"rows": truth_rows, "reused_true_value": predicted[0],
             "scope": "declared two-atom synthetic law; no external observations claimed"})
    e.truth("counter:log_strict_growth",
            all(b > a for a, b in zip(log_losses, log_losses[1:])), {"losses": log_losses})
    e.truth("counter:brier_strict_growth",
            all(b > a for a, b in zip(brier_losses, brier_losses[1:])), {"losses": brier_losses})
    e.truth("counter:opposed_updates",
            all(row["forecast_value_ascent_bad_logit"] < 0
                and row["proper_log_descent_bad_logit"] > 0 for row in directions),
            {"directions": directions})




def reward_composition_checks(e, nodes, results):
    base = nodes["asymmetric4"]
    rate = base["additive_reward"]/base["delta"]
    parts = results["asymmetric4"]["partials"]
    for mode in ("rate", "clock"):
        observed = []
        for sign, suffix in ((-1.0, "minus"), (1.0, "plus")):
            if mode == "rate":
                shifted = {**base, "additive_reward": base["delta"]*(rate+sign*config.H)}
            else:
                delta = base["delta"]+sign*config.H
                shifted = {**base, "delta": delta, "additive_reward": delta*rate}
            observed.append(reference.value(shifted, e, "reward_composition:"+mode+":"+suffix))
        derivative = (base["delta"]*parts["additive_reward"] if mode == "rate"
                      else parts["delta"]+rate*parts["additive_reward"])
        fd(e, "fd:reward_composition:"+mode,
           (observed[1]-observed[0])/(2*config.H), derivative,
           {"minus": observed[0], "plus": observed[1], "rate": rate,
            "rule": "central with k=delta*rate composed before independent forward"})

def rejection_checks(e, nodes, values):
    base, value = nodes["asymmetric4"], values["asymmetric4"]
    node_cases = (
        ({**base, "probabilities": (-0.125, 0.375, 0.25, 0.5)}, value, 1.0,
         config.ROOT_TOLERANCE, "ValueError", "probabilities outside [0,1]"),
        ({**base, "probabilities": (0.125, 0.375, 0.25, 0.125)}, value, 1.0,
         config.ROOT_TOLERANCE, "ValueError", "law mass outside observed tolerance"),
        ({**base, "continuations": (0.125, -0.5, -1.125, -1.75)}, value, 1.0,
         config.ROOT_TOLERANCE, "ValueError", "value or continuation outside declared"),
        ({**base, "rho": base["lam"]}, value, 1.0,
         config.ROOT_TOLERANCE, "ValueError", "bounded monotone driver domain"),
        (base, value, float("nan"), config.ROOT_TOLERANCE,
         "ValueError", "cotangent must be finite"),
        (base, value, 1.0, 0.0, "ValueError", "positive explicit residual tolerance"),
        (base, 0.0, 0.0, config.ROOT_TOLERANCE,
         "ArithmeticError", "supplied root exceeds observed residual tolerance"),
        ({**base, "continuations": base["continuations"][:-1]}, value, 1.0,
         config.ROOT_TOLERANCE, "ValueError", "equal nonempty law vectors"),
    )
    for index, (node, supplied_value, seed, tolerance, type_name, prefix) in enumerate(node_cases):
        vjp(e, node, supplied_value, seed,
            rejection=("rejection:node:"+str(index), type_name, prefix),
            tolerance=tolerance)
    proper(e, "log", (0.0, 0.0), True,
           rejection=("rejection:log:0", "ValueError", "integer event index"))
    proper(e, "log", (float("inf"), 0.0), 0,
           rejection=("rejection:log:1", "ValueError", "finite inputs required"))
    proper(e, "brier", (-0.125, 1.125), 0,
           rejection=("rejection:brier:0", "ValueError", "observed simplex mass required"))
    proper(e, "brier", (0.25, 0.5), 0,
           rejection=("rejection:brier:1", "ValueError", "observed simplex mass required"))


def execute(e):
    global CANDIDATE, SCORES
    from candidate import moment_partials, proper_scores
    CANDIDATE, SCORES = moment_partials, proper_scores
    nodes = cases.base_cases()
    values, results = {}, {}
    for name in config.BASE_ORDER:
        values[name] = reference.value(nodes[name], e, "base:"+name)
        results[name] = vjp(e, nodes[name], values[name])
    analytic_checks(e, nodes, values, results)
    central_checks(e, nodes, results)
    reward_composition_checks(e, nodes, results)
    boundary_and_cotangents(e, nodes, values, results)
    shared_chain_checks(e)
    counterexample_checks(e)
    rejection_checks(e, nodes, values)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    e = Evidence(args.output)
    before = after = None
    expected_names = ()
    complete = False
    source_root = Path(__file__).resolve().parents[1]
    try:
        e.record("entry_begin", {"argv": vars(args), "python": sys.version,
                                "executable": sys.executable,
                                "dont_write_bytecode": sys.dont_write_bytecode,
                                "new_main_invocation": 1})
        if not sys.dont_write_bytecode:
            raise ValueError("launcher must set -B from process startup")
        before = snapshot(source_root, args.source_freeze, args.source_freeze_sha256)
        e.record("source_before", before)
        menu = json.loads((Path(__file__).parent/"check_menu.json").read_text())
        expected_names = tuple(menu["names"])
        if menu["count"] != 128 or len(expected_names) != 128 or len(set(expected_names)) != 128:
            raise ValueError("fixed 128-check menu mismatch")
        execute(e)
        after = snapshot(source_root, args.source_freeze, args.source_freeze_sha256)
        e.record("source_after", after)
        e.truth("source:unchanged", before == after, {"before": before, "after": after})
        e.truth("counts:exact", all(e.counts[k] == v for k, v in config.EXPECTED.items()),
                {"actual": e.counts, "expected": config.EXPECTED})
        e.truth("counts:upper", all(e.counts[k] <= v for k, v in config.UPPER.items()),
                {"actual": e.counts, "upper": config.UPPER})
        observed = e.names | {"menu:complete"}
        e.truth("menu:complete", observed == set(expected_names),
                {"missing": sorted(set(expected_names)-observed),
                 "unexpected": sorted(observed-set(expected_names)),
                 "expected_check_count": 128})
        complete = True
    except BaseException as error:
        e.error(error, "main")
        if after is None:
            try:
                after = snapshot(source_root, args.source_freeze, args.source_freeze_sha256)
            except BaseException as cleanup:
                e.error(cleanup, "failure_source_after")
    try:
        result, receipt = e.finish(complete, before, after, expected_names)
        print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
        return 0 if result["all_passed"] else 1
    except BaseException as error:
        e.error(error, "result_finalization")
        failure = {"complete": False, "all_passed": False,
                   "first_error": e.first_error, "cleanup_errors": e.cleanup_errors,
                   "counts": e.counts, "checks": e.checks,
                   "active_reference": e.active_reference,
                   "active_candidate": e.active_candidate,
                   "source_before": before, "source_after": after}
        try:
            blob = encoded(failure)
            if len(blob) > 4194304:
                raise OSError("failure artifact exceeds fixed 4MiB cap")
            path = Path(args.output)/"FAILURE.json"
            with path.open("xb") as handle:
                handle.write(blob)
                handle.flush()
                import os
                os.fsync(handle.fileno())
            print(json.dumps({"complete": False, "all_passed": False,
                              "failure_bytes": len(blob),
                              "failure_sha256": hashlib.sha256(blob).hexdigest(),
                              "counts": e.counts}, sort_keys=True), flush=True)
        except BaseException as cleanup:
            e.error(cleanup, "failure_artifact")
            print(json.dumps({"complete": False, "all_passed": False,
                              "first_error": e.first_error,
                              "cleanup_errors": e.cleanup_errors,
                              "counts": e.counts}, default=repr, sort_keys=True), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
