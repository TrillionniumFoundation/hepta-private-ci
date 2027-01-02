"""One new finite test protocol; does not rerun Root's 12 joint-moment checks."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
from fractions import Fraction as Q

ROOT = Path(__file__).resolve().parent
START = time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (3, 4))
resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024, 128 * 1024 * 1024))
signal.alarm(5)
available = os.sched_getaffinity(0)
os.sched_setaffinity(0, {min(available)})
SOURCE_NAMES = ("terminal_edit.py", "FIXED_NEW_CASES.json", "run_new_checks.py",
                "TEST_PROTOCOL.json")
def identities():
    return {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            for name in SOURCE_NAMES for raw in [(ROOT / name).read_bytes()]}
BEFORE = identities()
FREEZE = json.loads((ROOT / "TEST_SOURCE_FREEZE.json").read_bytes())
assert BEFORE == FREEZE["files"], "FROZEN_NEW_TEST_SOURCE"
spec = importlib.util.spec_from_file_location("fixed_joint_terminal_edit", ROOT / "terminal_edit.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
F = json.loads((ROOT / "FIXED_NEW_CASES.json").read_bytes())
OUT = ROOT / "actual_once"
OUT.mkdir(mode=0o700)
JOURNAL = (OUT / "RECORDS.jsonl").open("xb")
CASES = []
COUNTS = {}
def enc(x):
    if type(x) is Q:
        return {"n": str(x.numerator), "d": str(x.denominator)}
    if type(x) is bytes:
        return {"bytes": len(x), "sha256": hashlib.sha256(x).hexdigest()}
    if type(x) is dict:
        return {k: enc(v) for k, v in x.items()}
    if type(x) in (tuple, list):
        return [enc(v) for v in x]
    return x
def emit(x):
    raw = (json.dumps(enc(x), sort_keys=True) + "\n").encode()
    assert JOURNAL.tell() + len(raw) <= 128 * 1024, "JOURNAL_BOUND"
    JOURNAL.write(raw)
    JOURNAL.flush()
    os.fsync(JOURNAL.fileno())
def invoke(name, *args, **kwargs):
    counts = COUNTS.setdefault(name, {"attempts": 0, "returns": 0, "raises": 0})
    counts["attempts"] += 1
    try:
        out = getattr(M, name)(*args, **kwargs)
    except BaseException:
        counts["raises"] += 1
        raise
    counts["returns"] += 1
    return out
def record(name, result, rejection=False):
    row = {"name": name, "pass": True, "expected_rejection": rejection, "result": enc(result)}
    CASES.append(row)
    emit(row)
def reject(name, function, text):
    try:
        function()
    except M.ContractError as error:
        assert text in str(error), (name, str(error))
        record(name, {"reason": str(error)}, True)
    else:
        raise AssertionError("ACCEPTED_INVALID_" + name)
def qv(xs):
    return tuple(Q(x) for x in xs)
def qm(rows):
    return tuple(qv(row) for row in rows)

try:
    emit({"event": "START", "source": BEFORE, "case_plan": F["expected_cases"],
          "new_local_math": True, "original_Root_cases_reexecuted": False})
    law = F["joint_law"]
    kernel = {name: qm(law[name]) for name in ("P", "B", "K", "L")}
    kernel.update({name: qv(law[name]) for name in ("c", "d")})
    identity = {key: hashlib.sha256(("NEW_SYNTHETIC_FIXED_LAW:" + key).encode()).hexdigest()
                for key in M.IDENTITY_KEYS}
    cache = invoke("compile_joint_cache", kernel, qm(law["fundamental"]),
                   qv(law["initial"]), identity)
    expected = law["hand_cache"]
    assert cache["p"] == qv(expected["p"])
    assert cache["reward_absorption_cross"] == qv(expected["reward_absorption_cross"])
    assert cache["reward_mean"] == Q(expected["reward_mean"])
    assert cache["reward_second"] == Q(expected["reward_second"])
    for case in F["radical_comparisons"]:
        args = tuple(Q(case[k]) for k in ("mean_increment", "variance0", "variance1", "beta", "delta"))
        relation = invoke("compare_ndu_delta", *args)
        packet = invoke("pack_native_comparison", *args)
        observed = invoke("native_polynomial_reference", packet)
        expected_bytes = bytearray(4096)
        struct.pack_into("<8Q", expected_bytes, 0, M.MAGIC_OUT, 1, 2432, 1,
                         {0: 0, 1: 1, -1: 2}[case["relation"]], case["branch"], 0, 0)
        assert relation == observed["relation"] == case["relation"]
        assert observed["branch"] == case["branch"]
        assert observed["output_bytes"] == bytes(expected_bytes)
        assert observed["maximum_reference_bits"] <= 1028
        record(case["name"], {"exact_relation": relation, "integer_reference": observed,
                              "packet": packet, "expected_output": bytes(expected_bytes)})
    base, weights = qv(law["terminal_base"]), qm(law["F"])
    for case in law["edits"]:
        observed = invoke("evaluate_terminal_edit", cache, base, weights, qv(case["h"]),
                          identity, cache["fixed_law_digest"], edit_kind=case["kind"])
        assert observed["after"]["mean"] == Q(case["mean"])
        assert observed["after"]["variance"] == Q(case["variance"])
        assert observed["exact_ndu_relation"] == case["relation"]
        assert observed["mapping"]["mean_linear"] == (Q(), Q(1))
        assert observed["mapping"]["variance_linear_half"] == (Q(1,2), Q())
        assert observed["mapping"]["variance_quadratic"] == ((Q(1), Q()), (Q(), Q()))
        assert observed["economic_improvement_claim"] is False
        assert observed["edit_kind"] == case["kind"]
        record(case["name"], observed)
    reject("incorrect_inverse", lambda: invoke("compile_joint_cache", kernel, ((Q(1),),),
                                               qv(law["initial"]), identity), "INVERSE_RESIDUAL")
    for key in F["version_rejections"]:
        changed = dict(identity)
        changed[key] = "0" * 64
        reject("changed_" + key, lambda changed=changed: invoke(
            "evaluate_terminal_edit", cache, base, weights, (Q(), Q()), changed,
            cache["fixed_law_digest"]), "FIXED_KERNEL_VERSION_CHANGED")
    tampered = dict(cache)
    tampered["reward_mean"] = Q(2)
    reject("cache_tamper", lambda: invoke("evaluate_terminal_edit", tampered, base, weights,
           (Q(), Q()), identity, cache["fixed_law_digest"]), "CACHE_CONTENT_CHANGED")
    # Fixed byte mutations, not additional payoff computations.
    raw = struct.pack("<15Q", M.MAGIC_IN, 1, 2432, 11, 0, 1, 1, 1, 1, 1, 1, 0, 1, 3, 1)
    reject("packet_length", lambda: invoke("native_polynomial_reference", raw[:-1]),
           "PACKET_LENGTH")
    bad = bytearray(raw); struct.pack_into("<Q", bad, 48, 0)
    reject("packet_zero_denominator", lambda: invoke("native_polynomial_reference", bytes(bad)),
           "POSITIVE_DENOMINATORS")
    badzero = bytearray(raw)
    struct.pack_into("<Q", badzero, 32, 1); struct.pack_into("<Q", badzero, 40, 0)
    reject("packet_negative_zero", lambda: invoke("native_polynomial_reference", bytes(badzero)),
           "GAIN_SIGN")
    reject("outside_Q64_encoding", lambda: invoke("pack_native_comparison",
           Q(1 << 64), Q(), Q()), "NATIVE_Q64_SUBDOMAIN")
    reject("negative_variance", lambda: invoke("compare_ndu_delta", Q(), Q(-1), Q()),
           "NDU_DOMAIN")
    impossible = dict(cache)
    impossible["reward_second"] = Q()
    impossible["cache_digest"] = M.canonical_hash({k: v for k, v in impossible.items()
                                                  if k != "cache_digest"})
    reject("unrealizable_cache_second", lambda: invoke("terminal_moments", impossible, base),
           "JOINT_REWARD_ABSORPTION_REALIZABILITY")
    expected_counts = {
        "compile_joint_cache": {"attempts": 2, "returns": 1, "raises": 1},
        "compare_ndu_delta": {"attempts": 14, "returns": 13, "raises": 1},
        "pack_native_comparison": {"attempts": 14, "returns": 13, "raises": 1},
        "native_polynomial_reference": {"attempts": 16, "returns": 13, "raises": 3},
        "evaluate_terminal_edit": {"attempts": 8, "returns": 3, "raises": 5},
        "terminal_moments": {"attempts": 1, "returns": 0, "raises": 1},
    }
    assert COUNTS == expected_counts
    assert len(CASES) == 28 and sum(x["expected_rejection"] for x in CASES) == 12
    AFTER = identities()
    assert AFTER == BEFORE
    assert time.monotonic() - START < 4, "SUCCESS_WORK_BOUND"
    report = {"schema": "hepta.joint-moment-terminal-edit.new-checks.v1", "pass": True,
              "cases": CASES, "explicit_entry_counts": COUNTS,
              "count_scope": "Top-level entries called by this runner; nested arithmetic helpers are included in their cost, not claimed zero.",
              "source": BEFORE, "source_after_equal": True,
              "new_original_evaluate_calls": 0, "original_Root_12_cases_reexecuted": False,
              "new_C_score_calls": 0, "new_model_calls": 0, "optimizer_calls": 0,
              "new_HIA_author_calls": 0, "new_VM_or_native_calls": 0,
              "wall_prefix_seconds": time.monotonic() - START,
              "cpu_prefix_seconds": time.process_time(),
              "python": sys.version, "executable": sys.executable}
    raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    assert len(raw) <= 256 * 1024
    with (OUT / "RESULT.json").open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    emit({"event": "COMPLETE", "result_bytes": len(raw),
          "result_sha256": hashlib.sha256(raw).hexdigest(), "cases": 28})
    print(json.dumps({"pass": True, "cases": 28, "expected_rejections": 12,
                      "explicit_entry_counts": COUNTS, "result_bytes": len(raw),
                      "result_sha256": hashlib.sha256(raw).hexdigest()}))
except BaseException as error:
    emit({"event": "FAILURE", "type": type(error).__name__, "message": str(error),
          "completed_cases": len(CASES), "explicit_entry_counts": COUNTS})
    raise
finally:
    JOURNAL.close()
    signal.alarm(0)
