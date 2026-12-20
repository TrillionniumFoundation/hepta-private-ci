"""Finite-event recursive utility and its adjoint, in double precision.

This differentiable reference uses a fixed observable graph. It does not
differentiate a quantizer, compile a policy, or invoke a model. Costs already
included at a leaf must not be charged again at an interior node.
"""
from dataclasses import dataclass
from math import exp, frexp, fsum, isfinite, ldexp, nextafter, inf
from typing import Mapping


@dataclass(frozen=True)
class Profile:
    alpha: float = 0.0
    beta: float = 0.0
    cubic: float = 0.0
    dt: float = 0.125

    def validate(self):
        if not isfinite(self.alpha) or not 0 <= self.alpha <= 0.5:
            raise ValueError("alpha must lie in [0, 1/2]")
        for x in (self.beta, self.cubic, self.dt):
            if not isfinite(x) or not 0 <= x <= 1e6:
                raise ValueError("bounded nonnegative numeric profile required")


@dataclass(frozen=True)
class LocalValue:
    value: float
    probabilities: tuple[float, ...]
    child_gradient: tuple[float, ...]
    weight_gradient: tuple[float, ...]
    logit_gradient: tuple[float, ...]
    profile_gradient: Mapping[str, float]
    mean: float
    variance: float
    implicit_residual: float


def softmax(logits):
    logits = tuple(float(x) for x in logits)
    if not logits or len(logits) > 512 or not all(isfinite(x) for x in logits):
        raise ValueError("one to 512 finite logits required")
    top = max(logits)
    unnormalized = tuple(exp(x - top) for x in logits)
    total = fsum(unnormalized)
    return tuple(x / total for x in unnormalized)


def _divide_by_product(numerator, left, right):
    if numerator == 0:
        return 0.0
    m, e = frexp(numerator)
    lm, le = frexp(left)
    rm, re = frexp(right)
    try:
        value = ldexp(m / (lm * rm), e - le - re)
    except OverflowError as error:
        raise ArithmeticError("weight derivative exceeds binary64 range") from error
    if not isfinite(value):
        raise ArithmeticError("nonfinite weight derivative")
    return value


def local_value(children, weights, profile=Profile()):
    """Return R and derivatives, including changes in the probability law.

    weights are normalized internally. weight_gradient differentiates these
    unnormalized nonnegative weights. logit_gradient differentiates logits
    whose softmax equals the returned probabilities. At zero weight the
    weight derivative denotes the one-sided feasible extension.
    """
    profile.validate()
    x, w = tuple(map(float, children)), tuple(map(float, weights))
    if not x or len(x) > 512 or len(x) != len(w):
        raise ValueError("matching one to 512 children and weights required")
    if not all(isfinite(v) and 0 <= v <= 1 for v in x):
        raise ValueError("child utilities must lie in [0, 1]")
    if not all(isfinite(v) and v >= 0 for v in w):
        raise ValueError("finite nonnegative weights required")
    try:
        total = fsum(w)
    except OverflowError as error:
        raise ValueError("weight mass exceeds binary64 range") from error
    if not isfinite(total) or total <= 0:
        raise ValueError("positive finite weight mass required")
    q = tuple(v / total for v in w)
    mean = fsum(p * v for p, v in zip(q, x))
    variance = fsum(p * (v - mean) ** 2 for p, v in zip(q, x))
    rhs = mean - profile.alpha * variance
    if not isfinite(rhs) or rhs < 0:
        raise ArithmeticError("invalid bounded mean-variance calculation")
    a, b = 1 + profile.dt * profile.beta, profile.dt * profile.cubic
    if rhs == 0:
        y = 0.0
    elif b == 0:
        y = rhs / a
    else:
        low, high = 0.0, rhs / a
        if high == 0:
            raise ArithmeticError("positive implicit root below binary64 range")
        def polynomial(point):
            return point * (a + b * point * point)
        if polynomial(high) < rhs:
            high = nextafter(high, inf)
        for _ in range(96):
            middle = low + (high - low) / 2
            if middle == low or middle == high:
                break
            observed = polynomial(middle)
            if observed == rhs:
                low = high = middle
                break
            if observed < rhs:
                low = middle
            else:
                high = middle
        y = min((low, high), key=lambda point: abs(polynomial(point) - rhs))
        if y == 0:
            raise ArithmeticError("positive implicit root not resolved in binary64")
    if rhs > 0 and y == 0:
        raise ArithmeticError("positive utility below binary64 range")
    slope = a + 3 * b * y * y
    child = tuple(p * (1 - 2 * profile.alpha * (v - mean)) / slope
                  for p, v in zip(q, x))
    influence = tuple(v - profile.alpha * v * v +
                      2 * profile.alpha * mean * v for v in x)
    center = fsum(p * v for p, v in zip(q, influence))
    normalized_weights = tuple(_divide_by_product(v - center, total, slope) for v in influence)
    logits = tuple(p * (v - center) / slope for p, v in zip(q, influence))
    parameters = {
        "alpha": -variance / slope,
        "beta": -profile.dt * y / slope,
        "cubic": -profile.dt * y ** 3 / slope,
        "dt": -(profile.beta * y + profile.cubic * y ** 3) / slope,
    }
    if not all(isfinite(v) for v in (y, *child, *normalized_weights, *logits, *parameters.values())):
        raise ArithmeticError("nonfinite utility derivative")
    return LocalValue(y, q, child, normalized_weights, logits, parameters,
                      mean, variance, a * y + b * y ** 3 - rhs)


@dataclass(frozen=True)
class Leaf:
    value: float


@dataclass(frozen=True)
class Branch:
    children: tuple[str, ...]
    weights: tuple[float, ...]
    profile: Profile = Profile()


@dataclass(frozen=True)
class TreeValue:
    value: float
    values: Mapping[str, float]
    node_adjoint: Mapping[str, float]
    terminal_gradient: Mapping[str, float]
    weight_gradient: Mapping[str, tuple[float, ...]]
    logit_gradient: Mapping[str, tuple[float, ...]]
    profile_gradient: Mapping[str, Mapping[str, float]]
    max_implicit_residual: float


