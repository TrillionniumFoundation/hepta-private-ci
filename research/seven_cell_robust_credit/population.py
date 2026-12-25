"""Projection into the existing Q24 population CLI and cold readback.

The seven affine rows expose measured quantities, not autonomous role owners.
No model files, raw observations, terminal labels or external effects.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

Q = 1 << 24


def check(ok, context):
    if not ok:
        raise ValueError(context)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def export(folder, destination):
    import numpy as np
    from labels import NAMES

    locks = json.loads(Path(__file__).with_name("locks.json").read_bytes())["labels"]
    actions = (folder/"actions.json").read_bytes()
    check(sha256(actions).hexdigest() == locks["actions_sha256"], "action lock")
    data = np.load(folder/"counts.npy", allow_pickle=False)
    ledger = json.loads(actions)
    check(sha256(data.tobytes()).hexdigest() == ledger["inputs"], "input lock")
    records = []
    for idx, (selected, proposals) in zip(np.ndindex(4, 32, 2), ledger["rows"], strict=True):
        a, b, c = data[idx]
        # Only B outcomes and the A summary are used for selection. No C outcomes.
        records.append([a.tolist(), b[:, :3].tolist(), c[:, 0].tolist(), selected[0],
                        proposals[-1], selected[NAMES.index("label")]])
    with destination.open("xb") as out:
        out.write(encode(records))


def signed_values(x):
    return [((x >> g) & 1)*Q for g in range(32)]


def state(row, use):
    a, _, _, parent, proposal, chosen = row
    return {
        "perc": [g*(Q//32) for g in range(32)],
        "mem": [n*(Q//4096) for n, *_ in a],
        "pred": [(16*(w-l)-n)*(Q//16384) for n, w, l, _, _ in a],
        "ctrl": signed_values(parent),
        "learn": signed_values(proposal),
        "verify": [int(use and chosen != parent)*Q]*32,
        "act": signed_values(chosen if use else parent),
    }


def population(context, columns):
    return dict(context=context, encoder_generation=1, input_width=32,
                heads=[dict(cell_id=role, action_width=1, weights_q24=columns[role]+[0]*64,
                            bias_q24=[0]*3, abstain_threshold_q24=Q)
                       for role in sorted(columns)])


def run_one(exe, root, i, row):
    _, b, hist, parent, proposal, chosen = row
    margin = sum((16*(w-l)-n)*(((proposal >> g) & 1)-((parent >> g) & 1))
                 for g, (n, w, l) in enumerate(b))
    update = margin > 0
    check(chosen == (proposal if update else parent), "B decision")
    path = root/f"{i}.jsonl"
    context = dict(principal_id="reference:cell-panel", scope_id=f"credit:task:{i}")
    calls = 0
    trace = sha256()

    def call(operation, **params):
        nonlocal calls
        msg = encode(dict(schema="hepta.native-population.command.v1",
                          command=dict(operation=operation, **params)))
        p = subprocess.run([exe, "--journal", path], input=msg, capture_output=True, timeout=30)
        calls += 1
        r = json.loads(p.stdout)
        check(p.returncode == 0 and r["ok"] and r["grants_authority"] is False
              and r["profile"] == "native-q24-affine-reference.v1", (operation, i, r.get("error")))
        trace.update(msg+b"\n"+p.stdout)
        return r["result"]

    def open_group(g, epoch, selection):
        request = f"{epoch}:group:{g}"
        pinned = call("open", request_id=request, context=context,
                      input_q24=[Q*int(k == g) for k in range(32)])
        check(pinned["versions"] == selection["versions"]
              and pinned["selection"] == selection["selection"], "mixed selection")
        return pinned

    def read(pinned, role):
        r = call("evaluate", request_id=pinned["request_id"], context=context, cell_id=role)
        out = r["output"]
        check(pinned == r["session"] and out["head_digest"] == pinned["versions"][role]
              and not out["abstain"] and out["cell_id"] == role, "pin")
        value, = out["action_logits_q24"]
        return value

    base = state(row, False)
    initial = call("install", operation_id="initial", expected_selection=None,
                   population=population(context, base))
    probe = next((j for j in range(32) if (chosen ^ parent) >> j & 1), hist.index(max(hist)))
    old = open_group(probe, "old", initial)
    new = state(row, True)
    current = initial
    if update:
        current = call("install", operation_id="adopt",
                       expected_selection=initial["selection"]["selection_digest"],
                       population=population(context, new))
        changed = {k for k in base if current["versions"][k] != initial["versions"][k]}
        check(changed == {"act", "verify"}, "wrong updated set")
    check(call("current") == current, "current")
    check(read(old, "act") == base["act"][probe], "old request")
    after = 0
    changed = 0
    groups = []
    # Include the selected probe even if that feature group is absent on C.
    for g, n in enumerate(hist):
        if not n and g != probe:
            continue
        session = open_group(g, "new", current)
        values = {role: read(session, role) for role in sorted(new)}
        check(values == {role: col[g] for role, col in new.items()}, "numeric projection")
        decision = values["learn"] if values["verify"] else values["ctrl"]
        check(values["act"] == decision and decision in (0, Q), "decision dependency")
        after += n*(decision//Q)
        changed += n*int(decision != base["act"][g])
        groups.append([g, decision//Q])
    check(call("current") == current and read(old, "act") == base["act"][probe], "cold old")
    return dict(task=i, adopted=update, rows=sum(hist), reads=after, changed=changed,
                groups=groups, calls=calls, trace=trace.hexdigest(),
                journal_bytes=path.stat().st_size, journal=sha256(path.read_bytes()).hexdigest())


def run(exe, inputs, out, pin):
    raw = inputs.read_bytes()
    check(sha256(raw).hexdigest() == pin, "projected input")
    rows = json.loads(raw)
    check(len(rows) == 256, "denominator")
    out.mkdir(mode=0o700)
    start = time.perf_counter()

    def job(i):
        result = run_one(exe.resolve(), out, i, rows[i])
        (out/f"{i}.result").write_bytes(encode(result))
        return result

    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for entry in pool.map(job, range(len(rows))):
            results.append(entry)
            if len(results) % 32 == 0:
                print("completed", len(results), flush=True)
    totals = {k: sum(r[k] for r in results)
              for k in ("adopted", "changed", "calls", "journal_bytes", "rows", "reads")}
    totals.update(tasks=len(rows), seconds=round(time.perf_counter()-start, 6),
                  input_sha256=pin, groups=sum(len(r["groups"]) for r in results),
                  executable_sha256=sha256(exe.read_bytes()).hexdigest(),
                  results_sha256=sha256(encode(results)).hexdigest())
    (out/"results.json").write_bytes(encode(results))
    (out/"summary.json").write_bytes(encode(totals))
    print(json.dumps(totals, sort_keys=True))


if __name__ == "__main__":
    if sys.argv[1] == "export":
        export(*map(Path, sys.argv[2:]))
    elif sys.argv[1] == "run":
        run(*map(Path, sys.argv[2:5]), sys.argv[5])
    else:
        raise SystemExit("expected export or run")
