"""Construct a frame PCA code from the two observed ready coordinates."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as ns

import torch

from speech_edit import merged, edit, ready, invert, geometry
from speech_readout import mse
from speech_replay import replay, require, write, stream, identity

PLAN = "e9406a9394d159348fd92e0f624f1ac400729374"
ORIGINAL = "6b2c3c7df20201014c5d178d4f6eb1cc33254c0e442b2f270f0ec1f6591e53f6"
BASE = "e6a55013bca848cc16490b4f044794204a2e8d0154c49e4e6c9b33ebe0058a9d"
HERE = Path(__file__).resolve().parent


def new(base, types, seed):
    torch.manual_seed(seed)
    return base.make_model("hcsn_state", types).eval()


@torch.no_grad()
def trial(root, src, subset, proof, weights, out):
    base, types, data, _, _, receipt = replay(root, src, subset, proof, weights)
    q, p = HERE/"speech_replay.json", HERE/"speech_trial.json"
    require(identity(q) == BASE and receipt == json.loads(q.read_bytes()), "replay")
    require(identity(p) == ORIGINAL, "paired")
    earlier = json.loads(p.read_bytes())
    for k in ("speech_replay.py", "speech_readout.py"):
        require(identity(HERE/k) == earlier["sources"][k], k)
    validation, test = data["validation"], data["test"]
    rows = []
    for old, seed in zip(earlier["rows"][:4], (2963, 2971, 2973, 2975), strict=True):
        ids, order = stream(seed)
        require((seed, order, "init") == (old["seed"], old["order"], old["mode"]), "order")
        pick, grid = None, []
        for steps in (50, 100):
            d, fold = merged(data["train"], ids[:steps*16])
            model = new(base, types, seed)
            changes = edit(model, d)
            observed, clock = ready(model, validation[0])
            code, recover = invert(observed)
            score = mse(d.decode(code), validation)[0]
            grid.append(dict(steps=steps, validation=score, state_ns=clock, solve=recover,
                             change=changes, merge=fold))
            if pick is None or score < pick[0]:
                pick = score, steps, model, d
        _, step, model, d = pick
        states, clock = ready(model, test[0])
        code, recovery = invert(states)
        t = ns()
        edited = d.decode(code)
        decode = ns()-t
        past, diagnostic = invert(states, True)
        raw, before_clock = ready(new(base, types, seed), test[0])
        before, untreated = invert(raw)
        # Freeze the state-only path before evaluating raw access or oracle errors.
        score, sse = mse(edited, test)
        direct_start = ns()
        direct = d.decode(d.encode(test[0]).float())
        direct_ns = ns()-direct_start
        baseline, direct_sse = mse(direct, test)
        intervention = {k: mse(d.decode(c), test)[0] for k, c in dict(
            past=past, swapped=code.roll(1, dims=0), zero=torch.zeros_like(code), untreated=before).items()}
        require(torch.equal(d.decode(code.roll(1, dims=0)), edited.roll(1, dims=0)), "swap")
        geom = geometry(*test[:2], d, code)
        diff = sse-direct_sse
        deletion = (diff.sum()-diff)/(test[1].sum()-test[1])
        eligible = (all(row["merge"]["projection_diff"] <= 1e-9 for row in grid)
                    and abs(score-baseline) <= 1e-7
                    and score < min(intervention["swapped"], intervention["zero"], intervention["untreated"],
                                    old["test"]["pair"]))
        rows.append(dict(seed=seed, order=order, grid=grid, chosen=step, passed=eligible,
                         test=score, direct=baseline, pair=old["test"]["pair"], controls=intervention,
                         max_abs_deletion=float(deletion.abs().max()), geometry=geom,
                         test_state_ns=clock, decode_ns=decode, direct_ns=direct_ns, untreated_state_ns=before_clock,
                         recovery=recovery, swapped_past=diagnostic, untreated=untreated))
        print(seed, step, score, baseline, eligible, flush=True)
    names = ("speech_edit.py", "speech_edit_trial.py", "speech_replay.py", "speech_readout.py")
    write(out, dict(plan=PLAN, previous=ORIGINAL, base=BASE, torch=torch.__version__,
                    rows=rows, samples=int(test[1].sum()), passed=all(v["passed"] for v in rows),
                    sources={k: identity(HERE/k) for k in names}, settlement=False, real_user=False))


if __name__ == "__main__":
    trial(*(Path(a).resolve() for a in sys.argv[1:]))
