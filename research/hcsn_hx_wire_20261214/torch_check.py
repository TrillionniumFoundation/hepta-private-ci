"""Independent PyTorch autograd and one-pass training check for a CUDA worker.

Requires only the public sklearn Digits and the two local mathematical modules.
"""
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import torch
from sklearn.datasets import load_digits

import flow


def tensor_map(p, device, dtype):
    return {k: torch.tensor(v, dtype=dtype, device=device, requires_grad=True)
            for k, v in p.items()}


def model(p, seq, coef):
    # Table coefficient layout [interval, degree descending, C or P].
    x = seq.new_full((len(seq), p["b"].numel()), .32)
    a = torch.zeros_like(x)
    m = torch.zeros_like(x)
    wire = []
    for frame in (seq@p["win"]+p["b"]).unbind(1):
        z = x.clamp_min(0.)
        ix = (1024*z).long()
        dx = (z - ix/1024.).unsqueeze(-1)
        c3, c2, c1, c0 = coef[ix].unbind(-2)
        call, panic = (((c3*dx+c2)*dx+c1)*dx+c0).unbind(-1)
        regen = .65*(panic-flow.P0)
        u = .45*torch.tanh(frame + m@p["w"])
        x = x + .38*(-(x-.32)-.8*(call-flow.C0)-regen+a+u)
        a = a+.152*(regen-a)
        m = .35*m+2.6*(x-.32)
        wire.append(m)
    f = torch.cat([torch.stack(wire).mean(0), m], dim=1)
    return f@p["out"]+p["bias"]


def main():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.set_num_threads(1)
    torch.manual_seed(13)
    torch.set_float32_matmul_precision("highest")
    d = load_digits()
    x = (d.images-d.images[:1078].mean((0, 1)))/(d.images[:1078].std((0, 1))+1e-6)
    y = torch.tensor(d.target, device=device, dtype=torch.long)
    coeff = np.stack([flow._CALL.c.T, flow._PANIC.c.T], axis=2)
    ref = flow.init("hx", 8, 16, 10, np.random.default_rng(13))
    dy = np.random.default_rng(14).normal(size=(48, 10))/48
    l, _, grad, stats = flow.run("hx", ref, x[:48], dy, input_grad=True)
    out = dict(torch=str(torch.__version__), numpy=np.__version__, device=device,
               hardware=torch.cuda.get_device_name(0) if device == "cuda" else "cpu")
    for dtype in [torch.float64, torch.float32]:
        p = tensor_map(ref, device, dtype)
        c = torch.tensor(coeff, device=device, dtype=dtype)
        inp = torch.tensor(x[:48], dtype=dtype, device=device, requires_grad=True)
        z = model(p, inp, c)
        z.backward(torch.tensor(dy, dtype=dtype, device=device))
        errors = {k: float(np.abs(v.grad.cpu().numpy()-grad[k]).max()) for k, v in p.items()}
        errors.update(input=float(np.abs(inp.grad.cpu().numpy()-stats["dX"]).max()),
                      logits=float(np.abs(z.detach().cpu().numpy()-l).max()))
        out[str(dtype)] = errors
        if max(errors.values()) > (1e-9 if dtype == torch.float64 else 2e-5):
            raise ValueError(errors)
    seq = torch.tensor(x, device=device, dtype=torch.float32)
    p = tensor_map(ref, device, torch.float32)
    opt = torch.optim.Adam(list(p.values()), lr=.005)
    rng = np.random.default_rng(1013)
    best, history = float("inf"), []
    if device == "cuda":
        torch.cuda.synchronize()
    start = perf_counter()
    for epoch in range(30):
        order = rng.permutation(1078)
        for i in range(0, len(order), 48):
            ix = torch.tensor(order[i:i+48], device=device)
            opt.zero_grad(set_to_none=True)
            loss = torch.nn.functional.cross_entropy(model(p, seq[ix], c), y[ix])
            loss.backward()
            opt.step()
        with torch.no_grad():
            dv = model(p, seq[1078:1437], c)
            val = float(torch.nn.functional.cross_entropy(dv, y[1078:1437]).item())
            history.append(val)
            if val < best:
                best, chosen = val, epoch+1
                chosen_p = {k: v.detach().clone() for k, v in p.items()}
    with torch.no_grad():
        test = model(chosen_p, seq[1437:], c)
        hits = int((test.argmax(1)==y[1437:]).sum().item())
    out.update(chosen=chosen, validation=history, test_hits=hits, n=360,
               training_and_eval_s=perf_counter()-start)
    return out


if __name__ == "__main__":
    result = main()
    Path("result.json").write_text(json.dumps(result, allow_nan=False))
    print(json.dumps(result))
