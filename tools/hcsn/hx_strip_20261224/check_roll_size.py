"""Compare small nonlinear classifiers and paired two-kernel routes."""

import numpy as np
from check_roll_spatial import read, correct

DEGREES = {"linear": (1, 1), "square": (2, 1), "static": (1, 2), "full": (2, 2)}


def audit():
    labels = {}
    subjects = {}
    windows = {}
    validations = {}
    budget = {}
    accuracies = {}
    for k in range(11):
        record = read(f"roll_size_{k}")
        ref = read("roll_subjects") if k == 10 else read(f"roll_cross_{k}")["meta"]
        previous = read(f"roll_route_{k}")["runs"]
        assert record["fold"] == k
        parts = record["runs"]
        assert set(parts) == {"roll", "raw", "tanh", "ssm", "noqueue", "linearized", "lif"}
        assert parts["roll"]["kernel"] == previous["roll"]["dual"]
        y = np.array(list(ref["truth"]))
        g = np.asarray(ref["person"])
        for arm, options in parts.items():
            if arm in previous:
                assert options["linear"]["guesses"] == previous[arm]["static_raw"]["guesses"]
            assert set(options) == {"kernel", *DEGREES, *(n + "_local" for n in DEGREES)}
            for key, r in options.items():
                name = arm + "_" + key
                base = 0 if arm == "raw" else 384
                width = 48 if arm == "raw" else 128
                count = r["choices"]
                assert len(count) == 6
                if key != "kernel":
                    d, e = DEGREES[key.removesuffix("_local")]
                    expected = width + 1 + 2 * (width * d + 1) + 2 * (48 * e + 1)
                    assert r["coefficients"] == expected
                    if key.endswith("_local"):
                        assert list(np.argmax(r["local"], 0)) == r["indices"]
                    else:
                        assert r["indices"] == [int(np.argmax(count))] * 3
                        assert r["validation"] == max(count)
                    budget[name] = base + expected
                else:
                    assert r["validation"] == max(count) and r["log_mass"] < 1e-5
                    budget[name] = base + width + 1 + (width + 48) * 1026 + 2 * 1025 * 6
                v = correct(r, y)
                labels.setdefault(name, []).append(r["guesses"])
                subjects.setdefault(name, []).append(
                    [float(v[g == i].mean()) for i in np.unique(g)]
                )
                windows.setdefault(name, []).append([r["right"], len(v)])
                validations.setdefault(name, []).append(r["validation"])
    ref = np.array(subjects["roll_square"][:-1])
    print(
        "arm, parameter count, rotating participants/windows, official participants/windows, official validation, wins/ties vs roll_square"
    )
    for key in subjects:
        p = subjects[key]
        counts = np.array(windows[key])
        d = np.array(p[:-1]) - ref
        a = [np.mean(p[:10]), counts[:10, 0].sum() / 10299, np.mean(p[10]), counts[10, 0] / 2947]
        accuracies[key] = a
        print(
            key,
            budget[key],
            *np.round(100 * np.array(a), 4),
            validations[key][-1],
            int((d > 0).sum()),
            int((d == 0).sum()),
        )
    bp = np.array([read(f"roll_cross_{k}")["rows"]["bp_roll"]["guesses"] for k in range(10)])
    for name in ("roll_square", "roll_full", "roll_kernel", "ssm_square", "tanh_square"):
        diff = []
        for i in range(10):
            meta = read(f"roll_cross_{i}")["meta"]
            group = np.asarray(meta["person"])
            y = np.array(list(meta["truth"]))
            hit = np.array(list(bp[i])) == y
            ws = np.array(list(labels[name][i])) == y
            diff.append(
                [float(ws[group == g].mean() - hit[group == g].mean()) for g in np.unique(group)]
            )
        d = np.array(diff)
        print(
            name,
            "against BP roll",
            int((d > 0).sum()),
            int((d == 0).sum()),
            np.round(100 * d.mean(1), 3),
        )
    return accuracies


if __name__ == "__main__":
    audit()
