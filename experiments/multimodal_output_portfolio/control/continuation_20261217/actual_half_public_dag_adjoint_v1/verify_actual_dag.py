"""Fixed actual-half DAG verification; ROOT is the only authorized launcher.

This program consumes immutable reports, not checkpoints or media archives.
It executes only the two pinned finite-graph reference modules. It does not
differentiate F32 neural arithmetic, a quantizer, Hamilton allocation or theta.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
from fractions import Fraction as F

SCHEMA = "actual-half-public-DAG-adjoint-verification.v1"
CKPT = "d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b"
LABEL = "lambda_1_2"
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
PROFILES = ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")
GRID = 1 << 80
EPS, FD_H, FD_EPS = F(1, 1 << 40), F(1, 1 << 16), F(1, 1 << 26)
FEES = (F(10, 64), F(15, 64), F(19, 64))
FILE_CAP, OUTPUT_CAP = 4 << 20, 8 << 20
ROLES = {
    "assessment": "HALF_ASSESSMENT.json",
    "rational": "RECEIVER_RATIONAL.json",
    "structure": "RECEIVER_STRUCTURE.json",
    "result": "RECEIVER_RESULT.json",
    "parameters": "RECEIVER_PARAMETERS.json",
    "receiver_manifest": "RECEIVER_MANIFEST.json",
    "root": "ROOT_RECEPTION.json",
    "producer_manifest": "PRODUCER_MANIFEST.json",
    "old_test": "OLD_BRIDGE_RESULT.json",
    "core": "recursive_ndu_adjoint.py",
    "bridge": "neural_ndu_bridge.py",
}
ENTRY_CLOCKS = globals().get("_NDU_ENTRY_CLOCKS")
T0, C0 = (time.monotonic(), 0.0) if ENTRY_CLOCKS is None else ENTRY_CLOCKS
if not (type(T0) in (int, float) and math.isfinite(T0)
        and 0 <= T0 <= time.monotonic() and C0 == 0.0):
    raise ValueError("trusted entry monotonic start and whole-process CPU origin")
WORK = {
    "checks": 0, "counted_rational_products": 0, "read_bytes": 0,
    "exact_certificate_locals": 0, "endpoint_polynomials": 0,
    "new_exact_inverse_searches": 0, "terminal_reconstructions": 0,
    "actor_laws": 0, "leaf_laws": 0, "direct_global_calls": 0,
    "bridge_global_calls": 0, "explicit_local_calls": 0,
    "context_FD_calls": 0, "FD_directions": 0, "interval_comparisons": 0,
    "local_calls_observed": 0, "implicit_calls_observed": 0,
}
PUBLISH = False
FILES = []
FD_LOG = []
CURRENT = {}
WORST = {"scaled_error": F(0), "label": None}
OUTPUT = None


class Limited(RuntimeError):
    pass


def check():
    cpu, wall = time.process_time() - C0, time.monotonic() - T0
    if cpu > (35 if PUBLISH else 30) or wall > (50 if PUBLISH else 42):
        raise Limited("fixed CPU/wall work or publication budget")
    if not PUBLISH and WORK["counted_rational_products"] > 2_000_000:
        raise Limited("fixed rational-product budget")


def need(ok, label):
    WORK["checks"] += 1
    if WORK["checks"] % 512 == 0:
        check()
    if not ok:
        raise ValueError(label)


def bounded(v):
    v = F(v)
    if max(abs(v.numerator).bit_length(), v.denominator.bit_length()) > 8192:
        raise Limited("rational numerator/denominator bit cap")
    return v


def mul(a, b):
    if WORK["counted_rational_products"] >= 2_000_000:
        raise Limited("fixed rational-product budget before another multiplication")
    WORK["counted_rational_products"] += 1
    if WORK["counted_rational_products"] % 512 == 0:
        check()
    return bounded(a * b)


def rat(p):
    need(type(p) is list and len(p) == 2
         and all(type(s) is str for s in p), "canonical rational pair shape")
    value = bounded(F(int(p[0]), int(p[1])))
    need([str(value.numerator), str(value.denominator)] == p,
         "canonical reduced rational pair")
    return value


def pair(v):
    v = F(v)
    return [str(v.numerator), str(v.denominator)]


def ff(value):
    need(type(value) is float and math.isfinite(value), "finite binary64 value")
    return bounded(F.from_float(value))


class I:
    """Outward exact rational interval; no hidden floating endpoint arithmetic."""
    __slots__ = ("lo", "hi")

    def __init__(self, lo, hi=None):
        self.lo, self.hi = bounded(lo), bounded(lo if hi is None else hi)
        need(self.lo <= self.hi, "ordered interval")

    @staticmethod
    def as_i(v):
        return v if isinstance(v, I) else I(v)

    def __add__(self, other):
        other = I.as_i(other)
        return I(self.lo + other.lo, self.hi + other.hi)

    __radd__ = __add__

    def __neg__(self):
        return I(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + (-I.as_i(other))

    def __rsub__(self, other):
        return I.as_i(other) - self

    def __mul__(self, other):
        other = I.as_i(other)
        points = [mul(a, b) for a in (self.lo, self.hi)
                  for b in (other.lo, other.hi)]
        return I(min(points), max(points))

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = I.as_i(other)
        need(other.lo > 0 or other.hi < 0, "interval division away from zero")
        return self * I(1 / other.hi, 1 / other.lo)

    def square(self):
        points = [mul(self.lo, self.lo), mul(self.hi, self.hi)]
        return I(0 if self.lo <= 0 <= self.hi else min(points), max(points))

    def outward80(self):
        low = (self.lo.numerator * GRID) // self.lo.denominator
        high = -((-self.hi.numerator * GRID) // self.hi.denominator)
        return I(F(low, GRID), F(high, GRID))

    def record(self):
        out = self.outward80()
        return [pair(out.lo), pair(out.hi)]


def box(p):
    need(type(p) is list and len(p) == 2, "saved interval shape")
    return I(rat(p[0]), rat(p[1]))


def same(a, b, why):
    need(a.lo == b.lo and a.hi == b.hi, why)


def comparison(value, expected, label):
    expected = I.as_i(expected).outward80()
    observed = ff(value)
    allowed = EPS * (1 + max(abs(expected.lo), abs(expected.hi)))
    error = max(abs(observed - expected.lo), abs(observed - expected.hi))
    need(error <= allowed, "binary64 vs independent interval: " + label)
    WORK["interval_comparisons"] += 1
    scale = 1 + max(abs(expected.lo), abs(expected.hi))
    if error / scale > WORST["scaled_error"]:
        WORST["scaled_error"], WORST["label"] = error / scale, label
    return [value.hex(), str(int(expected.lo * GRID)), str(int(expected.hi * GRID))]


def cubic(u):
    WORK["endpoint_polynomials"] += 1
    return bounded(F(9, 8) * u + mul(mul(u, u), u) / 64)


def certify(saved, values, weights, profile):
    """Check the original certificate endpoints; never search for a new root."""
    check()
    WORK["exact_certificate_locals"] += 1
    need(values and len(values) == len(weights)
         and all(0 <= v <= 1 for v in values)
         and all(w > 0 for w in weights), "positive exact local data")
    total = bounded(sum(weights))
    p = [bounded(w / total) for w in weights]
    mean = bounded(sum(mul(q, v) for q, v in zip(p, values)))
    variance = bounded(sum(mul(q, mul(v - mean, v - mean))
                           for q, v in zip(p, values)))
    alpha = F(0) if profile == "mean" else F(1, 4)
    rhs = bounded(mean - alpha * variance)
    need([pair(v) for v in values] == saved["values"]
         and [pair(w) for w in weights] == saved["weights"], "local inputs preserved")
    need(pair(total) == saved["normalizer"] and pair(mean) == saved["mean"]
         and pair(variance) == saved["variance"] and pair(rhs) == saved["rhs"],
         "independent local moments/RHS")
    need(0 <= rhs <= 1 and 0 <= variance <= F(1, 4), "local bounded domain")
    interval = box(saved["value_interval"])
    if profile == "implicit_cubic_q8over9":
        inverse = saved["inverse"]
        need(inverse["grid_bits"] == 80 and inverse["comparisons"] == 80,
             "original exact inverse certificate identity")
        need((interval.lo * GRID).denominator == 1
             and (interval.hi * GRID).denominator == 1
             and 0 <= interval.hi - interval.lo <= F(1, GRID),
             "Q80 singleton or one-cell bracket")
        lower, upper = cubic(interval.lo), cubic(interval.hi)
        need(pair(lower) == inverse["lower_polynomial"]
             and pair(upper) == inverse["upper_polynomial"]
             and lower <= rhs <= upper, "original inverse two-sided proof")
    else:
        need(profile in PROFILES and saved["inverse"] is None
             and interval.lo == interval.hi == rhs, "exact mean/MV value")
    need(0 <= interval.lo <= interval.hi <= 1, "certified local value domain")
    return interval


def reference_local(values, weights, result, profile):
    alpha = F(0) if profile == "mean" else F(1, 4)
    a, b = (F(9, 8), F(1, 64)) if profile == "implicit_cubic_q8over9" else (F(1), F(0))
    total = bounded(sum(weights))
    p = [bounded(w / total) for w in weights]
    mean = sum((I.as_i(x) * q for q, x in zip(p, values)), I(0))
    variance = sum(((I.as_i(x) - mean).square() * q
                    for q, x in zip(p, values)), I(0))
    slope = a + 3 * b * result.square()
    need(slope.lo > 0, "positive inverse derivative")
    child, raw = [], []
    for q, x in zip(p, values):
        centered = I.as_i(x) - mean
        child.append(q * (1 - 2 * alpha * centered) / slope)
        raw.append((centered - alpha * (centered.square() - variance)) / (total * slope))
    return {"mean": mean, "variance": variance, "child": child, "raw": raw,
            "logit": [w * g for w, g in zip(weights, raw)],
            "normalized_simplex": [total * g for g in raw]}


def digest(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()}


def read_pin(base, pin):
    name = pin["basename"]
    need(type(name) is str and Path(name).name == name and name not in (".", ".."),
         "flat explicit input basename")
    path = base / name
    need(not path.is_symlink() and path.is_file() and path.parent.resolve() == base.resolve(),
         "regular confined input file")
    need(0 <= path.stat().st_size <= FILE_CAP, "input single-file cap")
    data = path.read_bytes()
    WORK["read_bytes"] += len(data)
    need(WORK["read_bytes"] <= 16 << 20, "two-pass input byte budget")
    found = digest(data)
    need(all(found[k] == pin[k] for k in ("bytes", "sha256", "git_blob")),
         "complete immutable input pin: " + name)
    return data


def emit(name, value):
    check()
    need(OUTPUT is not None and Path(name).name == name, "flat publication name")
    payload = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    if len(payload) > FILE_CAP or sum(x["bytes"] for x in FILES) + len(payload) > OUTPUT_CAP:
        raise Limited("bounded publication bytes")
    with (OUTPUT / name).open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    item = {"name": name, **digest(payload)}
    FILES.append(item)
    return item


def imported(base, name):
    need(name not in sys.modules, "fresh finite-reference module namespace")
    path = base / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    need(spec is not None and spec.loader is not None, "finite-reference loader")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def admitted(spec, base, payloads):
    need(spec["schema"] == "actual-half-public-DAG-adjoint-input.v1"
         and spec["checkpoint_sha256"] == CKPT and spec["label"] == LABEL,
         "fixed concrete input identity")
    need(spec["runtime_root_from"] == "input_parent_parent"
         and spec["output_relative"] == "work/actual_dag_adjoint_v1",
         "portable explicit task layout")
    need(set(spec["files"]) == set(ROLES)
         and all(spec["files"][r]["basename"] == n for r, n in ROLES.items()),
         "complete eleven dependency menu")
    data = {k: json.loads(payloads[k]) for k in ROLES if k not in ("core", "bridge")}
    assessment, rr, st = data["assessment"], data["rational"], data["structure"]
    result, params, root = data["result"], data["parameters"], data["root"]
    pm, rm = data["producer_manifest"], data["receiver_manifest"]
    need(root["schema"] == "ROOT-anchored-round1-independent-reception-accepted.v1"
         and root["normal"] is True and root["independent_actual_outcome_accepted"] is True
         and root["selected_checkpoint_sha256"] == CKPT and root["selected_label"] == LABEL
         and root["thetaF"] is None, "accepted partial checkpoint, not thetaF")
    need(result["normal"] is True and result["schema"] ==
         "phase-I-anchored-three-endpoint-independent-data-reception.v1"
         and result["selected_restoration_label"] == LABEL
         and result["thetaF_label"] is None and result["restoration_status"] == "PARTIAL_RESTORATION",
         "normal original receiver scope")
    need(rr["normal"] is True and st["normal"] is True and params["normal"] is True,
         "complete independent detail reports")
    need(rm["normal"] is True and rm["publication_complete"] is True
         and pm["publication_complete"] is True and pm["fixed_menu_completed"] is True,
         "both original publications complete")
    names = {"rational": "RATIONAL_AND_QUALITY.json",
             "structure": "STRUCTURE_AND_DECISION.json", "parameters": "PARAMETERS.json",
             "result": "RESULT.json", "receiver_manifest": "MANIFEST.json"}
    root_files = {x["name"]: x for x in root["receiver_original_files"]}
    receiver_files = {x["name"]: x for x in rm["files"]}
    need(len(root_files) == 9 and len(receiver_files) == 8, "original receiver file menu")
    for role, name in names.items():
        pin = spec["files"][role]
        need(all(root_files[name][k] == pin[k] for k in ("bytes", "sha256", "git_blob")),
             "ROOT whole-byte receipt binding: " + role)
        if role != "receiver_manifest":
            need(all(receiver_files[name][k] == pin[k] for k in ("bytes", "sha256")),
                 "normal receiver manifest binding: " + role)
    detail = {x["name"]: x for x in result["complete_detail_reports"]}
    for role in ("rational", "structure", "parameters"):
        need(all(detail[names[role]][k] == spec["files"][role][k]
                 for k in ("bytes", "sha256")), "RESULT detail binding")
    need(all(result["original_manifest"][k] == spec["files"]["producer_manifest"][k]
             for k in ("bytes", "sha256", "git_blob")), "original producer manifest identity")
    producer_files = {x["name"]: x for x in pm["files"]}
    need(len(producer_files) == 124, "fixed producer payload count")
    assessment_pin = producer_files["assessments/lambda_1_2-train.json"]
    need(all(assessment_pin[k] == spec["files"]["assessment"][k]
             for k in ("bytes", "sha256")), "actual half assessment manifest pin")
    need(producer_files["checkpoints/lambda_1_2.f32le"]["sha256"] == CKPT,
         "selected original checkpoint artifact")
    endpoint = params["endpoints"][1]
    need(endpoint["index"] == 1 and endpoint["normal"] is True
         and endpoint["checkpoint_sha256"] == CKPT
         and endpoint["baseline_sha256"] ==
         "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8",
         "selected parameter receipt and original radius origin")
    need(endpoint["protected_parameter_blocks_byte_identical"] is True
         and endpoint["actual_L2_at_most_one_eighth"] is True,
         "inherited exact parameter receipt, not a new scan")
    old = data["old_test"]
    need(old["schema"] == "hepta.ndu.shared-parameter-bridge.functional-result.v1"
         and old["tests_run"] == 8 and old["passed"] == 6
         and len(old["skipped"]) == 2 and old["failures"] == [] and old["errors"] == []
         and old["torch_execution_complete"] is False, "reuse existing synthetic test receipt")
    old_sources = {x["path"]: x for x in old["sources"]}
    for role in ("core", "bridge"):
        need(all(old_sources[ROLES[role]][k] == spec["files"][role][k]
                 for k in ("bytes", "sha256", "git_blob")),
             "exact previously tested finite reference module")
    need(assessment["domain_failures"] == [] and assessment["incomplete_paths"] == [],
         "this original half is within positive-value operator domain")
    prior = rr["candidate_profiles"][1]
    need(prior["label"] == LABEL and prior["split"] == "train"
         and prior["domain_failures"] == [] and prior["incomplete_paths"] == [],
         "selected independent cohort identity")
    need(assessment["video_ids"] == prior["video_ids"]
         and len(set(assessment["video_ids"])) == 8, "fixed eight train contexts")
    for law in LAWS:
        need(assessment["laws"][law]["available"] is True
             and prior["laws"][law]["available"] is True
             and assessment["laws"][law]["quality"] == prior["laws"][law]["quality_rows"],
             "all original quality rows retained unchanged as data")
    archive_records = {x["archive_name"]: x for x in rr["complete_leaf_inputs"]}
    identities = {x["name"]: x for x in st["identity_trees"]}
    need(len(archive_records) == len(identities) == 40, "complete five-cohort original detail menu")
    selected = []
    for c in range(8):
        name = "trees/lambda_1_2/train/%02d.zip" % c
        leaf = archive_records[name]
        need(leaf["checkpoint_sha256"] == CKPT
             and leaf["video_id"] == assessment["video_ids"][c]
             and leaf["media_quality_independently_redecoded"] is True
             and leaf["archive_sha256"] == producer_files[name]["sha256"]
             and leaf["archive_bytes"] == producer_files[name]["bytes"],
             "half original archive identity and independently redecoded qualities")
        need(leaf["leaf_order"] == "original physical catalog indices0..72"
             and len(leaf["leaf_quality"]) == 73, "original full leaf order")
        selected.append(leaf)
    partition = st["literal_partitions"][LABEL]
    need(partition["root_classes"] == [[i] for i in range(8)]
         and partition["cross_root_child_aliases"] == []
         and len(partition["global_child_members"]) == 56,
         "fixed actual singleton roots and full child public partition")
    return data, prior, producer_files, selected, identities, partition


def hamilton(p, count, add_floor):
    quotas = [bounded(count * q) for q in p]
    integers = [x.numerator // x.denominator for x in quotas]
    remainder = count - sum(integers)
    need(0 <= remainder < 5, "five-action Hamilton remainder")
    order = sorted(range(5), key=lambda j: (-(quotas[j] - integers[j]), j))
    for j in order[:remainder]:
        integers[j] += 1
    return [n + add_floor for n in integers]


def leaf_law(rows, floating=False):
    need(len(rows) == 9 and all(len(row) == 5 for row in rows), "physical node shape")
    masses = [rows[0][4]]
    for n in range(8):
        a = n // 2
        reach = rows[0][a] / 2
        product = (lambda x, y: x * y) if floating else mul
        masses.append(product(reach, rows[n + 1][4]))
        for b in range(4):
            masses.extend([product(reach, rows[n + 1][b]) / 2] * 2)
    if not floating:
        need(len(masses) == 73 and min(masses) > 0 and sum(masses) == 1,
             "exact complete physical leaf probability")
        WORK["leaf_laws"] += 1
    return masses


def reconstruct(data, selected, identities, partition):
    assessment = data["assessment"]
    raw, rows = [], {law: [] for law in LAWS}
    phi, terminal_records, actors, groups_by_context = [], [], [], []
    need(len(assessment["node_law_audit"]) == 8, "eight saved actor cohorts")
    for c in range(8):
        check()
        audits = assessment["node_law_audit"][c]
        need(len(audits) == 9, "nine saved physical actors per context")
        local_rows = {law: [] for law in LAWS}
        local_raw = []
        for n, node in enumerate(audits):
            WORK["actor_laws"] += 1
            need(node["node"] == n and node["legal_actions"] == list(range(5)),
                 "all five original actions, actual physical node index")
            encoded = bytes.fromhex(node["policy_f32_hex"])
            need(len(encoded) == 20, "complete five F32 words")
            values = struct.unpack("<5f", encoded)
            need(all(math.isfinite(x) and x > 0 for x in values), "positive finite F32 actor")
            r = [bounded(F.from_float(x)) for x in values]
            total = bounded(sum(r))
            p = [bounded(x / total) for x in r]
            need([pair(x) for x in p] == node["normalized_probability"],
                 "exact represented F32 normalization")
            legacy = hamilton(p, 11, 1)
            need(legacy == node["Hamilton16_counts"] and sum(legacy) == 16,
                 "original base-five plus eleven remainder allocator")
            latent = hamilton(p, 1 << 60, 0)
            continuous = [bounded((1 + 11 * x) / 16) for x in p]
            fine = [F((1 << 60) + 11 * x, 1 << 64) for x in latent]
            saved = node["fine64"]
            tv = bounded(sum(abs(x - y) for x, y in zip(continuous, fine)) / 2)
            need(saved["latent_weights"] == [str(x) for x in latent]
                 and saved["action_numerators"] == [str((1 << 60) + 11 * x) for x in latent]
                 and saved["denominator"] == str(1 << 64)
                 and saved["TV_from_continuous"] == pair(tv)
                 and tv <= F(33, 40 * (1 << 60)), "original fine64 integer law")
            local_raw.append(r)
            local_rows["continuous_q"].append(continuous)
            local_rows["fine64_q"].append(fine)
            local_rows["legacy_hamilton16"].append([F(x, 16) for x in legacy])
        raw.append(local_raw)
        for law in LAWS:
            masses = leaf_law(local_rows[law])
            need([pair(x) for x in masses] == assessment["laws"][law]["leaf_probabilities"][c]
                 == selected[c]["leaf_probabilities"][law],
                 "independent three-law probability report equality")
            rows[law].append(local_rows[law])
        values, summaries = [], []
        for i, quality in enumerate(selected[c]["leaf_quality"]):
            q = [rat(x) for x in quality]
            need(len(q) == 4 and all(0 <= x <= 1 for x in q), "four real codec quality values")
            depth = 0 if i == 0 else (1 if (i - 1) % 9 == 0 else 2)
            joint = bounded(sum(q) / 8 + min(q) / 2)
            net = bounded(joint - FEES[depth])
            integer = round(net * (1 << 32))
            value = F(integer, 1 << 32)
            need(0 <= net <= 1 and 0 <= value <= 1, "unclipped original payoff domain")
            values.append(value)
            summaries.append({"leaf": i, "depth": depth, "joint": pair(joint),
                              "fee_once": pair(FEES[depth]), "net": pair(net),
                              "Q32_integer": str(integer), "phi": pair(value)})
            WORK["terminal_reconstructions"] += 1
        phi.append(values)
        terminal_records.append(summaries)
        name = "trees/lambda_1_2/train/%02d.zip" % c
        identity = identities[name]
        base = assessment["laws"]["continuous_q"]["profiles"]["mean"]["root_public_classes"][c]
        need(base["contexts"] == [c] and base["prior"] == ["1", "8"]
             and base["root_public_sha256"] == identity["root_public_sha256"],
             "actual singleton root public identity")
        members = [g["members"] for g in base["groups"]]
        need(members == [[[c, i] for i in group] for group in identity["public_groups_leaf_indices"]]
             and len(members) == 7, "canonical seven public child classes")
        groups_by_context.append([[i for cc, i in group] for group in members])
        actors.append({"context": c, "physical_nodes": [0],
                       "public_sha256": base["root_public_sha256"], "kind": "root"})
        seen = []
        for g in base["groups"]:
            physical = sorted({1 + (i - 1) // 9 for cc, i in g["members"]})
            expected = [[c, i] for n in physical for i in range(1 + 9 * (n - 1), 10 + 9 * (n - 1))]
            need(expected == g["members"] and g["zero_reach"] is False,
                 "entire nine-leaf occurrences in each public class")
            need(all(audits[n]["policy_f32_hex"] == audits[physical[0]]["policy_f32_hex"]
                     for n in physical), "shared public actor exact F32 words")
            actors.append({"context": c, "physical_nodes": physical,
                           "public_sha256": g["public_sha256"], "kind": "child"})
            seen.extend(physical)
        need(sorted(seen) == list(range(1, 9)), "all physical actors occur once in alias map")
    all_members = [[[c, i] for i in group] for c in range(8) for group in groups_by_context[c]]
    need(all_members == partition["global_child_members"] and len(actors) == 64,
         "whole-cohort public partition and exact shared actor count")
    need(WORK["actor_laws"] == 72 and WORK["leaf_laws"] == 24
         and WORK["terminal_reconstructions"] == 584, "complete reconstruction menu")
    return raw, rows, phi, terminal_records, actors, groups_by_context


def terminal_name(c, i):
    return "t%02d_%02d" % (c, i)


def root_name(c):
    return "root%02d" % c


def group_name(c, g):
    return "group%02d_%02d" % (c, g)


def checked_case(assessment, prior, phi, rows, groups, law, profile):
    record = assessment["laws"][law]["profiles"][profile]
    inherited = prior["laws"][law]["profiles"][profile]
    need(record["available"] is True and inherited["available"] is True
         and inherited["root_classes"] == 8 and inherited["child_classes"] == 56,
         "complete original nine-case profile")
    terminals = {terminal_name(c, i): I(phi[c][i]) for c in range(8) for i in range(73)}
    values, branches = dict(terminals), []
    for c in range(8):
        mass = [rat(x) for x in assessment["laws"][law]["leaf_probabilities"][c]]
        source = record["root_public_classes"][c]
        canonical = assessment["laws"]["continuous_q"]["profiles"]["mean"]["root_public_classes"][c]
        need(source["contexts"] == [c] and source["prior"] == ["1", "8"]
             and source["root_public_sha256"] == canonical["root_public_sha256"],
             "law/profile root identities unchanged")
        need(len(source["groups"]) == len(groups[c]) == 7, "all seven child classes")
        outer_names, outer_weights = [terminal_name(c, 0)], [mass[0]]
        for g, indices in enumerate(groups[c]):
            item = source["groups"][g]
            need(item["members"] == [[c, i] for i in indices]
                 and item["public_sha256"] == canonical["groups"][g]["public_sha256"]
                 and item["zero_reach"] is False, "all law/profile literal group members")
            children = [terminal_name(c, i) for i in indices]
            weights = [mass[i] for i in indices]
            need(sum(weights) == rat(item["mass"]), "outer mass equals inner raw-weight sum")
            interval = certify(item["local"], [phi[c][i] for i in indices], weights, profile)
            name = group_name(c, g)
            values[name] = interval
            branches.append({"name": name, "children": children, "weights": weights, "profile": profile})
            outer_names.append(name)
            outer_weights.append(sum(weights))
        lower = certify(source["root_lower_evaluation"],
                        [values[n].lo for n in outer_names], outer_weights, profile)
        upper = certify(source["root_upper_evaluation"],
                        [values[n].hi for n in outer_names], outer_weights, profile)
        interval = I(lower.lo, upper.hi)
        same(interval, box(source["value_interval"]), "original root lower/upper propagation")
        name = root_name(c)
        values[name] = interval
        branches.append({"name": name, "children": outer_names, "weights": outer_weights, "profile": profile})
    global_value = sum((values[root_name(c)] * F(1, 8) for c in range(8)), I(0))
    same(global_value, box(record["interval"]), "original global eight-context mean")
    same(global_value, box(inherited["interval"]), "independent receiver global exact interval")
    values["global"] = global_value
    branches.append({"name": "global", "children": [root_name(c) for c in range(8)],
                     "weights": [F(1, 8)] * 8, "profile": "mean"})
    need(len(terminals) == 584 and len(branches) == 65
         and sum(len(x["children"]) for x in branches) == 648
         and len(values) == 649, "complete fixed graph dimensions")
    locals_ = {}
    for item in branches:
        locals_[item["name"]] = reference_local([values[n] for n in item["children"]],
                                                item["weights"], values[item["name"]], item["profile"])
    adj = {name: I(0) for name in values}
    adj["global"] = I(1)
    raw_grad, logit_grad = {}, {}
    for item in reversed(branches):
        name, local = item["name"], locals_[item["name"]]
        for child, derivative in zip(item["children"], local["child"]):
            adj[child] = adj[child] + adj[name] * derivative
        raw_grad[name] = [adj[name] * x for x in local["raw"]]
        logit_grad[name] = [adj[name] * x for x in local["logit"]]
    return {"terminals": terminals, "values": values, "branches": branches,
            "locals": locals_, "adjoint": adj, "raw_gradient": raw_grad,
            "logit_gradient": logit_grad}


def profile_object(core, name):
    if name == "mean":
        return core.Profile()
    if name == "recursive_mean_variance":
        return core.Profile(alpha=0.25)
    need(name == "implicit_cubic_q8over9", "original profile name")
    return core.Profile(alpha=0.25, beta=1.0, cubic=0.125, dt=0.125)


def attach_call_counter(core):
    original = core.local_value

    def counted(children, weights, profile=core.Profile()):
        check()
        WORK["local_calls_observed"] += 1
        need(WORK["local_calls_observed"] <= 17115, "fixed finite-reference local-call cap")
        if profile.cubic != 0:
            WORK["implicit_calls_observed"] += 1
            need(WORK["implicit_calls_observed"] <= 5705, "fixed implicit-call upper cap")
        return original(children, weights, profile)

    core.local_value = counted


def evaluate_case(core, bridge, case, law, profile):
    nodes = {name: core.Leaf(float(interval.lo)) for name, interval in case["terminals"].items()}
    for item in case["branches"]:
        nodes[item["name"]] = core.Branch(tuple(item["children"]),
                                          tuple(float(w) for w in item["weights"]),
                                          profile_object(core, item["profile"]))
    WORK["direct_global_calls"] += 1
    result = core.evaluate(nodes, "global")
    report = {"law": law, "profile": profile, "value_and_adjoint": {},
              "branches": [], "comparison_encoding":
              "[binary64.hex, outward_lower_times_2^80_decimal_integer, outward_upper_times_2^80_decimal_integer]"}
    need(set(result.values) == set(case["values"])
         and set(result.node_adjoint) == set(case["values"]), "all actual graph nodes reached")
    for name in case["values"]:
        report["value_and_adjoint"][name] = [
            comparison(result.values[name], case["values"][name], name + ":value"),
            comparison(result.node_adjoint[name], case["adjoint"][name], name + ":adjoint")]
    need(set(result.terminal_gradient) == set(case["terminals"]), "every real terminal gradient")
    for name in case["terminals"]:
        need(result.terminal_gradient[name] == result.node_adjoint[name],
             "terminal gradient equals accumulated node adjoint")
    branch_specs, flat_weights = [], []
    for item in case["branches"]:
        name, children, weights = item["name"], item["children"], item["weights"]
        expected = case["locals"][name]
        actual_weights = tuple(float(w) for w in weights)
        WORK["explicit_local_calls"] += 1
        local = core.local_value([result.values[n] for n in children], actual_weights,
                                 profile_object(core, item["profile"]))
        comparisons = {
            "name": name,
            "local_value": comparison(local.value, case["values"][name], name + ":local-value"),
            "local_mean": comparison(local.mean, expected["mean"], name + ":mean"),
            "local_variance": comparison(local.variance, expected["variance"], name + ":variance"),
            "local_child": [], "local_raw_weight": [], "local_weight_logit": [],
            "local_normalized_simplex_cotangent": [], "global_raw_weight": [],
            "global_weight_logit": [],
        }
        total = sum(weights)
        for j in range(len(children)):
            label = name + ":" + str(j)
            comparison(local.probabilities[j], I(weights[j] / total), label + ":normalized")
            comparisons["local_child"].append(
                comparison(local.child_gradient[j], expected["child"][j], label + ":child"))
            comparisons["local_raw_weight"].append(
                comparison(local.weight_gradient[j], expected["raw"][j], label + ":raw"))
            comparisons["local_weight_logit"].append(
                comparison(local.logit_gradient[j], expected["logit"][j], label + ":weight-logit"))
            comparisons["local_normalized_simplex_cotangent"].append(
                comparison(float(total) * local.weight_gradient[j], expected["normalized_simplex"][j],
                           label + ":simplex"))
            comparisons["global_raw_weight"].append(
                comparison(result.weight_gradient[name][j], case["raw_gradient"][name][j],
                           label + ":global-raw"))
            comparisons["global_weight_logit"].append(
                comparison(result.logit_gradient[name][j], case["logit_gradient"][name][j],
                           label + ":global-logit"))
        gauge = sum((w * g for w, g in zip(weights, expected["raw"])), I(0))
        need(gauge.lo <= 0 <= gauge.hi, "independent raw-weight normalization gauge")
        gauge_float = math.fsum(w * g for w, g in zip(actual_weights, local.weight_gradient))
        comparison(gauge_float, gauge, name + ":raw-gauge")
        need(math.isfinite(local.implicit_residual), "finite local implicit residual")
        report["branches"].append(comparisons)
        branch_specs.append(bridge.BranchSpec(name, tuple(children), profile_object(core, item["profile"])))
        flat_weights.extend(actual_weights)
    names = tuple(case["terminals"])
    spec = bridge.GraphSpec(names, tuple(branch_specs), "global")
    WORK["bridge_global_calls"] += 1
    bound = bridge.evaluate_outputs(spec, [nodes[n].value for n in names], flat_weights)
    comparison(bound.value, case["values"]["global"], "bridge:global-value")
    need(len(bound.terminal_gradient) == 584 and len(bound.edge_weight_gradient) == 648,
         "bridge complete flattened actual graph")
    for name, value in zip(names, bound.terminal_gradient):
        comparison(value, case["adjoint"][name], name + ":bridge-terminal")
    edge = 0
    for item in case["branches"]:
        for j in range(len(item["children"])):
            comparison(bound.edge_weight_gradient[edge], case["raw_gradient"][item["name"]][j],
                       item["name"] + ":bridge-edge:" + str(j))
            edge += 1
    report["bridge"] = {"all_584_terminal_and_648_edge_components_checked": True,
                        "root_value_hex": bound.value.hex(),
                        "unexecuted_optional_Torch_wrapper": True}
    report["maximum_implicit_residual_hex"] = result.max_implicit_residual.hex()
    return result, report


def physical_sensitivities(leaf_gradient, q, interval):
    zero = (lambda: I(0)) if interval else (lambda: 0.0)
    s = [[zero() for _ in range(5)] for _ in range(9)]
    s[0][4] = leaf_gradient[0]
    for n in range(8):
        a, start = n // 2, 1 + 9 * n
        s[0][a] = s[0][a] + leaf_gradient[start] * q[n + 1][4] / 2
        s[n + 1][4] = leaf_gradient[start] * q[0][a] / 2
        for b in range(4):
            pair_sum = leaf_gradient[start + 1 + 2 * b] + leaf_gradient[start + 2 + 2 * b]
            s[0][a] = s[0][a] + pair_sum * q[n + 1][b] / 4
            s[n + 1][b] = pair_sum * q[0][a] / 4
    return s


def actor_chain(case, result, rows, raw, groups, actors):
    interval_physical, numeric_physical = [], []
    leaf_report = []
    for c in range(8):
        interval = [I(0) for _ in range(73)]
        numeric = [0.0 for _ in range(73)]
        interval[0] = case["raw_gradient"][root_name(c)][0]
        numeric[0] = result.weight_gradient[root_name(c)][0]
        for g, members in enumerate(groups[c]):
            for j, i in enumerate(members):
                interval[i] = (case["raw_gradient"][group_name(c, g)][j]
                               + case["raw_gradient"][root_name(c)][g + 1])
                numeric[i] = (result.weight_gradient[group_name(c, g)][j]
                              + result.weight_gradient[root_name(c)][g + 1])
        leaf_report.append([comparison(numeric[i], interval[i],
                                       "leaf-mass:" + str(c) + ":" + str(i)) for i in range(73)])
        interval_physical.append(physical_sensitivities(interval, rows[c], True))
        numeric_physical.append(physical_sensitivities(numeric, [[float(v) for v in row] for row in rows[c]], False))
    report, logit_intervals = [], []
    for k, actor in enumerate(actors):
        c, occurrences = actor["context"], actor["physical_nodes"]
        s = [sum((interval_physical[c][n][j] for n in occurrences), I(0)) for j in range(5)]
        sn = [math.fsum(numeric_physical[c][n][j] for n in occurrences) for j in range(5)]
        r = raw[c][occurrences[0]]
        total = bounded(sum(r))
        p = [v / total for v in r]
        center = sum((s[j] * p[j] for j in range(5)), I(0))
        rn = [float(v) for v in r]
        rtotal = math.fsum(rn)
        pn = [v / rtotal for v in rn]
        centern = math.fsum(pn[j] * sn[j] for j in range(5))
        raw_derivative = [F(11, 16) * (s[j] - center) / total for j in range(5)]
        logit = [F(11, 16) * p[j] * (s[j] - center) for j in range(5)]
        rawn = [(11 / (16 * rtotal)) * (sn[j] - centern) for j in range(5)]
        logitn = [(11 / 16) * pn[j] * (sn[j] - centern) for j in range(5)]
        record = {**actor, "actor_index": k, "q_sensitivity": [], "raw_derivative": [],
                  "formal_logit_derivative": []}
        for j in range(5):
            record["q_sensitivity"].append(comparison(sn[j], s[j], "shared-q:" + str(k) + ":" + str(j)))
            record["raw_derivative"].append(comparison(rawn[j], raw_derivative[j],
                                                       "shared-raw:" + str(k) + ":" + str(j)))
            record["formal_logit_derivative"].append(comparison(logitn[j], logit[j],
                                                                "shared-logit:" + str(k) + ":" + str(j)))
        gauge = sum(logit, I(0))
        need(gauge.lo <= 0 <= gauge.hi, "shared formal-logit zero-sum gauge")
        comparison(math.fsum(logitn), gauge, "shared-logit-gauge:" + str(k))
        report.append(record)
        logit_intervals.append(logit)
    return {"all_leaf_mass_channels": leaf_report, "shared_actors": report}, logit_intervals


def context_evaluate(core, c, phi, groups, q, profile):
    masses = leaf_law(q, floating=True)
    nodes = {terminal_name(c, i): core.Leaf(float(phi[i])) for i in range(73)}
    outer = [terminal_name(c, 0)]
    weights = [masses[0]]
    for g, indices in enumerate(groups):
        name = group_name(c, g)
        local_weights = tuple(masses[i] for i in indices)
        nodes[name] = core.Branch(tuple(terminal_name(c, i) for i in indices), local_weights,
                                  profile_object(core, profile))
        outer.append(name)
        weights.append(math.fsum(local_weights))
    nodes[root_name(c)] = core.Branch(tuple(outer), tuple(weights), profile_object(core, profile))
    WORK["context_FD_calls"] += 1
    need(WORK["context_FD_calls"] <= 1920, "fixed context FD evaluation cap")
    return core.evaluate(nodes, root_name(c)).value


def finite_differences(core, profile, refs, raw, phi, groups, actors):
    output = []
    for k, actor in enumerate(actors):
        c, occurrences = actor["context"], actor["physical_nodes"]
        for j in range(5):
            check()
            CURRENT.update({"stage": "formal_actor_FD", "profile": profile, "actor": k, "coordinate": j})
            values = []
            for sign in (-1, 1):
                q = []
                for n in range(9):
                    r = [float(v) for v in raw[c][n]]
                    if n in occurrences:
                        r[j] *= 1 + sign * float(FD_H)
                    total = math.fsum(r)
                    need(total > 0 and all(x > 0 for x in r), "positive formal perturbation")
                    q.append([(1 + 11 * x / total) / 16 for x in r])
                values.append(context_evaluate(core, c, phi[c], groups[c], q, profile))
            derivative = (values[1] - values[0]) / (2 * float(FD_H)) / 8
            reference = refs[k][j].outward80()
            observed = ff(derivative)
            scale = 1 + max(abs(reference.lo), abs(reference.hi))
            allowed = FD_EPS * scale
            error = max(abs(observed - reference.lo), abs(observed - reference.hi))
            CURRENT.update({"minus_hex": values[0].hex(), "plus_hex": values[1].hex(),
                            "derivative_hex": derivative.hex(), "error": pair(error), "allowed": pair(allowed)})
            need(error <= allowed, "fixed actual-context formal-logit FD consistency")
            WORK["FD_directions"] += 1
            output.append({"profile": profile, "actor": k, "context": c, "coordinate": j,
                           "physical_occurrences": occurrences,
                           "minus_context_value_hex": values[0].hex(),
                           "plus_context_value_hex": values[1].hex(),
                           "global_derivative_hex": derivative.hex(),
                           "reference_Q80": [str(int(reference.lo * GRID)), str(int(reference.hi * GRID))],
                           "error": pair(error), "allowed": pair(allowed)})
            FD_LOG.append(output[-1])
    return output


SUCCESS_COUNTS = {
    "actor_laws": 72, "leaf_laws": 24, "terminal_reconstructions": 584,
    "exact_certificate_locals": 648, "endpoint_polynomials": 432,
    "new_exact_inverse_searches": 0, "direct_global_calls": 9,
    "bridge_global_calls": 9, "explicit_local_calls": 585,
    "context_FD_calls": 1920, "FD_directions": 960,
    "local_calls_observed": 17115, "implicit_calls_observed": 5696,
}


def lower_limit(kind, desired_soft, desired_hard):
    soft, hard = resource.getrlimit(kind)
    new_hard = desired_hard if hard == resource.RLIM_INFINITY else min(hard, desired_hard)
    new_soft = min(new_hard, desired_soft if soft == resource.RLIM_INFINITY else soft, desired_soft)
    resource.setrlimit(kind, (new_soft, new_hard))


def interrupted(signum, frame):
    raise Limited("bounded signal " + str(signum))


def main():
    global OUTPUT, PUBLISH
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    input_path = Path(args.input).resolve(strict=True)
    base = input_path.parent
    need(input_path.name == "INPUT.json" and not Path(args.input).is_symlink(),
         "fixed explicit input filename")
    official = os.environ.get("HEPTA_PRIVATE_INPUT_ROOT")
    if official is not None:
        need(base == Path(official).resolve(strict=True), "official flat private-input root")
    root = base.parent
    work = root / "work"
    need(work.is_dir() and not work.is_symlink(), "pre-existing distinct task work directory")
    OUTPUT = work / "actual_dag_adjoint_v1"
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    signal.signal(signal.SIGALRM, interrupted)
    signal.signal(signal.SIGXCPU, interrupted)
    remaining = 50 - (time.monotonic() - T0)
    if remaining <= 0:
        raise Limited("whole-entry publication wall budget exhausted before admission")
    signal.setitimer(signal.ITIMER_REAL, remaining)
    lower_limit(resource.RLIMIT_AS, 512 << 20, 512 << 20)
    lower_limit(resource.RLIMIT_CPU, 36, 37)
    sys.dont_write_bytecode = True
    need(sys.implementation.name == "cpython" and sys.version_info >= (3, 10)
         and sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
         and sys.float_info.max_exp == 1024 and sys.float_info.rounds == 1,
         "CPython with nearest-rounding binary64 reference arithmetic")
    result_pin = None
    try:
        CURRENT.update({"stage": "admission"})
        need(input_path.stat().st_size <= 65536, "bounded concrete input")
        input_bytes = input_path.read_bytes()
        WORK["read_bytes"] += len(input_bytes)
        need(hashlib.sha256(input_bytes).hexdigest() == args.input_sha256,
             "complete concrete input hash")
        spec = json.loads(input_bytes)
        need(spec["source"]["basename"] == Path(__file__).name
             and Path(__file__).resolve().parent == base, "single staged verifier source")
        own = read_pin(base, spec["source"])
        need(spec["success_counts"] == SUCCESS_COUNTS, "fixed exact success menu")
        need(spec["work_budget"] == {
            "work_cpu_seconds": 30, "work_wall_seconds": 42,
            "publication_cpu_seconds": 35, "publication_wall_seconds": 50,
            "address_space_bytes": 536870912, "single_input_output_bytes": 4194304,
            "aggregate_input_bytes": 8388608, "aggregate_output_bytes": 8388608,
            "two_pass_read_bytes": 16777216, "counted_rational_products": 2000000,
            "rational_bits": 8192, "RLIMIT_CPU_soft": 36, "RLIMIT_CPU_hard": 37},
            "fixed bounded work/publication contract")
        need(set(spec["files"]) == set(ROLES), "fixed staged dependency role set")
        need(len(spec["files"]) + 2 == 13 and
             len(input_bytes) + len(own) + sum(p["bytes"] for p in spec["files"].values()) <= 8 << 20,
             "thirteen flat inputs fit current private-input contract")
        payloads = {role: read_pin(base, spec["files"][role]) for role in ROLES}
        data, prior, producer_files, selected, identities, partition = admitted(spec, base, payloads)
        raw, rows, phi, terminal_records, actors, groups = reconstruct(data, selected, identities, partition)
        emit("ADMISSION.json", {
            "schema": SCHEMA + ".admission", "normal": True,
            "input": digest(input_bytes), "source": digest(own),
            "dependencies": {role: digest(payloads[role]) for role in ROLES},
            "checkpoint": CKPT, "original_selected_label": LABEL, "thetaF": False,
            "terminal_fee_and_Q32_reconstruction": terminal_records,
            "public_actor_occurrences": actors,
            "original_synthetic_tests_reused": {"tests": 8, "passed": 6, "Torch_skipped": 2},
            "new_codec_or_archive_decodes": 0,
            "inherited_report_scope": "accepted independently decoded qualities and literal public equivalence; no new neural or media execution",
        })
        core = imported(base, "recursive_ndu_adjoint")
        bridge = imported(base, "neural_ndu_bridge")
        need(bridge.core is core, "one fixed finite-graph module identity")
        attach_call_counter(core)
        cases = []
        for law in LAWS:
            for profile in PROFILES:
                CURRENT.clear()
                CURRENT.update({"stage": "case", "law": law, "profile": profile})
                case = checked_case(data["assessment"], prior, phi, rows, groups, law, profile)
                evaluated, report = evaluate_case(core, bridge, case, law, profile)
                if law == "continuous_q":
                    report["actor_chain"], refs = actor_chain(case, evaluated, rows[law], raw, groups, actors)
                else:
                    report["actor_chain"] = {"not_differentiated":
                                             "Hamilton/fine integer law is held fixed; no actual integer-logit derivative claimed"}
                name = "CASE_" + law + "_" + profile + ".json"
                case_pin = emit(name, report)
                cases.append({"law": law, "profile": profile, "file": case_pin,
                              "global_value_hex": evaluated.value.hex()})
                if law == "continuous_q":
                    finite_differences(core, profile, refs, raw, phi, groups, actors)
                del case, evaluated, report
        emit("FINITE_DIFFERENCES.json", {
            "schema": SCHEMA + ".formal-logit-FD", "normal": True,
            "step": pair(FD_H), "tolerance": pair(FD_EPS), "directions": FD_LOG,
            "mean_prior_applied_once": True,
            "scope": "fixed actual public graph, multiplicative raw-weight coordinate tangent; not neural theta or discrete allocator derivative",
        })
        CURRENT.clear()
        CURRENT.update({"stage": "postimage"})
        need(input_path.read_bytes() == input_bytes, "complete concrete INPUT postimage")
        WORK["read_bytes"] += len(input_bytes)
        need(read_pin(base, spec["source"]) == own, "complete verifier source postimage")
        for role in ROLES:
            need(read_pin(base, spec["files"][role]) == payloads[role], "complete dependency postimage")
        for key, expected in SUCCESS_COUNTS.items():
            need(WORK[key] == expected, "entire fixed success count: " + key)
        check()
        PUBLISH = True
        result_pin = emit("RESULT.json", {
            "schema": SCHEMA, "normal": True, "status": "COMPLETE_ACTUAL_HALF_PUBLIC_DAG_ADJOINT_MENU",
            "checkpoint_sha256": CKPT, "old_selected_label": LABEL, "thetaF": False,
            "case_reports": cases, "work": dict(WORK),
            "maximum_interval_scaled_error": pair(WORST["scaled_error"]),
            "maximum_interval_error_label": WORST["label"],
            "interval_tolerance": pair(EPS), "FD_tolerance": pair(FD_EPS),
            "original_three_laws_and_three_profiles_unchanged": True,
            "cost_charged_exactly_once_before_Q32": True,
            "shared_actor_formal_logit_scope_only": True,
            "new_exact_Q80_inverse_searches": 0,
            "new_theta": 0, "neural_forward": 0, "VJP": 0, "codec": 0, "LP": 0,
            "old_toy_test_replays": 0, "heldout": 0,
            "hard_F32_policy_or_full_theta_derivative_verified": False,
            "global_NDU_training_or_optimality_closed": False,
            "remaining_original_kappa_constraints_not_reclassified": True,
        })
        runtime = {"schema": SCHEMA + ".runtime", "normal": True,
                   "cpu_seconds": time.process_time() - C0, "wall_seconds": time.monotonic() - T0,
                   "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                   "read_bytes": WORK["read_bytes"], "counted_rational_products": WORK["counted_rational_products"],
                   "local_call_counter_is_instrumented_at_original_function_boundary": True,
                   "source_code_bytes_unchanged": True,
                   "output_path": str(OUTPUT), "no_child_process_or_network": True}
        emit("RUNTIME.json", runtime)
        need(len(FILES) == 13, "thirteen complete payloads before manifest")
        emit("MANIFEST.json", {"schema": SCHEMA + ".publication", "normal": True,
                               "publication_complete": True, "files": list(FILES)})
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps({"normal": True, "status": "COMPLETE_ACTUAL_HALF_PUBLIC_DAG_ADJOINT_MENU",
                          "files": len(FILES), "checks": WORK["checks"], "result": result_pin},
                         sort_keys=True))
        return 0
    except Exception as error:
        PUBLISH = True
        original = {"type": type(error).__name__, "message": str(error)}
        failure = {"schema": SCHEMA + ".failure", "normal": False,
                   "status": "INCOMPLETE_FIXED_DATA_MENU", "original_error": original,
                   "current": dict(CURRENT), "work": dict(WORK),
                   "completed_FD_records": FD_LOG, "completed_output_pins": list(FILES),
                   "no_uncompleted_case_treated_as_success": True,
                   "thetaF_or_original_restoration_status_changed": False}
        publication_error = None
        try:
            emit("FAILURE.json", failure)
            emit("MANIFEST.json", {"schema": SCHEMA + ".publication", "normal": False,
                                   "publication_complete": False, "files": list(FILES),
                                   "original_error": original})
        except Exception as second:
            publication_error = {"type": type(second).__name__, "message": str(second)}
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps({"normal": False, "status": "INCOMPLETE_FIXED_DATA_MENU",
                          "original_error": original, "publication_error": publication_error,
                          "completed_files": len(FILES)}, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
