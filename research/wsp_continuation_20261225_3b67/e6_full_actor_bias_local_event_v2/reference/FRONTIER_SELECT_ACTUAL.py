"""One bounded selection from the complete, separately collected TRAIN curve.

Creates a 32-byte research proposal after all identity gates. This entry never
imports a model, evaluates a world, edits a checkpoint, or adopts the proposal.
"""
from collections import Counter
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import types
import zlib

HERE = Path(__file__).resolve().parent
OPERATION = "wsp-3b67-e6-actual-radius-frontier-v1-q1"
RADIUS_WORD = 0x3FF0000000000000
EXPECTED = {
    "frontier.py": {"bytes": 5986, "sha256": "5b47ac654e9be2af561cea0b0655b025f4a93ca0f3d5cb76696fcb99a0ce124d"},
    "rn64_reference.py": {"bytes": 17687, "sha256": "34a6c733b746ba05168a89f25773230385d4aa899947ba15a9d61d61ed9563be"},
    "TINY_RESULT.json": {"bytes": 7250, "sha256": "c29fb1a5f571d72c5b8bbf4c5b52423bb550c92ebd1187efbc97fc48ed1a32fe"},
    "TINY_OUTER_RESULT.json": {"bytes": 5116, "sha256": "6b997f3ca4afe05313c7a29d7e7f3c59b446f5d28cfffb79ff9648625e89fbbb"},
    "B2_PARENT.f64le": {"bytes": 32, "sha256": "6a8edcfb42dc20ee12c37ab7c4841a4f65eef3d7e36703eb854e7ccae3f5c999"},
    "PREDECLARED_RADIUS_ANALYSIS.json": {"bytes": 1163, "sha256": "0e139883fc07d6afbef2d08a761052c64de2e5d9c32d85b970568b6028cf5de6"},
}
LIMITS = {"CPU_soft_seconds": 20, "CPU_hard_seconds": 25,
          "address_space_bytes": 536870912, "alarm_seconds": 35,
          "outer_seconds": 45, "file_bytes": 4194304}
INPUTS = {"event_result", "event_environment", "curve", "threshold_result", "input_binding",
          "event_trusted_terminal", "event_collection_receipt"}
