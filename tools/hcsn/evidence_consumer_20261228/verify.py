"""Independent review of retained outputs. No model, consumer or controller imports."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import numpy as np


ROLES = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")
Q = 2**24


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def verify(folder, outputs, series):
    record = json.loads((outputs / "consumer.json").read_bytes())
    require(sha256((folder/"capture.npz").read_bytes()).hexdigest() ==
            record["capture"]["capture_sha256"], "capture identity")
    with np.load(folder/"capture.npz", allow_pickle=False) as saved:
        z = {k: saved[k] for k in saved.files}
    h = z["hidden"][4:].reshape(168, -1)
    x = z["x"][4:].reshape(168, -1)
    future = z["truth"][4:].reshape(96, -1)
    require(np.array_equal(z["x"][:8, 1:, :4], 2*z["truth"][:, :-1]-1), "causal target alignment")
    table = record["synthetic_calibration"]["rows"]
    calibration = z["PRED"][:4].astype(float)
    bin_id = np.digitize(calibration, [.25, .5, .75])
    for i, row in enumerate(table):
        residual = (calibration-z["truth"][:4])[bin_id == i]
        require(len(residual) == row["n"], "calibration n")
        if len(residual):
            require(abs(np.linalg.norm(residual) / len(residual)**.5 - row["rmse"]) < 1e-12,
                    "calibration error")
    max_error, max_memory_error = 0., 0.
    gen_info, scores, choices = [], [], []
    for gen in range(1, 4):
        with np.load(outputs / f"g{gen}.npz", allow_pickle=False) as row:
            actual = row["scores"]
            memory = row["memory"]
            action = row["choices"]
            preferred = row["preferred"]
            require(len(set(row["controls"].tolist())) == 9, "missing controls")
        require(actual.shape == (168, 7, 4), "incomplete readout")
        scores.append(actual)
        choices.append(action)
        for j, role in enumerate(ROLES):
            changed = gen == 2 and role in ("ACT", "CTRL")
            w = z["edit_" + role if changed else role + "_w"]
            b = z[role + "_b"]
            ref = (np.einsum("id,jd->ij", h, w, dtype=np.float64) + b if changed else
                   z[role][4:].reshape(168, 4))
            max_error = max(max_error, float(abs(ref - actual[:, j] / Q).max()))
            # An independent integer sum in Python, including the original Q24 bias.
            weights = np.rint(w.astype(float) * Q).astype(np.int64).tolist()
            bias = np.rint(b.astype(float) * Q).astype(np.int64).tolist()
            for i, features in enumerate(np.rint(h.astype(float) * Q).astype(np.int64).tolist()):
                for k, wk in enumerate(weights):
                    dot = sum(a*b for a, b in zip(wk, features)) + bias[k] * Q
                    result = abs(dot) // Q * (-1 if dot < 0 else 1)
                    require(int(actual[i,j,k]) == result, "mismatch with independent integer sum")
        memory_ref = np.zeros((7, 24, 2, 4))
        history = actual[:, 2].reshape(7, 24, 4) / Q
        for i in range(7):
            times = np.arange(24)
            if i >= 4:
                stamps = series[i-4]["timestamps"][:24]
                times = np.array([datetime.fromisoformat(s).timestamp() for s in stamps])
                require(np.array_equal(z["x"][i+4,:, (i-4)%4],
                                       2*np.array(list(series[i-4]["y"][:24]), int)-1), "real inputs")
            # Sum exact held-input integrals over all past intervals independently.
            for t in range(1, 24):
                for j, tau in enumerate((1.,60.)):
                    coefficients = np.diff(np.exp((times[:t+1]-times[t])/tau))
                    memory_ref[i,t,j] = coefficients @ history[i,:t]
        max_memory_error = max(max_memory_error,
                               float(abs(memory_ref.reshape(168, 2, 4) - memory).max()))
        legal = x[:, 12:16].astype(bool)
        ref = np.where(legal, actual[:, 5], -np.inf)
        k = np.argmax(np.c_[np.zeros(168), ref], axis=1)
        require(np.array_equal(k, preferred), "candidate ranking")
        use = k.copy()
        use[96:] = -1
        for i in range(96):
            if use[i]:
                p = actual[i,2,use[i]-1] / Q
                b = int(np.digitize(p, [.25, .5, .75]))
                rmse = table[b]["rmse"]
                if rmse is None or round(rmse*Q) > Q // 2:
                    use[i] = -1
        require(np.array_equal(use, action), "advisory selection")
        reward = future - x[:96,8:12] * z["prices"]
        def mean_gain(seq):
            return float(np.mean(np.sum(reward * (seq[:96, None] == np.arange(1,5)), axis=1)))
        gen_info.append(dict(generation=gen, proposals=int(sum(use[:96] > 0)),
                             holds=int(sum(use[:96] == 0)), deferred=int(sum(use[:96] == -1)),
                             real_abstentions=int(sum(use[96:] == -1)), reward=mean_gain(use),
                             before_rmse_filter=mean_gain(k), actions=use[:96].tolist(),
                             integral_digest=sha256(actual.astype("<i8").tobytes()).hexdigest(),
                             memory_digest=sha256(memory.astype("<f8").tobytes()).hexdigest()))
    require(max_error < 2e-5 and max_memory_error < 1e-12, "numerical error")
    require(np.array_equal(choices[0], choices[2]) and np.array_equal(scores[0], scores[2]),
            "full rollback")
    require(np.array_equal(scores[0][:, [0,1,2,4,6]], scores[1][:, [0,1,2,4,6]]), "protected rows")
    return dict(consumer=record, independent_integer_outputs=168*7*4*3,
                max_abs_error=max_error, max_memory_error=max_memory_error, generations=gen_info,
                changed_synthetic=int(np.count_nonzero(choices[0][:96] != choices[1][:96])),
                identical_after_rollback=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("capture", "outputs", "panel", "out"):
        cli.add_argument(arg, type=Path)
    cli.add_argument("sizes", nargs="+")
    args = cli.parse_args()
    samples = json.loads(args.panel.read_bytes())["series"]
    args.out.mkdir(parents=True, exist_ok=False)
    for size in args.sizes:
        result = verify(args.capture / size, args.outputs / size, samples)
        (args.out / (size+".json")).write_text(json.dumps(result, allow_nan=False)+"\n")
        print(size, result["changed_synthetic"], result["max_abs_error"], result["max_memory_error"],
              [{k:v for k,v in g.items() if k in ("reward","deferred","proposals","holds")}
               for g in result["generations"]], flush=True)
