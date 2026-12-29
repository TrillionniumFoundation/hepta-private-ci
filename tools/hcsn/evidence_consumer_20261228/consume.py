"""Bind actual dense states to the original RSI-stem research consumer."""
import argparse
from dataclasses import replace
from datetime import datetime
from io import BytesIO
import json
import math
from pathlib import Path
import time
import numpy as np

from .prepare import ROOT, FAMILIES, digest, expect_refusal, make_inputs, require
from . import runtime_contract as c

SOURCE = "32403bd49042a41ec8b14a1ca5fa81c00ec71dd45fa19daece1d41ffd19abd53"
CELLS = tuple("hcsn." + k for k in FAMILIES)
ACTIONS = ("hold", "lane1", "lane2", "lane3", "lane4")
Q = c.Q24


def identity(item):
    return digest(json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def materialize(folder):
    report = json.loads((folder / "capture.json").read_bytes())
    pins = json.loads((ROOT / "session" / (report["size"] + ".json")).read_bytes())
    require(all(pins[k] == report[k] for k in ("parent", "patch")), "capture pins")
    require(digest(Path(c.__file__).read_bytes()) == SOURCE, "consumer source")
    require(digest((ROOT / "transfer_panel.json").read_bytes()) == report["real_panel_sha256"],
            "real panel source")
    data = (folder / "capture.npz").read_bytes()
    require(digest(data) == report["capture_sha256"], "capture bytes")
    with np.load(BytesIO(data), allow_pickle=False) as z:
        saved = {k: z[k] for k in z.files}
    x, truth, series = make_inputs()
    require(np.array_equal(saved["x"], x) and np.array_equal(saved["truth"], truth), "cohort")
    return report, saved, series


def index(x):
    return np.clip(np.floor(4 * x).astype(int), 0, 3)


def calibrate(parent, p, y):
    """Only the four independent calibration streams enter this diagnostic."""
    grid = index(p)
    rows = []
    for j in range(4):
        group = grid == j
        rows.append(dict(n=int(group.sum()), rmse=(
            float(np.sqrt(np.mean((p[group]-y[group])**2))) if group.any() else None)))
    return dict(parent=parent, inputs=digest(p.tobytes()), outcomes=digest(y.tobytes()),
                kind="synthetic next-event empirical RMSE by forecast quartile of unit interval",
                threshold=.5, rows=rows)


def bind(report, generation, artifact, real):
    port = c.FeatureBinding(
        encoder_digest=identity([report["parent"], SOURCE, "raw_hidden_q24", report["width"]]),
        weights_digest=report["parent"], generation=generation,
        observation_schema_digest=identity("workflow" if real else "four synthetic lanes"),
        feature_schema_digest=identity(["signed", "observed", "fees", "legal", "complements"]),
        normalization_digest=identity("unit norm paired amplitudes"),
        input_units_digest=identity("binary feedback, normalized price and mask"),
        objective_digest=identity(["diagnostic reward", [.5, 1.5, 1.25, .75]]),
        input_width=32, output_schema_digest=identity(["raw_hidden_q24", report["width"]]),
        output_width=report["width"])
    policy = report["patch"] if generation == 2 else report["parent"]
    head = c.HeadBinding("hcsn.ACT", c.CellRole.ActionProposal, port, identity([policy, ACTIONS]),
                         identity("net reward"), ACTIONS, Q // 2, artifact)
    return port, head


def make_event(report, port, i, t, x, series):
    if i < 8:
        stamp, source = t * 1_000_000, ["simulated", i, t]
    else:
        item = series[i-8]
        stamps = item["timestamps"]
        delta = datetime.fromisoformat(stamps[t]) - datetime.fromisoformat(stamps[0])
        stamp, source = round(1_000_000*delta.total_seconds()), [item["workflow"], item["run_ids"][t]]
    scope = c.EventScope("hepta", "local." + report["size"], identity("advisory research"), f"s{i}")
    return c.EventEnvelope(scope, port, t+1, stamp, stamp+1_000_000, identity(source),
                           digest(x.tobytes()), port.objective_digest)


def compiled_rows(saved, generation):
    params = {}
    for role in FAMILIES:
        changed = generation == 2 and role in ("ACT", "CTRL")
        w = saved["edit_" + role if changed else role + "_w"]
        b = saved[role + "_b"]
        qw = np.array([c.quantize_q24(row.tolist()) for row in w], dtype=np.int64)
        qb = np.asarray(c.quantize_q24(b.tolist()), dtype=np.int64)
        bound = int(abs(qw).max()) * 8 * Q * w.shape[1] + int(abs(qb).max()) * Q
        require(bound < 2**63, "affine accumulator range")
        params[role] = (qw, qb)
    return params


def affine(shared, rows):
    # Reproduce signed truncation of the Rust CellHeadV1 affine rows.
    result = []
    for role, (w, b) in rows.items():
        features = shared.for_cell("hcsn." + role)
        require(features is shared.features_q24, "shared tuple was copied")
        total = w @ np.asarray(features, dtype=np.int64) + Q*b
        q = np.sign(total) * (abs(total) // Q)
        result.append(c.q24_vector(q.tolist()))
    return np.array(result, dtype=np.int64)


def diagnose(act, ctrl, pred, allowed, head, port, table):
    candidates = [c.Candidate(k, "action", bool(ok)) for k, ok in zip(ACTIONS, [True, *allowed])]
    candidates.append(c.Candidate("defer", "abstain", True))
    scores = [0., *act.tolist()]
    k = max((j for j in range(5) if candidates[j].allowed), key=lambda j: scores[j])
    risk = table["rows"][int(index(pred[k-1]))]["rmse"] if k else 0.
    uncertainty = 1. if risk is None else risk
    args = (port, scores, float(ctrl[k-1]) if k else 0., uncertainty, candidates)
    fallback = c.export_cell_head(replace(head, calibration_artifact_digest=None), *args)
    require((fallback.status, fallback.reason, fallback.selected_candidate) ==
            ("abstain", "no_calibration_artifact", "defer"), "undeclared calibration")
    delivered = c.export_cell_head(head, *args)
    require(delivered.authority == "advisory_only" and sum(t[2] for t in delivered.policy_ppm) == 10**6,
            "invalid policy")
    selected = -1 if delivered.status == "abstain" else ACTIONS.index(delivered.selected_candidate)
    require(selected <= 0 or allowed[selected-1], "illegal choice")
    return selected, k, delivered


def consume(report, z, series, table, generation):
    digest_cal = identity(table)
    rows = compiled_rows(z, generation)
    outputs, memories, choices, raw_choices = [], [], [], []
    controls = []
    for i in range(4, 11):
        real = i >= 8
        port, head = bind(report, generation, None if real else digest_cal, real)
        memory = c.PhysicalMemoryBank(4, (1., 60.))
        for t in range(24):
            x = z["x"][i, t]
            event = make_event(report, port, i, t, x, series)
            shared = c.export_shared_readout(event, z["hidden"][i, t].tolist(), CELLS)
            raw = affine(shared, rows)
            vals = dict(zip(FAMILIES, raw / Q))
            representation = c.export_representation(vals["PERC"].tolist(), vals["PRED"].tolist())
            require(representation.prediction_q24 == tuple(raw[FAMILIES.index("PRED")]) and
                    representation.drive_q24 == tuple(raw[FAMILIES.index("PERC")]), "representation")
            selected, preferred, advisory = diagnose(vals["ACT"], vals["CTRL"], vals["PRED"],
                                                      x[12:16], head, port, table)
            if real:
                require(selected == -1 and not advisory.calibration_declared, "real calibration leak")
            if i == 4 and t == 1:
                snapshot = (memory.memory, memory.held_input, memory.clock.previous)
                bad = replace(port, generation=generation + 1)
                invalid = [
                    ("unknown cell", lambda: shared.for_cell("unlisted")),
                    ("wrong generation", lambda: c.export_cell_head(head, bad, (), 0., 0., ())),
                    ("repeat clock", lambda: memory.observe(memory.clock.previous, [0.]*4)),
                    ("scope", lambda: memory.observe(replace(event, scope=replace(
                        event.scope, stream_id="other")), [0.]*4)),
                    ("mixed generation", lambda: memory.observe(replace(event, binding=bad), [0.]*4)),
                    ("partial latent", lambda: c.export_shared_readout(event, [0.], CELLS)),
                    ("duplicate cell", lambda: c.export_shared_readout(event,
                         z["hidden"][i, t].tolist(), CELLS + (CELLS[0],))),
                    ("out of range", lambda: c.quantize_q24([8.01])),
                    ("expired", lambda: replace(event, deadline_micros=0))]
                for name, fn in invalid:
                    expect_refusal(fn)
                    require(snapshot == (memory.memory, memory.held_input, memory.clock.previous),
                            "invalid input advanced temporal state")
                    controls.append(name)
            memories.append(memory.observe(event, vals["PRED"].tolist()))
            outputs.append(raw)
            choices.append(selected)
            raw_choices.append(preferred)
    return dict(scores=np.array(outputs), memory=np.array(memories), choices=np.array(choices),
                preferred=np.array(raw_choices), controls=controls)


def run(folder, destination):
    start = time.perf_counter()
    report, z, series = materialize(folder)
    table = calibrate(report["parent"], z["PRED"][:4].astype(float), z["truth"][:4])
    destination.mkdir(parents=True, exist_ok=False)
    (destination / "calibration.json").write_text(json.dumps(table, indent=2)+"\n")
    records = {}
    for gen in [1, 2, 3]:
        records[gen] = consume(report, z, series, table, gen)
        np.savez(destination / f"g{gen}.npz", **records[gen])
    for name in ["scores", "memory", "choices", "preferred"]:
        require(np.array_equal(records[1][name], records[3][name]), "restore " + name)
    for i, role in enumerate(FAMILIES):
        same = np.array_equal(records[1]["scores"][:, i], records[2]["scores"][:, i])
        require(same == (role not in ("ACT", "CTRL")), "unexpected edit impact")
    require(np.array_equal(records[1]["memory"], records[2]["memory"]), "memory changed")
    out = dict(capture=report, consumer_sha256=SOURCE, synthetic_calibration=table,
               calibration_digest=identity(table), generation_profiles=[1, 2, 3],
               synthetic_per_generation=96, real_per_generation=72, per_event_consumers=7,
               negative_controls_each_generation=records[1]["controls"],
               elapsed_consumer_seconds=time.perf_counter()-start)
    (destination / "consumer.json").write_text(json.dumps(out, indent=2)+"\n")
    print(report["size"], out["elapsed_consumer_seconds"], flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("sizes", nargs="+")
    args = cli.parse_args()
    for size in args.sizes:
        run(args.capture / size, args.out / size)
