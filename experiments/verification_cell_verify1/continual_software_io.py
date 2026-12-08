"""Frozen continued-task sampling, actual program execution and original joins."""

import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import time

from .continual_software_policy import validate_public
from .event_memory_dev_io import read_exact, typed_int
from .model_protocol import canonical, digest
from .source_memory_domain.contracts import fields
from .source_memory_domain.finite_event import REPLACEMENT, unknown_finite_contract_v3, validate_finite_contract_v3
from .source_memory_service_artifact import runtime_identity, source_manifest


ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = ROOT/"qualification/cell-continuation-20261208/continual-software-dev-v1/PROTOCOL.json"
PROTOCOL_SHA = "aa234ced15bfc79d3378bb1cb13133708c7a8d7aa685d392a8a418fac0b98969"


def make_plan():
    protocol = read_exact(PROTOCOL, PROTOCOL_SHA)
    sources, runtime = source_manifest(), runtime_identity()
    legacy = read_exact(ROOT/"qualification/cell-continuation-20261207/source-memory-confirmation-v1/frozen/CHECKPOINT.json",
                        protocol["learning"]["legacy_checkpoint_sha256"])
    if any(sources[name] != value for name, value in legacy["memories"]["identity"]["source_identity"]["files"].items()):
        raise ValueError("old four-core pins changed")
    events, populations = {}, {}
    for task in protocol["tasks"]:
        public = validate_public(task["public"])
        values = public["population"]
        population = dict(schema="hepta.continual-public-population.v1", id="public.continual."+digest(values),
                          version="1", values=values, kind="uniform_finite_population")
        populations[task["task_id"]] = population
        events[task["task_id"]] = {}
        for stage, setting in protocol["events"].items():
            event = unknown_finite_contract_v3()
            event["domain"] = dict(status="declared", arguments=[dict(type="integer", minimum=min(values), maximum=max(values))],
                                   distribution={key: population[key] for key in ("id", "version")})
            implementation = dict(id="public.continual.sampler", revision="1", source_manifest_sha256=digest(sources),
                                  runtime_semantics_sha256=digest(runtime))
            event["test_protocol"] = dict(status="declared", revision="1", planned_check_count=setting["checks"], execution="sequential",
                marginal=dict(id=population["id"], version="1", descriptor_sha256=digest(population),
                              kind="uniform_finite_population", population_size=8),
                joint_sampling=dict(law=setting["joint_law"], revision="1", replacement=REPLACEMENT[setting["joint_law"]], suite_randomness="fresh_suite"),
                sampler=implementation, stopping=dict(rule="fixed_count", interruption="preserve_partial"),
                aggregation=dict(target="any_failure", revision="1", incomplete_suite="unknown_unless_observed_failure"),
                checker=dict(implementation, id="public.continual.integer-reference",
                    public_specification_sha256=digest(public["candidates"][0]["view"]["specification"]),
                    value_comparison="exact_builtin_type_and_value_v1", exception="failure", timeout="unknown", transport="unknown"))
            events[task["task_id"]][stage] = validate_finite_contract_v3(event)
    return dict(schema="hepta.continual-software-plan.v1", protocol_sha256=PROTOCOL_SHA, protocol=protocol,
                sources=sources, runtime=runtime, events=events, populations=populations)


def read_plan(path, expected_sha):
    plan = read_exact(path, expected_sha)
    if canonical(plan) != canonical(make_plan()):
        raise ValueError("frozen continued-task source/runtime changed")
    return plan


def sample_indices(stage, next_byte):
    def choose(size):
        for _ in range(256):
            byte = next_byte()
            if type(byte) is not int or not 0 <= byte < 256:
                raise ValueError("exact source random byte required")
            if byte < 256-256 % size:
                return byte % size
        raise ValueError("bounded sampling exhausted")
    if stage == "probe":
        return [choose(8), choose(8)]
    if stage == "full":
        remaining, result = list(range(8)), []
        for _ in range(8):
            result.append(remaining.pop(choose(len(remaining))))
        return result
    raise ValueError("registered continued-task stage required")


def draw_stage(plan, plan_sha, task_id, stage):
    task = next(item for item in plan["protocol"]["tasks"] if item["task_id"] == task_id)
    raw = []
    def next_byte():
        byte = os.urandom(1)[0]
        raw.append(byte)
        return byte
    try:
        indices = sample_indices(stage, next_byte)
    except Exception as error:
        raise ValueError(canonical(dict(sampling_error=str(error), random_bytes=raw))) from error
    return dict(schema="hepta.continual-software-stage-attempt.v1", plan_sha256=plan_sha, task_id=task_id,
        stage=stage, public=task["public"], event=plan["events"][task_id][stage], random_bytes=raw,
        population_indices=indices, inputs=[[task["public"]["population"][i]] for i in indices],
        candidate_coupling="same ordered sampled inputs for both candidates")


