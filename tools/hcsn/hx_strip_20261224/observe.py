"""Can the boundary-only receiver identify a threshold crossing?"""

from fractions import Fraction
import hashlib
import json
import math

import numpy as np
from scipy.optimize import brentq
import torch

from datasets import load
from model import CALL, PANIC, SCALE, ZETA, Encoder, Fields, flow
from strip import Strip
from write import direct


def profile():
    ctrl = Strip().table()

    # Rational comparison of binary64 ordinates with the two decimal gains.
    def score(row):
        return (24 * Fraction(float(row[0])) + 55 * Fraction(float(row[1]))) / 100

    total = math.ceil(0.72 * len(ctrl))
    differences = []
    for seg in ctrl[:total]:
        t = list(map(score, seg))
        differences.extend(v - w for v, w in zip(t[1:], t))
    if not (
        differences[0] == 0
        and max(differences[1:]) < 0
        and score(ctrl[0, 0]) - score(ctrl[total - 1, -1]) < Fraction(1, 2)
        and np.array_equal(ctrl[1:, 0], ctrl[:-1, -1])
    ):
        raise ArithmeticError("wire may be ambiguous in accessible range")

    def gap(x):
        k = int(x * len(ctrl))
        u = x * len(ctrl) - k
        w = np.array([(1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u**2 * (1 - u), u**3])
        return PANIC - w @ ctrl[k] @ [CALL, PANIC]

    slope = 3 * len(ctrl)
    return dict(
        segments=total,
        strict_differences=len(differences) - 1,
        max_nonzero_derivative_control=float(slope * max(differences[1:])),
        curvature=float(6 * len(ctrl) ** 2 * differences[1]),
        gap_at_rest=float(gap(0.24)),
        control_sha256=hashlib.sha256(ctrl.astype("<f8").tobytes()).hexdigest(),
        signed_radius={
            str(k): float(brentq(lambda x: gap(x) - 1.5 * 2.0 ** (-k), 0.0, 0.72))
            for k in [8, 12, 16, 20, 24]
        },
        linear_radius={
            str(k): float(brentq(lambda x: gap(x) - 0.25 / (2**k - 1), 0.0, 0.72))
            for k in [8, 12, 16, 20, 24]
        },
        power_radius={
            str(k): float(brentq(lambda x: gap(x) - 0.5 * (0.5 / (2**k - 1)) ** 1.5, 0.0, 0.72))
            for k in [8, 12, 16, 20, 24]
        },
    )


def innovation(wire):
    previous = torch.nn.functional.pad(wire[:, :-1], (0, 0, 1, 0))
    return (wire - (1 - ZETA) * previous) / ZETA


def encode(ell, peak, scale, mode):
    """Use exactly k bits per sample. Decoder needs only the codes and fixed constants."""
    if mode == "signed":
        symbols = (ell * scale).round()
        if symbols.min() < -scale / 2 or symbols.max() >= scale / 2:
            raise ArithmeticError("signed range")
        wire = symbols / scale
        contact = peak - innovation(wire) <= 0.75 / scale + 1e-14
        return wire, contact
    deficit = peak - innovation(ell)
    if deficit.min() < -1e-14 or deficit.max() > 0.5:
        raise ArithmeticError("power range")
    exponent = 1.5 if mode == "power" else 1.0
    code = ((2 * deficit.clamp_min(0)) ** (1 / exponent) * (scale - 1)).round()
    recovered = peak - 0.5 * (code / (scale - 1)) ** exponent
    previous = torch.zeros_like(code[:, 0])
    states = []
    for value in recovered.unbind(1):
        previous = (1 - ZETA) * previous + ZETA * value
        states.append(previous)
    wire = torch.stack(states, 1)
    if (wire - ell).abs().max() > 0.25 * exponent / (scale - 1) + 1e-14:
        raise ArithmeticError("wire error accumulation")
    return wire, code == 0


@torch.no_grad()
def experiment():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    bounds = profile()
    rows = []
    for task in ["pen", "digits", "speech"]:
        x, y, e, labels, _ = load(task)
        for seed in [11, 37, 83, 127, 211]:
            torch.manual_seed(seed)
            net = Encoder(x.shape[-1]).float()
            direct(net, x, y, True)
            digest = hashlib.sha256(net(e).argmax(1).numpy().astype("u1").tobytes()).hexdigest()
            # Rebuild the fields at FP64 precision instead of upcasting FP32 controls.
            net.double()
            net.fields = Fields()
            sent, _, margin = flow(net.fields, net.blocks[0](e.double()))

            def classify(message):
                return net.head(net.layer(net.blocks[1](message / SCALE)).flatten(1)).argmax(1)

            ell = SCALE * sent
            original = classify(ell)
            stopped = margin <= 0
            entries = stopped.clone()
            entries[:, 1:] &= ~stopped[:, :-1]
            checks = {}
            for mode in ["signed", "linear", "power"]:
                radii = bounds[mode + "_radius"]
                for k, radius in radii.items():
                    scale = 2 ** int(k)
                    wire, contact = encode(ell, bounds["gap_at_rest"], scale, mode)
                    new = classify(wire)
                    false_contact = ~stopped & contact
                    if (stopped & ~contact).any() or (
                        false_contact & (margin > radius + 1e-9)
                    ).any():
                        raise ArithmeticError("outside quantization bound")
                    observed_entries = contact.clone()
                    observed_entries[:, 1:] &= ~contact[:, :-1]
                    checks[mode + k] = dict(
                        max_error=float((wire - ell).abs().max()),
                        changed=int((new != original).sum()),
                        correct=int((new == labels).sum()),
                        false_contact=int(false_contact.sum()),
                        false_event=int((observed_entries & ~entries).sum()),
                        missed_event=int((~observed_entries & entries).sum()),
                    )
            rows.append(
                dict(
                    task=task,
                    seed=seed,
                    fp32_replay=digest,
                    fp64_correct=int((original == labels).sum()),
                    eval=len(labels),
                    points=margin.numel(),
                    stopped=int(stopped.sum()),
                    events=int(entries.sum()),
                    checks=checks,
                )
            )
    return dict(profile=bounds, rows=rows)


if __name__ == "__main__":
    print(json.dumps(experiment(), indent=2, allow_nan=False))
