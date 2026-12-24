"""Source-only, validation-selected AdamW learning rate/epoch baselines for the external test."""

from hashlib import sha256
from time import process_time as cpu
import numpy as np
import torch
import roll_fast_bits as fast
import roll_weak as wk
import roll_bits as rb
import roll_switch as sw
import roll_fisher as field
from roll_decision import save
from write_bipolar import features

LRS = (0.001, 0.003, 0.01)
EPOCHS = (4, 8, 12, 20)


def tune(path, index, views, t):
    seed = rb.SEEDS[index]
    train = wk.labels(t[:168], seed)
    check = wk.codes(*wk.labels(t[168:192], seed + 5000))
    inputs = [v[:192] for v in views]
    start = cpu()
    pair = features(inputs) if path == "bipolar" else inputs
    (u, v), sd = field.prepare(*pair)
    a, b = fast.Clock(u[:168], v[:168]), fast.Clock(u[168:], v[168:])
    made = cpu() - start
    rows = []
    winner = None
    for i, lr in enumerate(LRS):
        tic = cpu()
        history = list(fast.adam(a, *train, seed, b, check, lr=lr, epochs=max(EPOCHS)))
        if lr == 0.01:
            loss = sw.read(f"roll_fast_bits_{index}")["data"][path]["rows"]["adam_compact"]["loss"]
            assert (
                np.max(abs(np.asarray(loss) - np.asarray([s for _, _, s in history[:12]]))) < 1e-9
            )
        for j in EPOCHS:
            k, w, loss = history[j - 1]
            assert k == j - 1
            temp = int(np.argmin(loss))
            if winner is None or loss[temp] < winner[0]:
                winner = loss[temp], i, j, temp, w * field.MULT[temp]
        rows.append(dict(lr=lr, cpu=cpu() - tic, loss=[s for _, _, s in history]))
    loss, i, j, k, w = winner
    mat = w.reshape(36, 32) / np.outer(*sd)
    elapsed = cpu() - start
    np.save(f"roll_cache/tune_{path}_{index}.npy", mat, allow_pickle=False)
    ext = [a[192:] for a in views]
    if path == "bipolar":
        ext = features(ext)
    info = field.totals(field.reapply(ext, mat), t[192:])
    print(path, seed, LRS[i], j, k, loss, np.mean(info["fair"]) / 6, elapsed, flush=True)
    return dict(
        seed=seed,
        history=rows,
        val=loss,
        selection=[i, j, k],
        cpu=elapsed,
        prepare=made,
        digest=sha256(mat.tobytes()).hexdigest(),
        **info,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    a, t, _, _ = rb.material()
    save("tune", {p: [tune(p, i, a, t) for i in range(5)] for p in wk.PATHS})