def validate_stage(plan, plan_sha, attempt):
    fields(attempt, ("schema", "plan_sha256", "task_id", "stage", "public", "event", "random_bytes", "population_indices", "inputs", "candidate_coupling"))
    tasks = [item for item in plan["protocol"]["tasks"] if item["task_id"] == attempt["task_id"]]
    stage = attempt["stage"]
    if (attempt["schema"] != "hepta.continual-software-stage-attempt.v1" or attempt["plan_sha256"] != plan_sha
            or len(tasks) != 1 or stage not in ("probe", "full") or attempt["candidate_coupling"] != "same ordered sampled inputs for both candidates"
            or canonical(attempt["public"]) != canonical(tasks[0]["public"])
            or canonical(attempt["event"]) != canonical(plan["events"][attempt["task_id"]][stage])):
        raise ValueError("exact frozen task, stage and event required")
    raw = attempt["random_bytes"]
    if type(raw) is not list or len(raw) > 2048 or any(type(x) is not int or not 0 <= x < 256 for x in raw):
        raise ValueError("bounded full random transcript required")
    iterator = iter(raw)
    try:
        indices = sample_indices(stage, lambda: next(iterator))
    except StopIteration as error:
        raise ValueError("incomplete random transcript") from error
    if next(iterator, None) is not None:
        raise ValueError("unconsumed random transcript")
    inputs = [[tasks[0]["public"]["population"][i]] for i in indices]
    if canonical(indices) != canonical(attempt["population_indices"]) or canonical(inputs) != canonical(attempt["inputs"]):
        raise ValueError("ordered inputs do not follow the declared joint sampler")
    return attempt


def candidate_attempt(attempt, attempt_sha, index):
    candidate = attempt["public"]["candidates"][index]
    return dict(schema="hepta.continual-software-candidate-attempt.v1", stage_attempt_sha256=attempt_sha,
                candidate_id=candidate["candidate_id"], public=candidate["view"], event=attempt["event"], inputs=attempt["inputs"])


def reference(x, contract):
    m = contract["divisor"]
    if contract["family"] == "ceil_div":
        q = 0
        while q*m < x:
            q += 1
        while (q-1)*m >= x:
            q -= 1
        return q
    y = x+contract["offset"]
    while y < 0:
        y += m
    while y >= m:
        y -= m
    return y


def execute(plan_path, plan_sha, attempt_path, attempt_sha, candidates):
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    plan = read_plan(plan_path, plan_sha)
    attempt = validate_stage(plan, plan_sha, read_exact(attempt_path, attempt_sha))
    if type(candidates) is not list or len(candidates) != 2:
        raise ValueError("two original candidate attempt pins required")
    results, captured = [], io.StringIO()
    with contextlib.redirect_stdout(captured):
        for index, pin in enumerate(candidates):
            fields(pin, ("path", "sha256"))
            record = read_exact(pin["path"], pin["sha256"])
            if canonical(record) != canonical(candidate_attempt(attempt, attempt_sha, index)):
                raise ValueError("original candidate operation differs")
            scope = {"__builtins__": {}}
            exec(compile(record["public"]["source"], "continued-public-candidate", "exec"), scope)
            checks, attempts, returns = [], 0, 0
            for inputs in record["inputs"]:
                expected = typed_int(reference(inputs[0], attempt["public"]["contract"]))
                attempts += 1
                try:
                    actual = scope["solve"](*inputs)
                except Exception as error:
                    checks.append(dict(kind="exception", input_sha256=digest(inputs), exception_type=type(error).__name__))
                else:
                    returns += 1
                    checks.append(dict(kind="returned", input_sha256=digest(inputs), actual=typed_int(actual), expected=expected))
            results.append(dict(candidate_id=record["candidate_id"], candidate_attempt_sha256=pin["sha256"],
                                solve_attempts=attempts, solve_returns=returns, checks=checks))
    read_plan(plan_path, plan_sha)
    return dict(schema="hepta.continual-software-execution.v1", status="EXECUTED", pid=os.getpid(),
        plan_sha256=plan_sha, stage_attempt_sha256=attempt_sha, task_id=attempt["task_id"], stage=attempt["stage"],
        source_manifest_sha256=digest(plan["sources"]), runtime_semantics_sha256=digest(plan["runtime"]),
        candidate_stdout=captured.getvalue(), candidates=results, module_loads=2,
        solve_attempts=sum(x["solve_attempts"] for x in results), solve_returns=sum(x["solve_returns"] for x in results),
        wall_ns=time.perf_counter_ns()-began, cpu_ns_before_serialization=time.process_time_ns()-cpu,
        native_authority=False, adoption_status="NO_ADOPTION")


