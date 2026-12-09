"""Held-out writer evaluation of Hepta's real shared/private adaptation paths."""

import os

for name in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[name] = "1"

from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
import traceback

import numpy as np

from hepta_cells.improvement_program import Program, apply_program, predicted
from hepta_cells.retention import MacBudget
from hepta_cells.subspace_retention import fit_new_context, learned_prior


ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / "PLAN.json").read_bytes())
PRICE = PLAN["lambda"]
PAIRS = PLAN["pairs"]
GRID = range(25)


def canonical(x):
    return json.dumps(
        x, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def rng(*args):
    word = int.from_bytes(
        hashlib.sha256(canonical(["hepta-optical-20261209", *args])).digest()[:8], "big"
    )
    return np.random.default_rng(word)


def unpack(stage):
    train = stage == "train"
    b = (ROOT / ("optdigits.tra.u8" if train else "optdigits.tes.u8")).read_bytes()
    spec = PLAN["dataset"]
    assert sha(b) == spec[stage + "_packed_sha256"]
    arr = np.frombuffer(b, dtype=np.uint8).reshape(-1, 65)
    assert (
        len(arr) == spec[stage + "_rows"]
        and np.max(arr[:, :64]) <= 16
        and np.max(arr[:, 64]) <= 9
    )
    return arr


def pixel_hashes(arr):
    return [sha(x[:64].tobytes()) for x in arr]


def unique_indices(arr):
    first = {}
    for i, key in enumerate(pixel_hashes(arr)):
        if key in first:
            assert arr[first[key], 64] == arr[i, 64]
        else:
            first[key] = i
    return sorted(first.values())


def stratified_draw(arr, pool, pair, draw, tag, count):
    groups = []
    for digit in pair:
        ids = [i for i in pool if arr[i, 64] == digit]
        chosen = rng(draw, *tag, digit).permutation(ids)[:count]
        assert len(chosen) == count
        groups.append(chosen)
    # Interleaved classes make all declared prefixes balanced.
    return np.column_stack(groups).reshape(-1)


def raw_features(arr, ids):
    return arr[ids, :64].astype(np.float64) / 16.0


def labels(arr, ids, pair):
    values = arr[ids, 64]
    assert np.all(np.isin(values, pair))
    return np.where(values == pair[1], 1.0, -1.0).reshape(-1, 1)


def with_bias(x):
    return np.column_stack([x, np.ones(len(x))])


def perception_fit(old_pixels):
    mean = old_pixels.mean(axis=0)
    _, singular, vt = np.linalg.svd(old_pixels - mean, full_matrices=False)
    components = vt[:16].copy()
    anchor = np.argmax(np.abs(components), axis=1)
    components *= np.sign(components[np.arange(16), anchor])[:, None]
    scale = singular[:16] / np.sqrt(len(old_pixels) - 1)
    assert scale.min() > 1e-10
    return dict(
        mean=mean.tolist(),
        transform=(components.T / scale).tolist(),
        singular=singular[:16].tolist(),
    )


def perception(frame, x):
    return with_bias((x - np.asarray(frame["mean"])) @ np.asarray(frame["transform"]))


def archived_head(model, role):
    q = model.head(role)
    return [
        np.asarray(q.first).tolist(),
        np.asarray(q.second).tolist(),
        np.asarray(q.bias).tolist(),
    ]


def forward(head, x):
    return x @ np.asarray(head[0]) @ np.asarray(head[1]) + np.asarray(head[2])


def old_digest(model):
    return sha(canonical([archived_head(model, k) for k in ("A0", "A1")]))


def mean_squared(pred, y):
    return float(np.mean((pred - y) ** 2))


def native_score(model, panel):
    x, y = panel
    bill = MacBudget(2000000)
    out = predicted(model, "B", x, bill, kind="validation")
    return mean_squared(out, y), bill.used, out


def native_trial(
    parent, prior_id, amount, coord, train, dev, feedback, count, category
):
    wall, cpu = time.monotonic_ns(), time.process_time_ns()
    i, j = divmod(coord, 5)
    p = Program(
        residual_threshold=PLAN["solver_thresholds"][i],
        private_scale=PLAN["solver_scales"][j],
        development_rows=32,
        shared_rows=amount,
        private_rows=amount,
    )
    bill = MacBudget(2000000)
    model, proposals, rec = apply_program(
        parent, train, dev, p, bill, parameter_price=0.0001
    )
    assert old_digest(model) == prior_id and old_digest(parent) == prior_id
    mse, mac, actual = native_score(model, feedback)
    head = archived_head(model, "B")
    assert np.allclose(forward(head, feedback[0]), actual, atol=1e-10, rtol=1e-10)
    count[category + "_fits"] += 1
    count[category + "_adapt_mac"] += bill.used
    count[category + "_feedback_mac"] += mac
    count[category + "_proposals"] += len(proposals)
    count[category + "_extra_multiplies"] += rec["scalar_multiplies_outside_dense_mac"]
    count[category + "_wall_ns"] += time.monotonic_ns() - wall
    count[category + "_cpu_ns"] += time.process_time_ns() - cpu
    return dict(
        head=sha(canonical(head)),
        adapt=bill.used,
        feedback_mac=mac,
        feedback_mse=mse,
        organization=rec["selected_organization"],
    ), head


def proposal(editor, target, tape):
    i, j = divmod(editor, 5)
    coords = list(divmod(target, 5))
    axis = int(tape[0] >= 2 * i + 1)
    length = 1 if tape[1] < 2 * j + 1 else 2
    delta = length if tape[2] else -length
    if not 0 <= coords[axis] + delta <= 4:
        delta = -delta
    coords[axis] += delta
    return coords[0] * 5 + coords[1]


def transition_counts():
    return {
        (editor, target): Counter(
            proposal(editor, target, (a, b, s))
            for a in range(10)
            for b in range(10)
            for s in range(2)
        )
        for editor in GRID
        for target in GRID
    }


def score_on_feedback(item):
    return item["feedback_mse"] + PRICE * (item["adapt"] + item["feedback_mac"])


def exact_path(editor, start, table, transitions):
    mass = {start: 1}
    sumwork = table[start]["adapt"] + table[start]["feedback_mac"]
    for depth in range(1, 4):
        following = Counter()
        charged = 0
        for current, frequency in mass.items():
            for next_coord, ways in transitions[editor, current].items():
                n = frequency * ways
                after = (
                    next_coord
                    if score_on_feedback(table[next_coord])
                    < score_on_feedback(table[current])
                    else current
                )
                following[after] += n
                charged += n * (
                    table[next_coord]["adapt"] + table[next_coord]["feedback_mac"]
                )
        sumwork = 200 * sumwork + charged
        mass = following
        assert sum(mass.values()) == 200**depth
    return [[int(k), int(v)] for k, v in sorted(mass.items())], int(sumwork)


def ridge(train_x, train_y, dev_x, dev_y, counts, arm):
    wall, cpu = time.monotonic_ns(), time.process_time_ns()
    evaluations = []
    for alpha in PLAN["ridge_values"]:
        regularizer = np.eye(train_x.shape[1])
        regularizer[-1, -1] = 0
        w = np.linalg.solve(
            train_x.T @ train_x + alpha * regularizer, train_x.T @ train_y
        )
        evaluations.append((mean_squared(dev_x @ w, dev_y), alpha, w))
        counts["ordinary_ridge_fits"] += 1
        width = train_x.shape[1]
        counts[arm + "_known_dense_mac"] += (
            len(train_x) * width * width + len(train_x) * width + len(dev_x) * width
        )
        counts[arm + "_solve_dimension_" + str(width)] += 1
    loss, alpha, weights = min(evaluations, key=lambda entry: (entry[0], entry[1]))
    counts[arm + "_wall_ns"] += time.monotonic_ns() - wall
    counts[arm + "_cpu_ns"] += time.process_time_ns() - cpu
    return dict(
        alpha=alpha,
        weights=weights.ravel().tolist(),
        development_mse=loss,
        all_development_mse=[v[0] for v in evaluations],
    )


def forced_models(prior, identity, train, feedback, counts):
    arms = {}
    errors = {}
    x, y = train
    source = prior.groups[prior._group("A0")].first[0]
    for arm in ("shared", "private"):
        budget = MacBudget(2000000)
        model, _ = fit_new_context(prior, "B", x, y, budget, organization=arm)
        assert old_digest(model) == old_digest(prior) == identity
        arms[arm] = archived_head(model, "B")
        _, score_mac, preds = native_score(model, feedback)
        features = x @ source if arm == "shared" else x
        w = np.linalg.lstsq(features, y, rcond=None)[0]
        fx = feedback[0] @ source if arm == "shared" else feedback[0]
        checks = fx @ w
        errors[arm] = float(np.max(np.abs(checks - preds)))
        assert np.allclose(checks, preds, atol=1e-7, rtol=1e-7)
        counts["native_forced_organization_fits"] += 1
        counts["native_forced_organization_fit_mac"] += budget.used
        counts["native_forced_feedback_mac"] += score_mac
        counts["independent_control_ols_fits"] += 1
    return arms, errors


def build_context(arr, pool, draw_index, task_index, counts):
    draw = PLAN["training_draws"][draw_index]
    pair = PAIRS[task_index]
    older = [PAIRS[(task_index + i) % len(PAIRS)] for i in (1, 2)]
    prior_ids = [
        stratified_draw(arr, pool, pp, draw, ["old", task_index, k], 64)
        for k, pp in enumerate(older)
    ]
    new_ids = stratified_draw(arr, pool, pair, draw, ["new", task_index], 56)
    old_rows = np.concatenate(prior_ids)
    assert len(set(old_rows) & set(new_ids)) == 0
    t, c = time.monotonic_ns(), time.process_time_ns()
    frame = perception_fit(raw_features(arr, old_rows))
    counts["perception_fit_wall_ns"] += time.monotonic_ns() - t
    counts["perception_fit_cpu_ns"] += time.process_time_ns() - c
    training = {
        name: (perception(frame, raw_features(arr, ids)), labels(arr, ids, pp))
        for name, ids, pp in zip(("A0", "A1"), prior_ids, older)
    }
    budget = MacBudget(2000000)
    prior, _ = learned_prior(training, draw, budget)
    counts["old_prior_fits"] += 1
    counts["old_prior_mac"] += budget.used
    counts["old_pca_svd_256_by_64"] += 1
    return frame, prior, prior_ids, new_ids


def train_case(arr, frame, prior, ids, draw_index, task_index, n, counts, transitions):
    pair = PAIRS[task_index]
    tr, dev, fb = ids[:n], ids[16:48], ids[48:112]
    assert len(set(tr) | set(dev) | set(fb)) == n + 32 + 64
    raw = [raw_features(arr, k) for k in (tr, dev, fb)]
    yy = [labels(arr, k, pair) for k in (tr, dev, fb)]
    train, development, feedback = [(perception(frame, x), y) for x, y in zip(raw, yy)]
    identity = old_digest(prior)
    heads, table = {}, []
    for coord in GRID:
        row, head = native_trial(
            prior, identity, n, coord, train, development, feedback, counts, "table"
        )
        heads.setdefault(row["head"], head)
        assert heads[row["head"]] == head
        table.append(row)
    forced, errors = forced_models(prior, identity, train, feedback, counts)
    ordinary = dict(
        pca_ridge=ridge(train[0], yy[0], development[0], yy[1], counts, "pca_ridge"),
        raw_ridge=ridge(
            with_bias(raw[0]), yy[0], with_bias(raw[1]), yy[1], counts, "raw_ridge"
        ),
    )
    wall, cpu = time.monotonic_ns(), time.process_time_ns()
    ordinary["raw_centroid"] = [
        raw[0][yy[0].ravel() == value].mean(axis=0).tolist() for value in (-1.0, 1.0)
    ]
    counts["centroid_fit_wall_ns"] += time.monotonic_ns() - wall
    counts["centroid_fit_cpu_ns"] += time.process_time_ns() - cpu
    counts["ordinary_centroid_fits"] += 1
    by_start = []
    for start in PLAN["solver_starts"]:
        rows = [exact_path(e, start, table, transitions) for e in GRID]
        trial_rng = rng(
            "transfer-tape", PLAN["training_draws"][draw_index], task_index, n, start
        )
        tapes = [
            [
                int(trial_rng.integers(10)),
                int(trial_rng.integers(10)),
                int(trial_rng.integers(2)),
            ]
            for _ in range(3)
        ]
        real = []
        for editor in (PLAN["seed_editor"], PLAN["editor_codes"][draw_index]):
            current = start
            paid = 0
            trace = []
            for i in range(4):
                coord = start if i == 0 else proposal(editor, current, tapes[i - 1])
                row, head = native_trial(
                    prior,
                    identity,
                    n,
                    coord,
                    train,
                    development,
                    feedback,
                    counts,
                    "trajectory",
                )
                assert row == table[coord] and heads[row["head"]] == head
                paid += row["adapt"] + row["feedback_mac"]
                if i == 0 or score_on_feedback(row) < score_on_feedback(table[current]):
                    current = coord
                trace.append([coord, current])
            real.append(dict(editor=editor, end=current, paid=paid, trace=trace))
        by_start.append(
            dict(start=start, editor_distributions=rows, tapes=tapes, physical=real)
        )
    winner = min(GRID, key=lambda k: (score_on_feedback(table[k]), k))
    return dict(
        n=n,
        heads=heads,
        table=table,
        forced=forced,
        ols_verification_max_abs=errors,
        ordinary=ordinary,
        feedback_winner=winner,
        starts=by_start,
        prior_digest=prior.digest,
        original_head_digest=identity,
        source_ids=dict(train=tr.tolist(), inner=dev.tolist(), feedback=fb.tolist()),
    )


def train(counts):
    arr = unpack("train")
    pool = unique_indices(arr)
    transitions = transition_counts()
    previous = json.loads((ROOT / "editor-deployment.json").read_bytes())
    assert previous["source"] == PLAN["inherited_study_source_sha256"]
    assert (
        sha((ROOT / "editor-deployment.json").read_bytes())
        == PLAN["inherited_deployment_sha256"]
    )
    assert [r["recursive"][-1] for r in previous["histories"]] == PLAN["editor_codes"]
    groups = []
    summary = []
    for i, draw in enumerate(PLAN["training_draws"]):
        for j, pair in enumerate(PAIRS):
            frame, prior, prior_ids, ids = build_context(arr, pool, i, j, counts)
            variants = [
                train_case(arr, frame, prior, ids, i, j, n, counts, transitions)
                for n in PLAN["bounds"]["new_sample_counts"]
            ]
            groups.append(
                dict(
                    draw=i,
                    pair=j,
                    perception=frame,
                    old_ids=[v.tolist() for v in prior_ids],
                    cases=variants,
                )
            )
            for v in variants:
                summary.append(
                    dict(
                        draw=draw,
                        pair=pair,
                        n=v["n"],
                        winner=v["feedback_winner"],
                        ols_max=v["ols_verification_max_abs"],
                        private_selected=sum(
                            o["organization"] == "private" for o in v["table"]
                        ),
                        selected_raw_ridge=v["ordinary"]["raw_ridge"]["alpha"],
                        selected_pca_ridge=v["ordinary"]["pca_ridge"]["alpha"],
                    )
                )
    for key, bound in [
        ("old_prior_fits", "old_prior_fits"),
        ("table_fits", "native_program_table_fits"),
        ("trajectory_fits", "extra_physical_trajectory_fits"),
        ("native_forced_organization_fits", "native_forced_organization_fits"),
        ("independent_control_ols_fits", "independent_control_ols_fits"),
        ("ordinary_centroid_fits", "ordinary_centroid_fits"),
        ("ordinary_ridge_fits", "ordinary_ridge_fits"),
    ]:
        assert counts[key] == PLAN["bounds"][bound]
    checkpoint = dict(
        schema="hepta.optical_model_checkpoint.v1",
        study=sha((ROOT / "study.py").read_bytes()),
        plan=sha((ROOT / "PLAN.json").read_bytes()),
        training_pixel_hashes=sorted(set(pixel_hashes(arr))),
        groups=groups,
    )
    raw = gzip.compress(canonical(checkpoint), compresslevel=9, mtime=0)
    (ROOT / "optical-checkpoint.json.gz").write_bytes(raw)
    return dict(
        checkpoint_sha256=sha(raw),
        checkpoint_bytes=len(raw),
        source_rows=len(arr),
        unique_training_pixels=len(pool),
        cases=summary,
    )


def metrics(pred, y):
    p = pred.reshape(-1)
    actual = y.reshape(-1)
    assert len(p) == len(actual) and np.isfinite(p).all()
    errors = [int(np.sum((p[actual == a] >= 0) != (a == 1))) for a in (-1, 1)]
    sizes = [int(np.sum(actual == a)) for a in (-1, 1)]
    return dict(
        mse=float(np.mean((p - actual) ** 2)),
        balanced_error=0.5 * sum(e / n for e, n in zip(errors, sizes)),
        errors=errors,
        sizes=sizes,
    )


def centroid_predict(x, centroids):
    a, b = np.asarray(centroids)
    minus = np.sum((x - a) ** 2, axis=1)
    plus = np.sum((x - b) ** 2, axis=1)
    return ((minus - plus) / np.maximum(minus + plus, 1e-14)).reshape(-1, 1)


def score_case(case, features, raw, y, keep, counts):
    outputs = {k: forward(h, features) for k, h in case["heads"].items()}
    forced = {k: forward(h, features) for k, h in case["forced"].items()}
    ordinary = case["ordinary"]
    base = dict(
        native_shared=forced["shared"],
        native_private=forced["private"],
        raw_centroid=centroid_predict(raw, ordinary["raw_centroid"]),
        pca_ridge=features @ np.asarray(ordinary["pca_ridge"]["weights"]),
        raw_ridge=with_bias(raw) @ np.asarray(ordinary["raw_ridge"]["weights"]),
    )
    winner = case["feedback_winner"]
    table = case["table"]
    base["feedback_selected_program"] = outputs[table[winner]["head"]]
    results = {}
    for scope, indices in (
        ("all", np.ones(len(y), dtype=bool)),
        ("deduplicated", keep),
    ):
        hmetrics = {k: metrics(v[indices], y[indices]) for k, v in outputs.items()}
        arms = {k: metrics(v[indices], y[indices]) for k, v in base.items()}
        starts = []
        for st in case["starts"]:
            ss = st["start"]
            original = table[ss]
            no_edit = hmetrics[original["head"]]
            by_editor = []
            for state, work in st["editor_distributions"]:
                assert sum(m for _, m in state) == 200**3
                mse = (
                    sum(m * hmetrics[table[k]["head"]]["mse"] for k, m in state)
                    / 200**3
                )
                be = (
                    sum(
                        m * hmetrics[table[k]["head"]]["balanced_error"]
                        for k, m in state
                    )
                    / 200**3
                )
                paid = work / 200**3
                by_editor.append([mse, be, paid, mse + PRICE * paid])
            optim = min(GRID, key=lambda k: (by_editor[k][3], k))
            physical = []
            for trial in st["physical"]:
                mm = hmetrics[table[trial["end"]]["head"]]
                physical.append(
                    [
                        trial["editor"],
                        trial["end"],
                        mm["mse"],
                        mm["balanced_error"],
                        trial["paid"],
                    ]
                )
            starts.append(
                dict(
                    start=ss,
                    no_edit=[
                        no_edit["mse"],
                        no_edit["balanced_error"],
                        original["adapt"],
                        no_edit["mse"] + PRICE * original["adapt"],
                    ],
                    editors=by_editor,
                    heldout_oracle_editor=optim,
                    physical=physical,
                )
            )
        results[scope] = dict(
            baselines=arms,
            starts=starts,
            unique_heads=hmetrics,
            feedback_selected_entire_search_mac=sum(
                v["adapt"] + v["feedback_mac"] for v in table
            ),
            feedback_selected_final_fit_mac=table[winner]["adapt"],
        )
    counts["adaptation_cases_scored"] += 1
    return results


def test(counts):
    raw_checkpoint = (ROOT / "optical-checkpoint.json.gz").read_bytes()
    cp = json.loads(gzip.decompress(raw_checkpoint))
    assert cp["study"] == sha((ROOT / "study.py").read_bytes()) and cp["plan"] == sha(
        (ROOT / "PLAN.json").read_bytes()
    )
    train_hashes = set(cp["training_pixel_hashes"])
    arr = unpack("test")
    hashes = pixel_hashes(arr)
    seen = set()
    usable = []
    for key in hashes:
        usable.append(key not in train_hashes and key not in seen)
        seen.add(key)
    rows = []
    for group in cp["groups"]:
        pair = PAIRS[group["pair"]]
        ids = np.flatnonzero(np.isin(arr[:, 64], pair))
        raw = raw_features(arr, ids)
        features = perception(group["perception"], raw)
        y = labels(arr, ids, pair)
        mask = np.asarray(usable, dtype=bool)[ids]
        for case in group["cases"]:
            scores = score_case(case, features, raw, y, mask, counts)
            rows.append(
                dict(
                    draw=group["draw"], pair=group["pair"], n=case["n"], metrics=scores
                )
            )
    assert len(rows) == 80
    return dict(
        checkpoint_sha256=sha(raw_checkpoint),
        test_rows=len(arr),
        train_overlap=sum(x in train_hashes for x in hashes),
        repeated_test_pixel_rows=len(arr) - len(set(hashes)),
        unique_nonoverlap=sum(usable),
        scores=rows,
    )


def main(stage):
    counts = Counter()
    t = time.monotonic_ns()
    cpu = time.process_time_ns()
    result = dict(passed=False, stage=stage)
    try:
        if stage == "train":
            result["measurement"] = train(counts)
        elif stage == "test":
            result["measurement"] = test(counts)
        else:
            raise ValueError(stage)
        result["passed"] = True
    except Exception:
        result["failure"] = traceback.format_exc()
    result.update(
        counts=dict(counts),
        wall_ns=time.monotonic_ns() - t,
        cpu_ns=time.process_time_ns() - cpu,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        python=sys.version,
        numpy=np.__version__,
    )
    raw = gzip.compress(canonical(result), compresslevel=9, mtime=0)
    (ROOT / ("optical-" + stage + ".json.gz")).write_bytes(raw)
    print(
        json.dumps(
            dict(
                stage=stage,
                passed=result["passed"],
                bytes=len(raw),
                counts=dict(counts),
                failure=result.get("failure", "")[-1000:],
            )
        ),
        flush=True,
    )
    return int(not result["passed"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
