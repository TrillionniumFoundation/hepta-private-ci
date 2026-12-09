"""Self-application of finite numerical editors, with a held-out task scorer."""

import os

for variable in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[variable] = "1"

from collections import Counter
from dataclasses import dataclass
import gzip
import hashlib
import json
from pathlib import Path
import resource
import statistics
import sys
import time
import traceback

import numpy as np

from hepta_cells.improvement_program import Program, apply_program, predicted
from hepta_cells.retention import MacBudget
from hepta_cells.subspace_retention import learned_prior


HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "PLAN.json").read_bytes())
PRICE = PLAN["lambda"]
STARTS = [tuple(s) for s in PLAN["solver_starts"]]
SEED_EDITOR = tuple(PLAN["seed_editor"])
ARMS = ("recursive", "frozen", "ordinary")
GRID = [(i, j) for i in range(5) for j in range(5)]


def encode(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def stable_int(*parts):
    return int.from_bytes(hashlib.sha256(encode(list(parts))).digest()[:8], "big")


def random(*parts):
    return np.random.default_rng(stable_int("editor-20261209", *parts))


def grid_code(pair):
    return 5 * pair[0] + pair[1]


def decode(number):
    assert type(number) is int and 0 <= number < 25
    return divmod(number, 5)


def draw_tape(generator):
    return (
        int(generator.integers(10)),
        int(generator.integers(10)),
        int(generator.integers(2)),
    )


def edit(editor, target, tape):
    axis = 0 if tape[0] < 2 * editor[0] + 1 else 1
    length = 1 if tape[1] < 2 * editor[1] + 1 else 2
    displacement = length if tape[2] else -length
    proposal = list(target)
    candidate = target[axis] + displacement
    proposal[axis] = candidate if 0 <= candidate <= 4 else target[axis] - displacement
    return tuple(proposal)


def check_edit(editor, target, tape, answer):
    # Independent enumerative description, including the reflection at a boundary.
    axis = int(tape[0] >= (1, 3, 5, 7, 9)[editor[0]])
    distance = (1, 2)[int(tape[1] >= (1, 3, 5, 7, 9)[editor[1]])]
    allowed = [
        q
        for q in GRID
        if q[1 - axis] == target[1 - axis] and abs(q[axis] - target[axis]) == distance
    ]
    assert answer == (max(allowed) if tape[2] else min(allowed))


def family_features(generator, count, distribution):
    if distribution == "student_t5":
        return generator.standard_t(5, (count, 64)) * np.sqrt(3 / 5)
    if distribution == "rademacher":
        return generator.choice((-1.0, 1.0), (count, 64))
    values = generator.normal(size=(count, 64))
    if distribution == "correlated_gaussian":
        original = values.copy()
        values[:, 1:] = 0.6 * original[:, :-1] + 0.8 * original[:, 1:]
    elif distribution == "block_ar":
        for i in range(1, 64):
            if i % 8:
                values[:, i] = (
                    0.85 * values[:, i - 1] + np.sqrt(1 - 0.85**2) * values[:, i]
                )
    elif distribution != "gaussian":
        raise ValueError(distribution)
    return values


class NumericalTask:
    def __init__(self, partition, seed, family, residual, counters):
        self.identity = [partition, seed, family, residual]
        axes, _ = np.linalg.qr(random("axes", partition, seed).normal(size=(64, 3)))
        self.laws = (
            axes[:, :1],
            axes[:, 1:2],
            np.sqrt(1 - residual**2) * (axes[:, :1] + axes[:, 1:2]) / np.sqrt(2)
            + residual * axes[:, 2:3],
        )
        old = {name: self.data(k, "old", 128) for k, name in enumerate(("A0", "A1"))}
        budget = MacBudget(2000000)
        self.prior, _ = learned_prior(old, seed, budget)
        counters["prior_fits"] += 1
        counters["prior_mac"] += budget.used
        self.train = self.data(2, "train", 16)
        self.development = self.data(2, "development", 128)
        self.feedback = self.data(2, "feedback", 64)

    def data(self, which, purpose, n):
        rng = random("data", *self.identity, which, purpose)
        x = family_features(rng, n, self.identity[2])
        return x, x @ self.laws[which] + rng.normal(0, 0.1, (n, 1))


def evaluate(model, panel):
    x, y = panel
    budget = MacBudget(2000000)
    values = predicted(model, "B", x, budget, kind="validation")
    return (
        float(np.mean((values - y) ** 2)),
        budget.used,
        hash_bytes(np.ascontiguousarray(values, dtype="<f8").tobytes()),
    )


@dataclass
class Trial:
    coordinates: tuple
    model: object
    feedback: float
    adapt_mac: int
    feedback_mac: int
    parameter_multiplies: int
    proposals: int
    prediction_digest: str

    def decision_loss(self):
        return self.feedback + PRICE * (self.adapt_mac + self.feedback_mac)


def fit_trial(task, coordinates, counters):
    p = Program(
        residual_threshold=PLAN["solver_thresholds"][coordinates[0]],
        private_scale=PLAN["solver_scales"][coordinates[1]],
        development_rows=32,
    )
    before = task.prior.digest
    budget = MacBudget(2000000)
    model, candidates, rec = apply_program(
        task.prior, task.train, task.development, p, budget, parameter_price=0.0001
    )
    assert (
        task.prior.digest == before
        and rec["program_digest"] == p.digest
        and rec["selected_digest"] == model.digest
    )
    feedback, score_cost, digest = evaluate(model, task.feedback)
    counters["adapt_fits"] += 1
    counters["adapt_mac"] += budget.used
    counters["feedback_mac"] += score_cost
    counters["shared_private_proposals"] += len(candidates)
    counters["outside_scalar_multiplies"] += rec["scalar_multiplies_outside_dense_mac"]
    return Trial(
        coordinates,
        model,
        feedback,
        budget.used,
        score_cost,
        rec["scalar_multiplies_outside_dense_mac"],
        len(candidates),
        digest,
    )


def episode(task, editor, start, tapes, counters):
    incumbent = fit_trial(task, start, counters)
    trials = [incumbent]
    best = 0
    for index, tape in enumerate(tapes, 1):
        next_point = edit(editor, incumbent.coordinates, tape)
        check_edit(editor, incumbent.coordinates, tape, next_point)
        candidate = fit_trial(task, next_point, counters)
        trials.append(candidate)
        if candidate.decision_loss() < incumbent.decision_loss():
            incumbent, best = candidate, index
    assert best == min(range(4), key=lambda i: (trials[i].decision_loss(), i))
    counters["episodes"] += 1
    return incumbent, best, trials


def close_episode(opened, evaluation, counters, stream):
    incumbent, best, trials = opened
    final_mse, score_mac, prediction = evaluate(incumbent.model, evaluation)
    counters["final_evaluations"] += 1
    counters["final_evaluation_mac"] += score_mac
    codes = [grid_code(t.coordinates) for t in trials]
    fits = [t.adapt_mac for t in trials]
    feedback = [t.feedback_mac for t in trials]
    measurements = [t.feedback for t in trials]
    certificate = [
        codes,
        fits,
        feedback,
        measurements,
        [
            [t.model.digest, t.prediction_digest, t.parameter_multiplies, t.proposals]
            for t in trials
        ],
        best,
        prediction,
        final_mse,
        score_mac,
    ]
    stream.update(encode(certificate) + b"\n")
    # An identical numerical map with a different arm name is physically re-run before any packet deduplication.
    return [codes, fits, feedback, measurements, best, final_mse, score_mac, prediction]


def utility(row):
    return row[5] + PRICE * (sum(row[1]) + sum(row[2]))


def inner_tapes(lineage, task, start):
    rng = random("inner-tape", lineage, task.identity, start)
    return [draw_tape(rng) for _ in range(3)]


def candidate_editors(arm, current, lineage, generation):
    rng = random("outer-tape", lineage, generation)
    tapes = [draw_tape(rng) for _ in range(2)]
    if arm == "ordinary":
        candidates = [point for point in GRID if point != current]
        ix = random("ordinary-grid", lineage, generation).choice(
            len(candidates), size=2, replace=False
        )
        return [current] + [candidates[int(i)] for i in ix]
    proposer = current if arm == "recursive" else SEED_EDITOR
    options = [edit(proposer, current, tape) for tape in tapes]
    for t, v in zip(tapes, options):
        check_edit(proposer, current, t, v)
    return [current] + options


def evaluate_generation(
    lineage_index, lineage, generation, incumbents, counters, stream
):
    options = {
        arm: candidate_editors(arm, incumbents[arm], lineage, generation)
        for arm in ARMS
    }
    random_stream = random("outer-tape", lineage, generation)
    proposal_tapes = [draw_tape(random_stream) for _ in range(2)]
    results = {arm: [[] for _ in range(3)] for arm in ARMS}
    for case_index, residual in enumerate(PLAN["train_residuals"]):
        law_seed = 100000 + 1000 * lineage_index + 10 * generation + case_index
        family = PLAN["train_families"][(case_index + generation + lineage_index) % 2]
        task = NumericalTask("development", law_seed, family, residual, counters)
        pending = []
        for start in STARTS:
            tapes = inner_tapes(lineage, task, start)
            for arm in ARMS:
                for index, editor in enumerate(options[arm]):
                    pending.append(
                        (arm, index, episode(task, editor, start, tapes, counters))
                    )
        scores = task.data(2, "protected_score", 256)
        for arm, index, run in pending:
            results[arm][index].append(
                utility(close_episode(run, scores, counters, stream))
            )
    choices, log = {}, {}
    for arm in ARMS:
        means = [statistics.fmean(v) for v in results[arm]]
        winner = min(range(3), key=lambda i: (means[i], i))
        choices[arm] = options[arm][winner]
        log[arm] = dict(
            incumbent=grid_code(incumbents[arm]),
            options=list(map(grid_code, options[arm])),
            utilities=results[arm],
            selected=winner,
            tapes=None if arm == "ordinary" else proposal_tapes,
        )
    return choices, log


def develop(counters, stream):
    all_histories, logs = [], []
    for i, lineage in enumerate(PLAN["lineage_keys"]):
        curr = {arm: SEED_EDITOR for arm in ARMS}
        history = {arm: [] for arm in ARMS}
        for g in range(1, PLAN["generations"] + 1):
            curr, log = evaluate_generation(i, lineage, g, curr, counters, stream)
            logs.append([i, g, log])
            for arm in ARMS:
                history[arm].append(grid_code(curr[arm]))
        all_histories.append(history)
    checkpoint = dict(
        schema="hepta.bounded_editor_deployment.v1",
        source=hash_bytes((HERE / "study.py").read_bytes()),
        plan=hash_bytes((HERE / "PLAN.json").read_bytes()),
        histories=all_histories,
    )
    (HERE / "deployment.json").write_bytes(encode(checkpoint))
    return dict(deployment=checkpoint, selection_log=logs)


def deployment_roles(history):
    return [
        SEED_EDITOR,
        *(decode(k) for k in history["recursive"]),
        decode(history["frozen"][-1]),
        decode(history["ordinary"][-1]),
    ]


def confirm(counters, stream):
    raw = (HERE / "deployment.json").read_bytes()
    checkpoint = json.loads(raw)
    assert set(checkpoint) == {"schema", "source", "plan", "histories"}
    assert checkpoint["source"] == hash_bytes((HERE / "study.py").read_bytes())
    assert checkpoint["plan"] == hash_bytes((HERE / "PLAN.json").read_bytes())
    blocks, case_ids, task_tables = [], [], []
    for seed in PLAN["confirmation_law_seeds"]:
        for family in PLAN["confirm_families"]:
            for residual in PLAN["confirm_residuals"]:
                task = NumericalTask("confirmation", seed, family, residual, counters)
                case_index = len(case_ids)
                case_ids.append(task.identity)
                pending = []
                for i, lineage in enumerate(PLAN["lineage_keys"]):
                    roles = deployment_roles(checkpoint["histories"][i])
                    for j, start in enumerate(STARTS):
                        tapes = inner_tapes(lineage, task, start)
                        runs = [
                            episode(task, editor, start, tapes, counters)
                            for editor in roles
                        ]
                        pending.append((i, j, roles, tapes, runs))
                scores = task.data(2, "protected_score", 256)
                observed, final = {}, {}
                no_edit = []
                for target_index, start in enumerate(STARTS):
                    first_trial = pending[target_index][4][0][2][0]
                    assert first_trial.coordinates == start
                    mse, mac, digest = evaluate(first_trial.model, scores)
                    no_edit.append(
                        [grid_code(start), first_trial.adapt_mac, mse, mac, digest]
                    )
                    counters["no_edit_additional_score_mac"] += mac
                    counters["no_edit_additional_scores"] += 1
                for i, j, roles, tapes, runs in pending:
                    unique, selections, keys = [], [], {}
                    for editor, opened in zip(roles, runs):
                        row = close_episode(opened, scores, counters, stream)
                        (
                            codes,
                            mac,
                            fb_mac,
                            feedback,
                            best,
                            mse,
                            evaluation_mac,
                            prediction,
                        ) = row
                        for code, m, f, v in zip(codes, mac, fb_mac, feedback):
                            entry = [m, f, v]
                            assert observed.setdefault(code, entry) == entry
                        endpoint = [mse, evaluation_mac, prediction]
                        assert final.setdefault(codes[best], endpoint) == endpoint
                        compact = [codes, best]
                        if editor not in keys:
                            keys[editor] = len(unique)
                            unique.append(compact)
                        assert unique[keys[editor]] == compact
                        selections.append(keys[editor])
                    blocks.append([case_index, i, j, tapes, selections, unique])
                task_tables.append(
                    dict(feedback=observed, endpoints=final, no_edit=no_edit)
                )
    return dict(
        deployment_sha256=hash_bytes(raw),
        cases=case_ids,
        tables=task_tables,
        blocks=blocks,
    )


def main(phase):
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    out = dict(passed=False, phase=phase)
    counters, stream = Counter(), hashlib.sha256()
    try:
        if phase == "development":
            result = develop(counters, stream)
            prefix = "meta"
        elif phase == "confirmation":
            result = confirm(counters, stream)
            prefix = "confirm"
        else:
            raise ValueError(phase)
        assert counters["prior_fits"] == PLAN["caps"][prefix + "_priors"]
        assert counters["adapt_fits"] == PLAN["caps"][prefix + "_adapt_fits"]
        assert (
            counters["episodes"]
            == counters["final_evaluations"]
            == PLAN["caps"][prefix + "_episodes"]
        )
        out.update(passed=True, measurements=result)
    except Exception:
        out["error"] = traceback.format_exc()
    out.update(
        counters=dict(counters),
        decision_stream_sha256=stream.hexdigest(),
        python=sys.version,
        numpy=np.__version__,
        wall_ns=time.monotonic_ns() - started,
        cpu_ns=time.process_time_ns() - cpu,
        maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    data = gzip.compress(encode(out), compresslevel=9, mtime=0)
    name = "editor-" + phase + ".json.gz"
    (HERE / name).write_bytes(data)
    print(
        json.dumps(
            dict(
                phase=phase,
                passed=out["passed"],
                logical_bytes=len(data),
                costs=dict(counters),
                failure=out.get("error", "")[-600:],
            )
        ),
        flush=True,
    )
    return int(not out["passed"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
