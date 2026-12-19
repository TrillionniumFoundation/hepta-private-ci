#!/usr/bin/python3.12
"""Fixed continuous-value validation; no RNG, model, network, subprocess or grid oracle."""
import datetime, hashlib, json, math, os, resource, stat, sys, time, traceback
from fractions import Fraction as F
from pathlib import Path

BASE = Path("/home/qian-qi/HeptaRuntimeTasks")
OUT = BASE / "ndu-continuous-signed-inner-20261218-v1"
SCRIPT = BASE / "ndu-continuous-signed-inner-worker-20261218-v1.py"
CORE = BASE / "ndu-continuous-signed-inner-core-20261218-v1.py"
CORE_SHA = "c7d4785e98beceb497c0c249f92492814c227e2ba42d8789a759842861aad7ff"
START, CAP, RESERVE = time.monotonic(), 2 << 20, 128 << 10
FILES, TOTAL, CREATED, REF_ROOTS = {}, 0, False, 0
REPORT = {"schema": "hepta.continuous-signed-inner.reference.v1", "passed": False,
          "cases": [], "active": None, "checks": 0, "error": None,
          "RNG_calls": 0, "grid_enumerations": 0, "model_or_HIA_accepted": False,
          "passed_means_interval_checks_not_all_tolerances": True}

def need(ok, message):
    REPORT["checks"] += 1
    if not ok: raise RuntimeError(message)

def pack(x):
    if isinstance(x, F): return [str(x.numerator), str(x.denominator)]
    if type(x) is dict: return {k: pack(v) for k, v in x.items()}
    if type(x) in (list, tuple): return [pack(v) for v in x]
    return x

