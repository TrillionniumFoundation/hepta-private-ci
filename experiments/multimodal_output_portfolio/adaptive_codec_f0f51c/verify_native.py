"""Reopen signed-off development checkpoints and compare every decision to Rust."""

import argparse
import hashlib
import json
import math
import subprocess
import time
from pathlib import Path

import neural_media_codecs as codec
import numpy as np
import torch
from memory_inputs import Bank

from policy import Portfolio
from qvi_torch import flat

LAYOUT = (
    "body.p",
    "body.adapter",
    "stem.weight",
    "stem.bias",
    "observe.weight",
    "observe.bias",
    "actor.weight",
    "actor.bias",
)


def wire(model, embedding, feedback):
    arrays = model.state_dict()
    return b"".join(
        t.detach().cpu().numpy().astype("<f8", copy=False).tobytes()
        for t in [*(arrays[k] for k in LAYOUT), embedding, feedback]
    )


@torch.no_grad()
def compare(executable, model, embedding, feedback):
    payload = wire(model, embedding, feedback)
    t0 = time.perf_counter()
    proc = subprocess.run(
        [str(executable)], input=payload, capture_output=True, check=True, timeout=5
    )
    wall = time.perf_counter() - t0
    if proc.stderr or len(proc.stdout) != 5 * 406 * 8:
        raise ValueError("native framing mismatch")
    got = np.frombuffer(proc.stdout, dtype="<f8").reshape(5, 406)
    if not np.isfinite(got).all():
        raise ArithmeticError("nonfinite native replay")
    r, state, d = model.begin(embedding.unsqueeze(0))
    physical = [flat(state)]
    logits = [r]
    for a in range(4):
        act = torch.eye(4, dtype=d.dtype)[a : a + 1]
        held = torch.tanh(
            d + model.observe(torch.cat((feedback[a : a + 1], act), dim=1))
        )
        physical.append(flat(model.body.advance(state, held, 4)))
        logits.append(model.resume(state, d, torch.tensor([a]), feedback[a : a + 1]))
    logits = torch.cat(logits).numpy()
    wanted = torch.cat(physical).numpy()
    valid = np.isfinite(logits)
    if int(valid.sum()) != 21:
        raise ValueError("expected exactly four masked choices")
    if not np.array_equal(logits.argmax(1), got[:, 405]):
        raise AssertionError("action mismatch")
    if not (
        np.allclose(got[:, :400], wanted, rtol=0.0, atol=2e-11)
        and np.allclose(got[:, 400:405][valid], logits[valid], rtol=0.0, atol=2e-11)
    ):
        raise AssertionError("native state or legal-logit mismatch")
    order = np.sort(logits, axis=1)
    return (
        float(np.abs(got[:, :400] - wanted).max()),
        float(np.abs(got[:, 400:405][valid] - logits[valid]).max()),
        float((order[:, -1] - order[:, -2]).min()),
        wall,
        got[:, 405].astype(int).tolist(),
    )


def negatives(executable, model, x, fb):
    valid = wire(model, x, fb)
    cases = [
        valid[:-1],
        valid + b"x",
        np.float64(math.nan).tobytes() + valid[8:],
        wire(model, x * 0, fb),
        wire(model, x, fb * 0),
    ]
    for data in cases:
        proc = subprocess.run(
            [str(executable)], input=data, capture_output=True, check=False, timeout=5
        )
        if proc.returncode == 0 or proc.stdout:
            raise AssertionError("invalid payload accepted")
    return len(cases)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bank", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("executable", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    exe = args.executable.resolve(strict=True)
    bank = Bank(args.bank)
    torch.set_num_threads(1)
    seal = json.loads((args.archive / "seal.json").read_bytes())
    source = (args.archive / "result.json").read_bytes()
    if (
        hashlib.sha256(source).hexdigest()
        != "8b1999586168c316acb10fd72b3aa5bcb7d147924a663e09194a899a56b8dba4"
    ):
        raise ValueError("unrecognized result")
    perf = []
    text_stop = 0
    for eta in (0, 4):
        for seed in (17, 71, 131):
            tag = f"qvi_eta{eta}_s{seed}"
            path = args.archive / (tag + ".pt")
            if hashlib.sha256(path.read_bytes()).hexdigest() != seal["hashes"][tag]:
                raise ValueError("model bytes changed")
            model = Portfolio("qvi", seed)
            model.load_state_dict(torch.load(path, weights_only=True), strict=True)
            model.eval()
            for split in ("train", "eval"):
                folder = args.archive / split
                for i, o in enumerate(bank.observations(split)):
                    candidate = [
                        (folder / f"sample{o.index}_{a}.bin").read_bytes()
                        for a in range(4)
                    ]
                    event = torch.tensor(
                        [
                            codec.feedback(a, codec.decode(a, b))
                            for a, b in enumerate(candidate)
                        ],
                        dtype=torch.float64,
                    )
                    x = o.embedding.double()
                    if not perf:
                        n_reject = negatives(exe, model, x, event)
                    a, b, margin, wall, decisions = compare(exe, model, x, event)
                    perf.append((a, b, margin, wall))
                    first = decisions[0]
                    second = 4 if first == 4 else decisions[first + 1]
                    text_stop += int(first == 0 and second == 4)
                    for k, m in enumerate(o.memories):
                        wanted = candidate[k] if k in (first, second) else m.raw
                        raw = (folder / f"{tag}_{i}_{k}.bin").read_bytes()
                        if raw != wanted:
                            raise AssertionError("different greedy output")
    bank.postcheck()
    if any(row["kind"] == "reward-target" for row in bank.reads):
        raise AssertionError("targets accessed")
    arr = np.array(perf)
    n = len(arr)
    result = {
        "native_binary_sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
        "torch": str(torch.__version__),
        "checkpoints": 6,
        "cases": n,
        "state_coordinates": n * 5 * 400,
        "legal_logits": n * 21,
        "decisions_equal": n * 5,
        "four_output_bytes_equal": n * 4,
        "invalid_cases_rejected": n_reject,
        "max_abs_state": float(arr[:, 0].max()),
        "max_abs_logit": float(arr[:, 1].max()),
        "minimum_legal_margin": float(arr[:, 2].min()),
        "native_process_s": float(arr[:, 3].sum()),
        "first_text_then_stop": text_stop,
        "target_reads": 0,
    }
    with args.result.open("x") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")
    print(hashlib.sha256(args.result.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
