"""Score the official held-out images independently and verify editor expectations."""

from collections import Counter, defaultdict
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path
import statistics
import sys

import numpy as np


def raw_json(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def close(a, b):
    return np.allclose(a, b, rtol=2e-9, atol=2e-10)


@lru_cache(maxsize=None)
def neighbors(editor, state):
    p, q = divmod(editor, 5)
    x, y = divmod(state, 5)
    h = (1, 3, 5, 7, 9)
    weights = Counter()
    for axis, axis_weight in ((0, h[p]), (1, 10 - h[p])):
        for step, step_weight in ((1, h[q]), (2, 10 - h[q])):
            choices = [
                j
                for j in range(25)
                if (axis == 0 and j % 5 == y and abs(j // 5 - x) == step)
                or (axis == 1 and j // 5 == x and abs(j % 5 - y) == step)
            ]
            for j in (min(choices), max(choices)):
                weights[j] += axis_weight * step_weight
    assert sum(weights.values()) == 200
    return tuple(weights.items())


def backward(editor, table, terminals, price):
    local = [t["adapt"] + t["feedback_mac"] for t in table]
    scores = [t["feedback_mse"] + price * w for t, w in zip(table, local)]
    # Protect against sharing the study's forward probability implementation.
    mse = [t["mse"] for t in terminals]
    error = [t["balanced_error"] for t in terminals]
    work = [0.0] * 25
    for depth in range(3):
        new_mse = []
        new_error = []
        new_work = []
        for current in range(25):
            mx = ex = wx = 0.0
            for candidate, weight in neighbors(editor, current):
                selected = candidate if scores[candidate] < scores[current] else current
                mx += weight * mse[selected]
                ex += weight * error[selected]
                wx += weight * (local[candidate] + work[selected])
            new_mse.append(mx / 200)
            new_error.append(ex / 200)
            new_work.append(wx / 200)
        mse, error, work = new_mse, new_error, new_work
    return [
        (m, e, w + iw, m + price * (w + iw))
        for m, e, w, iw in zip(mse, error, work, local)
    ]


def independent_metrics(pred, actual):
    scores = np.asarray(pred).reshape(-1)
    y = np.asarray(actual).reshape(-1)
    errors = [
        sum(bool(s >= 0) != (v == 1) for s, v in zip(scores, y) if v == label)
        for label in (-1, 1)
    ]
    sizes = [int(np.count_nonzero(y == label)) for label in (-1, 1)]
    mse = statistics.fmean(float(v - s) ** 2 for s, v in zip(scores, y))
    return dict(
        errors=errors,
        sizes=sizes,
        mse=mse,
        balanced_error=statistics.fmean(e / n for e, n in zip(errors, sizes)),
    )


def verify_metrics(pred, y, reported):
    new = independent_metrics(pred, y)
    assert new["errors"] == reported["errors"] and new["sizes"] == reported["sizes"]
    assert close(new["mse"], reported["mse"]) and close(
        new["balanced_error"], reported["balanced_error"]
    )


def avg(rows, keys):
    return {k: statistics.fmean(row[k] for row in rows) for k in keys}


def main(base):
    plan = json.loads((base / "PLAN.json").read_text())
    train = raw_json(base / "optical-train.json.gz")
    test = raw_json(base / "optical-test.json.gz")
    assert train["passed"] and test["passed"]
    held = (base / "optdigits.tes.u8").read_bytes()
    assert hash_bytes(held) == plan["dataset"]["test_packed_sha256"]
    test_array = np.frombuffer(held, dtype=np.uint8).reshape(-1, 65)
    cfile = base / "optical-checkpoint.json.gz"
    assert (
        hash_bytes(cfile.read_bytes())
        == train["measurement"]["checkpoint_sha256"]
        == test["measurement"]["checkpoint_sha256"]
    )
    cp = raw_json(cfile)
    assert cp["study"] == hash_bytes((base / "study.py").read_bytes()) and cp[
        "plan"
    ] == hash_bytes((base / "PLAN.json").read_bytes())
    rows = test["measurement"]["scores"]
    by_key = {(x["draw"], x["pair"], x["n"]): x["metrics"] for x in rows}
    assert len(by_key) == len(rows) == 80
    training = set(cp["training_pixel_hashes"])
    seen = set()
    keep = []
    for item in test_array:
        digest = hash_bytes(item[:64].tobytes())
        keep.append(digest not in seen and digest not in training)
        seen.add(digest)
    assert sum(keep) == test["measurement"]["unique_nonoverlap"]
    baselines = []
    editor_rows = []
    traces = 0
    number_curves = 0
    for g in cp["groups"]:
        i, j = g["draw"], g["pair"]
        a, b = plan["pairs"][j]
        use = np.flatnonzero((test_array[:, 64] == a) | (test_array[:, 64] == b))
        raw = test_array[use, :64].astype(np.float64) / 16
        labels = np.where(test_array[use, 64] == a, -1, 1)
        frame = g["perception"]
        proj = (raw - np.array(frame["mean"])).dot(np.array(frame["transform"]))
        x = np.concatenate((proj, np.ones((len(proj), 1))), axis=1)
        for case in g["cases"]:
            n = case["n"]
            table = case["table"]
            scores = by_key[i, j, n]
            ids = case["source_ids"]
            assert (
                len(set(ids["train"]) | set(ids["inner"]) | set(ids["feedback"]))
                == n + 32 + 64
            )
            assert case["feedback_winner"] == min(
                range(25),
                key=lambda k: (
                    table[k]["feedback_mse"]
                    + plan["lambda"] * (table[k]["adapt"] + table[k]["feedback_mac"]),
                    k,
                ),
            )

            def head_values(h):
                f, s, bias = map(np.asarray, h)
                return (x.dot(f).dot(s) + bias).reshape(-1)

            all_outputs = {k: head_values(v) for k, v in case["heads"].items()}
            fitted = {"native_" + k: head_values(v) for k, v in case["forced"].items()}
            ordinary = case["ordinary"]
            pc, rc = ordinary["pca_ridge"], ordinary["raw_ridge"]
            for ridge in (pc, rc):
                assert (
                    ridge["alpha"]
                    == plan["ridge_values"][
                        int(np.argmin(ridge["all_development_mse"]))
                    ]
                )
            fitted["pca_ridge"] = x.dot(np.asarray(pc["weights"]))
            rw = rc["weights"]
            fitted["raw_ridge"] = raw.dot(np.asarray(rw[:-1])) + rw[-1]
            negative, positive = map(np.asarray, ordinary["raw_centroid"])
            dn = np.einsum("ij,ij->i", raw - negative, raw - negative)
            dp = np.einsum("ij,ij->i", raw - positive, raw - positive)
            fitted["raw_centroid"] = (dn - dp) / np.maximum(dn + dp, 1e-14)
            fitted["feedback_selected_program"] = all_outputs[
                table[case["feedback_winner"]]["head"]
            ]
            for scope, mask in (
                ("all", np.ones(len(raw), dtype=bool)),
                ("deduplicated", np.asarray(keep)[use]),
            ):
                h = scores[scope]
                for name, values in all_outputs.items():
                    verify_metrics(values[mask], labels[mask], h["unique_heads"][name])
                for name, values in fitted.items():
                    verify_metrics(values[mask], labels[mask], h["baselines"][name])
                    mm = h["baselines"][name]
                    baselines.append(
                        dict(
                            scope=scope,
                            n=n,
                            draw=i,
                            pair=j,
                            role=name,
                            mse=mm["mse"],
                            balanced_error=mm["balanced_error"],
                        )
                    )
                terminal = [h["unique_heads"][t["head"]] for t in table]
                complete = [
                    backward(e, table, terminal, plan["lambda"]) for e in range(25)
                ]
                assert h["feedback_selected_entire_search_mac"] == sum(
                    t["adapt"] + t["feedback_mac"] for t in table
                )
                for ss, result in zip(case["starts"], h["starts"]):
                    st = ss["start"]
                    assert result["start"] == st
                    editors = result["editors"]
                    assert len(editors) == 25
                    for e, value in enumerate(editors):
                        assert close(value, complete[e][st])
                        number_curves += 1
                    expected_best = min(range(25), key=lambda k: (editors[k][3], k))
                    assert expected_best == result["heldout_oracle_editor"]
                    seed = editors[plan["seed_editor"]]
                    evolved = np.mean(
                        [editors[e] for e in plan["editor_codes"]], axis=0
                    )
                    for order, name, values in [
                        (0, "seed", seed),
                        (1, "all_G3", evolved),
                        (2, "no_edit", result["no_edit"]),
                        (3, "heldout_oracle", editors[expected_best]),
                    ]:
                        editor_rows.append(
                            dict(
                                scope=scope,
                                draw=i,
                                pair=j,
                                n=n,
                                start=st,
                                role=name,
                                mse=values[0],
                                balanced_error=values[1],
                                work=values[2],
                                J=values[3],
                            )
                        )
                    for base_trace, reported_trace in zip(
                        ss["physical"], result["physical"]
                    ):
                        policy = base_trace["editor"]
                        current = st
                        paid = 0
                        for index, (coord, kept) in enumerate(base_trace["trace"]):
                            if index:
                                axis, short, sign = ss["tapes"][index - 1]
                                p, q = divmod(policy, 5)
                                a1, b1 = divmod(current, 5)
                                ax = 0 if axis < 1 + 2 * p else 1
                                length = 1 if short < 1 + 2 * q else 2
                                candidates = [
                                    k
                                    for k in range(25)
                                    if (
                                        ax == 0
                                        and k % 5 == b1
                                        and abs(k // 5 - a1) == length
                                    )
                                    or (
                                        ax == 1
                                        and k // 5 == a1
                                        and abs(k % 5 - b1) == length
                                    )
                                ]
                                assert coord == (
                                    max(candidates) if sign else min(candidates)
                                )
                            else:
                                assert coord == st

                            def local_loss(k):
                                t = table[k]
                                return t["feedback_mse"] + plan["lambda"] * (
                                    t["adapt"] + t["feedback_mac"]
                                )

                            if local_loss(coord) < local_loss(current):
                                current = coord
                            assert current == kept
                            paid += table[coord]["adapt"] + table[coord]["feedback_mac"]
                        assert (
                            current == base_trace["end"] and paid == base_trace["paid"]
                        )
                        assert close(
                            reported_trace,
                            [
                                policy,
                                current,
                                terminal[current]["mse"],
                                terminal[current]["balanced_error"],
                                paid,
                            ],
                        )
                        if scope == "all":
                            traces += 1
    assert traces == 320 and number_curves == 8000

    def group(rows, dimensions, metrics):
        buckets = defaultdict(list)
        for row in rows:
            buckets[tuple(row[k] for k in dimensions)].append(row)
        return [
            dict(zip(dimensions, key), **avg(v, metrics), count=len(v))
            for key, v in sorted(buckets.items())
        ]

    base_metrics = ["mse", "balanced_error"]
    edit_metrics = [*base_metrics, "work", "J"]
    return dict(
        checkpoint_sha256=hash_bytes(cfile.read_bytes()),
        train_costs=train["counts"],
        test_costs=test["counts"],
        numeric_checks={
            "physically_replayed_trajectories": traces,
            "verified_backward_curves_across_both_filters": number_curves,
        },
        population={
            k: test["measurement"][k]
            for k in (
                "test_rows",
                "train_overlap",
                "repeated_test_pixel_rows",
                "unique_nonoverlap",
            )
        },
        resources={
            record["stage"]: {
                k: record[k]
                for k in ("cpu_ns", "wall_ns", "peak_rss_kib", "python", "numpy")
            }
            for record in (train, test)
        },
        baselines=group(baselines, ["scope", "n", "role"], base_metrics),
        baselines_by_pair=group(
            baselines, ["scope", "n", "pair", "role"], base_metrics
        ),
        editor_means=group(editor_rows, ["scope", "n", "start", "role"], edit_metrics),
        editor_by_pair=group(
            editor_rows, ["scope", "n", "start", "pair", "role"], edit_metrics
        ),
        editor_by_draw=group(
            editor_rows, ["scope", "n", "start", "draw", "role"], edit_metrics
        ),
    )


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    result = main(directory)
    (directory / "INDEPENDENT_RESULT.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "checked": result["numeric_checks"],
                "population": result["population"],
                "means": [r for r in result["baselines"] if r["scope"] == "all"],
                "editors": [r for r in result["editor_means"] if r["scope"] == "all"],
            }
        )
    )
