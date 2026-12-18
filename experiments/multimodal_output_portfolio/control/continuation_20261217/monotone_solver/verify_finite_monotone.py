"""One deterministic local verification; no models, sampling, training or network."""

from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SPEC_SHA = "df91464393bbbe3b173a7a5a8552f408ea32b26f532b5462e5b81a32aa354081"
ATOL = RTOL = 2e-13
IDS = ("declared-synthetic-joint-row", "frozen-continuation", "declared-reference-target")


def need(ok, reason):
    if not ok:
        raise AssertionError(reason)


def close(actual, expected):
    need(math.isclose(actual, expected, rel_tol=RTOL, abs_tol=ATOL), repr((actual, expected)))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def verify(m, report):
    def row(xs, ps=None, ws=None, **overrides):
        ps = [0.5, 0.5] if ps is None else ps
        ws = [(-1.0,), (1.0,)] if ws is None else ws
        return [m.Atom(p, x, 0.0, w, "state" + str(i), **overrides) for i, (p, x, w) in enumerate(zip(ps, xs, ws))]

    def poly(r, fs=None, **options):
        kw = dict(h=1.0, a=0.0, d=0.0, identities=IDS)
        kw.update(options)
        return m.polyhedral(r, [m.Facet((0.0,), 0.0)] if fs is None else fs, **kw)

    def ce(r, eta=1.0):
        return m.entropic(r, eta=eta, identities=IDS)

    def save(name, value):
        def check_output(obj):
            if type(obj) is dict and "scheme" in obj:
                rows = obj["tilted_weights_f64"] if "kappa_f64" in obj else [obj["tilted_weights_f64"]]
                for weights in rows:
                    need(all(math.isfinite(q) and q >= 0 for q in weights), "weight sign")
                    close(math.fsum(weights), 1)
                close(math.fsum(obj["sensitivity_f64"]), 1 / obj.get("kappa_f64", 1))
                need(obj["accepted"] is False and obj["rigorous_interval"] is False, "scope flags")
            if type(obj) is dict:
                for child in obj.values():
                    check_output(child)
        check_output(value)
        report["groups"].append({"name": name, "passed": True, "observations": value})

    report["pending"] = "negative Euler versus positive finite tilt"
    r = row([1.0, 0.0])
    old = F(1, 2) + 2 * F(-1, 2)
    new = poly(r, [m.Facet((2.0,), 0.0)])
    need(old == F(-1, 2) and new["value"] > 0, "Euler sign witness")
    close(new["value"], 1 / (1 + math.exp(4)))
    save("G1_negative_euler", {"old_exact": str(old), "positive_tilt": new})

    report["pending"] = "translation, monotonicity and sensitivities"
    fs = [m.Facet((0.0,), 0.125)]
    base = poly(row([2.0, 4.0]), fs, h=0.5, a=0.5, d=0.25)
    shifted = poly(row([4.0, 6.0]), fs, h=0.5, a=0.5, d=0.25)
    greater = poly(row([3.0, 4.5]), fs, h=0.5, a=0.5, d=0.25)
    close(base["value"], float(F(49, 12)))
    close(shifted["value"] - base["value"], float(F(8, 3)))
    need(base["value"] <= greater["value"] <= base["value"] + 4 / 3, "polyhedral order/Lipschitz")
    for s in base["sensitivity_f64"]:
        close(s, 2 / 3)
    tie = poly(row([5.0, 5.0]), [m.Facet((-1.0,), 0.0), m.Facet((1.0,), 0.0)])
    need(tie["computed_active_facets"] == [0, 1] and tie["canonical_facet"] == 0, "computed tie")
    eb = ce(row([1.0, 3.0]), 0.5)
    es = ce(row([8.0, 10.0]), 0.5)
    eg = ce(row([2.0, 3.5]), 0.5)
    ec = ce(row([5.0, 5.0]), 0.5)
    small_eta = ce(row([1.0, 3.0]), 1e-12)
    close(eb["value"], 1 - 2 * math.log((1 + math.exp(-1)) / 2))
    close(eb["sensitivity_f64"][0], 1 / (1 + math.exp(-1)))
    close(es["value"] - eb["value"], 7)
    close(ec["value"], 5)
    close(small_eta["value"], 2 - 0.5e-12)  # symmetric two-point expansion remainder O(eta^3)
    need(eb["value"] <= eg["value"] <= eb["value"] + 1, "entropic order/Lipschitz")
    save("G2_translation_order_sensitivity", {"polyhedral": base, "poly_shift": shifted["value"],
         "poly_greater": greater["value"], "tie": tie, "entropic": eb,
         "entropic_shift": es["value"], "entropic_greater": eg["value"], "entropic_constant": ec["value"],
         "small_eta": small_eta})

    report["pending"] = "physical combination versus action lottery"
    physical = ce(row([0.0, 0.0]))
    lottery = ce(row([1.0, -1.0, -1.0, 1.0], [0.25] * 4, [None] * 4))
    close(physical["value"], 0)
    close(lottery["value"], -math.log(math.cosh(1)))
    need(lottery["value"] < physical["value"], "lottery is not simultaneous hedging")
    save("G3_physical_not_lottery", {"physical": physical, "lottery": lottery})

    report["pending"] = "exact facets do not determine full Fenchel finite-step value"
    r3 = row([-1.0, 0.0, -1.0], [0.25, 0.5, 0.25], [(-1.0,), (0.0,), (1.0,)])
    ends = [m.Facet((-1.0,), 0.0), m.Facet((1.0,), 0.0)]
    two = poly(r3, ends, h=0.5)
    three = poly(r3, ends + [m.Facet((0.0,), 0.0)], h=0.5)
    close(two["value"], -math.cosh(1) / (1 + math.cosh(1)))
    close(three["value"], -0.5)
    need(two["value"] < three["value"], "finite catalog representation effect")
    save("G4_facets_not_full_fenchel", {"two_facets": two, "three_facets": three,
         "analytic_identity": "A(beta)=-cosh(beta)/(1+cosh(beta)); max on [-1,1] is -1/2 at zero",
         "scope": "same finite row and g(z)=abs(z); no general Fenchel optimizer executed"})

    report["pending"] = "zero-probability atom indexing"
    zr = row([-1.0, 99.0, 1.0], [0.5, 0.0, 0.5], [(-1.0,), (2.0,), (1.0,)])
    ze, zp = ce(zr), poly(zr, [m.Facet((1.0,), 0.0)])
    close(ze["value"], ce(row([-1.0, 1.0]))["value"])
    close(zp["value"], poly(row([-1.0, 1.0]), [m.Facet((1.0,), 0.0)])["value"])
    need(ze["tilted_weights_f64"][1] == zp["tilted_weights_f64"][0][1] == 0, "zero slot retained")
    save("G5_zero_probability", {"entropic": ze, "polyhedral": zp})

    bad = [
        ("empty row", "bounded joint row", m.InputError, lambda: ce([])),
        ("row type", "bounded joint row", m.InputError, lambda: ce(None)),
        ("atom type", "Atom records", m.InputError, lambda: ce([{}])),
        ("probability bool", "probability: number type", m.InputError, lambda: ce(row([0, 1], [False, True]))),
        ("negative probability", "probability range", m.InputError, lambda: ce(row([0, 1], [-0.5, 1.5]))),
        ("infinite probability", "probability: finite", m.InputError, lambda: ce(row([0, 1], [math.inf, 0]))),
        ("mass deficit", "exact binary probabilities", m.InputError, lambda: ce(row([0, 1], [0.25, 0.5]))),
        ("zero total mass", "exact binary probabilities", m.InputError, lambda: ce(row([0, 1], [0, 0]))),
        ("rounded decimal mass", "exact binary probabilities", m.InputError, lambda: ce(row([0, 1], [0.1, 0.9]))),
        ("nan reward", "reward: finite", m.InputError, lambda: ce(row([math.nan, 1]))),
        ("zero-mass bad reward", "reward: finite", m.InputError, lambda: ce(row([math.inf, 1], [0, 1]))),
        ("outcome overflow", "reward plus continuation", m.NumericalFailure,
         lambda: ce([m.Atom(1, 1e308, 1e308, None, "s")])),
        ("negative cost", "nonnegative recorded cost", m.InputError, lambda: ce(row([0, 1], cost=-1))),
        ("terminal int", "terminal bool", m.InputError, lambda: ce(row([0, 1], terminal=1))),
        ("empty identity", "bounded identity label", m.InputError, lambda: ce([m.Atom(1, 0, 0, None, "")])),
        ("missing innovation", "paired innovation required", m.InputError, lambda: poly(row([0, 1], ws=[None, None]))),
        ("empty innovation", "innovation shape", m.InputError, lambda: poly(row([0, 1], ws=[(), ()]))),
        ("unequal dimensions", "common innovation", m.InputError, lambda: poly(row([0, 1], ws=[(0,), (0, 0)]))),
        ("nan innovation", "innovation: finite", m.InputError, lambda: poly(row([0, 1], ws=[(math.nan,), (0,)]))),
        ("innovation bool", "innovation: number type", m.InputError, lambda: poly(row([0, 1], ws=[(False,), (0,)]))),
        ("h zero", "positive h", m.InputError, lambda: poly(r, h=0)),
        ("h negative", "positive h", m.InputError, lambda: poly(r, h=-1)),
        ("h bool", "h: number type", m.InputError, lambda: poly(r, h=True)),
        ("a infinity", "a: finite", m.InputError, lambda: poly(r, a=math.inf)),
        ("kappa zero", "positive exact kappa", m.InputError, lambda: poly(r, a=1)),
        ("kappa negative", "positive exact kappa", m.InputError, lambda: poly(r, a=2)),
        ("eta zero", "positive eta", m.InputError, lambda: ce(r, 0)),
        ("eta negative", "positive eta", m.InputError, lambda: ce(r, -1)),
        ("eta bool", "eta: number type", m.InputError, lambda: ce(r, True)),
        ("eta nan", "eta: finite", m.InputError, lambda: ce(r, math.nan)),
        ("empty facets", "bounded facet catalog", m.InputError, lambda: poly(r, [])),
        ("facet shape", "facet dimension", m.InputError, lambda: poly(r, [m.Facet((0, 0), 0)])),
        ("facet infinity", "facet cost: finite", m.InputError, lambda: poly(r, [m.Facet((0,), math.inf)])),
        ("dot overflow", "beta innovation product", m.NumericalFailure,
         lambda: poly(row([0, 1], ws=[(2,), (0,)]), [m.Facet((1e308,), 0)])),
        ("tilt underflow", "positive tilted weight underflow", m.NumericalFailure, lambda: poly(r, [m.Facet((1000,), 0)])),
        ("entropic underflow", "positive tilted weight underflow", m.NumericalFailure, lambda: ce(row([-1000, 1000]))),
        ("entropic perturbation underflow", "nonzero entropic perturbation underflow", m.NumericalFailure,
         lambda: ce(row([0, 1]), math.ulp(0.0))),
        ("entropic exponent underflow", "nonzero entropic exponent underflow", m.NumericalFailure,
         lambda: ce(row([0, 0.25]), math.ulp(0.0))),
        ("cost overflow", "h facet cost", m.NumericalFailure, lambda: poly(r, [m.Facet((0,), 1e308)], h=2)),
        ("atom cap", "bounded joint row", m.InputError, lambda: ce([r[0]] * 257)),
        ("facet cap", "bounded facet catalog", m.InputError, lambda: poly(r, [m.Facet((0,), 0)] * 33)),
        ("dimension cap", "innovation shape", m.InputError, lambda: poly(row([0, 1], ws=[(0,) * 17] * 2))),
        ("identity shape", "three identities", m.InputError, lambda: m.entropic(r, eta=1, identities=("only",))),
    ]
    rejected = []
    for name, message, cls, call in bad:
        report["pending"] = name
        try:
            call()
        except cls as error:
            need(message in str(error), name + ": wrong rejection " + str(error))
            rejected.append({"case": name, "exception": cls.__name__, "message": str(error)})
        else:
            raise AssertionError(name + ": rejection missing")
    save("G6_fixed_rejections", rejected)
    report["pending"] = None