CURVE_KEYS = {"word_start", "word_end_exclusive", "mean", "risk", "calls", "J", "atoms"}
RAW_CAP = 128 << 20
ROW_CAP = 1 << 20


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def identity(value):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= RAW_CAP
         and type(value["sha256"]) is str and len(value["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in value["sha256"]), "IDENTITY_SCHEMA")
    return value


def document(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    def bad(_):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def wire(value):
    def exact(x):
        if type(x) is Fraction:
            return {"numerator": str(x.numerator), "denominator": str(x.denominator)}
        raise TypeError(type(x).__name__)
    return (json.dumps(value, default=exact, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def version(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)


def read(path, cap, expected=None, old_version=None):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "ABSOLUTE_REGULAR_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 <= a.st_size <= cap,
             "BOUNDED_SINGLE_LINK_FILE")
        raw = f.read(cap + 1)
        b = os.fstat(f.fileno())
    need(version(a) == version(b) and len(raw) == a.st_size <= cap, "STABLE_FILE_SNAPSHOT")
    if expected is not None:
        need(pin(raw) == identity(expected), "FILE_IDENTITY:" + path.name)
    if old_version is not None:
        need(version(a) == tuple(old_version), "FILE_VERSION_AFTER:" + path.name)
    return raw, version(a)


def exact_fraction(value):
    need(type(value) is dict and set(value) == {"numerator", "denominator"}, "EXACT_FRACTION_SCHEMA")
    for key in value:
        text = value[key]
        need(type(text) is str and 1 <= len(text) <= 80000, "BOUNDED_DECIMAL_FRACTION")
        need(text == str(int(text)), "CANONICAL_DECIMAL_INTEGER")
    numerator, denominator = int(value["numerator"]), int(value["denominator"])
    need(denominator > 0 and max(abs(numerator).bit_length(), denominator.bit_length()) <= 262144,
         "BOUNDED_POSITIVE_DENOMINATOR")
    result = Fraction(numerator, denominator)
    need(result.numerator == numerator and result.denominator == denominator, "REDUCED_EXACT_FRACTION")
    return result


def parse_curve(raw, expected_rows, counts):
    need(type(expected_rows) is int and 1 <= expected_rows <= 1387, "FIXED_FULL_CURVE_ROW_CAP")
    decoder = zlib.decompressobj(31)
    expanded = decoder.decompress(raw, RAW_CAP + 1)
    need(len(expanded) <= RAW_CAP and decoder.eof and not decoder.unconsumed_tail
         and not decoder.unused_data, "ONE_COMPLETE_BOUNDED_GZIP_MEMBER")
    need(expanded.endswith(b"\n"), "COMPLETE_JSONL_ENDING")
    rows = expanded.splitlines()
    need(len(rows) == expected_rows and all(0 < len(r) <= ROW_CAP for r in rows), "EVERY_CURVE_ROW")
    result = []
    for raw_row in rows:
        row = document(raw_row)
        need(type(row) is dict and set(row) == CURVE_KEYS, "CLOSED_CURVE_ROW_SCHEMA")
        for key in ("mean", "risk", "calls", "J"):
            row[key] = exact_fraction(row[key])
        result.append(row)
        counts["complete_curve_rows_decoded"] += 1
    counts["decoded_curve_bytes"] = len(expanded)
    return tuple(result)


def no_models():
    need(not any(n.split(".")[0] in {"numpy", "torch", "jax", "scipy", "tensorflow"}
                 for n in sys.modules), "NO_MODEL_OR_NUMERICAL_LIBRARY_IMPORTS")


def limit(key, soft, hard):
    old = resource.getrlimit(key)
    need((old[0] == resource.RLIM_INFINITY or old[0] >= soft)
         and (old[1] == resource.RLIM_INFINITY or old[1] >= hard), "NO_LIMIT_WEAKENING")
    resource.setrlimit(key, (soft, hard))


def main():
    need(len(sys.argv) == 3, "REQUEST_SHA_AND_APPROVAL_SHA")
    for digest in sys.argv[1:]:
        need(len(digest) == 64 and all(c in "0123456789abcdef" for c in digest), "SHA_ARGUMENT")
    request_raw, request_version = read(HERE / "REQUEST.json", 1 << 20)
    approval_raw, approval_version = read(HERE / "ROOT_APPROVAL.json", 1 << 20)
    need(pin(request_raw)["sha256"] == sys.argv[1] and pin(approval_raw)["sha256"] == sys.argv[2],
         "PINNED_EXECUTION_CONTROLS")
    request, approval = document(request_raw), document(approval_raw)
    need(request["schema"] == "hepta.e6.actual-radius-frontier.request.v1"
         and request["operation_key"] == OPERATION and request["limits"] == LIMITS,
         "FIXED_ACTUAL_SELECTION_REQUEST")
    need(approval["schema"] == "hepta.e6.actual-radius-frontier.root-approval.v1"
         and approval["operation_key"] == OPERATION and approval["authorized"] is True
         and approval["request"] == pin(request_raw) and approval["allowed_runs"] == 1
         and approval["proposal_only"] is True and approval["production_adoption"] is False
         and approval["independently_verified_original_event_terminal_and_collection"] is True,
         "ROOT_APPROVED_SINGLE_PROPOSAL")
    out = HERE / "run_q1"
    out.mkdir(mode=0o700, exist_ok=False)
    started, cpu_started = time.monotonic(), time.process_time()
    tracked = {str(HERE / "REQUEST.json"): {"identity": pin(request_raw), "version": request_version, "cap": 1 << 20},
               str(HERE / "ROOT_APPROVAL.json"): {"identity": pin(approval_raw), "version": approval_version, "cap": 1 << 20}}
    counts, artifacts = Counter(), {}
    selection = None
    proposal = None
    result = {"schema": "hepta.e6.actual-radius-frontier.result.v1", "operation_key": OPERATION,
              "passed": False, "phase": "preflight", "selection_started": False,
              "new_worlds": 0, "new_PMF_or_graph_evaluations": 0, "model_calls": 0,
              "gradient_calls": 0, "TEST_queries": 0, "Core_calls": 0, "native_calls": 0,
              "checkpoint_writes": 0, "adoption_authorized": False, "production_eligible": False,
              "full_Actor_equivalence": False, "fresh_holdout_quality_evaluated": False,
              "automatic_retry": False, "decision": None}
    def checked(path, cap, expected=None):
        need(str(path) not in tracked, "ONE_BEFORE_READ_PER_FILE")
        raw, old = read(path, cap, expected)
        tracked[str(path)] = {"identity": pin(raw), "version": old, "cap": cap}
        return raw
    def publish(name, raw):
        need(Path(name).name == name and name not in artifacts and len(raw) <= 4 << 20,
             "FRESH_BOUNDED_OUTPUT")
        with (out / name).open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        need((out / name).read_bytes() == raw, "OUTPUT_READBACK")
        artifacts[name] = pin(raw)
    try:
        need(sys.platform == "linux" and sys.implementation.name == "cpython"
             and sys.version_info >= (3, 11) and sys.flags.isolated and sys.flags.no_site
             and not sys.flags.optimize, "ISOLATED_LINUX_CPYTHON")
        no_models()
        allowed = os.sched_getaffinity(0)
        need(allowed, "NONEMPTY_AFFINITY")
        os.sched_setaffinity(0, {min(allowed)})
        limit(resource.RLIMIT_CPU, 20, 25)
        limit(resource.RLIMIT_AS, 512 << 20, 512 << 20)
        limit(resource.RLIMIT_FSIZE, 4 << 20, 4 << 20)
        def expired(*_):
            raise TimeoutError("FIXED_FRONTIER_RESOURCE_LIMIT")
        signal.signal(signal.SIGALRM, expired)
        signal.signal(signal.SIGXCPU, expired)
        signal.alarm(35)
        sys.set_int_max_str_digits(100000)
        own = checked(HERE / "SELECT_ACTUAL.py", 128 << 10, request["entry"])
        need(pin(own) == approval["entry"], "APPROVED_ACTUAL_ENTRY_BYTES")
        sources = {name: checked(HERE / name, 2 << 20, expected) for name, expected in EXPECTED.items()}
        tiny, outer = document(sources["TINY_RESULT.json"]), document(sources["TINY_OUTER_RESULT.json"])
        need(tiny["passed"] is True and tiny["source_after_equal"] is True and tiny["after_errors"] == {}
             and outer["passed"] is True and outer["inner_exit_code"] == 0,
             "ORIGINAL_SYNTHETIC_QUALIFICATION_PASSED")
        for name in ("frontier.py", "rn64_reference.py"):
            need(tiny["source_before"][name] == tiny["source_after"][name] == EXPECTED[name],
                 "EXACT_QUALIFIED_RUNTIME_SOURCE")
        radius = document(sources["PREDECLARED_RADIUS_ANALYSIS.json"])
        need(radius["radius_word_hex"] == "3ff0000000000000"
             and radius["radius_exact"] == {"numerator": "1", "denominator": "1"},
             "RADIUS_FIXED_BEFORE_ACTUAL_CURVE")
        need(type(request["inputs"]) is dict and set(request["inputs"]) == INPUTS,
             "EXACT_REQUIRED_PROVENANCE_INPUTS")
        data = {}
        for name, spec in sorted(request["inputs"].items()):
            need(type(spec) is dict and set(spec) == {"path", "identity"}, "INPUT_SPEC")
            data[name] = checked(Path(spec["path"]), 4 << 20, spec["identity"])
        event, threshold, binding = (document(data[n]) for n in ("event_result", "threshold_result", "input_binding"))
        environment = document(data["event_environment"])
        need(event["schema"] == "hepta.e6.saved-event-curve-local.result.v1"
             and event["task_id"] == "wsp3b67-local-e6-event-sweep-v2-q1" and event["passed"] is True
             and event["source_and_inputs_after_equal"] is True and event["after_errors"] == []
             and event["artifacts_before_result"]["CURVE.private.jsonl.gz"] == pin(data["curve"])
             and event["artifacts_before_result"]["ENVIRONMENT.json"] == pin(data["event_environment"]),
             "COMPLETE_BOUND_EVENT_RESULT")
        need(environment["actual_source"] == request["event_entry"]
             and threshold["passed"] is True and threshold["source_and_read_inputs_after_equal"] is True
             and type(threshold["after_errors"]) is dict and threshold["after_errors"] == {},
             "BOUND_EVENT_SOURCE_AND_THRESHOLD_RESULT")
        summary, ts = event["summary"], threshold["summary"]
        need(summary["arithmetic_passed"] is True and summary["all_intervals_retained"] is True
             and summary["worlds"] == 128 and summary["physical_rows"] == 1386
             and summary["decision"] is None and summary["parameter_writes"] == 0
             and summary["executable_candidate"] is None and summary["input_binding"] == pin(data["input_binding"])
             and summary["source_threshold_result"] == pin(data["threshold_result"])
             and binding["files"]["THRESHOLD_RESULT.json"] == pin(data["threshold_result"]),
             "COMPLETE_EVENT_THRESHOLD_BINDING")
        need(ts["input_and_exact_arithmetic_passed"] is True and ts["physical_rows"] == 1386
             and type(ts["scale_exponent"]) is int and ts["scale_exponent"] == 0
             and summary["parameter_last_word"] == ts["maximum_parameter_word"] == (1026 << 52),
             "ORIGINAL_BOUNDED_PARAMETER_DOMAIN")
        unproved = summary["rank_unproved_rows"]
        need(type(unproved) is list and unproved == ts["unproved_rank_rows"]
             and ts["all_old_support_continuation_ranks_proved"] is (not unproved),
             "WHOLE_DOMAIN_RANK_PROOF_STATUS")
        need(summary["scope"] == ("SPECIFIED_TWO_RN_FAMILY" if not unproved else "PROJECTED_ONLY"),
             "RANK_SCOPE_CONSISTENCY")
        # These pinned documents are authenticated by the independent root gate.
        # This process does not impersonate a provider status service.
        for name in ("event_trusted_terminal", "event_collection_receipt"):
            need(type(document(data[name])) is dict, "PROVENANCE_DOCUMENT")
        for name in ("rn64_reference", "frontier"):
            need(name not in sys.modules, "FRESH_QUALIFIED_COMPONENT")
            module = types.ModuleType(name)
            module.__file__ = "<frozen:" + name + ".py>"
            sys.modules[name] = module
            exec(compile(sources[name + ".py"], module.__file__, "exec"), module.__dict__)
        result["phase"] = "complete_curve_decode"
        curve = parse_curve(data["curve"], summary["curve_cells"], counts)
        for name in ("mean", "risk", "calls", "J"):
            need(curve[0][name] == exact_fraction(summary["baseline_metrics"][name]), "SAVED_ZERO_BASELINE")
        original4 = struct.unpack("<4Q", sources["B2_PARENT.f64le"])
        result.update(phase="single_exact_radius_selection", selection_started=True)
        selection = sys.modules["frontier"].choose(original4[:3], ts["scale_exponent"],
                    curve, RADIUS_WORD, not unproved, counts)
        if selection["selected"] is not None:
            selected = selection["selected"]
            proposal = struct.pack("<4Q", *selected["new_bias3_words"], original4[3])
            need(len(proposal) == 32 and proposal[24:] == sources["B2_PARENT.f64le"][24:]
                 and selected["distance_squared"] <= 1
                 and selection["objective_improvement_from_zero"] >= 0,
                 "EXACT_RADIUS_AND_BELIEF_PROTECTION")
        result.update(phase="pending_after", baseline_metrics={k: curve[0][k] for k in ("mean", "risk", "calls", "J")},
                      curve=pin(data["curve"]), event_result=pin(data["event_result"]),
                      threshold_result=pin(data["threshold_result"]), original_bias4=pin(sources["B2_PARENT.f64le"]))
    except BaseException as exc:
        result["failure"] = {"type": type(exc).__name__, "message": str(exc)[:8192],
                             "traceback": traceback.format_exc(limit=16)[-16384:]}
    finally:
        remaining = signal.alarm(0)
        after, errors = {}, []
        for path, before in sorted(tracked.items()):
            try:
                raw, found = read(path, before["cap"], before["identity"], before["version"])
                after[path] = {"identity": pin(raw), "version": found, "cap": before["cap"]}
            except BaseException as exc:
                errors.append({"path": path, "type": type(exc).__name__, "message": str(exc)[:2048]})
        try:
            no_models()
        except BaseException as exc:
            errors.append({"path": "<sys.modules>", "message": str(exc)})
        complete = result["phase"] == "pending_after" and "failure" not in result and not errors and wire(tracked) == wire(after)
        result.update(passed=complete, phase="completed" if complete else "failed", selection=selection,
                      counters=dict(counts), source_and_inputs_before=tracked, source_and_inputs_after=after,
                      source_and_inputs_after_equal=not errors and wire(tracked) == wire(after), after_errors=errors,
                      cpu_seconds=time.process_time() - cpu_started, wall_seconds=time.monotonic() - started,
                      maxrss_KiB_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      actual_python=sys.version, actual_executable=sys.executable,
                      affinity=sorted(os.sched_getaffinity(0)),
                      limits_actual={name: list(resource.getrlimit(getattr(resource, name))) for name in
                                     ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE")},
                      alarm_remaining_when_cancelled=remaining, alarm_excludes_final_after_and_output=True,
                      timings_exclude_final_output_publication=True,
                      outer_original_trusted_terminal_and_full_dependency_gate_required=True,
                      original_checkpoint_modified=False, proposal_emitted=False)
        try:
            if complete and proposal is not None:
                publish("B2_CANDIDATE.private.f64le", proposal)
                result["proposal_emitted"] = True
                result["proposal_identity"] = pin(proposal)
            result["artifacts_before_result"] = dict(artifacts)
            publish("RESULT.json", wire(result))
        except BaseException as exc:
            result["passed"] = False
            sys.stderr.write("PUBLICATION_FAILURE " + type(exc).__name__ + ": " + str(exc)[:2048] + "\n")
        print(json.dumps({"operation_key": OPERATION, "passed": result["passed"], "artifacts": artifacts}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
