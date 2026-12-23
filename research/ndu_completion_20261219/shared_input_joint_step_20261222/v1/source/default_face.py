"""Compare the required first default-input Float call with its saved original."""
import hashlib
import math
from pathlib import Path
import stat
import step_math as sm
from external_inputs import INITIAL_THETA

FIXTURE_BYTES = 26159
FIXTURE_SHA256 = "d73921b4eb568bfad71a5293abf116058353b40dc9b972fd5ef82ef2ed4a700b"
FIELDS = {"gradient", "policy", "reverse_leaves", "reverse_visits", "trace"}


def verify(current, shared_theta, local_theta):
    import json
    path = Path(__file__).resolve().parent.parent / "fixtures_v1/default_feature1_initial.json"
    before = path.lstat()
    sm.require(stat.S_ISREG(before.st_mode), "default_fixture_regular_file")
    raw = path.read_bytes()
    sm.require(len(raw) == FIXTURE_BYTES and hashlib.sha256(raw).hexdigest() == FIXTURE_SHA256,
               "default_fixture_original_bytes")
    expected = json.loads(raw)
    sm.require(set(expected) == FIELDS == set(current), "default_fixture_five_fields")
    actual_hex = tuple(float(v).hex() for v in shared_theta)
    sm.require(actual_hex == tuple(v.hex() for v in INITIAL_THETA) ==
               tuple(float(v).hex() for v in local_theta), "default_initial_parameter_bits")
    counts = dict(values=0, floats=0, integers=0, booleans=0, strings=0,
                  nulls=0, lists=0, dictionaries=0)

    def equal(left, right, location):
        sm.require(type(left) is type(right), "default_type:" + location)
        counts["values"] += 1
        if type(left) is float:
            sm.require(math.isfinite(left) and math.isfinite(right) and
                       left.hex() == right.hex(), "default_float_bits:" + location)
            counts["floats"] += 1
        elif type(left) is dict:
            sm.require(set(left) == set(right), "default_keys:" + location)
            counts["dictionaries"] += 1
            for key in sorted(left):
                equal(left[key], right[key], location + "." + key)
        elif type(left) is list:
            sm.require(len(left) == len(right), "default_length:" + location)
            counts["lists"] += 1
            for index, (a, b) in enumerate(zip(left, right)):
                equal(a, b, location + "[" + str(index) + "]")
        else:
            sm.require(type(left) in (int, bool, str) or left is None,
                       "default_supported_json_type:" + location)
            sm.require(left == right, "default_scalar:" + location)
            key = "nulls" if left is None else {int: "integers", bool: "booleans",
                                              str: "strings"}[type(left)]
            counts[key] += 1

    equal(current, expected, "root")
    after = path.lstat()
    attributes = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
    sm.require(stat.S_ISREG(after.st_mode) and
               all(getattr(before, k) == getattr(after, k) for k in attributes) and
               path.read_bytes() == raw,
               "default_fixture_unchanged")
    return dict(passed=True, original_fixture_sha256=FIXTURE_SHA256,
                original_fixture_bytes=FIXTURE_BYTES, field_names=sorted(FIELDS),
                parameter_hex=list(actual_hex), comparisons=counts,
                extra_solver_calls=0, extra_reverse_calls=0,
                scope="first iteration feature=1; required call, not a replay of 17/193")
