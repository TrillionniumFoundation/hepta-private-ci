"""Reproduce the finite reductions. Optionally cross-check a pinned local source."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from fractions import Fraction as F

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("Run without optimizations. Assertions are required.")
import coupling
import frontier
import quality
import temporal

HERE = Path(__file__).resolve().parent
CONFIG = "config/pon/joint-consensus-qualification-v1.json"
FORMAL = "formal/pon-nakamoto-v1/"
DIGESTS = "sources.json"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inspect(root, pins):
    for rel,expected in pins["sha256"].items():
        assert digest(root/rel) == expected, rel
    q = json.loads((root/CONFIG).read_bytes())
    assert q["qualification"]=="HOLD_NO_GO" and not q["production_activation"]
    assert q["actual_lifetime_failure_bound"] is None
    assert not q["security_probability_calibrated"]
    assert list(q["obligations"])==pins["obligations"]
    assert len(q["obligations"])==13
    for row in q["obligations"].values():
        assert row["status"]=="open" and row["contract"] in pins["sha256"]
    unknown = [x for g in q["unknown_parameters"].values() for x in g.values()]
    assert len(unknown)==18 and all(x is None for x in unknown)
    assert q["native_semantics"]["owner_profiles"]==["PNH1/PNP1","PGH2/PNP2"]
    num = q["parameters"]
    assert int(num["pow_limit_hex"],16)==int(num["initial_target_hex"],16)==temporal.LIMIT
    keys = ["confirmation_depth","confirmation_work_multiplier","future_skew_seconds",
            "retarget_factor","retarget_interval","target_spacing_seconds","median_time_width"]
    assert [num[k] for k in keys]==[6,6,120,4,16,10,11]
    cost = json.loads((root/FORMAL/"fixed_probability_contract_v1.json").read_bytes())
    entries = [w for g in cost["cost_envelopes"].values() for w in g]
    assert len(entries)==16 and all(w["status"]=="unproved" and
                                    w["lower"] is None and w["upper"] is None for w in entries)
    drift = {name:dict(expected=exp,observed=digest(root/name))
             for name, exp in q["source_sha256"].items() if digest(root/name)!=exp}
    assert len(q["source_sha256"])==23 and list(drift)==["trillionnium/Cargo.lock"]
    assert drift==pins["contract_source_drift"]
    # Only these two independently hash-pinned arithmetic modules are imported.
    sys.path.insert(0,str((root/FORMAL).resolve()))
    import reference
    import joint_production_tail_v1 as tail
    for module in (reference, tail):
        assert Path(module.__file__).resolve().parent==(root/FORMAL).resolve()
    checks = temporal.stress(reference)
    assert checks == temporal.stress()
    for mode,ok in [("direct",True),("conditional-cauchy-schwarz",False)]:
        m = coupling.model(mode)
        a = tail.audit_model(m)
        assert a["finite_model_certificate_valid"] is ok
        assert a["actual_lifetime_failure_bound"] is None and not a["production_activation"]
        assert not a["execution_authority"] and not a["native_to_model_reduction_proved"]
        assert a["checked_states"]==1 and a["checked_actions"]==2
        def rational(x):
            return F(x["num"],x["den"])
        moments = coupling.moment(coupling.P,coupling.Q,coupling.Z,coupling.STEP)
        assert max(rational(row["joint_conditional_moment"]) for row in a["actions"])==F(moments["worst"])
        assert all(rational(row["cauchy_schwarz_product"])==F(moments["cs_squared"]) for row in a["actions"])
    m = coupling.model("direct")
    for d,n in [(1,2),(2,8),(7,32)]:
        x = tail.maximal_crossing_probability(m,d*coupling.STEP,n)
        assert x==coupling.bellman(coupling.P,coupling.Q,d,n,False)
        assert x<=tail.crossing_bound(m,d*coupling.STEP)
    print("Source cross-check OK. 13 open, 18 unknown, 16 costs unproved, 1 drift retained.")
    print("Temporal cross-check", checks)
    print("Endpoint-only agreement with upstream Bellman for 3 horizons.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source",type=Path)
    p.add_argument("--blockers",type=Path)
    p.add_argument("--print-results",action="store_true")
    opts = p.parse_args()
    pins = json.loads((HERE/DIGESTS).read_bytes())
    if opts.blockers:
        # Git normalizes the archived CSV to LF. Reconstruct the exact upstream CRLF bytes.
        data = opts.blockers.read_bytes()
        assert sha256(data).hexdigest()==pins["r12_sha256"] or (
            b"\r" not in data and sha256(data.replace(b"\n",b"\r\n")).hexdigest()==pins["r12_sha256"])
        with opts.blockers.open(encoding="utf-8-sig") as stream:
            rows = [r for r in csv.DictReader(stream) if 12<=int(r["编号"])<=24]
        assert [r["议题"] for r in rows]==pins["obligations"]
        assert all(r["R12状态"]=="OPEN_PROTOCOL" for r in rows)
        print("R12 mapping OK.")
    if opts.source:
        inspect(opts.source.resolve(),pins)
    result = dict(scope="conditional-arithmetic-only", qualification="HOLD_NO_GO",
                  production_activation=False, actual_lifetime_failure_bound=None,
                  source_manifest_sha256=digest(HERE/DIGESTS),
                  frontier=frontier.study(), coupling=coupling.study(),
                  quality=quality.study(), lifetime=coupling.lifetime(),
                  temporal=temporal.study())
    if opts.print_results:
        print(json.dumps(result,sort_keys=True,indent=2))
    else:
        assert result == json.loads((HERE/"results.json").read_bytes())
        print("Offline exact computations match results.json. HOLD_NO_GO.")


if __name__=="__main__":
    main()