def encode(x):
    return (json.dumps(pack(x), sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def version(s):
    return ":".join(str(x) for x in (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns))

def source(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        a = os.fstat(fd)
        need(path.resolve() == path and stat.S_ISREG(a.st_mode) and a.st_nlink == 1
             and 0 < a.st_size <= 65536, "bounded source")
        raw = os.read(fd, a.st_size + 1)
        need(len(raw) == a.st_size and version(a) == version(os.fstat(fd))
             == version(os.stat(path, follow_symlinks=False)), "stable source")
        need(hashlib.sha256(raw).hexdigest() == expected, "source SHA")
        return raw, {"bytes": len(raw), "sha256": expected, "version": version(a)}
    finally: os.close(fd)

def put(name, x, final=False):
    global TOTAL
    raw = encode(x)
    need(name not in FILES and "/" not in name and len(FILES) < 32, "fresh output")
    need(len(raw) <= (512 << 10) and TOTAL + len(raw) <= CAP - (0 if final else RESERVE), "output cap")
    fd = os.open(OUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    a = os.fstat(fd)
    try:
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, "regular output")
        pos = 0
        while pos < len(raw):
            n = os.write(fd, raw[pos:]); need(n > 0, "short write"); pos += n
        os.fsync(fd)
    finally:
        z = os.fstat(fd)
        TOTAL += z.st_size
        FILES[name] = (z.st_dev, z.st_ino, z.st_size)
        os.close(fd)

def make(name, h, d, R=(1, 1), tol=(1, 256)):
    def pairs(v): return [list(x) if type(x) in (tuple, list) else [x, 1] for x in v]
    return {"name": name, "h": pairs(h), "d": pairs(d), "R": list(R), "tol": list(tol)}

CASES = [
    make("zero_r", [2, -1, 0, 3], [1, -2, 0, 4], (0, 1)),
    make("nonpositive_tie", [2, -1, 2, 0], [0, 0, 0, 0], (3, 2)),
    make("negative_vertex", [0, 0], [-1, -2], (2, 1)),
    make("positive_norm", [0, 0, 0, 0], [1, 2, 3, 4]),
    make("positive_shift", [(1, 3), (1, 3)], [(1, 2), (3, 2)], (9, 4)),
    make("zero_active", [0, 1], [1, 0]),
    make("negative_inactive", [0, 0], [1, -1]),
    make("negative_active", [0, (95, 96)], [1, (-1, 4)]),
]
TAIL = make("budget_exhausted_tail", [0, 0, 0, 0], [1, 1, 1, 1])

def ref_root(x):
    global REF_ROOTS
    need(type(x) is F and x >= 0 and max(x.numerator.bit_length(), x.denominator.bit_length()) <= 2048,
         "independent root domain")
    need(REF_ROOTS < 700, "independent reference root budget")
    REF_ROOTS += 1
    scale = 1 << 96
    a = math.isqrt((x.numerator << 192) // x.denominator)
    exact = a * a * x.denominator == x.numerator << 192
    low, high = F(a, scale), F(a if exact else a + 1, scale)
    need(low * low <= x <= high * high, "independent directed root")
    return low, high

def reference(name):
    if name == "zero_r": return F(0), F(0)
    if name == "nonpositive_tie": return F(3), F(3)
    if name == "negative_vertex":
        a, z = ref_root(F(2)); return -z, -a
    if name == "positive_norm": return ref_root(F(30))
    if name == "positive_shift":
        a, z = ref_root(F(45, 8)); return F(3, 4) + a, F(3, 4) + z
    exact = {"zero_active": F(5, 4), "negative_inactive": F(1),
             "negative_active": F(31, 30), "budget_exhausted_tail": F(2)}
    return exact[name], exact[name]

def reference_value(h, d, q):
    low = high = F(0)
    for hi, di, qi in zip(h, d, q):
        a, z = ref_root(qi)
        if di < 0: a, z = z, a
        low += hi * qi + di * a
        high += hi * qi + di * z
    return low, high

def dual_C(h, d, P, nu):
    need(type(nu) is F and nu > max(h[i] for i in P), "independent dual domain")
    return sum((d[i] * d[i] / (4 * (nu - h[i])) for i in P), F(0))

def ref_one(h, d, x):
    a, z = ref_root(x)
    return (h*x+d*a, h*x+d*z) if d >= 0 else (h*x+d*z, h*x+d*a)

def verify(spec, result):
    h, d = [F(*x) for x in spec["h"]], [F(*x) for x in spec["d"]]
    R, tol = F(*spec["R"]), F(*spec["tol"])
    P, J = [i for i, x in enumerate(d) if x > 0], [i for i, x in enumerate(d) if x <= 0]
    low, upper, q = result["lower"], result["upper"], result["q"]
    need(result["P"] == P and result["J"] == J and result["R"] == R
         and result["tolerance"] == tol, "fixed problem interpretation")
    need(len(q) == len(h) and all(type(x) is F and x >= 0 for x in q)
         and sum(q, F(0)) == R, "actual exact feasible allocation")
    ql, qu = reference_value(h, d, q)
    vl, vu = reference(spec["name"])
    need(low <= ql <= qu <= upper and low <= vl <= vu <= upper, "independent analytic optimum and selected value")
    need(result["gap"] == upper-low and result["tolerance_met"] == (upper-low <= tol), "honest tolerance")
    coarse = R*max(h)+(R+1)*sum((max(F(0), x) for x in d), F(0)) if R else F(0)
    expected_low = h[0]*R+min(F(0), d[0])*(R+1) if R else F(0)
    need(result["initial"]["upper"] == coarse and result["initial"]["lower"] == expected_low, "fallback bounds")
    for v in result["vertices"]:
        xq = [F(0)]*len(h); xq[v["channel"]] = R
        a, z = reference_value(h, d, xq)
        need(v["low"] <= a <= z <= v["upper"], "independent vertex value")
    pure = result["pure_positive"]
    pure_bound = coarse
    if pure is not None:
        C = dual_C(h, d, P, pure["nu"])
        need(pure["C"] == C and pure["upper"] == pure["nu"]*R+C, "positive dual value")
        need(sum(pure["q"], F(0)) == R and all(x >= 0 for x in pure["q"])
             and all(pure["q"][i] == 0 for i in J), "positive feasible support")
        a, z = reference_value(h, d, pure["q"])
        need(pure["low"] <= a <= z <= pure["upper"], "positive primal/dual")
        pure_bound = min(coarse, pure["upper"])
    elif not P and len(result["vertices"]) == len(h):
        pure_bound = max(v["upper"] for v in result["vertices"])
    need(result["pure_cover_upper"] == pure_bound, "pure coverage bound")
    nodes = result["nodes"]
    need(len(nodes) <= 32 and all(n["id"] == i for i, n in enumerate(nodes)), "node identity/bound")
    active = set()
    for n in nodes:
        j, a, z = n["j"], n["a"], n["b"]
        need(j in J and 0 <= a < z <= R, "branch interval")
        if n["parent"] is None:
            need(P and n["method"] == "bootstrap_global_bound" and a == 0 and z == R
                 and n["upper"] == coarse, "initial branch coverage")
            active.add(n["id"]); continue
        need(0 <= n["parent"] < n["id"], "parent precedes child")
        parent = nodes[n["parent"]]
        need(parent["j"] == j and parent["a"] <= a < z <= parent["b"], "typed subinterval")
        C = dual_C(h, d, P, n["nu"])
        need(C == n["C"], "independent dual constant")
        for x, u in zip((a, z), n["endpoint_f_upper"]):
            need(u >= ref_one(h[j], d[j], x)[1], "directed convex endpoints")
        du = max(n["nu"]*(R-x)+C+u for x, u in zip((a, z), n["endpoint_f_upper"]))
        center, radius = (a+z)/2, (z-a)/2
        need(n["center_upper"] >= n["nu"]*(R-center)+C+ref_one(h[j], d[j], center)[1],
             "center value upper")
        rr = n["radius_root_upper"]
        need(rr >= 0 and rr*rr >= radius, "outward modulus root")
        mod = n["center_upper"]+(max(abs(h[i]) for i in P)+abs(h[j]))*radius
        mod += (sum((d[i] for i in P), F(0))+abs(d[j]))*rr
        need(n["dual_upper"] == du and n["modulus_upper"] == mod
             and n["upper"] == min(parent["upper"], du, mod), "independent interval upper")
    for t in result["transitions"]:
        need(t["parent"] in active and len(t["children"]) in (1, 2), "transactional parent coverage")
        children = [nodes[i] for i in t["children"]]
        parent = nodes[t["parent"]]
        need(all(n["parent"] == parent["id"] for n in children)
             and children[0]["a"] == parent["a"] and children[-1]["b"] == parent["b"]
             and (len(children) == 1 or children[0]["b"] == children[1]["a"]), "complete child partition")
        active.remove(parent["id"]); active.update(t["children"])
    need(active == set(result["active_node_ids"]), "final active cover")
    if P and R:
        for j in J:
            parts = sorted((nodes[i] for i in active if nodes[i]["j"] == j), key=lambda n: n["a"])
            need(parts and parts[0]["a"] == 0 and parts[-1]["b"] == R
                 and all(x["b"] == y["a"] for x, y in zip(parts, parts[1:])), "whole signed branch")
    need(upper == max([pure_bound]+[nodes[i]["upper"] for i in active]), "global coverage upper")
    return {"analytic_optimum": [vl, vu], "selected_value": [ql, qu],
            "tolerance_met": result["tolerance_met"], "valid_interval": True}

def analytic_identity():
    # For t=sqrt(q_negative), P(t)=(496+120t-475t^2)/480.
    # P^2-(1-t^2)=(5t-4)^2*(9025t^2+9880t+976)/480^2.
    a, b = [16, -40, 25], [976, 9880, 9025]
    product = [sum(a[i]*b[k-i] for i in range(3) if 0 <= k-i < 3) for k in range(5)]
    need(product == [15616, 119040, -226400, -114000, 225625], "independent polynomial factor")
    need(all(x > 0 for x in b) and 496 > 0 and 496+120-475 > 0, "polynomial sign on unit interval")
    value = F(3, 5)+F(95, 96)*F(16, 25)-F(1, 4)*F(4, 5)
    need(value == F(31, 30), "independent attained rational optimum")
    return {"factor_coefficients": [a, b], "expanded": product,
            "known_q": [F(9, 25), F(16, 25)], "known_optimum": value}

def rejections(module):
    base = CASES[3]
    changes = [
        ("empty_h", "h", [], "dimension"),
        ("fifth_h", "h", [[0, 1]]*5, "dimension"),
        ("short_d", "d", [[1, 1]], "dimension"),
        ("bool", "h", [[True, 1]]+[[0, 1]]*3, "rational_integer"),
        ("float", "h", [[0.0, 1]]+[[0, 1]]*3, "rational_integer"),
        ("zero_den", "R", [1, 0], "rational_input_bound"),
        ("negative_den", "R", [1, -1], "rational_input_bound"),
        ("large_den", "R", [1, 65537], "rational_input_bound"),
        ("large_num", "h", [[1048577, 1]]+[[0, 1]]*3, "rational_input_bound"),
        ("negative_R", "R", [-1, 1], "coefficient_or_R_bound"),
        ("large_d", "d", [[33, 1]]+[[0, 1]]*3, "coefficient_or_R_bound"),
        ("zero_tol", "tol", [0, 1], "tolerance_bound"),
    ]
    rows = []
    for name, field, v, expected in changes:
        spec = json.loads(json.dumps(base)); spec[field] = v
        try: module["problem"](spec)
        except module["DomainError"] as exc:
            need(str(exc) == expected, "exact rejection "+name)
            rows.append({"case": name, "input": spec, "reason": str(exc)})
        else: raise RuntimeError("invalid accepted: "+name)
    put("rejections.json", {"rows": rows})
    REPORT["domain_rejections"] = len(rows)

def prepare():
    global CREATED
    need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3)
         and sys.executable == "/usr/bin/python3.12", "fixed Linux Python")
    need(len(sys.argv) == 2 and sys.argv[0] == str(SCRIPT) and len(sys.argv[1]) == 64
         and all(c in "0123456789abcdef" for c in sys.argv[1]), "fixed argv")
    worker, wi = source(SCRIPT, sys.argv[1]); core, ci = source(CORE, CORE_SHA)
    prior = {}
    for name, cap in (("RLIMIT_AS", 256 << 20), ("RLIMIT_FSIZE", CAP), ("RLIMIT_CORE", 0)):
        key = getattr(resource, name); prior[name] = resource.getrlimit(key)
        need(all(v == resource.RLIM_INFINITY or v >= cap for v in prior[name]), "inherited limit "+name)
        resource.setrlimit(key, (cap, cap))
    allowed = sorted(os.sched_getaffinity(0))
    need(allowed and os.getpriority(os.PRIO_PROCESS, 0) >= 5, "CPU/nice admission")
    os.sched_setaffinity(0, {allowed[0]})
    need(BASE.resolve() == BASE and BASE.is_dir(), "normal base")
    os.mkdir(OUT, 0o700); CREATED = True
    REPORT.update(python=sys.version, executable=sys.executable, source=wi, core=ci,
                  affinity=sorted(os.sched_getaffinity(0)), inherited_rlimits=prior,
                  rlimits={k: resource.getrlimit(getattr(resource, k)) for k in prior},
                  output=str(OUT), normal_outer_timeout_seconds=60)
    put("sources.json", {"worker": worker.decode("utf-8"), "core": core.decode("utf-8"),
                         "worker_identity": wi, "core_identity": ci})
    put("cases.json", {"normal": CASES, "budget_tail": TAIL, "sampling": False})
    module = {"__name__": "frozen_continuous_core", "__file__": str(CORE)}
    exec(compile(core, str(CORE), "exec"), module)
    return module

def inventory():
    entries = []
    for name in sorted(FILES):
        fd = os.open(OUT/name, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            a = os.fstat(fd); raw = os.read(fd, a.st_size+1)
            need((a.st_dev, a.st_ino, a.st_size) == FILES[name] and len(raw) == a.st_size
                 and version(a) == version(os.fstat(fd)), "retained file identity")
        finally: os.close(fd)
        entries.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                        "version": version(a)})
    return entries

def run():
    module = prepare()
    proof = analytic_identity(); put("analytic_reference.json", proof)
    rejections(module)
    budget = module["Budget"](START + 45)
    for index, spec in enumerate(CASES + [TAIL]):
        filename = "case_%02d.candidate.json" % index
        REPORT["active"] = {"name": spec["name"], "candidate_file": filename, "phase": "solve"}
        if spec is TAIL:
            budget.deadline = min(budget.deadline, time.monotonic())
            before = budget.state()
        result = module["solve"](spec, budget)
        put(filename, {"input": spec, "result": result})
        REPORT["active"]["phase"] = "independent_validation"
        checked = verify(spec, result)
        if spec is TAIL:
            need(result["stop_reason"] == "shared_deadline" and not result["tolerance_met"]
                 and budget.work == before["work"] and budget.iterations == before["iterations"],
                 "expired budget returns valid unfinished enclosure without refinement")
        put("case_%02d.check.json" % index, checked)
        REPORT["cases"].append({"name": spec["name"], "file": filename,
                                "stop_reason": result["stop_reason"],
                                "tolerance_met": result["tolerance_met"],
                                "valid_interval": checked["valid_interval"]})
        REPORT["active"] = None
    need(len(REPORT["cases"]) == 9 and REPORT["domain_rejections"] == 12
         and budget.cases == 9 and budget.work <= module["MAX_WORK"]
         and budget.iterations <= module["MAX_ITERS"] and budget.nodes <= module["MAX_NEW_NODES"],
         "complete finite workload")
    need(REF_ROOTS <= 700, "independent reference work bound")
    source(SCRIPT, sys.argv[1]); source(CORE, CORE_SHA)
    REPORT.update(budget=budget.state(), independent_root_calls=REF_ROOTS,
                  normal_tolerances_met=all(x["tolerance_met"] for x in REPORT["cases"][:-1]),
                  interval_validation_passed=True, passed=True)

def main():
    try:
        run()
    except BaseException as exc:
        REPORT["passed"] = False
        REPORT["error"] = {"type": type(exc).__name__, "message": str(exc)[:4096],
                           "traceback": traceback.format_exc()[:16000]}
    try:
        if CREATED:
            put("manifest.json", {"members": inventory(), "excludes": ["manifest.json", "report.json"]}, final=True)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        REPORT["cost"] = {"cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
            "cpu_total_seconds": usage.ru_utime + usage.ru_stime, "maxrss_bytes": usage.ru_maxrss*1024,
            "wall_from_worker_clock_seconds": time.monotonic()-START,
            "scope": "pre-final-report snapshot; full terminal cost belongs to normal H"}
        REPORT["finished_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        REPORT["bytes_before_report"] = TOTAL
        if CREATED: put("report.json", REPORT, final=True)
        print(encode({"passed": REPORT["passed"], "files": len(FILES), "bytes": TOTAL,
                      "error": REPORT["error"] if not CREATED else None}).decode("ascii"), end="")
        return 0 if REPORT["passed"] and CREATED else 1
    except BaseException as exc:
        print(encode({"passed": False, "original_error": REPORT["error"],
                      "publication_error": type(exc).__name__+": "+str(exc)[:4096]}).decode("ascii"), end="")
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
