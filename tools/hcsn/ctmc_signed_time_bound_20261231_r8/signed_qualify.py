"""Frozen signed inverse-transform qualifier over saved complete frequency jets."""
import argparse
from contextlib import contextmanager
from decimal import Decimal
import decimal
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
from time import monotonic
from uuid import uuid4
from arithmetic import Engine, Interval, ComplexInterval, PRECISION

HERE = Path(__file__).resolve().parent
Q, OMEGA, MAX_TIME = Fraction(1, 2), Fraction(4096), Fraction(6, 5)
N_TIME, GATE = 128, Fraction(1, 50)
STEP = MAX_TIME / N_TIME
MUS = (Fraction(-1, 5), Fraction(0), Fraction(1, 5))
CHANNELS = ("fresh", "mixed")
BREAKPOINTS = (Fraction(0),) + tuple(Fraction(2)**k for k in range(-2, 13))
SCIENCE_SECONDS = 180.0
INPUT_LIMIT = 16 * 1024**2
ORIGINAL_MANIFEST_SHA = "3b48c49fba010d3d137e89bc2476fcbbd358f7f902cf134fb684ea1a09d9733c"
ORIGINAL_SOURCES = [{"path":"arithmetic.py","bytes":14487,"sha256":"a055db0870d8cb0f7413bd7a6619ecb1b3301b8adcb7ba62c78e8b49014ab149"},{"path":"model.py","bytes":17198,"sha256":"43cd3e8a817d8b51642a63309744fbcf2d9decff6e60af7ab5ce140cb09154c5"},{"path":"qualify.py","bytes":8460,"sha256":"bdf780b9fec26b777e91fe6b9611a875769a1c93087f5a04042f81d149ea3ef8"},{"path":"THEORY_ZH.md","bytes":9792,"sha256":"3fd19555cbd98986a3edcf96e61f48b746fe3a2f459e123cbf88d59654da6761"},{"path":"PROTOCOL_ZH.md","bytes":6582,"sha256":"5ecbadc1c939d614c5af18e8438e2a14b847e48c51c776eb5f340c0a1b0f5602"},{"path":"README.md","bytes":1034,"sha256":"936589add08ddb9c44cfbbe837c82ec062d7c7b957693dec43ab93533a81a695"},{"path":"STATUS.json","bytes":1091,"sha256":"6c35ea3d2be872c00c1ac2b4e53e6065cb3795b29f71e2c6e52981167f26b972"}]
LIMITS = {
    "input_admission": 1, "input_row": 6, "input_node": 8178,
    "configuration": 3, "time_cell": 384, "frequency_cell": 524288,
    "phase": 1048576, "setup": 1, "pi_term": 80, "coefficient": 66,
    "real_operation": 40000000, "complex_operation": 8000000,
    "transcendental": 400000, "trig_term": 20000000,
    "constant_conversion": 2000000,
}


class BudgetExceeded(RuntimeError):
    pass


class Budget:
    def __init__(self):
        self.started = monotonic()
        self.attempts, self.events, self.failures = {}, [], []
        self.serial = 0

    def check_time(self):
        if monotonic() - self.started > SCIENCE_SECONDS:
            raise BudgetExceeded("fixed scientific wall-time cap")

    def _begin(self, kind):
        self.serial += 1
        r = self.attempts.setdefault(kind, {"started": 0, "completed": 0, "failed": 0})
        r["started"] += 1
        try:
            if kind not in LIMITS or r["started"] > LIMITS[kind]:
                raise BudgetExceeded("fixed request cap: " + kind)
            if self.serial % 256 == 0:
                self.check_time()
        except BaseException as exc:
            r["failed"] += 1
            self.failures.append({"id": self.serial, "kind": kind,
                                  "phase": "admission", "error": repr(exc)})
            raise
        return self.serial

    def named_operation(self, kind, fn):
        token = self._begin(kind)
        try:
            value = fn()
        except BaseException as exc:
            self.attempts[kind]["failed"] += 1
            self.failures.append({"id": token, "kind": kind, "error": repr(exc)})
            raise
        self.attempts[kind]["completed"] += 1
        return value

    def unit(self, kind):
        return self.named_operation(kind, lambda: None)

    def operation(self, fn):
        return self.named_operation("real_operation", fn)

    @contextmanager
    def request(self, kind, detail):
        event = {"kind": kind, "detail": detail, "status": "started"}
        self.events.append(event)
        begin = monotonic()
        try:
            event["id"] = self._begin(kind)
            self.check_time()
            yield event
        except BaseException as exc:
            if "id" in event:
                self.attempts[kind]["failed"] += 1
            event.update(status="failed", error=repr(exc))
            raise
        else:
            self.attempts[kind]["completed"] += 1
            event["status"] = "completed"
        finally:
            event["elapsed_seconds"] = monotonic() - begin

    def snapshot(self):
        return {"limits": LIMITS, "attempts": self.attempts,
                "events": self.events, "failures": self.failures,
                "elapsed_seconds": monotonic() - self.started}


