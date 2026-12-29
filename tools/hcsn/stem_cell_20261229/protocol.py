"""Frozen finite control contracts for direct construction and qualification.

The labels describe known rules. They do not claim semantic generalization.
No holdout outcome is supplied to the parameter-field solver.
"""

from dataclasses import asdict
import hashlib
import json

from .model import Event, FEATURE_NAMES


EDITABLE_ROLES = ("Decision", "ActionProposal")


def cases():
    result = []
    for horizon in (19.3, 23.7, 29.1):
        for recovery in (1.2, 1.7, 2.2):
            for risk, action in ((1., "WAIT"), (0., "ACT")):
                events = [Event(risk=risk, evidence=0., dt=horizon),
                          Event(risk=0., evidence=0., dt=recovery)]
                result.append(dict(name=f"history-{horizon}-{recovery}-{risk}",
                                   group="history", expected_before=action,
                                   expected_after=action, events=[asdict(x) for x in events]))
    for horizon in (9., 17., 31.):
        for uncertainty in (.51, .6, .7):
            events = [Event(risk=0., evidence=0., dt=horizon),
                      Event(risk=0., evidence=0., uncertainty=uncertainty, dt=.17)]
            result.append(dict(name=f"uncertainty-{horizon}-{uncertainty}",
                               group="new_rule", expected_before="ACT", expected_after="OBSERVE",
                               events=[asdict(x) for x in events]))
    return result


def protocol():
    value = dict(schema="hepta.hcsn.stem.qualification.v1", cases=cases(),
                 rule=dict(roles=EDITABLE_ROLES, output_index=2,
                           coefficient="uncertainty", old_value=1., new_value=2.,
                           construction="write explicit operator on the coordinate basis"),
                 feature_names=FEATURE_NAMES,
                 budgets=dict(hia_max_abs_state_error=2e-5, hia_max_abs_head_error=4e-5,
                              gpu_float64_max_abs_error=1e-10, gpu_float32_max_abs_error=3e-5,
                              minimum_new_rule_passes=9, minimum_old_task_passes=18,
                              maximum_protected_weight_drift=4e-10),
                 optimizer_steps=0,
                 limits=["27 structured finite tasks", "known numerical rule targets",
                         "no raw language, image, audio, or device observations",
                         "no autonomous discovery of the new rule"])
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    value["sha256"] = hashlib.sha256(encoded).hexdigest()
    return value
