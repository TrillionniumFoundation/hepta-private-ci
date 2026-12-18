"""One fixed, exact finite-tree recursive-NDU engineering cohort; no RNG/model."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback
import types

CORE_BLOB = "abaa899a0e42b568e3c0e8c27669eb43ce17fae5"
CORE_BYTES = 6196
POLICIES = ((Q(1, 2), Q(1, 3), Q(2, 3)), (Q(1, 2), Q(1, 2), Q(1, 2)),
            (Q(3, 8), Q(2, 5), Q(3, 5)), (Q(5, 8), Q(3, 5), Q(2, 5)))
G = ((Q(1, 4), Q(3, 4)), (Q(3, 8), Q(7, 8)))
K = ((Q(3, 4), Q(1, 4)), (Q(1, 4), Q(3, 4)))
L = (((Q(3, 4), Q(1, 4)), (Q(1, 4), Q(3, 4))),
     ((Q(1, 4), Q(3, 4)), (Q(3, 4), Q(1, 4))))
C0 = (Q(1, 64), Q(3, 64))
C1 = ((Q(1, 64), Q(2, 64)), (Q(2, 64), Q(4, 64)))
GROUPS = ("exact_tree_and_adjoint", "independent_differences",
          "wrong_adjoint_and_one_proposal", "global_ce_comparator",
          "domain_and_extension")
ZERO = (0,)*7
START = time.monotonic()


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def admitted(path, expected=None):
    need(path.is_file() and not path.is_symlink(), "ordinary source file required")
    raw = path.read_bytes()
    need(len(raw) <= 64*1024, "source exceeds 64KiB")
    record = identity(raw)
    if expected:
        need(record["git_blob"] == expected[0] and len(raw) == expected[1], "source pin differs")
    return raw, record


def poly_constant(x):
    return {} if not x else {ZERO: Q(x)}


def poly_var(i):
    exponent = list(ZERO)
    exponent[i] = 1
    return {tuple(exponent): Q(1)}


def add(*polys):
    out = {}
    for poly in polys:
        for powers, coefficient in poly.items():
            out[powers] = out.get(powers, Q(0))+coefficient
    return {powers: value for powers, value in out.items() if value}


def scale(poly, factor):
    return {powers: factor*value for powers, value in poly.items() if factor*value}


def mul(left, right):
    out = {}
    for a, c in left.items():
        for b, d in right.items():
            powers = tuple(x+y for x, y in zip(a, b))
            out[powers] = out.get(powers, Q(0))+c*d
    return {powers: value for powers, value in out.items() if value}


def derivative(poly, i):
    out = {}
    for powers, value in poly.items():
        if powers[i]:
            key = list(powers)
            key[i] -= 1
            out[tuple(key)] = powers[i]*value
    return out


def polynomial_tree():
    """Independent forward polynomial algebra for y + g(y); no subject calls."""
    one = poly_constant(1)
    p = tuple(poly_var(i) for i in range(3))
    terminal = tuple(tuple(poly_var(3+2*s+t) for t in range(2)) for s in range(2))
    def weights(i):
        return (add(one, scale(p[i], -1)), p[i])
    def euler(y):
        return add(y, scale(y, -Q(1, 4)), scale(mul(y, y), -Q(1, 8)))
    qa = tuple(tuple(add(poly_constant(-C1[s][b]),
        *(scale(euler(terminal[s][t]), L[s][b][t]) for t in range(2)))
        for b in range(2)) for s in range(2))
    values = tuple(add(*(mul(weights(s+1)[b], qa[s][b]) for b in range(2)))
                   for s in range(2))
    root = tuple(add(poly_constant(-C0[a]),
        *(scale(euler(values[s]), K[a][s]) for s in range(2))) for a in range(2))
    return add(*(mul(weights(0)[a], root[a]) for a in range(2))), values, qa, root


def peval(poly, values):
    total = Q(0)
    for powers, coefficient in poly.items():
        term = coefficient
        for value, power in zip(values, powers):
            term *= value**power
        total += term
    return total


def decimal(q):
    return Decimal(q.numerator)/Decimal(q.denominator)


def deval(poly, values):
    total = Decimal(0)
    for powers, coefficient in poly.items():
        term = decimal(coefficient)
        for value, power in zip(values, powers):
            term *= value**power
        total += term
    return total


def fixed_groups(core, emit, checkpoint):
    poly, state_polys, action_polys, root_polys = polynomial_tree()
    terminal = tuple(x for row in G for x in row)
    derivatives = tuple(derivative(poly, i) for i in range(7))
    full, records = [], []
    for index, p in enumerate(POLICIES):
        checkpoint()
        point = p+terminal
        got = core.evaluate(p)
        exact = tuple(peval(d, point) for d in derivatives)
        need(got["value"] == peval(poly, point), "root polynomial/value mismatch")
        need(got["gradient"] == exact[:3], "policy adjoint mismatch")
        need(tuple(x for row in got["terminal_adjoint"] for x in row) == exact[3:],
             "terminal adjoint mismatch")
        rows = core.histories(p)
        need([r["history"] for r in rows] ==
             [(a, s, b, t) for a in range(2) for s in range(2)
              for b in range(2) for t in range(2)], "history order/coverage differs")
        sums, score_gradient = [Q(0)]*3, [Q(0)]*3
        for row in rows:
            a, s, b, t = row["history"]
            prob = (p[0] if a else 1-p[0])*K[a][s]*(p[s+1] if b else 1-p[s+1])*L[s][b][t]
            expected_score = [Q(0)]*3
            expected_score[0] = 1/p[0] if a else -1/(1-p[0])
            expected_score[s+1] = 1/p[s+1] if b else -1/(1-p[s+1])
            need(row["probability"] == prob and row["policy_score"] == tuple(expected_score),
                 "law/score differs")
            need(row["quality"] == G[s][t] and row["first_fee"] == C0[a]
                 and row["last_fee"] == C1[s][b], "quality or fee changed")
            expected_cash = -C0[a]+Q(3, 4)*(-C1[s][b]+Q(3, 4)*G[s][t])
            need(row["discounted_cash"] == expected_cash, "cash cost counted incorrectly")
            for i in range(3):
                sums[i] += prob*expected_score[i]
            score_gradient[0] += prob*expected_score[0]*peval(root_polys[a], point)
            factor = Q(3, 4)-peval(state_polys[s], point)/4
            score_gradient[s+1] += prob*expected_score[s+1]*factor*peval(action_polys[s][b], point)
        need(sums == [0, 0, 0] and tuple(score_gradient) == exact[:3],
             "complete law score/recursive propagation mismatch")
        records.append(dict(index=index, exact=got, histories=rows,
                            polynomial_derivatives=exact, score_gradient=score_gradient))
        full.append((p, got, rows))
    emit(GROUPS[0], dict(policies=4, histories=64, derivative_equalities=28,
        polynomial=[dict(powers=k, coefficient=v) for k, v in sorted(poly.items())],
        records=records))

    point = POLICIES[0]+terminal
    fd_rows = []
    for i in range(7):
        differences = []
        for h in (Q(1, 256), Q(1, 512)):
            xp, xm = list(point), list(point)
            xp[i] += h
            xm[i] -= h
            # Actual subject evaluations for its trainable coordinates.
            vp = core.evaluate(xp[:3])["value"] if i < 3 else peval(poly, xp)
            vm = core.evaluate(xm[:3])["value"] if i < 3 else peval(poly, xm)
            differences.append((vp-vm)/(2*h))
        extrapolated = (4*differences[1]-differences[0])/3
        need(extrapolated == peval(derivatives[i], point), "exact Richardson derivative mismatch")
        fd_rows.append(dict(coordinate=i, differences=differences, richardson=extrapolated))
    logit_fd = []
    for precision in (80, 120):
        with localcontext() as ctx:
            ctx.prec = precision
            base = [decimal(x) for x in point]
            logits = [(x/(1-x)).ln() for x in base[:3]]
            for h, tolerance in ((Decimal("1e-12"), Decimal("1e-20")),
                                 (Decimal("1e-18"), Decimal("1e-32"))):
                for i in range(3):
                    xp, xm = list(base), list(base)
                    xp[i] = 1/(1+(-(logits[i]+h)).exp())
                    xm[i] = 1/(1+(-(logits[i]-h)).exp())
                    fd = (deval(poly, xp)-deval(poly, xm))/(2*h)
                    exact = decimal(core.evaluate(POLICIES[0])["logit_gradient"][i])
                    error = abs(fd-exact)
                    need(error <= tolerance, "fixed-precision logit FD error: "+str(error))
                    logit_fd.append(dict(precision=precision, h=str(h), coordinate=i,
                                         finite_difference=str(fd), exact=str(exact),
                                         error=str(error), tolerance=str(tolerance)))
    emit(GROUPS[1], dict(exact_coordinates=7, exact_steps=2, logit_comparisons=12,
                         exact=fd_rows, logit=logit_fd,
                         decimal_scope="Fixed high-precision check, not an interval proof."))

    correct, omitted = core.candidate(), core.candidate(omit_gy=True)
    before = correct["before"]
    need(before["gradient"][0] == before["missing_gy_gradient"][0], "root derivative changed")
    need(all(before["gradient"][i] != before["missing_gy_gradient"][i] for i in (1, 2)),
         "omitted gy did not expose both downstream errors")
    need(all(Q(1, 4) <= x <= Q(3, 4) for x in correct["candidate_policy"]+omitted["candidate_policy"]),
         "fixed proposal escaped policy domain")
    norm2 = sum(x*x for x in before["gradient"])
    guaranteed = Q(1, 64)*(1-Q(1, 128))*norm2
    need(correct["value_change"] >= guaranteed > 0, "fixed exact ascent lower bound failed")
    emit(GROUPS[2], dict(correct=correct, omitted=omitted, exact_ascent_lower=guaranteed,
                         selected_between_proposals=False, adopted=False))

    ce_rows = []
    for p, got, rows in full:
        checkpoint()
        mean = sum(r["probability"]*r["discounted_cash"] for r in rows)
        width = max(r["discounted_cash"] for r in rows)-min(r["discounted_cash"] for r in rows)
        lower = mean-width*width/8  # Hoeffding for the separately fixed eta=1.
        need(lower-got["value"] >= Q(10029, 524288), "uniform CE-vs-recursive separation failed")
        numeric = []
        for precision in (80, 120):
            with localcontext() as ctx:
                ctx.prec = precision
                terms = [decimal(r["probability"])*(-decimal(r["discounted_cash"])).exp() for r in rows]
                z = sum(terms)
                ce = -z.ln()
                grad = tuple(-sum(w*decimal(r["policy_score"][i]) for w, r in zip(terms, rows))/z
                             for i in range(3))
                numeric.append(dict(precision=precision, partition=str(z), ce=str(ce),
                                    gradient=[str(x) for x in grad]))
        with localcontext() as ctx:
            ctx.prec = 120
            need(abs(Decimal(numeric[0]["ce"])-Decimal(numeric[1]["ce"])) < Decimal("1e-65"),
                 "fixed Decimal precision comparison failed")
        ce_rows.append(dict(policy=p, recursive=got["value"], cash_mean=mean, cash_range=width,
            rigorous_eta1_ce_lower=lower, rigorous_separation=lower-got["value"], numeric=numeric))
    emit(GROUPS[3], dict(eta=1, profiles=4, records=ce_rows,
        scope="Global CE uses the same finite path law and discounted cash; it is not the recursive objective."))

    extension_rows = []
    for y, q, dq in ((Q(-1), Q(0), Q(0)), (Q(0), Q(0), Q(0)),
                     (Q(1, 2), Q(1, 4), Q(1)), (Q(1), Q(1), Q(2)),
                     (Q(2), Q(3), Q(2))):
        need(core.quadratic_extension(y) == q and core.extension_derivative(y) == dq,
             "extension boundary differs")
        need(core.continuation_derivative(y) == Q(3, 4)-dq/8, "driver-y sensitivity differs")
        need(core.driver(y, Q(1, 64))+y == core.continuation(y)-Q(1, 64), "Euler identity differs")
        extension_rows.append(dict(y=y, q=q, derivative=dq))
    half = Q(1, 2)
    invalid = (
        ("not_a_sequence", lambda: core.policy(None), TypeError),
        ("short", lambda: core.policy((half, half)), ValueError),
        ("long", lambda: core.policy((half,)*4), ValueError),
        ("bool", lambda: core.policy((True, half, half)), TypeError),
        ("float", lambda: core.policy((0.5, half, half)), TypeError),
        ("string", lambda: core.policy(("1/2", half, half)), TypeError),
        ("nan", lambda: core.policy((float("nan"), half, half)), TypeError),
        ("infinity", lambda: core.policy((float("inf"), half, half)), TypeError),
        ("below_domain", lambda: core.policy((Q(1, 4)-Q(1, 1024), half, half)), ValueError),
        ("above_domain", lambda: core.policy((Q(3, 4)+Q(1, 1024), half, half)), ValueError),
        ("bit_limit", lambda: core.policy((Q(1, 1 << 257), half, half)), ValueError),
        ("nonboolean_mode", lambda: core.candidate(omit_gy=1), TypeError))
    rejected = []
    for name, action, error in invalid:
        try:
            action()
        except error as exc:
            rejected.append(dict(name=name, error_type=type(exc).__name__, message=str(exc)))
        else:
            raise RuntimeError("invalid input accepted: "+name)
    emit(GROUPS[4], dict(extension_points=5, rejections=rejected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--remaining-seconds", type=float, required=True)
    args = parser.parse_args()
    need(sys.flags.optimize == 0 and sys.flags.isolated == 1, "isolated optimize0 required")
    need(0 < args.remaining_seconds <= 8, "remaining duration outside (0,8]")
    deadline = START+args.remaining_seconds
    args.output.mkdir(parents=False, exist_ok=False)
    report = dict(schema="hepta.recursive-two-stage-verification.v1", complete=False,
                  groups=[], groups_expected=list(GROUPS), model_training=False,
                  stochastic_samples=0, source_before={}, actual_python=platform.python_version())
    raw, own = b"", b""
    def checkpoint():
        need(time.monotonic() <= deadline, "child relative-duration deadline exceeded")
    def write():
        encoded = (json.dumps(core.encode(report), sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
        need(len(encoded) <= 1024*1024, "verification exceeds 1MiB")
        (args.output/"verification.json").write_bytes(encoded)
    def emit(name, record):
        checkpoint()
        report["groups"].append(dict(name=name, passed=True, result=record))
        write()
    core = types.ModuleType("_frozen_recursive_control")
    try:
        raw, record = admitted(args.core, (CORE_BLOB, CORE_BYTES))
        own, own_record = admitted(Path(__file__).resolve())
        report["source_before"] = dict(core=record, verifier=own_record)
        core.__file__ = str(args.core)
        exec(compile(raw, str(args.core), "exec"), core.__dict__)
        fixed_groups(core, emit, checkpoint)
        need([x["name"] for x in report["groups"]] == list(GROUPS), "cohort incomplete")
        report["complete"] = True
    except Exception:
        report.update(complete=False, failure=traceback.format_exc())
    finally:
        if not hasattr(core, "encode"):
            core.encode = lambda x: x
        try:
            need(raw and own and args.core.read_bytes() == raw
                 and Path(__file__).resolve().read_bytes() == own, "source changed or not admitted")
            report["source_after"] = dict(core=identity(raw), verifier=identity(own))
        except Exception:
            report.update(complete=False, finalization_failure=traceback.format_exc())
        report["elapsed_before_publication"] = time.monotonic()-START
        if time.monotonic() > deadline:
            report.update(complete=False, deadline_exceeded=True)
        write()
        if time.monotonic() > deadline:
            report.update(complete=False, deadline_exceeded=True)
            write()
    print(json.dumps(dict(complete=report["complete"], groups=len(report["groups"])), sort_keys=True), flush=True)
    if time.monotonic() > deadline:
        report.update(complete=False, deadline_exceeded=True)
        write()
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
