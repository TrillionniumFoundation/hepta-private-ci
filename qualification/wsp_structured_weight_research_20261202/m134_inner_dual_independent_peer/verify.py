"""Independent exact check of stored M134 INNER multiplier certificates.

No producer imports, coordinate optimization, neural inference, RN or policy DP.
"""
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import zipfile


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(x):
    require(set(x) == {"numerator_hex", "denominator_hex"}, "exact scalar schema")
    den = int(x["denominator_hex"], 16)
    require(den > 0, "positive denominator")
    return F(int(x["numerator_hex"], 16), den)


def encode(x):
    return {"numerator_hex": format(x.numerator, "x"), "denominator_hex": format(x.denominator, "x")}


def exact(x):
    require(type(x) in (int, float) and math.isfinite(x), "finite float")
    return F.from_float(float(x))


def read(pin):
    raw = Path(pin["path"]).read_bytes()
    require(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "complete pinned file")
    return raw


def save(path, x):
    data = json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    with path.open("xb") as stream:
        stream.write(data)
    require(path.read_bytes() == data, "output readback")


def main():
    cpu, wall = time.process_time(), time.monotonic()
    raw = Path(sys.argv[1]).read_bytes()
    require(digest(raw) == sys.argv[2], "frozen peer protocol")
    p = json.loads(raw)
    require(p["status"] == "FROZEN_ROOT_INDEPENDENT_CHECK", "reviewed peer")
    require(read(p["source"]) == Path(__file__).read_bytes(), "exact independent source")
    out = Path(p["output"])
    out.mkdir(parents=True, exist_ok=False)
    work = dict(exact_coefficients=0, exact_dual_products=0, certificates=0,
                optimizer_runs=0, neural_forwards=0, RN_replays=0, new_policy_DP=0)

    def guard():
        require(time.process_time()-cpu < 10 and time.monotonic()-wall < 30, "fixed peer budget")

    def timeout(signum, frame):
        raise TimeoutError("fixed independent peer time budget")

    signal.signal(signal.SIGALRM, timeout)
    signal.signal(signal.SIGXCPU, timeout)
    signal.alarm(30)
    resource.setrlimit(resource.RLIMIT_CPU, (9, 10))
    try:
        plan = json.loads(read(p["producer_protocol"]))
        actual = json.loads(read(p["producer_result"]))
        require(actual["protocol_sha256"] == p["producer_protocol"]["sha256"] and
                actual["source"] == plan["source"], "original executed method")
        for key in ("source", "owner_source", "M_source", "M_protocol", "M_failure", "M_external_cost", "floor_proof", "b_solver"):
            read(plan[key])
        mplan = json.loads(read(plan["M_protocol"]))
        with zipfile.ZipFile(io.BytesIO(read(mplan["model_archive"]))) as archive:
            base_raw = archive.read("ORIGINAL_KEEP.MODEL.json")
        require(digest(base_raw) == mplan["model_sha256"] == p["anchor_sha256"], "original model bytes")
        net = json.loads(base_raw)["network"]
        base = [exact(v) for row in range(3) for v in net["w2"][row]+[net["b2"][row]]]
        require(len(base) == 147, "Q147 extent")
        radius = sum((q*q for q in base), F())/4
        system = json.loads(gzip.decompress(read(plan["constraints"])))
        require(decode(system["original_radius_squared"]) == radius and 0 < radius < 1,
                "original exact sphere")
        require(decode(system["margin"]) == F(1, 2**30) and decode(system["solver_guard"]) == F(1, 2**36),
                "original INNER margin and separate numerical guard")
        rows = [(tuple(map(decode, x["a"])), decode(x["inner"])) for x in system["rows"]]
        require(len(rows) == 3247 and len(system["memberships"]) == 3725, "complete original system")
        matrix = read(plan["A"])
        require(len(matrix) == 3247*147*8, "complete F64 matrix")
        members = [[] for _ in rows]
        for x in system["memberships"]:
            members[x["row"]].append(x)
        require(all(members), "all rows have original memberships")
        for i, (a, b) in enumerate(rows):
            if i % 64 == 0:
                guard()
            require(len(a) == 147 and tuple(map(exact, struct.unpack_from("<147d", matrix, i*1176))) == a,
                    "all independently checked coefficient words")
            work["exact_coefficients"] += 147
        checkpoints = actual["checkpoints"]
        require([x["stage"] for x in checkpoints] == ["HILDRETH_SWEEP_"+str(n) for n in (1,4,16,64,256)],
                "all five retained checkpoints")
        checked = []
        for item in checkpoints:
            guard()
            certificate = json.loads(read(item["certificate"]))
            lraw = read(item["lambda_file"])
            require(len(lraw) == 3247*8 and certificate["lambda_file"] == item["lambda_file"], "complete multiplier bytes")
            multipliers = tuple(x[0] for x in struct.iter_unpack("<d", lraw))
            require(all(math.isfinite(v) and v >= 0 for v in multipliers), "nonnegative multipliers")
            beta, g, support = F(), [F()]*147, []
            scopes, worlds = Counter(), Counter()
            for i, value in enumerate(multipliers):
                if i % 128 == 0:
                    guard()
                if value == 0:
                    continue
                lam = exact(value)
                a, b = rows[i]
                beta += lam*b
                for j, coefficient in enumerate(a):
                    if coefficient:
                        g[j] += lam*coefficient
                        work["exact_dual_products"] += 1
                support.append({"row":i, "lambda":encode(lam), "memberships":members[i]})
                kinds = {x["in_mandatory_region"] for x in members[i]}
                scopes["mixed" if len(kinds) == 2 else "M_only" if True in kinds else "outside_M_only"] += 1
                worlds.update(x["world"] for x in members[i])
            g2 = sum((v*v for v in g), F())
            require(decode(certificate["beta"]) == beta and list(map(decode, certificate["g"])) == g and
                    decode(certificate["g_squared"]) == g2 and decode(certificate["R0_squared"]) == radius,
                    "all exact certificate scalars")
            require(certificate["support"] == support and certificate["support_rows"] == len(support) and
                    certificate["support_row_scope_counts"] == dict(scopes) and
                    certificate["support_membership_world_counts"] == dict(worlds), "complete support provenance")
            excluded = beta > 0 and beta*beta > radius*g2
            empty = beta > 0 and g2 == 0
            require(certificate["strict_original_ball_exclusion"] == item["strict_original_ball_exclusion"] == excluded and
                    certificate["fixed_linear_INNER_empty_at_any_radius"] == item["linear_empty"] == empty,
                    "strict exact Cauchy and Farkas predicates")
            require(decode(certificate["raw_weak_dual"]) == beta-g2/2, "raw weak dual")
            if beta > 0 and g2:
                require(decode(certificate["ray_optimized_weak_dual"]) == beta*beta/(2*g2) and
                        decode(certificate["linear_required_norm_squared"]) == beta*beta/g2, "exact ray expressions")
            work["certificates"] += 1
            checked.append({"stage":item["stage"],"excluded":excluded,"linear_empty":empty,
                            "beta":encode(beta),"g_squared":encode(g2),"support_rows":len(support),
                            "support_scope_counts":dict(scopes),"required_norm_squared_ratio":
                            encode(beta*beta/(g2*radius)) if beta>0 and g2 else None})
        require([x["excluded"] for x in checked] == [False,False,False,False,True], "original actual exclusion sequence")
        guard()
        save(out/"RESULT.json", {"status":"PASS_INDEPENDENT_EXACT_CERTIFICATES", "source":p["source"],
             "protocol_sha256":digest(raw),"original_R0_squared":encode(radius),"checkpoints":checked,"work":work,
             "scope":"Only the frozen M134 chosen-witness INNER branch and original sphere. No infeasibility claim for every safe policy, other witnesses or root-only optimum.",
             "input_derivation":"Rechecks all stored exact coefficients, original F64 A, original complete model radius and all multiplier/scalar/support identities. Original graph-to-constraint semantics reuse the separately reviewed and pinned M construction; not a new graph/DP derivation."})
    except BaseException as exc:
        save(out/"FAILURE.json", {"type":type(exc).__name__,"message":str(exc),"work":work})
        raise
    finally:
        signal.alarm(0)
        save(out/"COMPLETE_COST.json", {"CPU_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-wall,
             "maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"work":work})


if __name__ == "__main__":
    main()
