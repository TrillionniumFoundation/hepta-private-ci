"""Construct two full laws with identical C/J but different next event rates.

This is a counterexample to two-observable Markov closure, not to using the
observables as messages while retaining the complete active/age state.
"""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "implicit_dual"))
from controller import Controller
from dense_oracle import transition


def main():
    controller = Controller()
    values, _ = controller.fields(0.)
    step, active_event, _ = transition(0., controller.dt)
    event = np.r_[active_event, np.zeros(controller.age)]
    constraints = np.vstack((np.ones(len(step)), values.T))
    _, singular_values, right = np.linalg.svd(constraints, full_matrices=True)
    null = right[len(singular_values):].T
    direction = null @ (null.T @ event)
    direction /= np.max(np.abs(direction))
    uniform = np.ones(len(step)) / len(step)
    left = uniform + .9 / len(step) * direction
    right = uniform - .9 / len(step) * direction
    result = dict(
        schema="hcsn.dual-observable-nonclosure.v1",
        control=0., discount=controller.discount, dt=controller.dt,
        same_channels_max_error=float(np.max(np.abs(left@values-right@values))),
        difference_channels_residual=float(np.max(np.abs((left-right)@values))),
        same_mass_error=float(abs(left.sum()-right.sum())),
        left_next_event_probability=float(left@event),
        right_next_event_probability=float(right@event),
        probability_difference=float((left-right)@event),
        minimum_probability=float(min(left.min(), right.min())),
        constraint_singular_values=singular_values.tolist(),
        left_law=left.tolist(), right_law=right.tolist(),
        scope="Same full-law C/J at fixed control; the two observables do not determine next event probability",
        source_sha256={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                       for name in ("reproduce_nonclosure.py", "implicit_dual/controller.py", "implicit_dual/dense_oracle.py")},
    )
    if result["same_channels_max_error"] > 1e-13 or result["minimum_probability"] < 0:
        raise ArithmeticError("Invalid probability-law construction")
    if result["probability_difference"] < .004:
        raise ArithmeticError("Counterexample separation lost")
    output = HERE / "dual_observable_nonclosure.json"
    output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("left_law", "right_law")}))


if __name__ == "__main__":
    main()
