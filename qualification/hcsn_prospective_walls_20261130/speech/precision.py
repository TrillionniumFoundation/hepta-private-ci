"""Evaluate precision of the observed terminal boundary of three trained speech encoders."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np
import torch
from stream import EXPECTED, trajectory
from study import design, make_model, read_inputs, sha


TYPES = (torch.float64, torch.float32, torch.float16, torch.bfloat16)
DIGEST = {71: "9ea2e4376a8cc936b9b6ea8162bfa213433fb859aafad4d244693a0afbe88661",
          137: "7dc814c43903685203f0b106193fc90f4d1c68afe0c41d58560d3c792d5106b2",
          263: "87cc99645fd3f46f84b9eaff9c8d80a785e790bedc78213d1f3cbf371ce02f35"}


def projected_errors(model, x, terminal, inverses):
    states = [c.initial_state(len(x)) for c in model.cells]
    alive = torch.ones(len(x), dtype=torch.bool)
    worst = torch.zeros(len(x), dtype=torch.float64)
    first_failure = torch.full((len(x),), -1)
    for t, wire in enumerate(terminal.unbind(1)):
        recovered = []
        for i in reversed(range(len(model.cells))):
            cell, old = model.cells[i], states[i]
            signal = torch.expm1(wire) / cell.log_wall_gain
            good = torch.isfinite(signal).all(1) & (signal.abs() < 1).all(1)
            first_failure[alive & ~good] = t
            alive &= good
            # Failed rows get a placeholder solely to keep the batch rectangular.
            # Their error is excluded from complete-trajectory summaries.
            signal = torch.where(alive[:,None], signal, 0.)
            projection = (torch.atanh(signal) - cell.recurrent(old.log_boundary)
                          - cell.flow_feedback * old.refractory - cell.input_projection.bias)
            wire = projection @ inverses[i]
            recovered.append(wire)
        for i, cell in enumerate(model.cells):
            states[i] = cell.step(recovered[-1-i], states[i])
        true_projection = x[:,t] @ model.cells[0].input_projection.weight.T
        worst = torch.maximum(worst, (projection - true_projection).abs().amax(1))
    return first_failure, worst[alive]


@torch.no_grad()
def run(seed, corpus, y, parent, archive):
    assert sha(parent.read_bytes()) == EXPECTED[seed][0]
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == DIGEST[seed]
    with zipfile.ZipFile(archive) as z:
        head = np.load(io.BytesIO(z.read("stream-result/trained_boundary_all.npz")))
        scorefile = np.load(io.BytesIO(z.read("stream-result/trained_boundary_all_held.npz")))
        assert np.array_equal(scorefile["label"], y.numpy())
        historical = torch.from_numpy(scorefile["logits"])
        norm = tuple(torch.from_numpy(head[k]) for k in ("mean","scale"))
        w = torch.from_numpy(head["weight"])
    model = make_model("original", seed).eval()
    model.load_state_dict(torch.load(parent, weights_only=True))
    # First repeat the archived F32 forward with the original batch size.
    full32 = torch.cat([trajectory(model,b)[0][:,:,:6] for b in corpus.split(48)]).double()
    scored32 = design(full32.flatten(1),norm) @ w
    archived_drift = (scored32 - historical).abs().max().item()
    assert archived_drift < 1e-10
    model.double()
    inverse = [torch.linalg.pinv(c.input_projection.weight.T) for c in model.cells]
    marks = torch.cat([trajectory(model,b.double())[0][:,:,:6] for b in corpus.split(48)])
    ref = design(marks.flatten(1),norm) @ w
    summary = {}
    for dtype in TYPES:
        observed = marks.to(dtype).double()
        scored = design(observed.flatten(1),norm) @ w
        f, e = [], []
        for x,mark in zip(corpus.split(48),observed.split(48)):
            bad_t, err = projected_errors(model, x.double(), mark, inverse)
            f.append(bad_t)
            e.append(err)
        failures, errors = torch.cat(f), torch.cat(e)
        assert (failures == -1).sum().item() == len(errors)
        summary[str(dtype)] = {
            "n":len(y), "point_inverse_complete":len(errors),
            "fail_by_frame":[(failures==j).sum().item() for j in range(marks.shape[1])],
            "worst_abs_projection_error_on_complete_utterances": {
                name: (errors.quantile(q).item() if len(errors) else None)
                for name,q in (("median",.5),("p95",.95),("max",1.))},
            "correct":(scored.argmax(1)==y).sum().item(),
            "changed_prediction_vs_f64":(scored.argmax(1)!=ref.argmax(1)).sum().item(),
            "max_logit_change_vs_f64":(scored-ref).abs().max().item(),
        }
    return {"archived_logit_replay_max_error":archived_drift,
            "f64_vs_historical_f32_prediction_changes":(ref.argmax(1)!=historical.argmax(1)).sum().item(),
            "wire_shapes":list(marks.shape),"precision":summary}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    args=p.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    _,_,held,y,src=read_inputs(args.work/"corpus")
    assert src["archive_sha256"]=="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d"
    results = {seed:run(seed,held,y,args.work/f"parent{seed}.pt",args.work/f"stream{seed}.zip") for seed in DIGEST}
    encoded = json.dumps(results,sort_keys=True,indent=2)
    (args.work/"precision.json").write_text(encoded+"\n")
    print(encoded)


if __name__=="__main__":
    main()
