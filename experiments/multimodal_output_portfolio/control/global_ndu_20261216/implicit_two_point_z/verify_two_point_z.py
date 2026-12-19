"""Exact finite two-point implicit BSDE reference; no stochastic/model execution."""
import hashlib
import json
import os
from fractions import Fraction as F
from pathlib import Path
import resource
import sys
import time

start = time.monotonic()
assert sys.platform == "linux" and sys.version_info[:3] == (3, 12, 16)
assert sys.flags.isolated and sys.dont_write_bytecode and sys.flags.optimize == 0
resource.setrlimit(resource.RLIMIT_CPU, (2, 3))
resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_FSIZE, (128 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
os.nice(15)
alpha, eta, dt = F(1, 4), F(1, 2), F(1)
den = 1 + alpha * dt

def exact(value):
    return str(value.numerator) + "/" + str(value.denominator)

def children(theta):
    return 1 + F(11, 10) * theta, -F(9, 10) * theta

def backward(theta):
    plus, minus = children(theta)
    mean = (plus + minus) / 2
    z = (plus - minus) / 2
    y = (mean - eta * z * z / 2) / den
    return plus, minus, mean, z, y

def polynomial(theta):
    return F(7, 20) - F(3, 25) * theta - theta * theta / 5

rows = []
for theta in (F(-1, 16), F(-3, 400), F(0), F(1, 200), F(1, 16)):
    plus, minus, mean, z, y = backward(theta)
    assert y == mean + (-alpha * y - eta * z * z / 2) * dt
    assert (plus + minus) / 2 == mean
    assert (plus - minus) / 2 == z
    assert y == polynomial(theta)
    weights = ((F(1, 2) - eta * z / 2) / den,
               (F(1, 2) + eta * z / 2) / den)
    assert min(weights) >= 0 and sum(weights) == F(4, 5)
    derivative = weights[0] * F(11, 10) - weights[1] * F(9, 10)
    assert derivative == -F(3, 25) - F(2, 5) * theta
    h = F(1, 8192)
    if theta == -F(1, 16):
        difference = (-3 * y + 4 * backward(theta + h)[-1] - backward(theta + 2 * h)[-1]) / (2 * h)
    elif theta == F(1, 16):
        difference = (3 * y - 4 * backward(theta - h)[-1] + backward(theta - 2 * h)[-1]) / (2 * h)
    else:
        difference = (backward(theta + h)[-1] - backward(theta - h)[-1]) / (2 * h)
    assert difference == derivative
    swapped_z = (minus - plus) / 2
    assert (mean - eta * swapped_z * swapped_z / 2) / den == y
    rows.append({"theta": exact(theta), "mean": exact(mean), "z": exact(z),
                 "value": exact(y), "weights": [exact(v) for v in weights],
                 "derivative": exact(derivative)})

true_gradient = -F(3, 25)
omitted_gradient = F(1, 10) / den
rate = F(1, 16)
true_step = rate * true_gradient
omitted_step = rate * omitted_gradient
true_gain = backward(true_step)[-1] - backward(F(0))[-1]
omitted_gain = backward(omitted_step)[-1] - backward(F(0))[-1]
assert true_step == -F(3, 400) and omitted_step == F(1, 200)
assert abs(true_step) <= F(1, 16) and abs(omitted_step) <= F(1, 16)
assert true_gain == F(711, 800000) > 0
assert omitted_gain == -F(121, 200000) < 0

# Exact finite-change failure outside the monotonicity domain, not a floating derivative.
def outside(plus):
    mean, z = plus / 2, plus / 2
    return (mean - eta * z * z / 2) / den
outside_increment = outside(F(501, 100)) - outside(F(5))
assert outside_increment == -F(201, 200000) < 0

source = Path(__file__).read_bytes()
result = {
    "schema": "ndu-two-point-implicit-z-exact-v1",
    "scope": "A fixed finite Bernoulli implicit BSDE scheme; not a continuous BSDE solver, real model or population experiment.",
    "source_sha256": hashlib.sha256(source).hexdigest(),
    "python": sys.version.split()[0],
    "isolated": bool(sys.flags.isolated),
    "bytecode_disabled": bool(sys.dont_write_bytecode),
    "groups": 3,
    "parameter_points": 5,
    "rows": rows,
    "true_gradient": exact(true_gradient),
    "omitted_g_z_gradient": exact(omitted_gradient),
    "learning_rate": exact(rate),
    "true_step": exact(true_step),
    "omitted_step": exact(omitted_step),
    "true_gain": exact(true_gain),
    "omitted_gain": exact(omitted_gain),
    "outside_domain_increase_in_child_value": "1/100",
    "outside_domain_change_in_parent_value": exact(outside_increment),
    "all_checks_passed": True,
    "accepted_real_candidate": False,
    "new_rng_calls": 0,
    "model_forward_calls": 0,
    "training_steps": 0,
    "child_processes": 0,
    "resource_observation": {
        "cpu_soft_hard": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "as_soft_hard": list(resource.getrlimit(resource.RLIMIT_AS)),
        "fsize_soft_hard": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "core_soft_hard": list(resource.getrlimit(resource.RLIMIT_CORE)),
        "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0),
        "process_cpu_seconds": time.process_time(),
        "max_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "elapsed_before_serialization_seconds": time.monotonic() - start,
    },
}
output = Path(sys.argv[1])
with output.open("x", encoding="utf-8") as stream:
    json.dump(result, stream, ensure_ascii=False, indent=2)
    stream.write("\n")
print(json.dumps({"result": str(output), "groups": 3, "all_checks_passed": True}))