def evaluate(nodes: Mapping[str, Leaf | Branch], root: str):
    """Accumulate all uses in one fixed finite DAG.

    A reused node must denote the same observable continuation problem. This
    routine cannot prove that information equivalence for its caller. Shared
    neural parameters require a further Jacobian contraction.
    """
    if not 0 < len(nodes) <= 4096 or root not in nodes:
        raise ValueError("bounded nonempty graph and existing root required")
    marked, order, edges = {}, [], 0
    stack = [(root, False)]
    while stack:
        name, expanded = stack.pop()
        if name not in nodes:
            raise ValueError("missing child")
        if expanded:
            marked[name] = 2
            order.append(name)
            continue
        mark = marked.get(name, 0)
        if mark == 2:
            continue
        if mark == 1:
            raise ValueError("cycle in continuation graph")
        node = nodes[name]
        marked[name] = 1
        stack.append((name, True))
        if isinstance(node, Branch):
            if len(node.children) != len(node.weights) or not 0 < len(node.children) <= 512:
                raise ValueError("branch shape")
            edges += len(node.children)
            if edges > 131072:
                raise ValueError("edge bound")
            stack.extend((child, False) for child in reversed(node.children))
        elif not isinstance(node, Leaf):
            raise TypeError("Leaf or Branch required")
    values, locals_ = {}, {}
    for name in order:
        node = nodes[name]
        if isinstance(node, Leaf):
            value = float(node.value)
            if not isfinite(value) or not 0 <= value <= 1:
                raise ValueError("terminal utility domain")
            values[name] = value
        else:
            local = local_value([values[c] for c in node.children], node.weights, node.profile)
            values[name], locals_[name] = local.value, local
    adjoint = dict.fromkeys(order, 0.0)
    adjoint[root] = 1.0
    weights, logits, parameters = {}, {}, {}
    for name in reversed(order):
        node = nodes[name]
        if isinstance(node, Branch):
            scale, local = adjoint[name], locals_[name]
            for child, derivative in zip(node.children, local.child_gradient):
                adjoint[child] += scale * derivative
            weights[name] = tuple(scale * v for v in local.weight_gradient)
            logits[name] = tuple(scale * v for v in local.logit_gradient)
            parameters[name] = {k: scale * v for k, v in local.profile_gradient.items()}
    terminals = {n: adjoint[n] for n in order if isinstance(nodes[n], Leaf)}
    residual = max((abs(v.implicit_residual) for v in locals_.values()), default=0.0)
    return TreeValue(values[root], values, adjoint, terminals, weights, logits,
                     parameters, residual)


# The exact 8,999-byte reviewed adjoint above is the only embedded executable
# dependency. ZIP model/tree originals below are hashed provenance, never code.
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import zipfile
from fractions import Fraction

TASK = "ndu-colab-shared-policy-ndu-training-v1"
RUN_ID = "ndu-colab-shared-policy-range-normalized-v1"
SCHEMA = "hepta.shared-policy-ndu-training.range-normalized.v1"
MODES = ("text", "image", "audio", "video")
DIMS = (16448, 3072, 16000, 12288)
CHECKPOINT = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR_CHECKPOINT = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
BUNDLE_NAME = "original_inputs_v2.zip"
BUNDLE_BYTES = 670503
BUNDLE_SHA = "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"
CONTRACT_BYTES = 4380
CONTRACT_SHA = "97ca5105f9b2ca1ebaff2df0c59975cc9a1e4bb6f740c5f7c1646413ee415fe6"
ADJOINT_BYTES = 8999
ADJOINT_SHA = "25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71"
POLICY_SHA = "dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d"
OUTPUT_NAMES = ("ADMISSION.json", "GRADIENT_CHECK.json", "TRACE.json",
                "CANDIDATES.json", "RESULT.json")
ITERATIONS = 96
QUALITY_MARGIN = 1e-10
PROFILE_NAMES = ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")
TRAIN_PROFILES = ("mean", "implicit_cubic_q8over9")
PROFILES = {"mean": Profile(),
            "recursive_mean_variance": Profile(alpha=0.25),
            "implicit_cubic_q8over9": Profile(alpha=0.25, beta=1.0,
                                               cubic=0.125, dt=0.125)}
Q32 = 1 << 32
METHOD_SPEC = {
    "name": "exact-complete-support-range-normalized-constraints-v1",
    "scale": "s_cm=max_73 Q_cm-min_73 Q_cm, computed as Fraction",
    "centered_leaf": "Fraction(Q_i-kappa_cm)/s_cm, then one float conversion",
    "normalized_residual": "physical expectation of centered_leaf",
    "constant_rows": "exactly feasible constants inactive; zero quality gradient",
    "lagrangian": "(1/8)*sum_c(U_c+sum_m(lambda_normalized_cm*C_normalized_cm))",
    "dual_per_request_normalized_residual_step": 4.0,
    "normalized_dual_cap": 128.0,
    "raw_equivalent_dual_cap": "128/s_cm for positive scales",
    "raw_equivalent_residual_step": "4/(s_cm*s_cm) for positive scales",
    "raw_quality_margin_and_selection_unchanged": True,
    "new_preconditioner_not_same_raw_multiplier_cap_or_trajectory": True,
}
COUNTERS = {"checks": 0, "cohort_evaluations": 0,
            "shared_policy_node_forwards": 0, "recursive_root_evaluations": 0,
            "adam_updates": 0, "dual_row_updates": 0,
            "finite_difference_evaluations": 0, "integer_node_allocations": 0}
WRITTEN = {}
PROCESS_BIRTH = None
APPLICATION_START = time.monotonic()


class BudgetLimit(RuntimeError):
    pass


def require(ok, reason):
    COUNTERS["checks"] += 1
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def unique_pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def fraction(value):
    require(type(value) is list and len(value) == 2
            and all(type(v) is str for v in value), "rational_pair")
    numerator, denominator = map(int, value)
    require(denominator > 0 and max(abs(numerator).bit_length(),
                                   denominator.bit_length()) <= 256,
            "bounded_rational")
    return Fraction(numerator, denominator)


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def exact_sign(value):
    return (value > 0) - (value < 0)


def raw_file(path, cap):
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts
            and not any(p.is_symlink() for p in (path, *path.parents)), "physical_path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= cap, "bounded_regular_file")
        body = handle.read(cap + 1)
        after = os.fstat(handle.fileno())
    final = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode")
    require(len(body) == before.st_size <= cap
            and all(getattr(before, k) == getattr(after, k) == getattr(final, k)
                    for k in fields), "file_changed_during_read")
    return body


def elapsed():
    # Linux /proc start ticks and CLOCK_BOOTTIME include prefix/bootstrap time.
    if PROCESS_BIRTH is None:
        return time.monotonic() - APPLICATION_START
    return time.clock_gettime(time.CLOCK_BOOTTIME) - PROCESS_BIRTH


def budget():
    if time.process_time() > 32.0 or elapsed() > 45.0:
        raise BudgetLimit("single_run_cpu32_or_wall45")
    if COUNTERS["cohort_evaluations"] > 240:
        raise BudgetLimit("cohort_evaluation_cap")


def on_alarm(signum, frame):
    raise BudgetLimit("alarm58")


def save(name, value):
    require(name in OUTPUT_NAMES and name not in WRITTEN, "create_only_output_name")
    body = canonical(value)
    if len(body) > 1 << 20 or sum(v["bytes"] for v in WRITTEN.values()) + len(body) > 3 << 20:
        raise BudgetLimit("output_byte_cap")
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as handle:
        require(handle.write(body) == len(body), "short_output_write")
        handle.flush()
        os.fsync(handle.fileno())
    require(raw_file(Path.cwd() / name, 1 << 20) == body, "output_readback")
    WRITTEN[name] = {"bytes": len(body), "sha256": sha(body)}


def f32_values(word_hex, count):
    require(type(word_hex) is str and len(word_hex) == 8 * count, "f32_word_shape")
    raw = bytes.fromhex(word_hex)
    values = struct.unpack("<" + str(count) + "f", raw)
    require(all(math.isfinite(v) for v in values), "finite_saved_f32")
    return values