def clean(obj):
    if isinstance(obj, (Fraction, Decimal)):
        return str(obj)
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items() if not k.startswith("_")}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    return obj


def atomic_json(path, obj):
    temporary = path.with_name(path.name + ".part")
    raw = (json.dumps(clean(obj), ensure_ascii=False, allow_nan=False,
                      indent=2) + "\n").encode()
    with temporary.open("wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    temporary.replace(path)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact_fraction(value):
    require(isinstance(value, str) and len(value) < 200, "Exact rational string required")
    return Fraction(value)


def exact_decimal(value):
    require(isinstance(value, str) and len(value) < 200, "Decimal endpoint string required")
    ans = Decimal(value)
    require(ans.is_finite(), "Nonfinite endpoint")
    return ans


def checked_pair(raw, nonnegative=False):
    require(isinstance(raw, list) and len(raw) == 2, "Endpoint pair required")
    lo, hi = map(exact_decimal, raw)
    require(lo <= hi and (not nonnegative or lo >= 0), "Invalid endpoint order/sign")
    return lo, hi


def real_interval(engine, pair):
    lo, hi = checked_pair(pair)
    return Interval(engine, lo, hi)


def complex_interval(engine, value):
    require(isinstance(value, dict) and set(value) == {"real", "imag"},
            "Complex rectangle fields required")
    return ComplexInterval(real_interval(engine, value["real"]),
                           real_interval(engine, value["imag"]))


def source_binding():
    raw = (HERE / "SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(raw)
    require(len(manifest["files"]) == 4 and {r["path"] for r in manifest["files"]} ==
            {"arithmetic.py", "signed_qualify.py", "THEORY_ZH.md", "PROTOCOL_ZH.md"},
            "Exact frozen local source set required")
    for row in manifest["files"]:
        data = (HERE / row["path"]).read_bytes()
        require(len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"],
                "Local frozen source mismatch: " + row["path"])
    return {"manifest_sha256": hashlib.sha256(raw).hexdigest(), "files": manifest["files"]}


def runtime_contract():
    affinity = sorted(os.sched_getaffinity(0))
    require(len(affinity) == 1, "Actual single logical CPU required")
    limits = {k: resource.getrlimit(v) for k, v in
              (("as", resource.RLIMIT_AS), ("cpu", resource.RLIMIT_CPU),
               ("fsize", resource.RLIMIT_FSIZE))}
    for name, cap in (("as", 384*1024**2), ("cpu", 190), ("fsize", 32*1024**2)):
        soft, hard = limits[name]
        require(0 < soft <= hard <= cap, "Finite actual resource cap: " + name)
    require(PRECISION == 48 and sys.version_info >= (3, 10), "Arithmetic runtime contract")
    return {"python": sys.version, "implementation": platform.python_implementation(),
            "decimal_version": decimal.__version__, "libmpdec_version": decimal.__libmpdec_version__,
            "affinity": affinity, "limits": limits, "precision": PRECISION}


def validate_tree(row, budget):
    nodes, roots = row.get("nodes"), row.get("roots")
    require(isinstance(nodes, list) and 15 <= len(nodes) <= 1363, "Frozen node count range")
    require(isinstance(roots, list) and len(roots) == 15, "Fifteen original roots required")
    require(all(type(x) is int and 0 <= x < len(nodes) for x in roots)
            and len(set(roots)) == 15, "Unique valid root IDs")
    seen, leaves = set(), []
    stack = [(roots[k], None, BREAKPOINTS[k], BREAKPOINTS[k+1])
             for k in reversed(range(15))]
    while stack:
        idx, parent, left, right = stack.pop()
        require(type(idx) is int and 0 <= idx < len(nodes) and idx not in seen,
                "Invalid, repeated or cyclic node ID")
        seen.add(idx)
        n = nodes[idx]
        with budget.request("input_node", {"row": row["name"], "node": idx}):
            require(n["id"] == idx and type(n["id"]) is int and n["parent"] == parent,
                    "Node identity/parent mismatch")
            require(n["status"] == "completed" and "pending_children" not in n,
                    "Complete node required; case acceptance may be false")
            require(exact_fraction(n["left"]) == left and exact_fraction(n["right"]) == right
                    and left < right, "Node interval/partition mismatch")
            require(set(n["evidence"]) == set(CHANNELS)
                    and set(n["local"]) == set(CHANNELS), "Both fixed channels required")
            for channel in CHANNELS:
                ev = n["evidence"][channel]
                for key in ("Z_at_center", "Z_s_at_center", "Z_ss_on_cell"):
                    require(set(ev[key]) == {"real", "imag"}, "Complex evidence fields")
                    checked_pair(ev[key]["real"])
                    checked_pair(ev[key]["imag"])
                checked_pair(ev["abs_Z0"], True)
                checked_pair(ev["abs_Z1"], True)
                checked_pair(n["local"][channel], True)
                m2 = exact_decimal(ev["M2_upper"])
                require(m2 >= 0, "Nonnegative second derivative bound")
                ss = ev["Z_ss_on_cell"]
                re = max(abs(Fraction(x)) for x in checked_pair(ss["real"]))
                im = max(abs(Fraction(x)) for x in checked_pair(ss["imag"]))
                require(Fraction(m2)**2 >= re*re+im*im,
                        "M2 must enclose the entire saved second derivative rectangle")
            children = n["children"]
            require(isinstance(children, list) and len(children) in (0, 2), "Binary tree required")
            if children:
                mid = (left + right) / 2
                stack.append((children[1], idx, mid, right))
                stack.append((children[0], idx, left, mid))
            else:
                leaves.append(idx)
    require(len(seen) == len(nodes), "Unreachable or omitted input nodes")
    require(leaves and exact_fraction(nodes[leaves[0]]["left"]) == 0
            and exact_fraction(nodes[leaves[-1]]["right"]) == OMEGA, "Full frequency coverage")
    for a, b in zip(leaves[:-1], leaves[1:]):
        require(exact_fraction(nodes[a]["right"]) == exact_fraction(nodes[b]["left"]),
                "Frequency gap or overlap")
    return leaves


def admit_input(path, expected_sha, expected_execution, budget, evidence):
    with budget.request("input_admission", {"path": str(path)}):
        require(len(expected_sha) == 64 and all(x in "0123456789abcdef" for x in expected_sha),
                "Pinned lowercase SHA256 required")
        require(path.is_file() and path.stat().st_size <= INPUT_LIMIT, "Bounded complete input file required")
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        evidence.update(path=str(path), bytes=len(raw), sha256=digest,
                        expected_sha256=expected_sha, expected_execution_id=expected_execution)
        require(digest == expected_sha, "Input SHA mismatch")
        data = json.loads(raw)
        require(expected_execution != "32d50de2-c99b-478d-9025-05d1c25299fa",
                "A new distinct durable execution is required by this protocol")
        require(data["schema"] == "hepta.hcsn.ctmc-uniform-transform-bound.v1", "Input schema")
        require(data["execution_id"] == expected_execution, "Distinct durable input execution binding")
        evidence["execution_id"] = data["execution_id"]
        evidence["original_status"] = data["status"]
        evidence["original_acceptance"] = data["acceptance"]
        require(data["status"] in ("completed", "bound_method_rejected")
                and type(data["acceptance"]) is bool, "Full terminal scientific input required")
        require(not data.get("deadline_exceeded", False) and 0 <= data["science_seconds"] <= 180,
                "Input scientific deadline")
        require(data["sources"]["manifest_sha256"] == ORIGINAL_MANIFEST_SHA
                and data["sources"]["files"] == ORIGINAL_SOURCES, "Original fbb scientific source binding")
        params = {"D": "8/25", "reset": "17/20", "refractory": "1/5",
                  "upper": "4", "Tmax": "6/5", "q": "1/2", "omega": "4096",
                  "upper_escape_q": "8", "base_breakpoints": list(map(str, BREAKPOINTS))}
        require(data["frozen_parameters"] == params, "Frozen input parameters")
        require(len(data["primitive_checks"]) == 6
                and all(v is True for v in data["primitive_checks"].values()), "Original primitive checks")
        require(not data["budget"]["failures"], "No incomplete source arithmetic")
        for kind, counts in data["budget"]["attempts"].items():
            require(counts["started"] == counts["completed"] and counts["failed"] == 0,
                    "Input attempt/completion mismatch: " + kind)
        require(isinstance(data["rows"], list) and len(data["rows"]) == 6, "All six input configurations")
        selections = []
        for i, mu in enumerate(MUS):
            for j, grid in enumerate(("coarse", "fine")):
                row = data["rows"][2*i+j]
                with budget.request("input_row", {"name": row.get("name")}):
                    delta = Fraction(1, 8 if grid == "coarse" else 16)
                    gate = Fraction(1, 50 if grid == "coarse" else 100)
                    require(row["name"] == "mu%d_%s" % (i, grid)
                            and exact_fraction(row["mu"]) == mu and row["grid"] == grid
                            and exact_fraction(row["delta"]) == delta
                            and exact_fraction(row["gate"]) == gate, "Input configuration identity")
                    require(row["status"] in ("completed", "bound_method_rejected"),
                            "Every original configuration must finish")
                    require(set(row["latest"]["states"]) == set(CHANNELS)
                            and all(x in ("qualified", "fixed_majorant_obstruction")
                                for x in row["latest"]["states"].values()),
                            "Original source decisions must be terminal")
                    leaves = validate_tree(row, budget)
                    checked_pair(row["tail"]["upper_escape"], True)
                    for channel in CHANNELS:
                        checked_pair(row["tail"]["high_frequency_integrals"][channel], True)
                    if grid == "coarse":
                        selections.append((row, leaves))
        evidence.update(all_source_rows_complete=True, source_rows=6,
                        source_nodes=sum(len(r["nodes"]) for r in data["rows"]),
                        source_science_seconds=data["science_seconds"],
                        input_case_rejection_explicitly_admitted=True)
        return selections


def prepare_saved_configuration(engine, source, leaf_ids, output):
    output.update(name=source["name"], mu=source["mu"], delta=source["delta"],
                  original_status=source["status"], original_acceptance=source["acceptance"],
                  selected_leaf_ids=leaf_ids, leaf_count=len(leaf_ids),
                  preparation={}, cells=[], accepted=False, status="preparing")
    factor = engine.i(Q*MAX_TIME).exp()/engine.pi
    data = {c: {"S": engine.i(0), "weighted_integral": engine.i(0)} for c in CHANNELS}
    leaves = []
    output["preparation_prefix"] = {"completed_leaves": 0, "channels": {}}
    for idx in leaf_ids:
        output["preparation_prefix"]["active_leaf"] = idx
        n = source["nodes"][idx]
        left, right = exact_fraction(n["left"]), exact_fraction(n["right"])
        center, half = (left+right)/2, (right-left)/2
        h = engine.i(half)
        weight = engine.i(Q*Q+right*right).sqrt()
        saved = {"id": idx, "center": center, "half": half, "channels": {}}
        for channel in CHANNELS:
            ev = n["evidence"][channel]
            z0 = complex_interval(engine, ev["Z_at_center"])
            z1 = complex_interval(engine, ev["Z_s_at_center"])
            m2 = engine.i(exact_decimal(ev["M2_upper"]))
            u = engine.i(checked_pair(n["local"][channel], True)[1])
            remainder = m2*(h**3)/3
            data[channel]["S"] = data[channel]["S"] + remainder
            data[channel]["weighted_integral"] = data[channel]["weighted_integral"] + weight*u
            saved["channels"][channel] = (z0, z1)
        leaves.append(saved)
        output["preparation_prefix"]["completed_leaves"] += 1
        output["preparation_prefix"]["channels"] = {
            c: {"S": data[c]["S"].pair(), "weighted_integral": data[c]["weighted_integral"].pair()}
            for c in CHANNELS}
    output["preparation_prefix"].pop("active_leaf", None)
    for channel in CHANNELS:
        item = data[channel]
        tail = real_interval(engine, source["tail"]["high_frequency_integrals"][channel])
        escape = real_interval(engine, source["tail"]["upper_escape"])
        item["K"] = factor*item["weighted_integral"]
        item["time_cover"] = item["K"]*STEP/2
        item["tail_and_escape"] = factor*tail+escape
        item["maximum"] = Decimal(0)
        output["preparation"][channel] = {
            "frequency_taylor_S": item["S"].pair(),
            "weighted_integral": item["weighted_integral"].pair(),
            "low_frequency_time_derivative_K": item["K"].pair(),
            "time_cover_radius": str(STEP/2),
            "time_cover_upper_interval": item["time_cover"].pair(),
            "high_frequency_integral": tail.pair(), "upper_escape": escape.pair(),
            "high_tail_and_escape": item["tail_and_escape"].pair()}
    return leaves, data


def phase_pair(engine, angle):
    return engine.b.named_operation("phase", lambda: engine.sin_cos(engine.i(angle)))


def evaluate_time_cell(engine, leaves, data, j, record):
    t = (Fraction(j) + Fraction(1, 2))*STEP
    record.update(index=j, center=str(t), left=str(j*STEP), right=str((j+1)*STEP),
                  status="started", completed_frequency_cells=0,
                  channels={c: {"status": "not_started"} for c in CHANNELS})
    sums = {c: engine.c(0) for c in CHANNELS}
    ti = engine.i(t)
    for leaf in leaves:
        record["active_frequency_leaf"] = leaf["id"]
        def add_leaf():
            sin_c, cos_c = phase_pair(engine, leaf["center"]*t)
            sin_v, cos_v = phase_pair(engine, leaf["half"]*t)
            phase = ComplexInterval(cos_c, sin_c)
            a0 = 2*sin_v/ti
            a1 = 2*(engine.i(leaf["half"]*t)*cos_v-sin_v)/ti.square()
            next_sums = {}
            for channel in CHANNELS:
                z0, z1 = leaf["channels"][channel]
                next_sums[channel] = sums[channel]+phase*(z0*a0+z1*a1)
            return next_sums
        sums = engine.b.named_operation("frequency_cell", add_leaf)
        record["completed_frequency_cells"] += 1
        record["summation_prefix"] = {c: sums[c].pair() for c in CHANNELS}
    record.pop("active_frequency_leaf", None)
    factor = engine.i(Q*t).exp()/engine.pi
    for channel in CHANNELS:
        r = record["channels"][channel]
        r["status"] = "started"
        center = factor*sums[channel].re
        abs_upper = max(center.lo.copy_negate(), center.hi)
        remainder = factor*data[channel]["S"]
        total = engine.i(abs_upper)+remainder+data[channel]["time_cover"]+data[channel]["tail_and_escape"]
        data[channel]["maximum"] = max(data[channel]["maximum"], total.hi)
        r.update(status="completed", signed_center_interval=center.pair(),
                 center_absolute_upper=str(abs_upper),
                 frequency_remainder_interval=remainder.pair(),
                 uniform_cell_total_upper=str(total.hi),
                 cell_gate=total.hi <= engine.i(GATE).lo)
    record["status"] = "completed"


def primitive_sanity(engine, checks, evidence):
    third = engine.i(Fraction(1, 3))
    evidence["one_third"] = third.pair()
    checks["one_third_outward"] = Fraction(third.lo) <= Fraction(1, 3) <= Fraction(third.hi)
    root = engine.i(4).sqrt()
    evidence["sqrt_four"] = root.pair()
    checks["sqrt_four_contains_two"] = root.lo <= 2 <= root.hi
    exp0 = engine.i(0).exp()
    evidence["exp_zero"] = exp0.pair()
    checks["exp_zero_contains_one"] = exp0.lo <= 1 <= exp0.hi
    evidence["pi"] = engine.pi.pair()
    checks["pi_in_coarse_exact_bracket"] = 3 < engine.pi.lo and Fraction(engine.pi.hi) < Fraction(22, 7)
    sin0, cos0 = engine.sin_cos(engine.i(0))
    evidence["sin_zero"], evidence["cos_zero"] = sin0.pair(), cos0.pair()
    checks["sin_zero_contains_zero"] = sin0.lo <= 0 <= sin0.hi
    checks["cos_zero_contains_one"] = cos0.lo <= 1 <= cos0.hi
    require(all(checks.values()), "Exact primitive checks failed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    parser.add_argument("--input-execution-id", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = monotonic()
    result = {
        "schema": "hepta.hcsn.ctmc-signed-time-bound.v1",
        "execution_id": str(uuid4()), "status": "started", "acceptance": False,
        "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "unlabelled CPU"),
        "scope": "same three coarse ideal CTMCs, two fixed initial laws, every t in [0,6/5]",
        "frozen_parameters": {"q": str(Q), "omega": str(OMEGA), "T": str(MAX_TIME),
                              "time_cells": N_TIME, "time_step": str(STEP),
                              "gate": str(GATE), "precision": PRECISION},
        "new_transform_jets": 0, "new_ode_solves": 0, "new_financial_calls": 0,
        "new_gaussian_reference_calls": 0, "new_trajectory_simulations": 0,
        "new_ctmc_grid_trajectories": 0,
        "new_signed_time_channel_centers_planned": 768,
        "input": {}, "primitive_checks": {}, "primitive_evidence": {},
        "rows": [{"name": "mu%d_coarse" % i, "status": "not_started",
                  "accepted": False} for i in range(3)],
        "runtime_adopted": False, "parameter_fields_written": 0,
        "historical_original_r7r2_archive_gap_preserved": True,
    }
    atomic_json(output/"RESULTS_STARTED.json", result)
    budget = None
    try:
        result["sources"] = source_binding()
        result["runtime"] = runtime_contract()
        result["preflight_seconds"] = monotonic()-started
        budget = Budget()
        admitted = admit_input(Path(args.input).resolve(), args.input_sha256,
                               args.input_execution_id, budget, result["input"])
        engine = Engine(budget)
        primitive_sanity(engine, result["primitive_checks"], result["primitive_evidence"])
        for idx, (source, leaves) in enumerate(admitted):
            row = result["rows"][idx]
            try:
                with budget.request("configuration", {"row": source["name"]}):
                    prepared, data = prepare_saved_configuration(engine, source, leaves, row)
                    row["status"] = "evaluating"
                    atomic_json(output/"PROGRESS.json", result)
                    for j in range(N_TIME):
                        cell = {"index": j, "status": "started"}
                        row["cells"].append(cell)
                        try:
                            with budget.request("time_cell", {"row": source["name"], "index": j}):
                                evaluate_time_cell(engine, prepared, data, j, cell)
                        except BaseException as exc:
                            cell.update(status="failed", error=repr(exc))
                            raise
                        if (j+1) % 16 == 0:
                            atomic_json(output/"PROGRESS.json", result)
                    row["maximum_total_upper"] = {c: str(data[c]["maximum"]) for c in CHANNELS}
                    row["channel_gates"] = {c: data[c]["maximum"] <= engine.i(GATE).lo for c in CHANNELS}
                    row["accepted"] = all(row["channel_gates"].values())
                    row["status"] = "completed" if row["accepted"] else "signed_bound_rejected"
            except BaseException as exc:
                row.update(status="failed", accepted=False, error=repr(exc))
                raise
        budget.check_time()
        require(hashlib.sha256(Path(args.input).read_bytes()).hexdigest() == args.input_sha256,
                "Input changed during qualification")
        result["input"]["unchanged_after"] = True
        require(source_binding() == result["sources"], "Source changed during qualification")
        result["sources_unchanged_after"] = True
        result["acceptance"] = all(result["primitive_checks"].values()) and all(
            row["accepted"] for row in result["rows"])
        result["status"] = "completed" if result["acceptance"] else "signed_bound_rejected"
    except BaseException as exc:
        result.update(status="failed", acceptance=False, error=repr(exc))
    finally:
        end = monotonic()
        if budget is not None:
            result["budget"] = budget.snapshot()
            result["science_seconds"] = end-budget.started
            if result["science_seconds"] > SCIENCE_SECONDS:
                result["acceptance"] = False
                result["deadline_exceeded"] = True
                result["status"] = "failed"
        result["completed_time_cells"] = sum(
            cell["status"] == "completed" for row in result["rows"] for cell in row.get("cells", []))
        result["completed_channel_centers"] = sum(
            r["status"] == "completed" for row in result["rows"] for cell in row.get("cells", [])
            for r in cell.get("channels", {}).values())
        result["process_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        result["elapsed_before_result_write_seconds"] = end-started
        result["trig_full_range_returns"] = engine.trig_full_range_returns if "engine" in locals() else None
        atomic_json(output/"RESULTS.json", result)
        raw = (output/"RESULTS.json").read_bytes()
        receipt = {
            "execution_id": result["execution_id"], "scientific_acceptance": result["acceptance"],
            "status": result["status"], "results_bytes": len(raw),
            "results_sha256": hashlib.sha256(raw).hexdigest(),
            "total_entrypoint_seconds": monotonic()-started,
            "completed_time_cells": result["completed_time_cells"],
            "completed_channel_centers": result["completed_channel_centers"],
            "scope": "one saved-jet signed-time qualification; inherited transform cost is separate",
        }
        atomic_json(output/"EXECUTION_RECEIPT.json", receipt)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if result["acceptance"] else 2


if __name__ == "__main__":
    sys.exit(main())
