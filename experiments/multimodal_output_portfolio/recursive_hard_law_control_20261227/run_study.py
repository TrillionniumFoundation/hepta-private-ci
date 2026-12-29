"""One fixed finite experiment; retain every declared candidate, including harm."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import math
import sys
import time

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "hard_output_gradient_20261227"
sys.path.insert(0, str(PARENT))
import finite_hard_ndu as model
import probability_control as control


def dump(name, value):
    with (HERE/name).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main():
    started = time.monotonic()
    paths = (HERE/"PROTOCOL.json", HERE/"probability_control.py", Path(__file__),
             PARENT/"fixture.json", PARENT/"finite_hard_ndu.py")
    hashes = {str(p.relative_to(HERE.parent)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    protocol = json.loads(paths[0].read_text())
    dump("RUN.json", {"source_sha256": hashes, "protocol": protocol, "status": "started"})
    try:
        fixture = json.loads((PARENT/"fixture.json").read_text())
        eta, tau, tol = protocol["eta"], protocol["tau"], protocol["numerical_tolerance"]
        assert eta == fixture["eta"] and protocol["coordinate_order"] == list(range(4))
        theta = model.initial_parameters()
        banks = model.make_banks(fixture)
        baseline = model.forward(theta, fixture, banks)
        nodes = control.nodes_and_credits(model, theta, baseline, banks, eta)
        checks = []

        def check(name, valid, detail=None):
            checks.append({"name": name, "passed": bool(valid), "detail": detail})
            if not valid:
                raise AssertionError(name)

        check("fixed_node_count", len(nodes) == protocol["terminal_nodes"])
        terminals = {k: [] for k in ("joint_kl_proximal", "product_coordinate_sweep", "wrong_risk_posterior_target")}
        details, product_targets = [], []
        for i, node in enumerate(nodes):
            q, r = node["q"], node["risks"]
            moment = node["risk_moment"]
            joint = control.joint_step(q, r, tau)
            p_new, product, trace = control.product_sweep(node["bits"], node["p"], r, tau)
            wrong = tuple(a*b/moment for a, b in zip(q, r))
            joint_loss = math.fsum(a*b for a, b in zip(joint, r))
            prox = joint_loss-moment+control.relative_entropy(joint, q)/tau
            check(f"joint_proximal_{i}", prox <= tol, prox)
            check(f"coordinate_proximal_{i}", all(t["proximal_difference"] <= tol for t in trace))
            for name, law in zip(terminals, (joint, product, wrong)):
                check(f"probability_{name}_{i}", min(law) > 0 and abs(math.fsum(law)-1) <= tol)
                value = -math.log(math.fsum(a*b for a, b in zip(law, r)))/eta
                terminals[name].append(value)
            check(f"terminal_improved_{i}", terminals["joint_kl_proximal"][-1] >= node["old_value"]-tol
                  and terminals["product_coordinate_sweep"][-1] >= node["old_value"]-tol)
            check(f"wrong_tilt_hurts_{i}", terminals["wrong_risk_posterior_target"][-1] < node["old_value"])
            details.append(dict(node, joint_q=joint, product_q=product, wrong_q=wrong,
                                product_p=p_new, coordinate_trace=trace, joint_proximal_difference=prox))
            product_targets.append(p_new)
        margins = []
        for row in fixture["rows"]:
            for law in row["laws"]:
                w = tuple(Fraction.from_float(x) for x in law["weights"])
                d = Fraction.from_float(law["increments"][1])-Fraction.from_float(law["increments"][0])
                amplitude = Fraction.from_float(law["coefficients"][2])
                margin = min(w)/sum(w)*d*d-2*amplitude*Fraction(27, 20)
                margins.append(str(margin))
                check(f"exact_box_monotonicity_{len(margins)}", margin > 0, str(margin))
        old, _ = control.graph_value(model, fixture, baseline, [n["old_value"] for n in nodes])
        check("baseline_graph_reconstruction", abs(old-baseline["value"]) <= tol)
        candidate_results = {}
        for name, values in terminals.items():
            value, children = control.graph_value(model, fixture, baseline, values)
            check(f"child_box_{name}", all(-0.35 <= v <= 1.0 for v in children))
            gain = value-baseline["value"]
            check(f"global_direction_{name}", gain < 0 if name.startswith("wrong") else gain > 0)
            candidate_results[name] = {"global_ndu": value, "gain": gain, "terminal_values": values}
        projected, diagnostics = control.project_heads(theta, nodes, product_targets, eta, protocol["ridge"])
        projected_forward = model.forward(projected, fixture, banks)
        check("only_generator_heads_changed", all(projected[k] == theta[k] for k in (*range(18), *range(34, 54))))
        candidate_results["shared_head_projection"] = {"global_ndu": projected_forward["value"],
            "gain": projected_forward["value"]-baseline["value"], "theta": projected,
            "diagnostics": diagnostics, "improvement_required_for_qualification": False}
        after = {str(p.relative_to(HERE.parent)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        check("sources_unchanged", hashes == after)
        result = {"schema": protocol["schema"], "passed": True, "checks": checks,
                  "baseline_ndu": baseline["value"], "candidates": candidate_results, "nodes": details,
                  "exact_child_box_margins": margins, "ordinary_binary64_execution": True,
                  "source_sha256": hashes, "elapsed_seconds": time.monotonic()-started,
                  "scope": "Constructed finite support; no natural holdout, model-training cost calibration, or production shared-policy guarantee."}
        dump("RESULT.json", result)
        print(json.dumps({"passed": True, "checks": len(checks), "baseline": baseline["value"],
                          "candidates": {k: {a: v[a] for a in ("global_ndu", "gain")} for k, v in candidate_results.items()},
                          "elapsed_seconds": result["elapsed_seconds"]}))
    except BaseException as error:
        dump("FAILURE.json", {"exception": type(error).__name__, "message": str(error), "source_sha256": hashes})
        raise


if __name__ == "__main__":
    main()