def hamilton(probabilities):
    require(len(probabilities) == 5 and all(math.isfinite(v) and v > 0
                                          for v in probabilities), "five_positive_probabilities")
    values = [Fraction.from_float(v) for v in probabilities]
    total = sum(values)
    quotas = [11 * v / total for v in values]
    floors = [v.numerator // v.denominator for v in quotas]
    remaining = 11 - sum(floors)
    require(0 <= remaining < 5, "hamilton_remainder")
    order = sorted(range(5), key=lambda j: (-(quotas[j] - floors[j]), j))
    for j in order[:remaining]:
        floors[j] += 1
    result = [v + 1 for v in floors]
    require(sum(result) == 16 and min(result) >= 1, "integer_policy_sum")
    return result


def leaf_masses(node_laws):
    require(len(node_laws) == 9 and all(len(q) == 5 for q in node_laws), "node_law_shape")
    masses = [node_laws[0][4]]
    for i in range(1, 73):
        n, j = 1 + (i - 1) // 9, (i - 1) % 9
        first, second = (n - 1) // 2, 4 if j == 0 else (j - 1) // 2
        value = node_laws[0][first] * node_laws[n][second] / 2
        masses.append(value if j == 0 else value / 2)
    return masses


def admit_environment():
    global PROCESS_BIRTH
    require(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 13, 18),
            "fixed_cpython_3_13_18")
    with open("/proc/self/stat", "rb") as handle:
        process_stat = handle.read(8193)
    require(len(process_stat) <= 8192 and b") " in process_stat, "linux_process_birth")
    ticks = int(process_stat.rsplit(b") ", 1)[1].split()[19])
    tick_rate = os.sysconf("SC_CLK_TCK")
    require(ticks > 0 and tick_rate > 0, "process_birth_ticks")
    PROCESS_BIRTH = ticks / tick_rate
    require(0 <= elapsed() <= 45.0, "process_wall_admission")
    root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    require(root.is_absolute() and root.resolve() == root and root.is_dir(), "private_input_root")
    before_raw = raw_file(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"], 65536)
    before = parse(before_raw)
    resource_raw = raw_file(Path.cwd() / "hepta-process-resources.json", 65536)
    resources = parse(resource_raw)
    source = raw_file(Path(__file__).absolute(), 131072)
    require(len(source) > ADJOINT_BYTES and sha(source[:ADJOINT_BYTES]) == ADJOINT_SHA,
            "exact_reviewed_adjoint_prefix")
    expected = {"name": BUNDLE_NAME, "bytes": BUNDLE_BYTES, "sha256": BUNDLE_SHA}
    require(before["schema"] == "hepta-colab-private-input-attestation-v1"
            and before["router_binding"]["task_id"] == RUN_ID
            and before["all_file_bytes_verified_before_child"] is True
            and before["all_file_bytes_unchanged_after_child"] is None
            and before["input_root"] == str(root)
            and before["files"] == [expected] and before["total_bytes"] == BUNDLE_BYTES
            and sorted(p.name for p in root.iterdir()) == [BUNDLE_NAME], "before_private_attestation")
    identity = {k: before[k] for k in ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")}
    require(resources["schema"] == "hepta-colab-private-process-resource-v1"
            and resources["identity"] == identity and resources["pid"] == os.getpid()
            and resources["code_sha256"] == sha(source)
            and resources["python"] == sys.version and resources["python_executable"] == sys.executable
            and resources["profile"]["name"] == "private-cpu-process-60-v1"
            and resources["cgroup_enforced"] is False
            and resources["source_imports_before_limits"] is False, "same_limited_child")
    maxima = {"CPU": (45, 46), "AS": (1 << 30, 1 << 30), "FSIZE": (4 << 20, 4 << 20),
              "NOFILE": (64, 64), "CORE": (0, 0)}
    observed = {}
    for name, maximum in maxima.items():
        actual = list(resource.getrlimit(getattr(resource, "RLIMIT_" + name)))
        require(actual == resources["actual_rlimits"][name]
                and all(type(x) is int and 0 <= x <= y for x, y in zip(actual, maximum)),
                "actual_child_rlimits")
        observed[name] = actual
    affinity = sorted(os.sched_getaffinity(0))
    require(affinity == resources["affinity"] and len(affinity) == 1
            and os.nice(0) == resources["nice"] >= 15, "actual_affinity_and_nice")
    for name in OUTPUT_NAMES:
        require(not (Path.cwd() / name).exists(), "fresh_output_namespace")
    bundle = raw_file(root / BUNDLE_NAME, 4 << 20)
    require(len(bundle) == BUNDLE_BYTES and sha(bundle) == BUNDLE_SHA, "v2_bundle_identity")
    info = {"logical_task": TASK, "run_id": RUN_ID,
            "source_sha256": sha(source), "source_bytes": len(source), "identity": identity,
            "router_binding": before["router_binding"], "manifest_sha256": before["manifest_sha256"],
            "before_attestation_sha256": sha(before_raw), "resource_receipt_sha256": sha(resource_raw),
            "observed_rlimits": observed, "affinity": affinity, "nice": os.nice(0),
            "python": sys.version, "python_executable": sys.executable,
            "cgroup_enforced": False, "aggregate_kernel_or_account_resource_limit_claimed": False,
            "normal_after_child_attestation_still_required": True,
            "bundle": expected, "work_wall_origin": "Linux process birth, including bootstrap and prefix"}
    budget()
    return root, bundle, info


def unpack_originals(bundle):
    with zipfile.ZipFile(io.BytesIO(bundle), "r") as archive:
        infos = archive.infolist()
        names = [i.filename for i in infos]
        expected_names = {"INPUT_CONTRACT.json", "audit.json", "controller.json", "mapping.json",
                          "policy_original.f32le", "checkpoint.layout.json",
                          "neural_media_model.original.py", "neural_media_tree.original.py"}
        expected_names.update("tree_%02d.json" % c for c in range(8))
        require(len(infos) == len(set(names)) == 16 and set(names) == expected_names,
                "complete_bundle_namespace")
        require(sum(i.file_size for i in infos) == 2903455 <= 4 << 20
                and all(not i.is_dir() and not i.flag_bits & 1 and 0 <= i.file_size <= 2 << 20
                        and stat.S_IFMT(i.external_attr >> 16) == stat.S_IFREG
                        for i in infos), "bounded_memory_only_zip")
        members = {i.filename: archive.read(i) for i in infos}
        require(all(len(members[i.filename]) == i.file_size for i in infos), "full_zip_members")
    contract_raw = members["INPUT_CONTRACT.json"]
    require(len(contract_raw) == CONTRACT_BYTES and sha(contract_raw) == CONTRACT_SHA,
            "v2_contract_identity")
    contract = parse(contract_raw)
    require(contract["task"] == TASK and contract["current_checkpoint"] == CHECKPOINT
            and contract["floor_checkpoint"] == FLOOR_CHECKPOINT
            and contract["adjoint_sha256"] == ADJOINT_SHA
            and contract["training_only"] is True and contract["development_used"] is False
            and contract["preparation_amendment"]["version"] == 2, "frozen_scope")
    require(set(contract["original_files"]) == set(members) - {"INPUT_CONTRACT.json"}, "original_file_pins")
    for name, pin in contract["original_files"].items():
        require(len(members[name]) == pin["bytes"] and sha(members[name]) == pin["sha256"],
                "member_byte_identity")
    recipe = contract["fixed_recipe"]
    exact_recipe = {"profiles": list(TRAIN_PROFILES), "iterations": ITERATIONS,
                    "adam_learning_rate": 0.05, "adam_beta1": 0.9, "adam_beta2": 0.999,
                    "adam_epsilon": 1e-8, "dual_learning_rate": 4.0, "dual_cap": 128.0,
                    "parameter_box": 4.0, "global_gradient_l2_cap": 1.0,
                    "numerical_quality_margin": QUALITY_MARGIN}
    require(all(recipe[k] == v for k, v in exact_recipe.items())
            and recipe["feasibility_rule"]["floor_changes"] is False
            and recipe["feasibility_rule"]["strict_positive_margin_required_on_exact_support"] is False,
            "unchanged_numeric_recipe_v2_with_explicit_new_constraint_units")
    policy = members["policy_original.f32le"]
    theta = list(struct.unpack("<115f", policy))
    require(len(policy) == 460 and sha(policy) == POLICY_SHA
            and all(math.isfinite(v) and abs(v) <= 4 for v in theta), "original_115_parameters")
    layout = parse(members["checkpoint.layout.json"])
    require(layout["sha256"] == CHECKPOINT and layout["parameters"] == 827123
            and [r for r in layout["layout"] if r["name"].startswith("policy")] == [
                {"bytes": 440, "name": "policy_w", "offset": 57088, "shape": [5, 22]},
                {"bytes": 20, "name": "policy_b", "offset": 57528, "shape": [5]}], "policy_slice_layout")
    budget()
    return members, contract, theta


def admit_problem(members):
    mapping = parse(members["mapping.json"])
    controller = parse(members["controller.json"])
    audit = parse(members["audit.json"])
    require(mapping["schema"] == "hepta.frozen677d.same-Q32-CE.occupancy-mapping.v1"
            and mapping["Q"] == Q32 and fraction(mapping["global_context_probability"]) == Fraction(1, 8)
            and len(mapping["variables"]) == len(mapping["baseline_occupancy"]) == 360
            and len(mapping["leaves"]) == 584, "original_fixed_mapping")
    require(controller["schema"] == "hepta.fixed677d.p50.dyadic64-controller.v1"
            and controller["generator_checkpoint_sha256"] == CHECKPOINT
            and controller["original_floor_checkpoint_sha256"] == FLOOR_CHECKPOINT
            and fraction(controller["global_prior"]) == Fraction(1, 8)
            and set(controller["domains"]) == {"public_history", "actor_feature"}
            and all(len(v) == 8 for v in controller["domains"].values()), "original_public_observations")
    floor_rows = [r for r in mapping["greater_equal_inequalities"] if r["kind"] == "quality"]
    require(len(floor_rows) == 32, "all_32_original_floors")
    floors, floor_by_key = {}, {}
    for row in floor_rows:
        key = (row["context"], row["modality"])
        require(key not in floors and key[0] in range(8) and key[1] in range(4), "floor_row_key")
        floors[key] = fraction(row["rhs"])
        floor_by_key[key] = row
    audit_by_key = {(r["context_for_audit_only"], r["domain"]): r for r in audit["roots"]}
    require(len(audit["roots"]) == len(audit_by_key) == 16, "audit_root_keys")
    saved_occupancy = [fraction(v) for v in mapping["baseline_occupancy"]]
    seen_observations, problems, public_sizes = {}, [], []
    modes = list(MODES)
    for c in range(8):
        budget()
        tree = parse(members["tree_%02d.json" % c])
        require(tree["schema"] == "neural-media-complete-tree-payload-v1"
                and tree["decoder_route"] == "text-initial-memory-v1"
                and tree["all_canonical_paths_constructed"] is True
                and tree["failure_probability_count"] == 0 and tree["integer_total"] == 1024
                and tree["actual_head_outputs"] == tree["actual_byte_decodes"] == 76
                and tree["policy_calls"] == 9 and tree["leaf_scores"] == 73
                and tree["rng_calls"] == 0
                and len(tree["policy_nodes"]) == 9 and len(tree["first_branches"]) == 8
                and len(tree["leaves"]) == 73 and len(tree["payloads"]) == 76
                and tree["requested_modalities"] == [True] * 4
                and tree["root_legal_actions"] == list(range(5)), "complete_saved_tree")
        nodes = tree["policy_nodes"]
        root_words = bytes.fromhex(nodes[0]["state_f32_hex"])
        mask_words = struct.pack("<4f", 1.0, 1.0, 1.0, 1.0)
        root_key = (len(root_words).to_bytes(8, "big") + root_words
                    + len(mask_words).to_bytes(8, "big") + mask_words).hex()
        public = controller["domains"]["public_history"][root_key]
        observations = public["observations"]
        actor_observations = controller["domains"]["actor_feature"][root_key]["observations"]
        require(type(observations) is list and type(actor_observations) is list
                and len(observations) == len(actor_observations) == 9 and observations[0] == root_key,
                "public_and_actor_observation_shapes")
        for domain in ("public_history", "actor_feature"):
            saved = audit_by_key[(c, domain)]
            require(saved["root_public_key"] == root_key
                    and [fraction(v) for v in saved["original_kappa"]] == [floors[c, m] for m in range(4)],
                    "same_original_kappa_and_public_root")
        features, counts, word_keys = [], [], []
        for n, node in enumerate(nodes):
            remaining = 2 if n == 0 else 1
            require(node["remaining_refines"] == remaining
                    and node["completed_modalities"] == [True] * 4
                    and node["legal_actions"] == list(range(5)), "five_legal_actions_every_node")
            h = f32_values(node["state_f32_hex"], 16)
            features.append(tuple(h) + (remaining / 2, (2 - remaining) / 2) + (1.0,) * 4)
            require(actor_observations[n] == struct.pack("<22f", *features[-1]).hex(),
                    "saved_actor_feature_word_key")
            words = (node["state_f32_hex"], remaining, tuple(node["completed_modalities"]))
            word_keys.append(words)
            observation = observations[n]
            require(type(observation) is str and len(observation) <= 131072
                    and sha(bytes.fromhex(observation)) == node["public_history_sha256"], "public_history_bytes")
            if observation in seen_observations:
                require(seen_observations[observation] == words, "same_public_history_same_features")
            else:
                seen_observations[observation] = words
            represented = f32_values(node["policy_f32_hex"], 5)
            require(hamilton(represented) == node["integer_counts"], "actual_saved_d16_counts")
            normalized = [Fraction.from_float(p) / sum(Fraction.from_float(v) for v in represented)
                          for p in represented]
            require(normalized == [fraction(v) for v in node["normalized_represented_probabilities"]],
                    "actual_saved_normalized_probabilities")
            counts.append(node["integer_counts"])
        actual_q = [[Fraction(v, 16) for v in row] for row in counts]
        actual_masses = leaf_masses(actual_q)
        require(sum(actual_masses) == 1, "actual_complete_law")
        for n in range(9):
            reach = Fraction(1) if n == 0 else actual_q[0][(n - 1) // 2] / 2
            for action in range(5):
                index = 45 * c + 5 * n + action
                variable = mapping["variables"][index]
                require(variable == {"index": index, "context": c, "node": n, "action": action}
                        and saved_occupancy[index] == reach * actual_q[n][action], "baseline_occupancy_binding")
        qualities, phi, groups = [], [], {}
        for n in range(1, 9):
            branch = tree["first_branches"][n - 1]
            require(branch["first_action"] == (n - 1) // 2
                    and branch["stop_leaf"] == 1 + 9 * (n - 1)
                    and branch["refine_leaves"] == [[2 + 9 * (n - 1) + 2 * j,
                                                      3 + 9 * (n - 1) + 2 * j] for j in range(4)]
                    and branch["public_key"] == nodes[n]["public_history_sha256"], "canonical_first_branch")
            groups.setdefault(observations[n], []).extend(range(1 + 9 * (n - 1), 1 + 9 * n))
        for i, leaf in enumerate(tree["leaves"]):
            if i == 0:
                path, depth, variable, chance = ["STOP"], 0, 45 * c + 4, Fraction(1)
            else:
                n, j = 1 + (i - 1) // 9, (i - 1) % 9
                a, sigma = (n - 1) // 2, (-1 if (n - 1) % 2 == 0 else 1)
                action = 4 if j == 0 else (j - 1) // 2
                path = [a, sigma, "STOP"] if j == 0 else [a, sigma, action, (-1 if (j - 1) % 2 == 0 else 1)]
                depth, variable, chance = (1 if j == 0 else 2), 45 * c + 5 * n + action, (Fraction(1) if j == 0 else Fraction(1, 2))
            require(leaf["path"] == path and leaf["depth"] == depth
                    and leaf["structural_complete"] is True and leaf["terminal_status"] == "complete"
                    and Fraction(leaf["count"], 1024) == actual_masses[i], "canonical_leaf_and_actual_mass")
            ids = leaf["payload_ids"]
            require(len(ids) == 4 and all(type(v) is int and 0 <= v < 76 for v in ids), "leaf_payload_ids")
            q = tuple(fraction(tree["payloads"][index]["quality"]) for index in ids)
            require(all(0 <= v <= 1 for v in q)
                    and [tree["payloads"][index]["mode"] for index in ids] == modes
                    and all(tree["payloads"][index]["structural_complete"] is True for index in ids),
                    "modal_quality_source_and_order")
            mapped = mapping["leaves"][73 * c + i]
            require(mapped["context"] == c and mapped["leaf"] == i and mapped["variable"] == variable
                    and mapped["path"] == path and fraction(mapped["chance"]) == chance
                    and [fraction(v) for v in mapped["quality"]] == list(q)
                    and chance * saved_occupancy[variable] == actual_masses[i], "same_mapping_leaf")
            quality = sum(q) / 8 + min(q) / 2
            fee = Fraction((10, 15, 19)[depth], 64)
            raw = leaf["reward_q32_raw"]
            require(type(raw) is int and 0 <= raw <= Q32 and mapped["reward_q32_raw"] == raw
                    and fraction(leaf["quality"]) == quality and fraction(leaf["fee"]) == fee
                    and fraction(leaf["reward"]) == quality - fee
                    and abs(Fraction(raw, Q32) - (quality - fee)) <= Fraction(1, 2 * Q32),
                    "fixed_net_q32_payoff_no_repeated_fees")
            qualities.append(q)
            phi.append(raw / Q32)
        original_quality = [sum(actual_masses[i] * qualities[i][m] for i in range(73)) for m in range(4)]
        for m in range(4):
            row = floor_by_key[c, m]
            mapped_quality = sum(saved_occupancy[j] * Fraction(int(a), int(b)) for j, a, b in row["terms"])
            require(mapped_quality == original_quality[m] and original_quality[m] >= floors[c, m],
                    "original_baseline_quality_rows")
        constant = [qualities[0][m] if all(q[m] == qualities[0][m] for q in qualities) else None for m in range(4)]
        supported = [min(q[m] for q in qualities) >= floors[c, m] for m in range(4)]
        scales = [max(q[m] for q in qualities) - min(q[m] for q in qualities) for m in range(4)]
        require(all(scales[m] > 0 or constant[m] is not None
                    and constant[m] >= floors[c, m] for m in range(4)),
                "zero_range_rows_exactly_feasible")
        normalized_quality = [tuple(0.0 if scales[m] == 0
                                    else float((q[m] - floors[c, m]) / scales[m])
                                    for m in range(4)) for q in qualities]
        require(all(math.isfinite(v) for row in normalized_quality for v in row),
                "finite_fraction_centered_normalized_qualities")
        problems.append({"context_for_audit_only": c, "video_id": tree["video_id"],
                         "root_public_sha256": sha(bytes.fromhex(root_key)), "features": features,
                         "groups": list(groups.values()), "phi": phi, "quality": qualities,
                         "quality_float": [tuple(map(float, q)) for q in qualities],
                         "kappa": [floors[c, m] for m in range(4)], "constant": constant,
                         "quality_range": scales, "normalized_quality_float": normalized_quality,
                         "support_feasible": supported, "actual_counts": counts,
                         "actual_masses": actual_masses, "original_quality": original_quality})
        public_sizes.append([len(v) for v in groups.values()])
    require(len(problems) == 8 and all(sum(map(len, p["groups"])) == 72 for p in problems), "eight_complete_public_graphs")
    budget()
    return problems, {"public_continuation_group_sizes": public_sizes,
                      "unique_public_observations": len(seen_observations),
                      "exact_support_feasible_rows": sum(sum(p["support_feasible"]) for p in problems),
                      "constant_quality_rows": sum(sum(v is not None for v in p["constant"]) for p in problems),
                      "constraint_scales": [
                          {"context_for_audit_only": c, "mode": MODES[m],
                           "range": pair(p["quality_range"][m]),
                           "normalized_active": p["quality_range"][m] > 0,
                           "raw_equivalent_dual_cap": pair(Fraction(128) / p["quality_range"][m])
                               if p["quality_range"][m] > 0 else None,
                           "raw_equivalent_residual_step": pair(Fraction(4) / p["quality_range"][m] ** 2)
                               if p["quality_range"][m] > 0 else None}
                          for c, p in enumerate(problems) for m in range(4)],
                      "all_original_floors_pass": True, "modes": list(MODES), "generator_output_dims": list(DIMS),
                      "original_tree_count": 8, "nodes": 72, "leaves": 584,
                      "source_provenance_only": ["neural_media_model.original.py", "neural_media_tree.original.py"]}


def policy_forward(theta, problems):
    require(len(theta) == 115 and all(math.isfinite(v) and abs(v) <= 4.0 for v in theta),
            "bounded_shared_policy_parameters")
    result = []
    for problem in problems:
        rows = []
        for feature in problem["features"]:
            pre = [math.fsum([theta[110 + a]] + [theta[22 * a + k] * feature[k] for k in range(22)])
                   for a in range(5)]
            activation = tuple(math.tanh(v) for v in pre)
            probabilities = softmax([1.5 * v for v in activation])
            law = tuple(1.0 / 16 + (11.0 / 16) * p for p in probabilities)
            require(all(math.isfinite(p) and p > 0 for p in probabilities)
                    and min(law) > 1.0 / 16 and abs(math.fsum(law) - 1.0) <= 1e-14,
                    "continuous_five_action_law")
            rows.append((activation, probabilities, law))
            COUNTERS["shared_policy_node_forwards"] += 1
        result.append(rows)
    return result


def recursive_utility(problem, masses, profile, with_gradient):
    nodes = {"l" + str(i): Leaf(problem["phi"][i]) for i in range(73)}
    children, root_weights = ["l0"], [float(masses[0])]
    for g, indices in enumerate(problem["groups"]):
        name = "g" + str(g)
        weights = tuple(float(masses[i]) for i in indices)
        nodes[name] = Branch(tuple("l" + str(i) for i in indices), weights, profile)
        children.append(name)
        root_weights.append(math.fsum(weights))
    nodes["root"] = Branch(tuple(children), tuple(root_weights), profile)
    value = evaluate(nodes, "root")
    COUNTERS["recursive_root_evaluations"] += 1
    require(math.isfinite(value.value) and 0 <= value.value <= 1, "bounded_recursive_utility")
    if not with_gradient:
        return value.value, None, value.max_implicit_residual
    gradient = [0.0] * 73
    gradient[0] = value.weight_gradient["root"][0]
    for g, indices in enumerate(problem["groups"]):
        # evaluate already multiplies the child's local weight derivative by
        # its root adjoint. The root group mass contributes a separate term.
        local = value.weight_gradient["g" + str(g)]
        outer = value.weight_gradient["root"][g + 1]
        for j, i in enumerate(indices):
            gradient[i] = local[j] + outer
    require(all(math.isfinite(v) for v in gradient), "finite_mass_adjoint")
    return value.value, gradient, value.max_implicit_residual


def cohort(theta, dual, profile_name, problems, with_gradient=True):
    budget()
    COUNTERS["cohort_evaluations"] += 1
    require(profile_name in PROFILES and len(dual) == 8
            and all(len(row) == 4 and all(math.isfinite(v) and 0 <= v <= 128 for v in row) for row in dual),
            "profile_and_32_duals")
    forwards = policy_forward(theta, problems)
    gradient, records, values, lagrangians = [0.0] * 115, [], [], []
    normalized_rows = []
    residual_max, mass_error_max = 0.0, 0.0
    for c, problem in enumerate(problems):
        budget()
        rows = forwards[c]
        q = [row[2] for row in rows]
        masses = leaf_masses(q)
        mass_error = abs(math.fsum(masses) - 1.0)
        require(min(masses) > 0 and mass_error <= 1e-12, "complete_continuous_leaf_law")
        mass_error_max = max(mass_error_max, mass_error)
        utility, sensitivity, residual = recursive_utility(problem, masses, PROFILES[profile_name], with_gradient)
        residual_max = max(residual_max, residual)
        qualities, margins, feasible = [], [], []
        for m in range(4):
            constant = problem["constant"][m]
            if constant is not None:
                quality = float(constant)
                margin = float(constant - problem["kappa"][m])
            else:
                quality = math.fsum(masses[i] * problem["quality_float"][i][m] for i in range(73))
                margin = quality - float(problem["kappa"][m])
            require(math.isfinite(quality) and math.isfinite(margin), "finite_quality_expectation")
            qualities.append(quality)
            margins.append(margin)
            feasible.append(problem["support_feasible"][m] or margin >= QUALITY_MARGIN)
        normalized = [0.0 if problem["quality_range"][m] == 0
                      else math.fsum(masses[i] * problem["normalized_quality_float"][i][m]
                                     for i in range(73)) for m in range(4)]
        require(all(math.isfinite(v) for v in normalized), "finite_normalized_residuals")
        normalized_rows.append(normalized)
        values.append(utility)
        lagrangians.append(utility + math.fsum(dual[c][m] * normalized[m] for m in range(4)))
        records.append({"context_for_audit_only": c, "utility": utility,
                        "quality": qualities, "margins": margins, "feasible_rows": feasible})
        if not with_gradient:
            continue
        for i in range(73):
            sensitivity[i] += math.fsum(dual[c][m] * problem["normalized_quality_float"][i][m]
                                       for m in range(4) if problem["quality_range"][m] > 0)
        gq = [[0.0] * 5 for _ in range(9)]
        gq[0][4] += sensitivity[0]
        for i in range(1, 73):
            n, j = 1 + (i - 1) // 9, (i - 1) % 9
            first, second = (n - 1) // 2, 4 if j == 0 else (j - 1) // 2
            contribution = sensitivity[i] * masses[i]
            gq[0][first] += contribution / q[0][first]
            gq[n][second] += contribution / q[n][second]
        for n, (activation, probabilities, law) in enumerate(rows):
            center = math.fsum(probabilities[a] * gq[n][a] for a in range(5))
            feature = problem["features"][n]
            for a in range(5):
                glogit = (11.0 / 16) * probabilities[a] * (gq[n][a] - center)
                # The factor 1/8 is only the fixed input-population average.
                gpre = glogit * 1.5 * (1 - activation[a] ** 2) / 8
                for k in range(22):
                    gradient[22 * a + k] += gpre * feature[k]
                gradient[110 + a] += gpre
    result = {"objective": math.fsum(values) / 8, "lagrangian": math.fsum(lagrangians) / 8,
              "roots": records, "normalized_constraint_residuals": normalized_rows,
              "feasible": all(all(r["feasible_rows"]) for r in records),
              "max_implicit_residual": residual_max, "max_leaf_mass_roundoff": mass_error_max}
    require(math.isfinite(result["objective"]) and math.isfinite(result["lagrangian"])
            and all(math.isfinite(v) for v in gradient), "finite_cohort_and_shared_gradient")
    budget()
    return result, gradient if with_gradient else None


def verify_gradient(theta, problems):
    seeds = ([1.0 if i % 2 == 0 else -1.0 for i in range(115)],
             [float(i % 11 - 5) for i in range(115)])
    directions = []
    for seed in seeds:
        norm = math.sqrt(math.fsum(v * v for v in seed))
        directions.append([v / norm for v in seed])
    steps = (2.0 ** -14, 2.0 ** -16)
    dual = [[(1 + (c + 2 * m) % 5) / 16 for m in range(4)] for c in range(8)]
    records = []
    for profile in TRAIN_PROFILES:
        _, gradient = cohort(theta, dual, profile, problems, True)
        for d, direction in enumerate(directions):
            predicted = math.fsum(a * b for a, b in zip(gradient, direction))
            for h in steps:
                plus = [a + h * b for a, b in zip(theta, direction)]
                minus = [a - h * b for a, b in zip(theta, direction)]
                require(max(map(abs, plus + minus)) <= 4.0, "gradient_probe_inside_original_box")
                up, _ = cohort(plus, dual, profile, problems, False)
                COUNTERS["finite_difference_evaluations"] += 1
                down, _ = cohort(minus, dual, profile, problems, False)
                COUNTERS["finite_difference_evaluations"] += 1
                observed = (up["lagrangian"] - down["lagrangian"]) / (2 * h)
                error = abs(observed - predicted)
                records.append({"profile": profile, "direction": d, "step": h,
                                "analytic": predicted, "central_difference": observed,
                                "absolute_error": error, "passed": math.isfinite(error) and error <= 5e-8})
    result = {"schema": SCHEMA + ".gradient-check", "complete": True,
              "actual_saved_roots": 8, "shared_parameter_count": 115,
              "directions": directions, "fixed_nonzero_duals": dual,
              "dual_units": "range-normalized quality residual", "method": METHOD_SPEC,
              "steps": list(steps), "absolute_threshold": 5e-8,
              "cases": records, "passed": all(r["passed"] for r in records),
              "training_started": False, "actual_Torch_gradient_claimed": False}
    require(len(records) == 8 and COUNTERS["finite_difference_evaluations"] == 16,
            "complete_fixed_gradient_check_menu")
    return result


def train_one(initial_theta, problems, profile):
    theta = list(initial_theta)
    dual = [[0.0] * 4 for _ in range(8)]
    first_moment, second_moment = [0.0] * 115, [0.0] * 115
    trajectory, best = [], None
    current = None
    for iteration in range(ITERATIONS + 1):
        budget()
        current, gradient = cohort(theta, dual, profile, problems, True)
        norm = math.sqrt(math.fsum(v * v for v in gradient))
        require(math.isfinite(norm), "finite_gradient_norm")
        scale = 1.0 if norm <= 1.0 else 1.0 / norm
        trajectory.append({"iteration": iteration, "objective": current["objective"],
                           "lagrangian": current["lagrangian"], "feasible": current["feasible"],
                           "roots": current["roots"], "duals": [list(row) for row in dual],
                           "theta_f64_hex": struct.pack("<115d", *theta).hex(),
                           "unclipped_gradient_l2": norm, "gradient_scale": scale,
                           "max_implicit_residual": current["max_implicit_residual"],
                           "max_leaf_mass_roundoff": current["max_leaf_mass_roundoff"]})
        if current["feasible"] and (best is None or current["objective"] > best["objective"]):
            best = {"iteration": iteration, "objective": current["objective"],
                    "theta": list(theta), "roots": current["roots"]}
        if iteration == ITERATIONS:
            break
        step = iteration + 1
        for j, raw_gradient in enumerate(gradient):
            g = raw_gradient * scale
            first_moment[j] = 0.9 * first_moment[j] + 0.1 * g
            second_moment[j] = 0.999 * second_moment[j] + 0.001 * g * g
            corrected_first = first_moment[j] / (1 - 0.9 ** step)
            corrected_second = second_moment[j] / (1 - 0.999 ** step)
            update = 0.05 * corrected_first / (math.sqrt(corrected_second) + 1e-8)
            theta[j] = min(4.0, max(-4.0, theta[j] + update))
        for c in range(8):
            for m in range(4):
                # 4 multiplies the per-request normalized residual.
                # The globally averaged normalized L has dual step 32.
                dual[c][m] = min(128.0, max(0.0, dual[c][m]
                    - 4.0 * current["normalized_constraint_residuals"][c][m]))
                COUNTERS["dual_row_updates"] += 1
        COUNTERS["adam_updates"] += 1
    require(len(trajectory) == 97, "all_initial_and_96_iterates_saved")
    if best is None:
        selected = {"iteration": ITERATIONS, "objective": current["objective"],
                    "theta": list(theta), "roots": current["roots"]}
        status = "NO_NUMERICALLY_FEASIBLE_ITERATE_FINAL_DIAGNOSTIC"
    else:
        selected, status = best, "HIGHEST_OWN_OBJECTIVE_FEASIBLE_ITERATE"
    return {"profile": profile, "status": status, "numerically_feasible_selected": best is not None,
            "selected": selected}, trajectory


def assess_laws(problems, laws, label):
    require(len(laws) == 8 and all(len(v) == 9 for v in laws), "assessment_law_shape")
    root_rows, values = [], {p: [] for p in PROFILE_NAMES}
    for c, (problem, q) in enumerate(zip(problems, laws)):
        budget()
        require(all(len(row) == 5 and sum(row) == 1 and min(row) > 0 for row in q),
                "exact_normalized_assessment_law")
        masses = leaf_masses(q)
        require(sum(masses) == 1 and min(masses) > 0, "exact_complete_assessment_law")
        means = [sum(masses[i] * problem["quality"][i][m] for i in range(73)) for m in range(4)]
        margins = [means[m] - problem["kappa"][m] for m in range(4)]
        utilities = {}
        for name in PROFILE_NAMES:
            utilities[name], _, _ = recursive_utility(problem, masses, PROFILES[name], False)
            values[name].append(utilities[name])
        root_rows.append({"context_for_audit_only": c, "video_id": problem["video_id"],
                          "quality_by_mode": {MODES[m]: {"mean": pair(means[m]),
                              "kappa": pair(problem["kappa"][m]), "margin": pair(margins[m]),
                              "sign": exact_sign(margins[m])} for m in range(4)},
                          "three_profile_float_values": utilities})
    return {"label": label, "roots": root_rows,
            "three_profile_float_means": {name: math.fsum(v) / 8 for name, v in values.items()},
            "all_32_exact_quality_floors_pass": all(r["quality_by_mode"][m]["sign"] >= 0
                                                       for r in root_rows for m in MODES)}


def candidate_assessment(training, problems):
    chosen = training["selected"]
    words = struct.pack("<115f", *chosen["theta"])
    theta32 = list(struct.unpack("<115f", words))
    forwards = policy_forward(theta32, problems)
    integer_counts, probability_words, laws = [], [], []
    for rows in forwards:
        local_counts, local_words, local_laws = [], [], []
        for _, probabilities, continuous_q in rows:
            # Round p (original softmax output), not q, before original D16.
            raw = struct.pack("<5f", *probabilities)
            represented = struct.unpack("<5f", raw)
            counts = hamilton(represented)
            COUNTERS["integer_node_allocations"] += 1
            local_counts.append(counts)
            local_words.append(raw.hex())
            local_laws.append([Fraction(v, 16) for v in counts])
        integer_counts.append(local_counts)
        probability_words.append(local_words)
        laws.append(local_laws)
    rounded_assessment = assess_laws(problems, laws, "reference_F32_probability_Hamilton_not_Torch")
    zero = [[0.0] * 4 for _ in range(8)]
    selected_continuous = {}
    rounded_continuous = {}
    for name in PROFILE_NAMES:
        selected_continuous[name], _ = cohort(chosen["theta"], zero, name, problems, False)
        rounded_continuous[name], _ = cohort(theta32, zero, name, problems, False)
    return {"training_profile": training["profile"], "selection_status": training["status"],
            "selected_iteration": chosen["iteration"],
            "selected_continuous_numerical_feasible": training["numerically_feasible_selected"],
            "selected_theta_f64_hex": struct.pack("<115d", *chosen["theta"]).hex(),
            "policy_f32_word_hex": words.hex(), "policy_f32_sha256": sha(words),
            "policy_words": 115, "full_checkpoint_created": False,
            "continuous_selected_float_profiles": selected_continuous,
            "rounded_theta_continuous_float_profiles": rounded_continuous,
            "reference_probability_f32_words": probability_words,
            "reference_integer_counts": integer_counts,
            "reference_integer_assessment": rounded_assessment,
            "Torch_actual_probabilities_counts_and_full_tree_verified": False,
            "deployed_or_adopted": False}


def main():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, on_alarm)
    signal.alarm(58)
    root, bundle, environment = admit_environment()
    members, contract, theta = unpack_originals(bundle)
    problems, admitted = admit_problem(members)
    admission = {"schema": SCHEMA + ".admission", "complete": True,
                 "environment": environment, "input_contract": contract, "problem": admitted,
                 "modes": list(MODES), "all_original_kappa": [[pair(v) for v in p["kappa"]] for p in problems],
                 "quality_feasibility": [{"context_for_audit_only": c,
                     "exact_support_rows": p["support_feasible"],
                     "constant_quality": [pair(v) if v is not None else None for v in p["constant"]]}
                     for c, p in enumerate(problems)],
                 "method": METHOD_SPEC,
                 "dual_step": {"per_request_normalized_residual_step": 4.0,
                               "equivalent_globally_averaged_normalized_L_dual_gradient_step": 32.0,
                               "raw_row_units": "see problem.constraint_scales"},
                 "same_initial_theta_and_zero_duals_for_both_training_profiles": True,
                 "original_model_and_tree_sources_executed": False, "training_started": False}
    save("ADMISSION.json", admission)
    check = verify_gradient(theta, problems)
    save("GRADIENT_CHECK.json", check)
    if not check["passed"]:
        raise ArithmeticError("GRADIENT_CHECK_FAILED_NO_TRAINING")
    zero = [[0.0] * 4 for _ in range(8)]
    actual_laws = [[[Fraction(v, 16) for v in row] for row in p["actual_counts"]] for p in problems]
    actual_baseline = assess_laws(problems, actual_laws, "saved_actual_677d_original_NN_D16")
    continuous_initial = {}
    for name in PROFILE_NAMES:
        continuous_initial[name], _ = cohort(theta, zero, name, problems, False)
    trained, trajectories = [], {}
    for name in TRAIN_PROFILES:
        result, trajectory = train_one(theta, problems, name)
        trained.append(result)
        trajectories[name] = trajectory
    save("TRACE.json", {"schema": SCHEMA + ".trace", "complete": True,
                        "method": METHOD_SPEC,
                        "duals_and_lagrangian_use_normalized_constraint_units": True,
                        "roots_quality_margins_and_feasibility_use_original_raw_units": True,
                        "iteration_zero_is_initial_state": True, "trajectories": trajectories,
                        "iteration_selection_used_training_only": True,
                        "numeric_margin": QUALITY_MARGIN, "feasibility_rule": contract["fixed_recipe"]["feasibility_rule"]})
    candidates = [candidate_assessment(result, problems) for result in trained]
    save("CANDIDATES.json", {"schema": SCHEMA + ".candidates", "complete": True,
                             "method": METHOD_SPEC,
                             "actual_saved_D16_baseline": actual_baseline,
                             "continuous_initial_reference_distinct_from_actual_baseline": continuous_initial,
                             "candidates": candidates,
                             "candidate_selection_precedes_integer_assessment": True,
                             "integer_assessment_does_not_reselect_iterates": True})
    require(raw_file(root / BUNDLE_NAME, 4 << 20) == bundle, "input_bundle_unchanged_after_work")
    require(COUNTERS["adam_updates"] == 192 and COUNTERS["dual_row_updates"] == 6144
            and COUNTERS["integer_node_allocations"] == 144, "complete_fixed_training_counts")
    budget()
    result = {"schema": SCHEMA + ".result", "status": "COMPLETED_SHARED_POLICY_RANGE_NORMALIZED_REFERENCE_TRAINING",
              "complete": True, "logical_task": TASK, "run_id": RUN_ID,
              "method": METHOD_SPEC, "constraint_scales": admitted["constraint_scales"],
              "source_sha256": environment["source_sha256"],
              "bundle_sha256": BUNDLE_SHA, "current_checkpoint": CHECKPOINT,
              "floor_checkpoint": FLOOR_CHECKPOINT, "modes": list(MODES),
              "training_only": True, "development_inputs_used": False,
              "candidates": [{"profile": c["training_profile"], "status": c["selection_status"],
                  "selected_iteration": c["selected_iteration"], "policy_f32_sha256": c["policy_f32_sha256"],
                  "continuous_selected_feasible": c["selected_continuous_numerical_feasible"],
                  "reference_integer_32_floors_pass": c["reference_integer_assessment"]["all_32_exact_quality_floors_pass"],
                  "reference_integer_three_profile_means": c["reference_integer_assessment"]["three_profile_float_means"]}
                  for c in candidates],
              "counters_before_final_publication": dict(COUNTERS),
              "cpu_seconds_before_final_publication": time.process_time(),
              "process_wall_seconds_before_final_publication": elapsed(),
              "other_output_pins": dict(WRITTEN), "input_unchanged_after_work": True,
              "actual_Torch_or_codec_or_generator_calls": 0, "new_random_trials": 0,
              "old_model_tree_source_imports": 0, "full_checkpoint_created": False,
              "true_environment_generalization_or_deployment_claimed": False,
              "normal_exit_zero_all_five_files_and_after_child_attestation_required": True}
    save("RESULT.json", result)
    require(set(WRITTEN) == set(OUTPUT_NAMES), "complete_five_outputs")
    budget()
    signal.alarm(0)
    print(json.dumps({"complete": True, "status": result["status"], "files": len(WRITTEN),
                      "bytes": sum(v["bytes"] for v in WRITTEN.values()), "cpu_seconds": time.process_time(),
                      "process_wall_seconds": elapsed(), "checks": COUNTERS["checks"]}, sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        signal.alarm(0)
        resource_failure = isinstance(error, (BudgetLimit, MemoryError, OSError))
        status = "UNKNOWN_RESOURCE_OR_PUBLICATION_PREFIX" if resource_failure else "FAILED_INPUT_OR_NUMERIC_CHECK"
        failure = {"schema": SCHEMA + ".result", "complete": False, "status": status,
                   "logical_task": TASK, "run_id": RUN_ID,
                   "error_type": type(error).__name__, "reason": str(error)[:240],
                   "completed_output_pins": dict(WRITTEN), "counters": dict(COUNTERS),
                   "cpu_seconds": time.process_time(), "process_wall_seconds": elapsed(),
                   "retry_or_extra_optimizer_steps": False, "adopted": False}
        if not (Path.cwd() / "RESULT.json").exists():
            try:
                save("RESULT.json", failure)
            except BaseException:
                pass
        print(json.dumps(failure, sort_keys=True, allow_nan=False), flush=True)
        raise SystemExit(1)
