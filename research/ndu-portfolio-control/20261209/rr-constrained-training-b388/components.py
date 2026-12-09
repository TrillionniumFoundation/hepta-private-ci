"""Zero-neural exact bridge algebra, dual conventions and population admission."""

from fractions import Fraction as F
import itertools
from pathlib import Path
import sys

sys.dont_write_bytecode = True

from admission import require, sha, write


def exact_risk_bridge():
    worlds = 0
    results = []
    for theta in (F(1, 5), F(1, 2), F(4, 5)):
        q = F(7, 10)
        mean, derivative, offpath = F(), F(), F()
        for x in itertools.product((0, 1), repeat=4):
            mass = theta**sum(x) * (1-theta)**(4-sum(x))
            score = [F(value, 1)/theta - F(1-value, 1)/(1-theta) for value in x]
            qq = q*q + (1-q)*(1-q)
            risk = sum(F(int(x[i] == x[j]), 6) for i in range(4) for j in range(i+1, 4))
            risk -= sum((q if value else 1-q)/2 for value in x)
            risk += qq
            coefficients = [sum(F(int(x[i] == x[j]), 6) for j in range(4) if i != j)
                            - (q if x[i] else 1-q)/2 for i in range(4)]
            for z in (0, 1):
                extra_mass = theta if z else 1-theta
                extra_score = F(z, 1)/theta - F(1-z, 1)/(1-theta)
                mean += mass * extra_mass * risk
                derivative += mass * extra_mass * sum(c*s for c, s in zip(coefficients, score, strict=True))
                offpath += mass * extra_mass * risk * extra_score
                worlds += 1
        require(mean == 2*(theta-q)**2 and derivative == 4*(theta-q) and offpath == 0,
                "Exact proper-risk path coefficients or ancillary-law integration failed")
        require(theta == q or 2*derivative != derivative, "Duplicated score negative control failed")
        results.append({"theta": str(theta), "proper_risk": str(mean), "selected_path_derivative": str(derivative),
                        "ancillary_whole_value_score_expectation": str(offpath), "duplicated_score_rejected": True})
    return {"exact_worlds": worlds, "rows": results,
            "independent_offpath_score_is_mean_zero_but_original_pathwise_parity_excludes_it": True,
            "not_a_neural_gradient_or_totality_proof": True}


def run(rr_source, destination):
    sys.path.insert(0, str(rr_source))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from plan import identity, profile
    from study_plan import innovation_admission, jobs, protocol, runs
    from study_geometry import counts, predraw
    p = protocol()
    registered = jobs(p)
    qualification = registered[0]
    control_shapes = predraw(profile(p), qualification["cases"])
    control_counts = counts(qualification["cases"], control_shapes)
    require(control_counts["delivery"] == 27 and control_counts["shared"] == 81
            and control_counts["encode"] == control_counts["autograd"] == 15 and control_counts["optimizer_step"] == 0,
            "Forced new path/gradient bridge qualification counts differ")
    role_counts = {role: sum(len(job["cases"]) for job in registered if job["role"] == role)
                   for role in ("PREFLIGHT", "TRAIN", "FIT", "CONFIRMATION")}
    require(role_counts == {"PREFLIGHT": 3, "TRAIN": 960, "FIT": 270, "CONFIRMATION": 1080}, "Incomplete registered case roles")
    require(len(runs(p)) == 8 and sum(role_counts.values()) * 4 == 9252, "Candidate root population changed")
    registration = {"protocol_sha256": sha(Path(__file__).with_name("PROTOCOL.json")), "population_sha256": identity(registered),
                    "all_jobs": 101, "jobs": registered, "innovation_admission": innovation_admission(p, profile(p))}
    result = {"status": "passed", "risk_bridge": exact_risk_bridge(), "roles": role_counts,
              "forced_preflight_counts": control_counts, "population_sha256": identity(registered),
              "innovation_admission": registration["innovation_admission"],
              "new_neural_calls": 0, "actual_neural_gradients": 0, "scientific_random_draws": 0,
              "primary_shapes_inspected": False, "optimizer_updates": 0}
    write(destination, result)
    return registration, result


if __name__ == "__main__":
    registration, _ = run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
    if len(sys.argv) > 3:
        write(Path(sys.argv[3]).resolve(), registration)
