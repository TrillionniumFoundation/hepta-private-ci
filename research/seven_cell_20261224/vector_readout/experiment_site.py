"""Already-exposed SITE replay: original causal information, native affine heads."""
import argparse
import csv
from datetime import datetime
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path
import sys
import urllib.request
import zipfile

import experiment_tetouan as common
import numpy as np
from adapter import Q, Readout

URL = "https://archive.ics.uci.edu/static/public/864/room+occupancy+estimation.zip"
ARCHIVE = "a0db79ee96ea297c22458ac77a28fba20d41246e75d24b2655ca3ab624cc08fd"
CSV = "c090ee5c94b61762bfec9d22767864490b51030f98cca030f02822468db25d9c"
EVIDENCE = {"site_bound.json": "71a82fbcbb11d1fa8ad64cc539b67e27c7bd3948ecbfe1bb17ef36fe22c29d4b",
            "site_score.json": "0b979edb45c602024dbce366e21f1d6f8b51d9c0e288167bdb18846ba1676c72",
            "site_training.json": "7db9a62cbfa5fd4884d6bd9aec2751a3c7b523f7e2f73dc612da8e2a572510af"}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def source(archive):
    check(common.digest(archive) == ARCHIVE, "archive fingerprint")
    with zipfile.ZipFile(archive) as z:
        raw = z.read("Occupancy_Estimation.csv")
    check(hashlib.sha256(raw).hexdigest() == CSV, "CSV fingerprint")
    rows = list(csv.DictReader(io.StringIO(raw.decode())))
    check(len(rows) == 10129, "source row count")
    return rows


def sequence(rows, start):
    result, history = [], None
    for r in rows[start:start + 16]:
        co = F(r["S5_CO2"])
        values = [(F(r[f"S{i}_Temp"]) - 24) / 8 for i in range(1, 5)]
        values += [(co - 700) / 700, (co - history) / 100 if history is not None else F(0)]
        result.append([2 * round(min(F(1), max(-F(1), x)) * 174762) for x in values])
        history = co
    return np.array(result, dtype=np.int64)


def representations(rows, starts):
    seq = np.array([sequence(rows, i) for i in starts], dtype=np.int64)
    x = seq.astype(float) / 349524
    mean, trend, last = x.mean(1), (x[:, -1] - x[:, 0]) / 2, x[:, -1]
    return {"mean": mean, "mean_trend": np.concatenate((mean, trend), axis=1),
            "last_mean_trend": np.concatenate((last, mean, trend), axis=1)}, seq


def labels(rows, starts):
    return np.array([int(int(rows[i + 16]["Room_Occupancy_Count"]) > 0) for i in starts], dtype=float)[:, None]


