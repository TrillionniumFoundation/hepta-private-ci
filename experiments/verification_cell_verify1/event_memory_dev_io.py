"""Frozen public DEV inputs, independent execution, and original-receipt joins."""

import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import time

from .model_protocol import canonical, digest, file_sha
from .source_memory_domain.contracts import fields
from .source_memory_domain.finite_event import REPLACEMENT, unknown_finite_contract_v3, validate_finite_contract_v3
from .source_memory_service_artifact import source_manifest, runtime_identity


ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = ROOT/"qualification/cell-continuation-20261208/event-memory-dev-v1/PROTOCOL.json"
PROTOCOL_SHA = "f620881fc984e3056e09135d25a602d54363069003d5d365974fbd62ce51539f"


def read_exact(path, expected):
    with Path(path).open("rb") as stream:
        data = stream.read(4_000_001)
    if len(data) > 4_000_000 or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("complete bounded original file SHA required")
    return json.loads(data)


def write_record(path, value):
    data = (canonical(value)+"\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(data).hexdigest()


def make_plan():
    protocol = read_exact(PROTOCOL, PROTOCOL_SHA)
    legacy = read_exact(ROOT/"qualification/cell-continuation-20261207/source-memory-confirmation-v1/frozen/CHECKPOINT.json",
                        protocol["legacy_checkpoint_sha256"])
    sources, runtime = source_manifest(), runtime_identity()
    if any(sources[name] != value for name, value in legacy["memories"]["identity"]["source_identity"]["files"].items()):
        raise ValueError("original four-core source pins changed")
    events = {}
    population = protocol["population"]
    for name, law in protocol["events"].items():
        event = unknown_finite_contract_v3()
        event["domain"] = dict(status="declared",
            arguments=[dict(type="integer", minimum=min(population["values"]), maximum=max(population["values"]))],
            distribution={key: population[key] for key in ("id", "version")})
        implementation = dict(id="public.dev.sampler", revision="1",
                              source_manifest_sha256=digest(sources), runtime_semantics_sha256=digest(runtime))
        event["test_protocol"] = dict(status="declared", revision="1", planned_check_count=4, execution="sequential",
            marginal=dict(id=population["id"], version=population["version"], descriptor_sha256=digest(population),
                          kind="uniform_finite_population", population_size=4),
            joint_sampling=dict(law=law, revision="1", replacement=REPLACEMENT[law], suite_randomness="fresh_suite"),
            sampler=implementation, stopping=dict(rule="fixed_count", interruption="preserve_partial"),
            aggregation=dict(target="any_failure", revision="1", incomplete_suite="unknown_unless_observed_failure"),
            checker=dict(implementation, id="public.dev.affine-reference",
                public_specification_sha256=digest(protocol["programs"]["R"]["specification"]),
                value_comparison="exact_builtin_type_and_value_v1", exception="failure", timeout="unknown", transport="unknown"))
        events[name] = validate_finite_contract_v3(event)
    return dict(schema="hepta.event-memory-dev-plan.v1", protocol_sha256=PROTOCOL_SHA,
                protocol=protocol, sources=sources, runtime=runtime, events=events)


def read_plan(path, expected):
    plan = read_exact(path, expected)
    if canonical(plan) != canonical(make_plan()):
        raise ValueError("frozen protocol/source/runtime epoch changed")
    return plan


def sample_indices(law, next_byte):
    def choose(size):
        for _ in range(256):
            value = next_byte()
            if type(value) is not int or not 0 <= value < 256:
                raise ValueError("exact recorded random byte required")
            if value < 256-256 % size:
                return value % size
        raise ValueError("frozen random-draw budget exhausted")
    if law == "one_draw_repeated":
        return [choose(4)]*4
    if law == "iid_with_replacement":
        return [choose(4) for _ in range(4)]
    if law == "uniform_without_replacement":
        remaining, result = list(range(4)), []
        for _ in range(4):
            result.append(remaining.pop(choose(len(remaining))))
        return result
    raise ValueError("unregistered joint law")


def draw_attempt(plan, plan_sha, slot):
    raw = []
    def next_byte():
        value = os.urandom(1)[0]
        raw.append(value)
        return value
    try:
        indexes = sample_indices(plan["protocol"]["events"][slot["event"]], next_byte)
    except Exception as error:
        raise ValueError(canonical(dict(sampling_error=str(error), random_bytes=raw))) from error
    return dict(schema="hepta.event-memory-attempt.v1", plan_sha256=plan_sha, slot=slot,
                public=plan["protocol"]["programs"][slot["program"]], event=plan["events"][slot["event"]],
                random_bytes=raw, population_indices=indexes,
                inputs=[[plan["protocol"]["population"]["values"][index]] for index in indexes])


def validate_attempt(attempt, plan, plan_sha):
    fields(attempt, ("schema", "plan_sha256", "slot", "public", "event", "random_bytes", "population_indices", "inputs"))
    if (attempt["schema"] != "hepta.event-memory-attempt.v1" or attempt["plan_sha256"] != plan_sha
            or not any(canonical(attempt["slot"]) == canonical(slot) for slot in plan["protocol"]["slots"])):
        raise ValueError("exact planned operation slot required")
    slot = attempt["slot"]
    if (canonical(attempt["public"]) != canonical(plan["protocol"]["programs"][slot["program"]])
            or canonical(attempt["event"]) != canonical(plan["events"][slot["event"]])):
        raise ValueError("original public program and event required")
    raw = attempt["random_bytes"]
    if (type(raw) is not list or len(raw) > 1024
            or any(type(value) is not int or not 0 <= value < 256 for value in raw)):
        raise ValueError("bounded original random-byte transcript required")
    iterator = iter(raw)
    try:
        indexes = sample_indices(plan["protocol"]["events"][slot["event"]], lambda: next(iterator))
    except StopIteration as error:
        raise ValueError("incomplete random-byte transcript") from error
    if next(iterator, None) is not None:
        raise ValueError("unconsumed random bytes")
    inputs = [[plan["protocol"]["population"]["values"][index]] for index in indexes]
    if canonical(indexes) != canonical(attempt["population_indices"]) or canonical(inputs) != canonical(attempt["inputs"]):
        raise ValueError("ordered actual inputs differ from declared sampler")
    return attempt


def reference(value, parameters):
    number = parameters["a"]*value+parameters["b"]
    return parameters["lo"] if number < parameters["lo"] else parameters["hi"] if number > parameters["hi"] else number


def typed_int(value):
    if type(value) is not int:
        raise ValueError("declared affine DEV output is an exact builtin int")
    return dict(type="int", value=value)


def execute_attempt(plan_path, plan_sha, attempt_path, attempt_sha):
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    plan = read_plan(plan_path, plan_sha)
    attempt = validate_attempt(read_exact(attempt_path, attempt_sha), plan, plan_sha)
    scope, checks, captured = {"__builtins__": {"min": min, "max": max}}, [], io.StringIO()
    attempts = returned = 0
    with contextlib.redirect_stdout(captured):
        exec(compile(attempt["public"]["source"], "frozen-public-dev.py", "exec"), scope)
        for arguments in attempt["inputs"]:
            expected = typed_int(reference(arguments[0], plan["protocol"]["parameters"]))
            attempts += 1
            try:
                actual = scope["solve"](*arguments)
            except Exception as error:
                checks.append(dict(kind="exception", input_sha256=digest(arguments), exception_type=type(error).__name__))
            else:
                returned += 1
                checks.append(dict(kind="returned", input_sha256=digest(arguments), actual=typed_int(actual), expected=expected))
    read_plan(plan_path, plan_sha)
    return dict(schema="hepta.event-memory-execution-child.v1", status="EXECUTED", attempt_sha256=attempt_sha,
                plan_sha256=plan_sha, source_manifest_sha256=digest(plan["sources"]), runtime_semantics_sha256=digest(plan["runtime"]),
                pid=os.getpid(), solve_attempts=attempts, solve_returns=returned, checks=checks, candidate_stdout=captured.getvalue(),
                wall_ns=time.perf_counter_ns()-began, cpu_ns_before_serialization=time.process_time_ns()-cpu,
                native_authority=False, adoption_status="NO_ADOPTION")


def admit_original(plan, plan_sha, attempt_path, attempt_sha, execution_path, execution_sha):
    attempt = validate_attempt(read_exact(attempt_path, attempt_sha), plan, plan_sha)
    execution = read_exact(execution_path, execution_sha)
    checks, child, reason = [], None, None
    try:
        if execution["attempt_sha256"] != attempt_sha or execution["plan_sha256"] != plan_sha:
            raise ValueError("execution belongs to another attempt")
        if execution["status"] != "RETURNED" or execution["returncode"] != 0:
            raise ValueError("no complete independent child return")
        child = json.loads(execution["stdout"])
        if (child["schema"] != "hepta.event-memory-execution-child.v1" or child["status"] != "EXECUTED"
                or child["attempt_sha256"] != attempt_sha or child["plan_sha256"] != plan_sha
                or child["source_manifest_sha256"] != digest(plan["sources"])
                or child["runtime_semantics_sha256"] != digest(plan["runtime"]) or child["candidate_stdout"] != ""
                or type(execution["child_pid"]) is not int or type(execution["parent_pid"]) is not int
                or child["pid"] != execution["child_pid"] or execution["child_pid"] == execution["parent_pid"]
                or type(child["solve_attempts"]) is not int or child["solve_attempts"] != 4
                or type(child["solve_returns"]) is not int or type(child["checks"]) is not list or len(child["checks"]) != 4):
            raise ValueError("independent child identity or counts differ")
        for check, arguments in zip(child["checks"], attempt["inputs"]):
            if check["input_sha256"] != digest(arguments):
                raise ValueError("returned check order differs from original attempt")
            if check["kind"] == "returned":
                fields(check, ("kind", "input_sha256", "actual", "expected"))
                if canonical(check["expected"]) != canonical(typed_int(reference(arguments[0], plan["protocol"]["parameters"]))):
                    raise ValueError("independent expected value differs from public specification")
                if canonical(check["actual"]) != canonical(typed_int(check["actual"]["value"])):
                    raise ValueError("actual value type tag differs")
            elif check["kind"] == "exception":
                fields(check, ("kind", "input_sha256", "exception_type"))
                if type(check["exception_type"]) is not str or not check["exception_type"].isidentifier():
                    raise ValueError("unregistered exception observation")
            else:
                raise ValueError("unregistered child outcome")
        if child["solve_returns"] != sum(check["kind"] == "returned" for check in child["checks"]):
            raise ValueError("independent child return count differs")
        checks = child["checks"]
    except (KeyError, TypeError, ValueError, RecursionError, OverflowError) as error:
        reason = str(error)
    receipt = dict(schema="hepta.event-scoped-observation.v1", operation_id=attempt_sha,
                   public=attempt["public"], event=attempt["event"], source_group="development/public-event-memory",
                   split="train", origin=dict(attempt_sha256=attempt_sha, execution_receipt_sha256=execution_sha), checks=checks)
    return dict(receipt=receipt, receipt_content_sha256=digest(receipt), admitted_complete_child=reason is None,
                unknown_reason=reason, reported_solve_attempts=None if reason else child["solve_attempts"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for field in ("plan", "plan-sha", "attempt", "attempt-sha"):
        parser.add_argument("--"+field, required=True)
    args = parser.parse_args()
    print(canonical(execute_attempt(args.plan, args.plan_sha, args.attempt, args.attempt_sha)))
