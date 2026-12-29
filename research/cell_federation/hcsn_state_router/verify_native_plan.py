"""Verify the registered arithmetic and finite envelopes; execute no Cell or native call."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ArithmeticError(message)


def verify():
    plan = json.loads(Path(__file__).with_name("NATIVE_PROTOCOL.json").read_text())
    Q, alpha, epsilon, target, nu = 2**24, F(27, 32), F(5, 4*2**24), F(1, 16), F(3, 16384)
    require(plan["Q"] == Q and plan["alpha"] == str(alpha) and plan["D"] == plan["P_age"] == 2,
            "registered constants")
    gap, output = 1-alpha, {}
    for case in plan["cases"]:
        H, batch, steps = case["H"], case["B"], case["transitions"]
        budget = (gap*gap*target-gap*epsilon)/(H+2*alpha+2*gap)
        constant = (H+2*alpha)*nu/gap+epsilon+2*nu
        floor = constant/gap
        expected_floor = (F(9, 200) if H == 4 else F(3, 100))+F(8, Q)
        require(budget == F(case["nu_max"]) and floor == expected_floor and nu <= budget,
                "registered drift budget and floor")
        require(steps*batch == 256 and H*batch == 4 and steps//H == 64, "equal main update counts")
        unit = F(case["aggregate_probe_unit"])
        first, double = F(3, 16)*unit, F(3, 8)*unit
        require(first == F(case["probe_single_drift"]) <= budget
                and double == F(case["probe_double_drift"]) > budget, "aggregate probe brackets budget")
        values = []
        for t in range(steps+1):
            values.append(F(1) if t < H+2 else alpha*max(values[t-H-2:t])+constant)
        require(values[-1] <= target, "finite terminal envelope")
        output[case["name"]] = dict(H=H, B=batch, transitions=steps, nu=nu,
            nu_max=budget, floor=floor, constant=constant, envelope=values,
            terminal_envelope=values[-1], terminal_target=target,
            main_backend_pairs=steps*batch, native_scalar_calls=2*steps*batch,
            aggregate_single_drift=first, aggregate_double_drift=double)
    fixed = plan["fixed_point"]
    require(fixed["host_local_evaluations_per_case_per_mode"] == 2*128*4 == 1024
            and fixed["host_local_evaluations_per_mode"] == 2048
            and fixed["host_local_evaluations_reference_plus_native"] == 4096,
            "fixed-point denominator across four case/mode combinations")
    require(fixed["residual_probability_evaluations_per_case"] == 8
            and fixed["residual_extra_integer_evaluations"] == 0, "direct residual accounting")
    radius_before_oracle_width = (1+alpha)/gap*(alpha**128/2+epsilon/gap)
    require(radius_before_oracle_width < F(1, 65536), "Picard numerical allowance leaves positive oracle-width margin")
    return dict(schema="hepta.hcsn.state-router.hybrid-arithmetic.v1", passed=True,
        cases=output, picard_radius_bound_before_oracle_interval_width=radius_before_oracle_width,
        measured_residual_radius_still_required=True, total_fixed_point_host_evaluations=4096,
        total_main_native_scalar_calls=1024, separately_registered_probe_scalar_calls=2,
        executed_cell_evaluations=0, executed_native_calls=0, arithmetic_only=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = verify()
    plain = json.loads(json.dumps(result, default=str, sort_keys=True))
    with Path(args.output).open("x") as handle:
        json.dump(plain, handle, sort_keys=True)
        handle.write("\n")
    print(json.dumps(dict(passed=plain["passed"], arithmetic_only=True,
        terminal_envelopes={name:case["terminal_envelope"] for name,case in plain["cases"].items()},
        total_fixed_point_host_evaluations=4096, total_main_native_scalar_calls=1024,
        separately_registered_probe_scalar_calls=2, executed_native_calls=0), sort_keys=True))
