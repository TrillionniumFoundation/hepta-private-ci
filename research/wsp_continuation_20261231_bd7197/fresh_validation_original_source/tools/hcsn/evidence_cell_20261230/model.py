"""Two authored continuous evidence cells. Construction accepts no data or labels."""
import math

import numpy as np

from ..direct_stem_20261227.upstream.config import HCSNConfig, parameter_manifest
from ..leased_stem_20261230.model import Stem, affine_coefficients


DURATIONS = {"fast": .5, "slow": .05}
CONTRACT = "authored-binary-evidence-margin-v1"
FROZEN_MODEL_SHA256 = "9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b"


def make_cell(profile, *, backend="numpy", parent=None):
    """Fill every parameter explicitly; only four time biases differ by profile."""
    duration = DURATIONS[profile]
    heads = {name: dict(kind="mse", dim=4)
             for name in ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")}
    config = HCSNConfig(width=4, layers=1, input_dim=32, heads=heads,
                        dt_min=.02, dt_max=1., rms_eps=1e-6,
                        initial_boundary=.5, initial_ready=.5, residual_scale=1.)
    core = {spec["name"]: np.zeros(spec["shape"], dtype="<f4")
            for spec in parameter_manifest(config) if not spec["name"].startswith("heads.")}
    core["input_projection.weight"][0, 0] = 1.
    core["input_projection.bias"][1] = 1.
    core["blocks.0.drive.weight"][0, 0] = .25
    core["blocks.0.drive.weight"][1, 0] = -.25
    core["blocks.0.out.weight"][2, 0] = np.float32(1/3)
    core["blocks.0.out.weight"][3, 1] = np.float32(1/3)
    probability = (duration-config.dt_min)/(config.dt_max-config.dt_min)
    core["blocks.0.time.bias"][:] = np.float32(math.log(probability/(1-probability)))
    readout = np.zeros((28, 11), dtype="<f4")
    for even in (8, 12, 20):  # PRED, CTRL, ACT: negative and positive class scores.
        readout[even, 2:4] = (-1., 1.)
        readout[even+1, 2:4] = (1., -1.)
    return Stem(config, core, readout, np.ones(1), np.ones(1),
                backend=backend, parent=parent, contract=CONTRACT, exact_receipt=False)


def make_pair():
    fast = make_cell("fast")
    return {"fast": fast, "slow": make_cell("slow", parent=fast.identity)}


def duration_report(cell, profile):
    """The stored F32 bias, rather than its requested decimal, defines actual dt."""
    q = affine_coefficients(np.zeros(4), cell.core["blocks.0.time.bias"].astype(np.float64),
                            cell.config.dt_min, cell.config.dt_max)
    return dict(requested_duration=DURATIONS[profile],
                stored_time_bias=cell.core["blocks.0.time.bias"].tolist(),
                actual_duration=q["dt"].tolist(), boundary_decay=q["db"].tolist())


def edit_relation(cells):
    fast, slow = cells["fast"], cells["slow"]
    changed = {key: (slow.core[key].astype(np.float64)-fast.core[key]).tolist()
               for key in fast.core if not np.array_equal(fast.core[key], slow.core[key])}
    if set(changed) != {"blocks.0.time.bias"}:
        raise AssertionError("the declared differentiation must change only time.bias")
    if (fast.config_json != slow.config_json or fast.contract != slow.contract
            or not np.array_equal(fast.readout, slow.readout)
            or not np.array_equal(fast.rates, slow.rates)
            or not np.array_equal(fast.memory_weights, slow.memory_weights)):
        raise AssertionError("all other numerical contracts must remain identical")
    return dict(parent_model=fast.identity, child_model=slow.identity,
                changed_core_parameters=changed, sample_or_label_used=False,
                optimization_steps=0, interpretation="A prescribed time-scale edit, not learned specialization.")
