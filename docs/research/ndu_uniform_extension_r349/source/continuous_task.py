"""SOURCE_ONLY continuous synthetic public task; no module-level experiment.

The scalar is the complete state of this time-homogeneous synthetic task, with no
finite horizon or resource cap. This is not a state abstraction of natural media.
One joint outcome index drives the whole successor. No implicit modal resampling.
"""
from fractions import Fraction as F

ACTION_NAMES = ("a0", "a1", "a2")
JOINT_COUNTS = (1, 3, 3, 1)
CRITIC_NAMES = ("baseline", "candidate")


def state(value):
    if not isinstance(value, F) and type(value) is not int:
        raise TypeError("exact rational state only")
    value = F(value)
    if not 0 <= value <= 1:
        raise ValueError("public state outside [0,1]")
    return value


def successor(value, action, joint_index):
    value = state(value)
    if action not in ACTION_NAMES or type(joint_index) is not int or not 0 <= joint_index < 4:
        raise ValueError("fixed legal action/joint outcome")
    number = ACTION_NAMES.index(action)
    return value / 2 + F(number, 8) + F(joint_index, 12)


def total_cost(action):
    if action not in ACTION_NAMES:
        raise ValueError("legal action")
    return F(2 + ACTION_NAMES.index(action), 32)


def stop(value):
    value = state(value)
    return -(1 - value) ** 2


def critic(name, value):
    value = state(value)
    if name == "baseline":
        return stop(value)
    if name == "candidate":
        return -(1 - value) / 2 - F(1, 4)
    raise ValueError("two predeclared frozen function approximators")


def nearest_anchor(value):
    value = state(value)
    # Deterministic smaller-index tie; use all nine anchors, no data-dependent mesh.
    return min(range(9), key=lambda j: (abs(value - F(j, 8)), j))


def sample_joint_index(rng, work):
    # Future runner must persist each returned index and any incomplete prefix.
    # This gate charges once before the only random draw; it does not resample.
    work.hit("continuous_joint_sample")
    word = rng.getrandbits(3)
    if type(word) is not int or not 0 <= word < 8:
        raise ValueError("exact three-bit draw")
    return 0 if word == 0 else 1 if word <= 3 else 2 if word <= 6 else 3
