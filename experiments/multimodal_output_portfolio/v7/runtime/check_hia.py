"""Cross-check a bounded harmonic Bellman step against HIA Core, x86-64 and Rust MP1."""
from collections import Counter
import ctypes
from fractions import Fraction as F
from hashlib import sha1, sha256
import json
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
S = 1 << 24
MAX = 8 * S
MODES = ("text", "audio", "image", "video")
ACTIONS = ("EMIT", *("REFINE_" + m for m in MODES))
BUDGET = (347648, 338944, 330240)
ADVANTAGE_SCALE = 1 << 16


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def inverse(row):
    depth, remaining, e, *children = row
    if depth not in range(3) or remaining != BUDGET[depth] or not 1 <= e <= MAX:
        return []
    if depth == 2:
        return [F(e, S)] if not any(children) else []
    if not all(1 <= x <= MAX for x in children):
        return []
    means = [F(a + b, 2*S) for a, b in zip(children[::2], children[1::2])]
    return [F(e, S)] + [w / (1 + w / 16) for w in means]


def scores(costs, centered):
    # Transform for action selection only. Round once, after exact subtraction.
    xs = [float(ADVANTAGE_SCALE * (costs[0] - w) if centered else -w) for w in costs]
    return xs + [0.0] * (5 - len(xs))


def build(tmp, backend, report):
    pins = json.loads((HERE / "hia_blobs.json").read_text())
    for name, git_blob in pins.items():
        check(not Path(name).is_absolute() and ".." not in Path(name).parts, name)
        raw = (backend / name).read_bytes()
        check(sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == git_blob, name)
        loc = tmp / name
        loc.parent.mkdir(exist_ok=True)
        loc.write_bytes(raw)
    sys.path.insert(0, str(tmp))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import execute_program
    from hepta.hia_program_native import build_program_machine

    src = (HERE / "choose.hia").read_bytes()
    program = assemble_program(src)
    lib = tmp / "choose.so"
    result = build_program_machine(program, lib, linker="ld")
    claims = result["claims"]
    check(result["exports"] == ["choose"] and claims["direct_machine_code"]
          and not claims["fallback_used"] and claims["standalone_core_reverified"], "HIA build")
    check(sha256(lib.read_bytes()).hexdigest() == result["artifact_sha256"], "machine hash")
    report["compiler"] = {k: result[k] for k in ("target", "machine_text_bytes", "core_sha256",
                                                "artifact_sha256", "implementation_sha256")}
    report["compiler"].update(blobs=len(pins), source_sha256=sha256(src).hexdigest())
    fn = ctypes.CDLL(str(lib)).choose
    fn.argtypes = [ctypes.c_int64] * 11
    fn.restype = ctypes.c_int64

    def decide(row, vm=False):
        check(len(row) == 11 and all(type(x) is int and -(1 << 63) <= x < (1 << 63) for x in row), "i64")
        costs = inverse(row)
        action = costs.index(min(costs)) if costs else -1
        check(fn(*row) == action, ("machine", row))
        report["counts"]["native"] += 1
        if vm:
            res = execute_program(program, "choose", row)
            check(res["status"] == "returned" and res["values"] == [action], ("VM", row))
            report["counts"]["vm"] += 1
        return action
    return decide


def stress(decide, counts):
    rng = random.Random(96360)
    for i in range(8192):
        d = rng.randrange(3)
        children = [rng.randint(1, MAX) for _ in range(8)] if d < 2 else [0]*8
        if i % 4 == 0 and d < 2:
            children = [rng.choice([1, MAX, S])] * 8
        row = [d, BUDGET[d], rng.randint(1, MAX), *children]
        if i % 2:
            j = rng.randrange(len(row))
            row[j] = rng.choice([-(1 << 63), -1, 0, MAX + 1, (1 << 63)-1])
        counts["rejected" if decide(row, i < 256) < 0 else "valid"] += 1