def main():
    start = time.monotonic()
    out = HERE / "run_01"
    out.mkdir(exist_ok=False)
    report = {"schema": "finite-monotone-local-verification-v1", "passed": False, "accepted": False,
              "groups": [], "pending": "source admission", "argv": sys.orig_argv, "cwd": str(Path.cwd()),
              "tolerances": {"absolute": ATOL, "relative": RTOL}, "no_models_rng_training_network": True}
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
        resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        signal.signal(signal.SIGALRM, lambda s, f: (_ for _ in ()).throw(TimeoutError("ten-second wall deadline")))
        signal.alarm(10)
        paths = [HERE / "finite_monotone.py", Path(__file__), HERE.parent / "MONOTONE_TILTED_NDU_SOLVER_ZH.md"]
        raw = [p.read_bytes() for p in paths]
        report["source_before"] = [{"name": p.name, "bytes": len(b), "sha256": digest(b)} for p, b in zip(paths, raw)]
        need(digest(raw[2]) == SPEC_SHA, "frozen normative specification")
        spec = importlib.util.spec_from_file_location("finite_monotone", paths[0])
        m = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = m
        exec(compile(raw[0], str(paths[0]), "exec"), m.__dict__)
        verify(m, report)
        report["source_after"] = [{"name": p.name, "bytes": p.stat().st_size, "sha256": digest(p.read_bytes())} for p in paths]
        need(report["source_before"] == report["source_after"], "source stability")
        report["passed"] = True
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(limit=8)}
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report["resources"] = {"wall_before_publication_seconds": time.monotonic() - start,
                           "cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
                           "linux_maxrss_bytes": usage.ru_maxrss * 1024,
                           "cpu_limit_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
                           "address_space_limit_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
                           "scope": "one local Linux process; no cgroup/RSS hard-limit claim"}
    encoded = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(encoded) <= 256 << 10, "bounded report")
    (out / "verification.json").write_bytes(encoded)
    signal.alarm(0)
    print(json.dumps({"passed": report["passed"], "accepted": False, "groups": len(report["groups"]),
                      "report_bytes": len(encoded), "report_sha256": digest(encoded), "resources": report["resources"]}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
