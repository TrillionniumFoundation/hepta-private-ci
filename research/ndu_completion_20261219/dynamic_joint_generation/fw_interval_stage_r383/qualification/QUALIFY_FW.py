"""Fixed 20-contract qualification of same-event FW interval arithmetic.
This is a Fraction interface qualification, not a model or joint-data experiment.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import traceback
from fractions import Fraction as Q
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
MODULE_PIN = (12875, "f3e0caeadec14433c0d3921c0a24eac4e9e9a4d782630f01c4e89b6ffc89e1b1")
checks = 0
rows = []


def need(ok, label):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(label)


def pin(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def read_fixed(name, expected):
    fd = os.open(ROOT / name, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, "single-link regular source")
        need(0 < a.st_size <= 65536, "bounded source")
        parts, count = [], 0
        while count <= 65536:
            part = os.read(fd, min(65536, 65537-count))
            if not part:
                break
            parts.append(part)
            count += len(part)
        b, c = os.fstat(fd), (ROOT / name).lstat()
        sig = lambda x: (x.st_dev, x.st_ino, x.st_mode, x.st_nlink,
                         x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        raw = b"".join(parts)
        need(sig(a) == sig(b) == sig(c) and len(raw) == a.st_size,
             "whole unchanged source read")
        need(pin(raw) == expected, "frozen source identity")
        return raw
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("additional source close: " + repr(error))


def encode(value):
    def exact(x):
        if type(x) is Q:
            return [str(x.numerator), str(x.denominator)]
        raise TypeError(type(x).__name__)
    return (json.dumps(value, default=exact, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def write_exact(raw):
    need(0 < len(raw) <= 65536, "complete bounded stdout report")
    at = 0
    while at < len(raw):
        n = sys.stdout.buffer.write(raw[at:])
        if type(n) is not int or not 0 < n <= len(raw)-at:
            raise OSError("invalid stdout write progress")
        at += n
    sys.stdout.buffer.flush()


def main():
    report = {"schema": "hepta.r383.FW.fixed20.qualification.v1",
              "status": "STARTED", "cases_started": 0, "cases_completed": 0,
              "accepted": 0, "refused": 0, "rows": rows,
              "primary_error": None, "integrity_errors": [],
              "model_calls": 0, "H_calls": 0, "sqrt_or_isqrt_calls": 0,
              "provider_calls": 0, "parameter_writes": 0,
              "real_joint_data_or_model_performance_claim": False}
    expected = {}
    try:
        need(len(sys.argv) == 3 and len(sys.argv[1]) == 64, "exact self pin arguments")
        int(sys.argv[1], 16)
        expected = {"QUALIFY_FW.py": (int(sys.argv[2]), sys.argv[1]),
                    "fw_interval_stage.py": MODULE_PIN}
        resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
        resource.setrlimit(resource.RLIMIT_AS, (256*1024*1024,)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024*1024,)*2)
        resource.setrlimit(resource.RLIMIT_NOFILE, (64,)*2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        raw = {name: read_fixed(name, target) for name, target in expected.items()}
        report["source_before"] = {name: pin(value) for name, value in raw.items()}
        namespace = {"__name__": "fixed_fw_interval_stage",
                     "__file__": str(ROOT / "fw_interval_stage.py")}
        exec(compile(raw["fw_interval_stage.py"], namespace["__file__"], "exec"),
             namespace)
        fw = SimpleNamespace(**namespace)
        zero = (Q(0), Q(0))
        point = lambda x: (Q(x), Q(x))
        p, alpha = (Q(1, 2), Q(1, 2)), (Q(1, 2), Q(1, 2))
        matrix = ((point(0), point(0)), (point(-2), point(0)))
        cost = (point(0), point(Q(1, 2)))
        common = dict(probabilities=p, payoff_matrix=matrix, random_cost=cost,
                      alpha=alpha, beta=Q(1, 4), delta=Q(1),
                      common_cost=zero, common_cost_gradient=(zero, zero),
                      common_cost_smoothness=Q(0),
                      sqrt_interval=point(Q(5, 4)))

        def run(name, function, error=None):
            row = {"id": name, "status": "STARTED"}
            rows.append(row)
            report["cases_started"] += 1
            try:
                value = function()
            except fw.StageRefusal as exc:
                row.update(status="REFUSED", error=str(exc))
                need(error is not None and str(exc) == error, "exact expected refusal")
                report["refused"] += 1
            else:
                need(error is None, "expected successful contract")
                row.update(status="PASS", result=value)
                report["accepted"] += 1
            report["cases_completed"] += 1

        def stage_a():
            s = fw.enclose_stage(**common)
            need(s["mean"] == point(Q(-3, 4)) and s["variance"] == point(Q(9, 16)),
                 "same-event A mean and variance")
            need(s["covariances"] == (point(Q(3, 4)), zero), "random cost covariance retained")
            need(s["value_interval"] == point(Q(-13, 16)), "A exact objective")
            need(s["gradient_intervals"] == (point(Q(-23, 20)), zero), "A exact gradient")
            need(s["global_f_smoothness_upper"] == Q(1, 4), "A global curvature")
            proposal = fw.propose_or_stop(alpha, s["gradient_intervals"], Q(1, 4), Q(1), Q(0))
            need(proposal["metrics"]["gap_upper"] == Q(23, 40), "A FW gap")
            need(proposal["step"] == 1 and proposal["proposed_alpha"] == (Q(0), Q(1)),
                 "A feasible full rational proposal")
            need(proposal["predicted_gain"]["f_gain_lower"] == Q(41, 80), "A gain lower")
            return {"stage": s, "proposal": proposal}

        def stage_b():
            options = dict(common, common_cost=point(Q(1, 2)),
                           common_cost_gradient=(point(1), point(1)),
                           common_cost_smoothness=Q(2))
            s = fw.enclose_stage(**options)
            need(s["value_interval"] == point(Q(-21, 16)), "B objective")
            need(s["gradient_intervals"] == (point(Q(-43, 20)), point(-1)), "B gradient")
            need(s["global_f_smoothness_upper"] == Q(9, 4), "B curvature")
            proposal = fw.propose_or_stop(alpha, s["gradient_intervals"], Q(9, 4), Q(1), Q(0))
            need(proposal["step"] == Q(23, 45), "B rational step")
            need(proposal["proposed_alpha"] == (Q(11, 45), Q(34, 45)), "B proposal")
            need(proposal["predicted_gain"]["f_gain_lower"] == Q(529, 3600), "B gain")
            return {"stage": s, "proposal": proposal}

        def box_uncertain():
            gradients = ((Q(0), Q(2)),)*2
            s = fw.propose_or_stop(alpha, gradients, Q(1), Q(1), Q(0))
            need(s["status"] == "REFINE_OR_KEEP_NOT_OPTIMALITY", "wide box remains unresolved")
            need(s["metrics"]["gap_upper"] == 1, "tight gap does not double count gradient")
            need(s["metrics"]["chosen_direction_lower"] == -1
                 and s["metrics"]["linear_oracle_error_upper"] == 2, "signed direction / LMO")
            return s

        def interval_data():
            widen = lambda band, radius: (band[0]-radius, band[1]+radius)
            matrix_box = tuple(tuple(widen(x, Q(1, 10)) for x in row) for row in matrix)
            cost_box = tuple(widen(x, Q(1, 20)) for x in cost)
            s = fw.enclose_stage(**dict(common, payoff_matrix=matrix_box,
                                       random_cost=cost_box, sqrt_interval=(Q(1), Q(2))))
            contains = lambda interval, value: interval[0] <= value <= interval[1]
            for interval, value in ((s["value_interval"], Q(-13, 16)),
                                    (s["gradient_intervals"][0], Q(-23, 20)),
                                    (s["gradient_intervals"][1], Q(0)),
                                    (s["variance"], Q(9, 16))):
                need(contains(interval, value), "original exact same-event point enclosed")
            return s

        def beta_zero():
            s = fw.enclose_stage(**dict(common, beta=Q(0), delta=Q(5),
                                       sqrt_interval=(Q(1), Q(2))))
            need(s["value_interval"] == point(Q(-3, 4)), "zero risk exact mean minus cost")
            need(s["gradient_intervals"] == (point(-1), zero)
                 and s["global_f_smoothness_upper"] == 0, "zero risk affine derivative")
            proposal = fw.propose_or_stop(alpha, s["gradient_intervals"], Q(0), Q(1), Q(0))
            need(proposal["step"] == 1 and proposal["predicted_gain"]["f_gain_lower"] == Q(1, 2),
                 "zero curvature no division by zero")
            return {"stage": s, "proposal": proposal}

        def nonunit_delta():
            s = fw.enclose_stage(**dict(common, delta=Q(1, 4),
                                       sqrt_interval=(Q(9, 5), Q(19, 10))))
            need(s["radicand"] == point(Q(13, 4)), "original nonunit delta radicand")
            need(s["value_interval"] == (Q(-129, 160), Q(-4, 5)), "delta-scaled objective")
            need(s["gradient_intervals"] == ((Q(-53, 48), Q(-167, 152)), zero),
                 "delta-correct gradient")
            return s

        def vertex_stop():
            s = fw.enclose_stage(**dict(common, alpha=(Q(0), Q(1)),
                                       sqrt_interval=(Q(1), Q(17, 16))))
            proposal = fw.propose_or_stop((Q(0), Q(1)), s["gradient_intervals"],
                                          s["global_f_smoothness_upper"], Q(1), Q(0))
            need(proposal["status"] == "STAGE_GAP_BOUND_REACHED"
                 and proposal["metrics"]["gap_upper"] == 0, "exact vertex zero gap")
            return proposal

        def rate_bound():
            values = [fw.fixed_gamma_value_gap(t, Q(9, 4), Q(1, 10)) for t in (1, 10)]
            need(values == [Q(31, 10), Q(17, 20)], "fixed-gamma finite bounds")
            return {"iterations": [1, 10], "bounds": values,
                    "arbitrary_proposal_trajectory_claimed": False}

        def recursive_bound():
            value = fw.recursive_regret((Q(1, 10), Q(1, 5)), (Q(2), Q(3)), Q(1, 7))
            need(value["reverse_suffix_bounds"] == (Q(1, 7), Q(22, 35), Q(19, 14)),
                 "true-continuation recursive composition")
            return value

        def actual_difference():
            value = fw.actual_difference_gain(alpha, (Q(1, 4), Q(3, 4)),
                                               (point(Q(-43, 20)), point(-1)), Q(9, 4))
            need(value["actual_difference"] == (Q(-1, 4), Q(1, 4))
                 and value["f_gain_lower"] == Q(47, 320), "actual endpoints differ from proposal")
            need(value["parameter_write_performed"] is False, "no invented write")
            return value

        run("A_same_event_random_cost", stage_a)
        run("B_convex_common_cost", stage_b)
        run("C_uncertain_gradient_box", box_uncertain)
        run("D_invalid_sqrt", lambda: fw.enclose_stage(**dict(common, sqrt_interval=point(1))),
            "external sqrt interval covers full radicand interval")
        run("E_invalid_probability_sum",
            lambda: fw.enclose_stage(**dict(common, probabilities=(Q(1, 2), Q(1, 4)))),
            "exact fixed nominal law")
        run("F_interval_data_contains_exact_point", interval_data)
        run("G_zero_risk_zero_curvature", beta_zero)
        run("H_nonunit_delta", nonunit_delta)
        run("I_vertex_gap_zero", vertex_stop)
        run("J_fixed_gamma_bound", rate_bound)
        run("K_recursive_bound", recursive_bound)
        run("L_actual_endpoint_gain", actual_difference)
        run("M_infeasible_written_endpoint",
            lambda: fw.actual_difference_gain(alpha, (Q(1, 4), Q(1)), (zero, zero), Q(1)),
            "exact feasible simplex")
        run("N_zero_probability_atom",
            lambda: fw.enclose_stage(**dict(common, probabilities=(Q(0), Q(1)))),
            "positive fixed support; delete zero atoms explicitly")
        run("O_float_input", lambda: fw.enclose_stage(**dict(common, beta=0.25)),
            "explicit Fraction required")
        run("P_external_bit_cap", lambda: fw.enclose_stage(**dict(common, beta=Q(1 << 2048))),
            "rational bit budget")
        run("Q_event_cap", lambda: fw.prepare_moments((Q(1, 33),)*33, matrix, cost, alpha, Q(1)),
            "event cap")
        run("R_asset_cap", lambda: fw.simplex((Q(1, 17),)*17), "asset cap")
        run("S_inverted_interval", lambda: fw.enclose_stage(**dict(common, sqrt_interval=(Q(2), Q(1)))),
            "ordered interval")
        run("T_negative_value_tolerance",
            lambda: fw.propose_or_stop(alpha, (zero, zero), Q(1), Q(1), Q(-1)),
            "fixed nonnegative bounds")
        need(report["cases_completed"] == 20 and report["accepted"] == 10
             and report["refused"] == 10, "complete fixed20 menu")
        report["status"] = "QUALIFIED_FIXED20_FW_INTERFACE"
    except BaseException as error:
        report["status"] = "FAILED"
        report["primary_error"] = {"type": type(error).__name__, "message": str(error),
                                  "traceback": traceback.format_exc()[-8192:]}
    finally:
        after = {}
        for name, target in expected.items():
            try:
                after[name] = pin(read_fixed(name, target))
            except BaseException as error:
                report["integrity_errors"].append({"file": name, "type": type(error).__name__,
                                                   "message": str(error)})
        report["source_after"] = after
        if after != report.get("source_before") or report["integrity_errors"]:
            report["status"] = "FAILED"
    report["predicate_checks_before_output"] = checks
    write_exact(encode(report))
    return 0 if report["status"] == "QUALIFIED_FIXED20_FW_INTERFACE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
