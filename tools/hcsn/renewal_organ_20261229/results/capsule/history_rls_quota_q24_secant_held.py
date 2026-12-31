"""Replay aggregated Q24 diagnostics through the pinned official HIA CPU API."""
import argparse, hashlib, json, os, runpy
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
ROOT = Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("verification")


def read(name, digest):
    p = ROOT / name
    check(p.is_file() and not p.is_symlink())
    x = p.read_bytes()
    check(hashlib.sha256(x).hexdigest() == digest)
    return x


def run(tool):
    raw = read("history_rls_quota_q24_secant_held.json", "11e73b15aed113bd5c6b33383bef14015d90c93f115c8da995854a39d9820c10")
    source = read("history_rls_quota_secant.hepta", "da701ae3a8b3d1a598ce1ba652e870382646149632e57702a8c9af0f9d220216")
    dep = "history_rls_q23_hia.py"
    read(dep, "778814c3a50fce59f624359788429553a2c3a61235b6c6a3cae66172c4a34f26")
    commit = runpy.run_path(str(ROOT / dep))["deps"](tool)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import execute_program
    program = assemble_program(source.decode())
    rows = json.loads(raw)
    check([r["seed"] for r in rows] == [137, 311, 557])
    records, summary = [], []
    for r in rows:
        check(r["part"] == "held" and len(r["stages"]) == 6)
        for stage, rec in enumerate(r["stages"]):
            p, q, s = (rec["pool"][k] for k in ("parent", "proposal", "stage"))
            Q = 2**24
            check(stage == s and len(p) == len(q) == 72)
            check(sum(p) == sum(q) == Q and min(p + q) > 0)
            k = (stage + 1) * 6
            check(p[k:] == q[k:])
            i, j = p.index(max(p)), q.index(max(q))
            check(i < k or i == j)
            def term(x, y):
                def ub(d):
                    return ((x - y)**2 + d - 1) // d
                return min(ub(y), ub(x+y) if x <= y else ub(4*y) + ub(2*(x+y)))
            chi = sum(term(x, y) for x, y in zip(p, q))
            check(chi == rec["pool"]["chi"] and chi * 200 <= Q)
            out = list(execute_program(program, "certify", [stage] + p + q)["result"])
            check(out == [1, chi] + q)
            records.append([r["seed"], stage, chi])
            v = rec["v"]
            check(sum(v["n"]) == 1311)
            check(v["acceptedFull"] + v["acceptedReduced"] + v["zeroStep"] == 1311)
            check(v["worstChi"] * 200 <= Q and v["maxKL"] <= v["worstChi"]/Q + 1e-14)
            check(v["oldInactiveChanges"] == 0 and v["delta"][2] == 0)
            summary.append(v)
    return dict(compiler=commit, pooled_official_CPU=records,
                held_rows=sum(sum(v["n"]) for v in summary),
                peak_integer_bound=max(v["worstChi"] for v in summary),
                peak_KL=max(v["maxKL"] for v in summary),
                protected_mean_KL=sum(v["protectedKL"] for v in summary)/len(summary),
                current_hit=sum(v["hit"][0] for v in summary),
                parent_hit=sum(v["base"][0] for v in summary),
                current_n=sum(v["n"][0] for v in summary),
                protected_hit_delta=sum(v["hit"][2]-v["base"][2] for v in summary),
                passed=sum(v["pass"] for v in summary),
                totals={k:sum(v[k] for v in summary) for k in
                        ("acceptedFull", "acceptedReduced", "zeroStep", "moved", "protectedChanges")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tool", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run(args.tool)
    if args.check:
        check(result == json.loads((ROOT / "history_rls_quota_q24_secant_held_cpu.json").read_bytes()))
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
