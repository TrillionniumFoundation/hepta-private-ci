"""Explicit v2 generator: initial event is random, never a privileged WRITE.

New streams and shape contract; the frozen original generator is untouched.
Family identifiers and event truth are evaluator-only, never policy arguments.
"""
import numpy as np
from original.observations import _rng, measured_q24

FAMILIES = ("hold_suffix_iid", "hold_suffix_shared", "mixed_iid", "mixed_shared",
            "noise_shift_iid", "noise_shift_shared")
OOD_FAMILIES = ("drift_step_shared", "drift_ramp_shared")


def world_data(seed, family, episodes, horizon):
    if family not in FAMILIES + OOD_FAMILIES or not 1 <= episodes <= 64 or not 1 <= horizon <= 512:
        raise ValueError("v2 generator domain")
    shape = (episodes, horizon)
    payload = _rng(seed, 4101).integers(-2048, 2049, size=shape, dtype=np.int16)
    u = _rng(seed, 4102).random(shape)
    event = np.where(u < .70, 0, np.where(u < .95, 1, 2)).astype(np.uint8)
    if family.startswith("hold_suffix"):
        event[:, 1:] = 0  # initial event retains the same random mixed law
    sensor = _rng(seed, 4103).uniform(-1., 1., shape + (4,))
    nuisance = _rng(seed, 4104).uniform(-1., 1., shape)
    if family.endswith("shared"):
        nuisance = np.broadcast_to(nuisance[:, :1], shape).copy()
    nuisance_amplitude, sensor_amplitude = (1., .75) if family.startswith("noise_shift") else (.5, .5)
    nuisance *= nuisance_amplitude
    if family == "drift_step_shared":
        nuisance[:, horizon // 2:] *= -1
    if family == "drift_ramp_shared":
        end = _rng(seed, 4105).uniform(-.5, .5, size=(episodes, 1))
        fraction = np.linspace(0., 1., horizon)[None, :]
        nuisance = nuisance * (1 - fraction) + end * fraction
    return {"observation_q24": measured_q24(event, nuisance, sensor * sensor_amplitude),
            "payload_code": payload, "event": event}


def combined_world(seed, families, episodes, horizon):
    parts = [world_data(seed, family, episodes, horizon) for family in families]
    return {key: np.concatenate([part[key] for part in parts], axis=0) for key in parts[0]}
