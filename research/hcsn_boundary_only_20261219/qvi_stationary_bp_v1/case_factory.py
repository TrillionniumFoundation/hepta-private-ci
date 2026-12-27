"""Predeclared old-data development and future source-frozen synthetic cases."""

import copy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import tarfile
import time

import numpy as np

from stationary_bp import modules


OLD_ARCHIVE_SHA = "174d9e5eb963d1a3c12a994c92951774199e99f21c7ed085a093b0806bc7c1a8"
OLD_MEMBER = "run_002/REPLAY_RAW.json"


def inverse_center_interval(physical, boundary):
    _, slopes = modules()
    arithmetic = slopes.engine.Arithmetic(96)
    point = arithmetic.point
    H, lam, q, eps, _ = slopes.engine._geometry(arithmetic, physical, Decimal(0))
    y = (lam * (H-point(boundary))).positive()
    return (point(boundary)+point(physical["drift"])/point(physical["discount"])+1/lam
        +point(physical["discount"])*point(physical["event_cost"])/(point(physical["reward_slope"])*eps)
        -q*slopes.engine._surplus(y)/(lam*eps))


def constructed(physics, W, boundary, label, metadata):
    inputs, intervals = [], []
    for i, physical in enumerate(physics):
        center = inverse_center_interval(physical, boundary[i])
        for weight, value in zip(W[i], boundary):
            center = center-center.a.point(float(weight))*center.a.point(float(value))
        midpoint = center.a.near.divide(center.a.near.add(center.low, center.high), Decimal(2))
        inputs.append(float(midpoint))
        intervals.append(center.strings())
    n = len(physics)
    request = {"physics": physics, "inputs": inputs, "weights": np.asarray(W).tolist(), "bias": [0.]*n,
               "candidate": list(map(float, boundary)), "boundary_tolerance": 1e-12,
               "jvp_vector": [(-1.)**i*(i+1)/2 for i in range(n)],
               "vjp_vector": [(-1.)**i/(i+1) for i in range(n)]}
    metadata.append({"label": label, "construction_eta_intervals": intervals,
                     "interval_inverse_evaluations": n, "root_solves": 0})
    return {"label": label, "request": request, "expected_accepted": True}


def controls(base):
    cases = []
    for name in ("wrong_boundary", "noncontractive", "wrong_jacobian", "unavailable_jacobian_budget", "unavailable_vjp_budget"):
        request = copy.deepcopy(base["request"])
        n = len(request["physics"])
        if name == "wrong_boundary":
            request["candidate"][0] += .1
        elif name == "noncontractive":
            request["weights"][0] = [1.] + [0.]*(n-1)
        elif name == "wrong_jacobian":
            request["jacobian_candidate"] = [[0.]*n for _ in range(n)]
        elif name == "unavailable_jacobian_budget":
            request["jacobian_tolerance"] = 1e-30
        else:
            request["vjp_tolerance"] = 1e-30
        cases.append({"label": "negative/"+name, "request": request, "expected_accepted": False})
    return cases


def development():
    started = time.perf_counter()
    path = Path(__file__).resolve().parent.parent / "qvi_numerics_v2/network_evidence/network_enclosure_development_v1.tar.gz"
    if hashlib.sha256(path.read_bytes()).hexdigest() != OLD_ARCHIVE_SHA:
        raise ValueError("Old network observations changed")
    with tarfile.open(path) as archive:
        raw = archive.extractfile(OLD_MEMBER).read()
    cases = []
    for row in json.loads(raw)["validations"]:
        if row["tag"] not in ("before_keep_prediction_0", "before_new_prediction", "after_new_prediction"):
            continue
        old = row["validation"]["request"]
        request = {key: copy.deepcopy(old[key]) for key in ("physics", "inputs", "weights", "bias", "candidate")}
        n = len(request["physics"])
        request.update({"jvp_vector": [(-1.)**i*(i+1)/2 for i in range(n)],
                        "vjp_vector": [(-1.)**i/(i+1) for i in range(n)]})
        cases.append({"label": row["case"]+"/"+row["tag"], "request": request, "expected_accepted": True})
    metadata = []
    physical = copy.deepcopy(cases[0]["request"]["physics"][0])
    W = [[.2, -.1], [.1, .15]]
    for name, gap in (("near_seam", 0.), ("immediate_cycle", -.5)):
        boundary = [physical["reset_level"]-gap]*2
        cases.append(constructed([copy.deepcopy(physical) for _ in range(2)], W, boundary, name, metadata))
    cases += controls(cases[0])
    return cases, {"mode": "old-data development plus predeclared structural and negative controls",
        "old_archive_sha256": OLD_ARCHIVE_SHA, "old_member": OLD_MEMBER,
        "old_member_sha256": hashlib.sha256(raw).hexdigest(), "old_network_requests": 18,
        "construction": metadata, "generation_seconds": time.perf_counter()-started,
        "new_random_samples": 0}, raw


def qualification(protocol):
    started = time.perf_counter()
    rng = np.random.default_rng(protocol["qualification_seed"])
    cases, metadata = [], []
    for count in protocol["dimensions"]:
        for norm in protocol["row_norm_targets"]:
            for regime in protocol["regimes"]:
                physics = [{"drift": float(rng.uniform(-.2, .2)), "diffusion": float(rng.uniform(.3, .7)),
                    "discount": float(rng.uniform(.5, 1.2)), "refractory": float(rng.uniform(.2, .6)),
                    "reset_level": float(rng.uniform(.5, 1.5)), "reward_slope": float(rng.uniform(.8, 1.6)),
                    "event_cost": float(rng.uniform(.02, .15))} for _ in range(count)]
                W = rng.uniform(-1, 1, (count, count))
                W *= norm/np.sum(np.abs(W), axis=1)[:, None]
                boundary = [p["reset_level"] + (0. if regime == "near_seam" else
                            float(rng.uniform(.1, .5))*(1 if regime == "immediate_cycle" else -1)) for p in physics]
                label = f"n{count}/k{norm}/{regime}"
                case = constructed(physics, W, boundary, label, metadata)
                case["request"].update({"jvp_vector": rng.uniform(-1, 1, count).tolist(),
                                        "vjp_vector": rng.uniform(-1, 1, count).tolist()})
                cases.append(case)
    cases += controls(cases[0])
    return cases, {"mode": "source-frozen qualification synthetic family", "seed": protocol["qualification_seed"],
                   "construction": metadata, "generation_seconds": time.perf_counter()-started}, None
