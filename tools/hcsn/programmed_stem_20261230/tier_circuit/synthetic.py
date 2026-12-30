"""Synthetic mechanism tests only. No natural-language inputs."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from circuit import (HERE, P, PROTOCOL, PARAMETERS, ARMS, WIN, LOSE, H, source,
                     reference, np, compact, forward, materialize, digest, require)


def cases():
    axes = 16*np.eye(7)
    records = [("neutral", np.zeros((3, 7))), ("unrelated", axes[[1, 2]])]
    for c in range(7):
        records.append(("isolated", axes[[c]]))
    for i, j in zip(WIN, LOSE):
        for gap in (0, 1, 4, 12):
            for a, b in ((i, j), (j, i)):
                x = np.zeros((gap+2, 7))
                x[0] = axes[a]
                x[-1] = axes[b]
                records.append(("different_"+str(gap), x))
        records.append(("same", (axes[i]+axes[j])[None]))
    # No lexicon row required. Exercise real values and mixed signs of the state.
    records.append(("continuous", np.random.default_rng(20261230).uniform(0., 16., (68, 7))))
    return records


def run(repo):
    records = cases()
    raw = [row for _, row in records]
    x, ids = reference.pack(raw)
    last = np.zeros(len(raw), dtype=int)
    k = 0
    for active in ids:
        last[active] = np.arange(k, k+len(active))
        k += len(active)
    stats, tensor, ideal = {}, {}, {}
    with TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)
        prog, store = source.sources(repo, folder)
        for arm in ARMS:
            path = folder/arm
            if arm == "reset_context":
                path = folder/"full"
            else:
                cfg, model = materialize(prog, store, "smoke", path, arm)
            y, trace = forward(store, cfg, path, x, ids, arm=="reset_context")
            if arm != "reset_context":
                upstream, diag = reference.forward(store, cfg, path, x, ids)
                require(upstream.tobytes()==y.tobytes() and diag["all_outputs"]==trace["all_heads"],
                        "upstream forward disagreement")
            low = compact(x, ids, cfg, arm)
            err = float(np.max(abs(y-low)))
            require(err<1.e-4, "synthetic numerical bound")
            stats[arm] = {"error_vs_compact": err, **trace, "payloads": stats["full"]["payloads"]
                          if arm=="reset_context" else model["payloads"]}
            tensor[arm] = y[last]
            ideal[arm] = low[last]
        # Check the permutation preserves the pre-assignment row geometry.
        base = prog.DirectProgram("smoke")
        from circuit import plan
        r = [plan(prog, base, a)[0]["blocks.1.drive.weight"].reshape(14, 64).astype(float)
             for a in ("full", "mismatch")]
        gram_error = float(np.max(abs(r[0]@r[0].T-r[1]@r[1].T)))
        require(gram_error < 1.e-5)
    effects = {}
    for tag in sorted(set(k for k, _ in records)):
        sel = np.array([kind==tag for kind, _ in records])
        changes = {}
        for arm in ARMS[1:]:
            v = abs(tensor["full"][sel]-tensor[arm][sel]).max(1)
            changes[arm] = {"min": float(v.min()), "max": float(v.max())}
        effects[tag] = {"n": int(sel.sum()), "changes": changes}
    for tag in ("isolated", "neutral", "unrelated"):
        require(effects[tag]["changes"]["write_off"]["max"] < 1.e-5, "off-support activation")
    for arm in ("write_off", "read_off", "reset_context"):
        require(effects["different_0"]["changes"][arm]["min"] > .001, "absent cross-word effect")
    require(effects["same"]["changes"]["reset_context"]["max"] < 1.e-5,
            "reset must retain same-event coupling")
    return {"program": digest(Path(__file__).read_bytes()), "compiler": digest((HERE/"circuit.py").read_bytes()),
            "protocol": PROTOCOL, "parameters": PARAMETERS, "sequences": len(raw), "words": len(x),
            "arms": stats, "final_token": effects, "mismatch_stored_gram_max_error": gram_error}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    text = json.dumps(run(args.repo), allow_nan=False, indent=2, sort_keys=True)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(text)
    else:
        require((HERE/"SYNTHETIC.json").read_text()==text, "saved replay")
    print("Verified matrix reachability, clock reset, mismatch and projected controls.")
