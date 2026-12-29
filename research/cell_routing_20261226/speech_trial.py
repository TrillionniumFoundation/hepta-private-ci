"""Test shared readouts of fixed HCSN states on short natural speech."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as ns

import torch

from speech_replay import replay, require, stream, write, identity, PLAN
from speech_readout import METHODS, extract, mse, select

BASE = "e6a55013bca848cc16490b4f044794204a2e8d0154c49e4e6c9b33ebe0058a9d"
SEEDS = (2963, 2971, 2973, 2975)
HERE = Path(__file__).resolve().parent


def scores(best, z, split):
    all_scores, per_record, costs = {}, {}, {}
    for k in METHODS:
        _, _, _, arm = best[k]
        x, l, _ = split
        start = ns()
        code = arm.encode(x, l, z)
        middle = ns()
        y = arm.dictionary.decode(code)
        end = ns()
        require(code.numel() == 128*len(x) and code.element_size() == 4, "code size")
        costs[k] = [middle-start, end-middle]
        outputs = {k: y, k+"_swap": arm.dictionary.decode(code.roll(1, dims=0)),
                   k+"_zero": arm.dictionary.decode(torch.zeros_like(code))}
        require(torch.equal(outputs[k+"_swap"], y.roll(1, dims=0)), "donor identity")
        if k == "pair":
            outputs["pair_past_swap"] = arm.dictionary.decode(arm.encode(x, l, z, donor=True))
        for name, pred in outputs.items():
            all_scores[name], per_record[name] = mse(pred, split)
    return all_scores, per_record, costs


def compare(err, lengths):
    result = {}
    denom = int(lengths.sum())
    for name, ref in err.items():
        if name == "pair":
            continue
        delta = ref-err["pair"]
        loot = (delta.sum()-delta)/(denom-lengths)
        result[name] = [int((delta > 0).sum()), int((delta == 0).sum()), float(loot.min()), float(loot.max())]
    return result


def states(model, x):
    start = ns()
    z = extract(model, x)
    return z, ns()-start


@torch.no_grad()
def trial(root, src, subset, proof, weights, baseline, out):
    require(identity(baseline) == BASE, "replication")
    base, types, data, refs, trained, receipt = replay(root, src, subset, proof, weights)
    require(receipt == json.loads(baseline.read_bytes()), "controls")
    x, l, _ = data["test"]
    controls, errors = {}, {}
    for k, y in refs.items():
        controls[k], errors[k] = mse(y, data["test"])
    records = []
    for seed, mode in [*( (s, "init") for s in SEEDS ), (2963, "trained")]:
        ids, batches = stream(seed)
        torch.manual_seed(seed)
        model = base.make_model("hcsn_state", types).eval() if mode == "init" else trained
        z, clock = states(model, data["train"][0])
        zv, val_clock = states(model, data["validation"][0])
        best, trace, stats, costs = select(data["train"], data["validation"], z, zv, ids)
        selected = {k: [step, lam, value] for k, (value, step, lam, _) in best.items()}
        test, test_clock = states(model, x)
        require(torch.equal(test[torch.arange(len(x)), (l-1)//64], base.predictions(model, x, l)[1]),
                "terminal state")
        m, e, timing = scores(best, test, data["test"])
        sums = dict(errors, **e)
        name = f"speech_sse_{seed}_{mode}.json"
        path = out.parent/name
        write(path, dict(seed=seed, mode=mode, lengths=l.tolist(), errors={k: v.tolist() for k, v in sums.items()}))
        records.append(dict(mode=mode, seed=seed, order=batches, selected=selected, grid=trace, budget=stats,
                            fit_validation_ns=costs, state_ns=[clock, val_clock, test_clock],
                            test_encode_decode_ns=timing, test=m, compare=compare(sums, l),
                            table=dict(file=name, sha256=identity(path))))
        print(name, identity(path), m["pair"], selected["pair"], flush=True)
    primary = [r["test"]["pair"] < min(controls["mean"], controls["silence"], r["test"]["pair_swap"])
               for r in records[1:4]]
    original = records[0]["test"]["pair"] < controls["hcsn_state"]
    summary = dict(plan=PLAN, base=BASE, controls=controls, rows=records, primary=primary, original=original,
                   passed=all(primary) and original, words=128, samples=int(l.sum()), real_user=False, settlement=False,
                   sources={k: identity(HERE/k) for k in ("speech_trial.py", "speech_readout.py", "speech_replay.py")})
    write(out, summary)


if __name__ == "__main__":
    trial(*(Path(a).resolve() for a in sys.argv[1:]))
