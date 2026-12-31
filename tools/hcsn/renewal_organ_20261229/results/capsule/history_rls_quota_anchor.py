"""Stress a local KL guard, then test immutable baseline and reversible transitions."""
import argparse, hashlib, json, math, os, runpy
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
ROOT = Path(__file__).resolve().parent
Q = 1 << 24


def check(x):
    if not x:
        raise ValueError("verification")


def read(name, digest):
    p = ROOT / name
    check(p.is_file() and not p.is_symlink())
    body = p.read_bytes()
    check(hashlib.sha256(body).hexdigest() == digest)
    return body


def kl(p, q):
    return math.fsum(a*math.log(a/b)/Q for a,b in zip(p,q))


def run(tool):
    dep = "history_rls_q23_hia.py"
    read(dep, "778814c3a50fce59f624359788429553a2c3a61235b6c6a3cae66172c4a34f26")
    commit = runpy.run_path(str(ROOT / dep))["deps"](tool)
    src = read("history_rls_quota_secant.hepta", "da701ae3a8b3d1a598ce1ba652e870382646149632e57702a8c9af0f9d220216")
    batches = json.loads(read("history_rls_quota_q24_secant_dev.json", "51be32792a9d3efec3ab2ce153579c558e41ae8c30a1a34042c6c9b9d18a79ed"))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import execute_program, _Machine
    program = assemble_program(src.decode())
    machine, calls, official = None, 0, 0

    def gate(stage, p, q):
        nonlocal machine, calls, official
        args = [stage] + list(p) + list(q)
        if machine is None or machine.steps > 990000:
            machine = _Machine(program, 1000000, 4096, None, 256)
        result = list(machine.invoke(machine.functions["certify"], tuple(args)))
        calls += 1
        if calls <= 3 or calls % 29 == 0:
            check(list(execute_program(program, "certify", args)["result"]) == result)
            official += 1
        status, price = result[:2]
        check(status in (0,1) and result[2:] == list(q if status else p))
        if status:
            check(price * 200 <= Q and kl(p,q) <= price/Q + 1e-14)
        return status, price

    def anchored(parent, proposals):
        cur, history, report, last = parent, [], [], -1
        for stage, target in proposals:
            check(last <= stage < 6)
            last = stage
            a, base = gate(stage, parent, target)
            f, forward = gate(stage, cur, target)
            b, reverse = gate(stage, target, cur)
            ok = a and f and b
            report.append([stage, int(ok), base, forward, reverse])
            if ok:
                history.append((stage,cur))
                cur = target
            check(gate(stage, parent, cur)[0])
        final = kl(parent,cur)
        peak = len(history)
        while history:
            stage, previous = history.pop()
            check(gate(stage, cur, previous)[0])
            check(gate(stage, parent, previous)[0])
            cur = previous
        check(cur == parent)
        return dict(accepted=peak, anchored_KL=final, trace=report, restored=True)

    p = ((Q-70)//2, (Q-70)//2) + (1,)*70
    path = []
    prev = p
    local, forward_kl, first = [], [], None
    for i in range(1,21):
        q = (p[0] - 300000*i, p[1] + 300000*i) + p[2:]
        check(gate(0, prev, q)[0])
        check(gate(0, q, prev)[0])
        local.append(kl(prev,q))
        forward_kl.append(kl(p,q))
        if first is None and not gate(0,p,q)[0]:
            first = i
        path.append((0,q))
        prev = q
    check(first == 3 and max(local) < .005 and forward_kl[-1] > .35)
    stress = anchored(p, path)
    check(stress["accepted"] == 2)
    tests = []
    for r in batches:
        check(r["part"] == "dev")
        pools = [z["pool"] for z in r["stages"]]
        check([z["stage"] for z in pools] == list(range(6)))
        base = tuple(pools[0]["parent"])
        check(all(tuple(z["parent"]) == base for z in pools))
        steps = [(z["stage"], tuple(z["proposal"])) for z in pools]
        trace = anchored(base, steps)
        tests.append(dict(seed=r["seed"], **trace))
    return dict(compiler=commit, HIA_calls=calls, public_api_checks=official,
                stress=dict(rolling_accepted=20, peak_local_KL=max(local),
                            final_from_root_KL=forward_kl[-1], first_root_reject=first,
                            anchored=stress), dev_aggregate=tests)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tool", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = run(args.tool)
    if args.check:
        check(report == json.loads(Path(__file__).with_suffix(".json").read_bytes()))
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
