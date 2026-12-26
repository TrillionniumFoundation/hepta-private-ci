"""Independent waveform units, paired prompts and full lossless media roundtrips."""

import json

import assessment as ae
import numpy as np
import recursive_value as rv
import torch
from media import bands
from nine_data import T
from policy_tree import PATHS

from assess_ieo import bits, versions
from build_inputs import WORDS, fit, inputs, labels
from process import Process
from quantize_ieo import FILES, PHASE, evaluate, render
from verify_training import fixture


def check():
    torch.set_num_threads(1)
    raw = fixture()
    const = fit(raw)
    x = inputs(raw, const)
    y = labels(raw)
    law = rv.history(raw, rv.thresholds(raw))
    z = np.arange(64)
    model = Process("H", 71)
    for rep in ("A", "B"):
        q, pred = evaluate(raw, model, const, rep, chunk=11)
        plans = ae.fit(law, q)
        summaries = bits(law, q, pred, y, plans)
        parts = ae.by_actor(law, q, ae.plan_for(plans, "flex"))
        n = len(np.unique(law.actor))
        trial = ae.nonlinear(parts, np.full((1, n), 1 / n))
        assert abs(trial[0] - summaries["flex"]["J"]) < 1e-14
        assert np.array_equal(law.b // 2, z // 32)
        assert np.array_equal(q[:, :, 0], pred == y[:, None])
    paths = []
    worst = 0
    with torch.no_grad():
        for rows, nodes, *values in model(torch.tensor(x, dtype=T)):
            for h in np.unique(nodes):
                j = int(np.flatnonzero(nodes == h)[0])
                for state in ("A", "B"):
                    anchor = (
                        None
                        if state == "B"
                        else raw["frames"][
                            [rows[j] % len(raw["actor"])], 15 if 2 in PATHS[h] else 11
                        ]
                    )
                    pred = render(
                        [v[j : j + 1] for v in values], const.template, anchor
                    )
                    payload = FILES.encode(pred)
                    assert payload[0] == WORDS[int(pred.script[0])]
                    decoded = FILES.decode(payload)
                    for field in ("audio", "video", "script", "image"):
                        np.testing.assert_array_equal(
                            getattr(pred, field), getattr(decoded, field)
                        )
                    paths.append((int(h), state))
                    _, q = bands(decoded.audio)
                    worst = max(worst, float(np.max(np.abs(q - values[1][j].numpy()))))
    assert len(set(paths)) == len(paths) == 10
    freq = float(np.max(np.abs(np.abs(PHASE) - 1)))
    if freq > 1e-14 or worst > 0.05:
        raise ArithmeticError("phase convention")
    return {
        "files": len(paths) * 4,
        "max_spectral_gap": worst,
        "unit_deviation": freq,
        "code": versions(),
    }


if __name__ == "__main__":
    print(json.dumps(check(), allow_nan=False, sort_keys=True))