def bound_replay(directory, actual):
    docs = {}
    for name, sha in EVIDENCE.items():
        path = directory / name
        check(common.digest(path) == sha, "evidence fingerprint: " + name)
        docs[name] = json.loads(path.read_text())
    doc, score, training = (docs[n] for n in ("site_bound.json", "site_score.json", "site_training.json"))
    check(doc["trial"] == EVIDENCE["site_score.json"] and doc["scale"] == 10 ** 12, "trial identity")
    check(score["reader"]["labels"] == hashlib.sha256(encoded(actual)).hexdigest(), "old C label ordering")
    d = doc["statistics"]; h, b, n, y = (d[k] for k in ("gram", "xy", "n", "positives"))
    check(n == len(actual) == 211 and y == sum(v for _, v in actual), "old C counts")
    check(h == list(map(list, zip(*h))) and h[24][24] == n * Q * Q and b[24] == y * Q, "moments")
    check(0 <= d["shift_upper_ticks"] <= n * d["max_shift_upper_ticks"], "mass shift")
    check(doc["points"]["training_selection"]["theta"] == training["selected"]["models"][1]["theta"], "old head")
    box = [(-Q, Q)] * 24 + [(Q // 4, 3 * Q // 4)]
    for point in doc["points"].values():
        theta = point["theta"]
        check(len(theta) == 25 and all(type(v) is int and lo <= v <= hi for v, (lo, hi) in zip(theta, box)), "box")
        hz = [sum(row[j] * theta[j] for j in range(25)) for row in h]
        loss = sum(theta[j] * (hz[j] - 2 * Q * Q * b[j]) for j in range(25)) + y * Q ** 4
        gradient = [2 * (hz[j] - Q * Q * b[j]) for j in range(25)]
        gap = sum(g * (w - (lo if g >= 0 else hi)) for w, g, (lo, hi) in zip(theta, gradient, box))
        tangent = F(loss - gap, n * Q ** 4)
        fixed = tangent - 2 * F(67, 4 * Q)
        bound = fixed - 2 * F(d["shift_upper_ticks"], n * 10 ** 12)
        replay = dict(theta=theta, loss_numerator=loss, gap_numerator=gap, denominator=n * Q ** 4,
                      lower_surrogate=float(tangent), fixed_query_key=float(fixed), any_query_key=float(bound), exact=str(bound))
        check(loss >= 0 and gap >= 0 and point == replay, "integer/rational bound replay")
    return dict(points=doc["points"], sources=EVIDENCE, moments_rows_sha256=d["rows"],
                scope="published moment/witness arithmetic, not fresh moment generation or a future test",
                old_reader_predictions_replayed=False, old_reader_scores_omitted=True)


def metric(p, y):
    return dict(brier=float(np.mean((p - y) ** 2)), accuracy=float(np.mean((p >= .5) == y)))


def run(args):
    check(common.digest(Path(__file__).with_name("PROTOCOL.md")) == args.protocol_sha256, "protocol hash")
    out = Path(args.output); out.mkdir(parents=True, exist_ok=False)
    archive = Path(args.archive)
    if not archive.exists():
        archive.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(URL, timeout=60) as response:
            archive.write_bytes(response.read())
    rows = source(archive)
    starts = {"fit": [17 * u for u in list(range(128)) + list(range(192, 320))],
              "selection": [17 * u for u in list(range(128, 192)) + list(range(320, 384))],
              "C_development": list(range(6528, 10129 - 16, 17))}
    data = {k: representations(rows, v) for k, v in starts.items()}
    y = {k: labels(rows, v) for k, v in starts.items()}
    actual = [[i + 1, int(v)] for i, v in zip(starts["C_development"], y["C_development"][:, 0])]
    prior_bound = bound_replay(Path(args.evidence_dir), actual)
    reader = Readout(args.native); result, predictions, quantized = {}, {}, {}
    for model in ("mean", "mean_trend", "last_mean_trend"):
        weights = common.ridge(data["fit"][0][model], y["fit"])
        common.save(out / (model + "_fit.json"), dict(weights=weights.tolist(), lambda_ridge=1))
        wq = common.quantize_weights(weights); checks, scores = {}, {}
        quantized[model] = wq
        for part, (representations_, _) in data.items():
            x = representations_[model]; xq = np.rint(x * Q).astype(np.int64)
            q = common.native(reader, wq, xq)
            check(np.array_equal(q, common.integer_reference(wq, xq)), "native/integer parity")
            floating = x @ weights[:, :-1].T + weights[:, -1]
            clipped = np.clip(floating, 0, 1); error = float(np.max(np.abs(q / Q - clipped)))
            d = x.shape[1]; bound = (9 * d + 2) / (2 * Q) + d / (4 * Q * Q)
            check(error <= bound + 1e-12, "quantization bound")
            checks[part] = dict(integer_exact=True, max_float_error=error, bound=bound)
            scores[part] = dict(native=metric(q / Q, y[part]), float_clipped=metric(clipped, y[part]),
                                float_unclipped=metric(floating, y[part]))
            predictions[model + "_" + part] = q
        result[model] = dict(weights=weights.tolist(), weights_q24=wq.tolist(), metrics=scores, numerical=checks)
    selected = min(result, key=lambda m: result[m]["metrics"]["selection"]["native"]["brier"])
    reference = {k: {"half": metric(np.full(v.shape, .5), v),
                     "fit_frequency": metric(np.full(v.shape, float(y["fit"].mean())), v)} for k, v in y.items()}
    stamps = [datetime.strptime(r["Date"] + " " + r["Time"], "%Y/%m/%d %H:%M:%S") for r in rows]
    gaps = {k: sum(any((stamps[t + 1] - stamps[t]).total_seconds() != 30 for t in range(i, i + 16))
                   for i in v) for k, v in starts.items()}
    np.savez_compressed(out / "predictions.npz", **predictions)
    report = dict(status="completed", scope="SITE exposed development replay; no independent generalization or RSI claim",
                  protocol_sha256=args.protocol_sha256, freeze_commit=args.freeze_commit, archive_sha256=ARCHIVE, csv_sha256=CSV,
                  source="https://archive.ics.uci.edu/dataset/864/room+occupancy+estimation", license="CC BY 4.0",
                  models=result, references=reference, selected_by_development_selection=selected, old_bound=prior_bound,
                  counts={k: len(v) for k, v in starts.items()}, positives={k: int(v.sum()) for k, v in y.items()},
                  windows_with_non30_second_step=gaps, retain_original_windows=True,
                  input_grid_sha256={k: hashlib.sha256(encoded(v[1].tolist())).hexdigest() for k, v in data.items()},
                  benchmark=common.benchmark(reader, quantized[selected], np.rint(data["selection"][0][selected] * Q).astype(np.int64)),
                  code_sha256=common.digest(__file__), helper_sha256=common.digest(common.__file__),
                  adapter_sha256=common.digest(Path(__file__).with_name("adapter.py")), native_sha256=reader.image_sha256,
                  predictions_sha256=common.digest(out / "predictions.npz"), total_native_calls=reader.calls,
                  python=sys.version, numpy=np.__version__)
    common.save(out / "result.json", report)
    print(json.dumps({"result": str(out / "result.json"), "models": {k: v["metrics"]["C_development"] for k, v in result.items()},
                      "bound": prior_bound["points"]["posthoc_tangent"]["any_query_key"]}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for flag in ("native", "archive", "output", "evidence-dir", "protocol-sha256", "freeze-commit"):
        parser.add_argument("--" + flag, required=True)
    run(parser.parse_args())