def tree(rng, decide, depth=0, fixture=()):
    # Nodes index a known transition model, never a sample's future random draw.
    e, child_specs = fixture or (rng.randint(S // 2, 2*S), [()] * 8)
    children = [tree(rng, decide, depth + 1, f) for f in child_specs] if depth < 2 else []
    row = [depth, BUDGET[depth], e] + ([round(n["w"]*S) for n in children] or [0]*8)
    action = decide(row, depth == 0)

    def backup(key):
        costs = [F(e, S)]
        for u, v in zip(children[::2], children[1::2]):
            mean = (u[key] + v[key])/2
            costs.append(mean / (1 + mean/16))
        return costs

    # Depth-one decisions are exact since the leaves are dyadic. Only the root
    # can require an interval check in this two-refinement profile.
    top = sorted(inverse(row))[:2]
    ambiguous = (depth == 0 and top[1] - top[0] <= F(1, S)
                 and any((child["w"]*S).denominator != 1 for child in children))
    exact = backup("exact")
    recovery = exact if ambiguous else None
    best = exact.index(min(exact))
    check(ambiguous or action == best, "interval routing")
    return dict(row=row, children=children, exact=exact[best], w=backup("w")[action],
                recovery=recovery, best=best)


def fixtures():
    # A stop/refine gap below the MP1 tolerance, then a genuine Q24 rank reversal.
    def level(e, leaf):
        return e, [(v, ()) for v in leaf]
    high = level(2*S, [3*S]*8)
    near = 9798524, [level(e, [3*S]*8) for e in (10169743, 10169744)] + [high]*6
    child = level(2*S, [S, S+1] + [3*S]*6)
    flip = 14913081, [child]*2 + [high]*6
    return near, flip


def replay(exe, trees, decide, centered, guarded=False):
    lines, expected = [], []
    actions = Counter()
    fallback = 0
    for sid, node in enumerate(trees, 1):
        rng = random.Random(710 + sid)
        def frame(cmd, *args):
            lines.append("\t".join(map(str, ["MP1", cmd, sid, *args])))
        latents = [sha256(f"{sid} {m}".encode()).hexdigest() for m in MODES]
        profile = sha256(f"harmonic|q24|1/16|{centered}|{guarded}".encode()).hexdigest()
        frame("INIT", 0, profile, 351232, 3584, 2, 6656, 69632, 53248, 200704, *([8704]*4),
              *latents, "ADAPTIVE", "-")
        while True:
            d, left = node["row"][:2]
            digest = sha256(b"hepta.modality-portfolio.latents.v1\0" + bytes.fromhex("".join(latents))).hexdigest()
            values = scores(inverse(node["row"]), centered)
            a = decide(node["row"])
            if guarded and node["recovery"] is not None:
                fallback += 1
                costs = node["recovery"]
                best = min(costs)
                unit = min((x - best for x in costs if x > best), default=1)
                values = [float((best - x) / unit) for x in costs]
                a = costs.index(best)
            if guarded:
                check(node["best"] == a, "optimality")
            entries = [(a, q, 8704 if i else 330240) for i, (a, q) in enumerate(zip(ACTIONS, values))]
            expected.append((len(lines), a, left))
            frame("CHOOSE", d, digest, *(x for entry in entries for x in entry))
            # Raw float projection is tested only on the designated close-call case.
            if not centered:
                check(len(trees) == 1 and a == 1, "counterexample inputs")
                a = 0
            actions[ACTIONS[a]] += 1
            if a == 0:
                fields = [(m, sha256(("fixture-" + x).encode()).hexdigest()) for m, x in zip(MODES, latents)]
                frame("EMITTED", d + 1, digest, *(x for entry in fields for x in entry))
                break
            node = node["children"][2*(a-1)+rng.randrange(2)]
            latents[a-1] = sha256(str(node["row"]).encode()).hexdigest()
            frame("REFINED", d + 1, ACTIONS[a], *latents)
    payload = ("\n".join(lines)+"\n").encode()
    output = subprocess.run([str(exe)], input=payload, check=True, capture_output=True, timeout=60).stdout
    rows = [line.split("\t") for line in output.decode().splitlines()]
    check(len(rows) == len(lines) and all(r[:2] == ["MP1", "OK"] for r in rows), "protocol")
    check(sum(r[11] == "sealed" for r in rows) == len(trees), "seal")
    differences = 0
    for n, a, left in expected:
        got = ACTIONS.index(rows[n][13])
        differences += got != a
        check(int(rows[n][5]) == left - (8704 if got else 330240), "budget")
    check(differences == int(not centered), "unexpected MP1 difference")
    return dict(decisions=len(expected), sealed=len(trees), action_counts=actions, differences=differences,
                fallback=fallback,
                input_sha256=sha256(payload).hexdigest(), output_sha256=sha256(output).hexdigest())


def main(backend, mp1):
    report = dict(counts=Counter())
    with TemporaryDirectory() as folder:
        decide = build(Path(folder), backend, report)
        stress(decide, report["counts"])
        rng = random.Random(9841)
        trees = [tree(rng, decide, fixture=f) for f in fixtures()]
        trees.extend(tree(rng, decide) for _ in range(254))
        gap = max(t["w"]-t["exact"] for t in trees)
        check(0 < gap <= F(1, S), "rounding bound")
        check(trees[1]["w"] > trees[1]["exact"], "missing sign reversal")
        vals = inverse(trees[0]["row"])
        report.update(max_inverse_regret=float(gap), witness_gap=str(vals[0] - vals[1]),
                      raw=replay(mp1, trees[:1], decide, False),
                      centered=replay(mp1, trees, decide, True),
                      guarded=replay(mp1, trees, decide, True, guarded=True))
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