def admit(plan, plan_sha, attempt_path, attempt_sha, pins, execution_path, execution_sha):
    attempt = validate_stage(plan, plan_sha, read_exact(attempt_path, attempt_sha))
    originals = [read_exact(pin["path"], pin["sha256"]) for pin in pins]
    if len(originals) != 2 or any(canonical(record) != canonical(candidate_attempt(attempt, attempt_sha, i)) for i, record in enumerate(originals)):
        raise ValueError("two exact candidate origins required")
    execution = read_exact(execution_path, execution_sha)
    child, reason, checked = None, None, []
    count = len(attempt["inputs"])
    try:
        if (execution["status"] != "RETURNED" or execution["returncode"] != 0 or execution["role"] != "suite"
                or execution["plan_sha256"] != plan_sha or execution["attempt_sha256"] != attempt_sha):
            raise ValueError("no complete original stage return")
        child = json.loads(execution["stdout"])
        if (child["schema"] != "hepta.continual-software-execution.v1" or child["status"] != "EXECUTED"
                or child["plan_sha256"] != plan_sha or child["stage_attempt_sha256"] != attempt_sha
                or child["task_id"] != attempt["task_id"] or child["stage"] != attempt["stage"]
                or child["source_manifest_sha256"] != digest(plan["sources"]) or child["runtime_semantics_sha256"] != digest(plan["runtime"])
                or child["candidate_stdout"] != "" or type(execution["child_pid"]) is not int or type(execution["parent_pid"]) is not int
                or type(child["pid"]) is not int or child["pid"] != execution["child_pid"] or child["pid"] == execution["parent_pid"]
                or type(child["candidates"]) is not list or len(child["candidates"]) != 2):
            raise ValueError("actual independent stage child identity differs")
        for i, (row, origin) in enumerate(zip(child["candidates"], originals)):
            if (row["candidate_id"] != origin["candidate_id"] or row["candidate_attempt_sha256"] != pins[i]["sha256"]
                    or type(row["solve_attempts"]) is not int or row["solve_attempts"] != count
                    or type(row["solve_returns"]) is not int or type(row["checks"]) is not list or len(row["checks"]) != count):
                raise ValueError("candidate identity, order or invocation count differs")
            for check, inputs in zip(row["checks"], attempt["inputs"]):
                if check["input_sha256"] != digest(inputs):
                    raise ValueError("actual input order differs from pre-outcome attempt")
                if check["kind"] == "returned":
                    fields(check, ("kind", "input_sha256", "actual", "expected"))
                    if (canonical(check["actual"]) != canonical(typed_int(check["actual"]["value"]))
                            or canonical(check["expected"]) != canonical(typed_int(reference(inputs[0], attempt["public"]["contract"])))):
                        raise ValueError("typed actual or independent reference differs")
                elif check["kind"] == "exception":
                    fields(check, ("kind", "input_sha256", "exception_type"))
                    if type(check["exception_type"]) is not str or not check["exception_type"].isidentifier():
                        raise ValueError("explicit exception type required")
                else:
                    raise ValueError("unsupported stage observation")
            if row["solve_returns"] != sum(c["kind"] == "returned" for c in row["checks"]):
                raise ValueError("actual return count differs")
            checked.append(row["checks"])
        if (type(child["solve_attempts"]) is not int or child["solve_attempts"] != 2*count
                or type(child["solve_returns"]) is not int or child["solve_returns"] != sum(r["solve_returns"] for r in child["candidates"])):
            raise ValueError("whole-stage invocation accounting differs")
    except (KeyError, TypeError, ValueError, RecursionError, OverflowError) as error:
        reason, checked = str(error), [[], []]
    observations = []
    for i, origin in enumerate(originals):
        receipt = dict(schema="hepta.event-scoped-observation.v1", operation_id=pins[i]["sha256"],
            public=origin["public"], event=origin["event"], source_group="development/continual-software", split="train",
            origin=dict(attempt_sha256=pins[i]["sha256"], execution_receipt_sha256=execution_sha), checks=checked[i])
        observations.append(dict(candidate_id=origin["candidate_id"], receipt=receipt, receipt_content_sha256=digest(receipt),
                                 admitted_complete_child=reason is None, unknown_reason=reason, reported_solve_attempts=None if reason else count))
    return dict(schema="hepta.continual-software-admission.v1", observations=observations, admitted_complete_child=reason is None,
                unknown_reason=reason, reported_solve_attempts=None if reason else 2*count)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("plan", "plan-sha", "attempt", "attempt-sha", "candidates"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    print(canonical(execute(args.plan, args.plan_sha, args.attempt, args.attempt_sha, json.loads(args.candidates))))
