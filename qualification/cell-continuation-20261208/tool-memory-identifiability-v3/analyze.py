"""Read-only old range audit and public finite-space arithmetic; no dispatch."""

from collections import Counter
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import sqlite3
import sys
import time


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OLD = REPO / "qualification/cell-continuation-20261208/stateful-tool-cas-v2/execution-v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def analyze():
    cpu, wall = time.process_time(), time.perf_counter()
    allocation_raw = (HERE / "ANALYSIS-ALLOCATION.json").read_bytes()
    allocation = json.loads(allocation_raw)
    for name, expected in allocation["inputs"].items():
        if sha((REPO / name).read_bytes()) != expected:
            raise ValueError("predeclared read-only input changed: "+name)
    if allocation["dispatch_calls"] != 0 or allocation["new_heldout_allocations"] != 0:
        raise ValueError("this process has no environment or heldout allocation")
    sys.path.insert(0, str(REPO))
    from experiments.stateful_tool_cas_v2 import store
    from experiments.stateful_tool_loop_v2.common import FUNCTIONS, PROFILE, function_values
    from experiments.stateful_tool_loop_v2.exposure import validate

    old_plan = json.loads((OLD / "PLAN.json").read_bytes())
    old_result = json.loads((OLD / "RESULT.json").read_bytes())
    info = old_plan["public_info"]
    context = dict(profile=PROFILE, deployment_id=info["deployment_id"], revision=info["revision"],
        context_id="0"*64, tokens=info["tokens"])
    with sqlite3.connect((OLD / "world.sqlite").as_uri()+"?mode=ro&immutable=1", uri=True) as db:
        rows = db.execute("SELECT sequence,request_id,raw_utf8,raw_sha256,response FROM exposures_v2 ORDER BY sequence").fetchall()
    rejected, resolution_counts = [], Counter()
    for sequence, request_id, raw, expected_sha, response in rows:
        original = raw.encode()
        if sha(original) != expected_sha:
            raise ValueError("original SQL request bytes differ")
        request, response_value = store.decode(original), json.loads(response)
        if request["request_id"] != request_id:
            raise ValueError("original request id differs")
        outcome = response_value["receipt"]["outcome"]
        resolution = response_value["resolution"]
        # Syntax-only projection: zero IDs are explicit placeholders, never a
        # received native/public source. No projection bytes leave this process.
        validate(dict(schema="hepta.policy-eligible-tool-exposure.v2", source_id="0"*64,
            context=context, world_id="0"*64, episode_id="0"*64,
            request={k: request[k] for k in ("profile", "request_id", "deployment_id", "revision", "operation", "arguments")},
            observation=dict(resolution=resolution, outcome=outcome), origin="content-bound-external-unanchored"))
        resolution_counts[resolution] += 1
        if outcome["status"] == "REJECTED":
            rejected.append(dict(sequence=sequence, request_id=request_id, operation=request["operation"],
                arguments=request["arguments"], resolution=resolution, reason=outcome["reason"],
                original_request_sha256=expected_sha, original_response_sha256=sha(response.encode())))
    if len(rows) != 23 or len(rejected) != 5 or old_result["original_no_reply_unknown"] != 1:
        raise ValueError("original complete exposure accounting changed")
    if old_result["actual_api_handler_cpu_unknown_calls"] != [17] or old_plan["fault_call"] != 17:
        raise ValueError("original client UNKNOWN must remain unchanged")

    at_zero = tuple(function_values(0)[f] for f in FUNCTIONS)
    at_eleven = tuple(function_values(11)[f] for f in FUNCTIONS)
    at_thirteen = tuple(function_values(13)[f] for f in FUNCTIONS)
    four_eleven, eight_zero, eight_eleven = Counter(), Counter(), set()
    hypotheses = 0
    for permutation in itertools.permutations(range(8)):
        hypotheses += 1
        observed = tuple(at_eleven[f] for f in permutation)
        four_eleven[observed[:4]] += 1
        eight_zero[tuple(at_zero[f] for f in permutation)] += 1
        eight_eleven.add(observed)
    if hypotheses != 40320 or set(four_eleven.values()) != {24} or set(eight_zero.values()) != {120}:
        raise ValueError("finite-space identification count differs")
    first = second = total = 0
    for remaining in itertools.permutations(range(4, 8)):
        total += 1
        first += remaining[0] == 6
        second += 6 in remaining[:2]
    if (total, first, second) != (24, 6, 12) or len(eight_eleven) != hypotheses:
        raise ValueError("conditional exact selection count differs")
    identity, swapped = tuple(range(8)), (0, 1, 3, 2, 4, 5, 6, 7)
    if tuple(at_zero[f] for f in identity) != tuple(at_zero[f] for f in swapped):
        raise ValueError("zero-input indistinguishability witness differs")
    report = dict(schema="hepta.tool-memory-identifiability-readonly-analysis.v1",
        allocation_sha256=sha(allocation_raw), status="READONLY_DERIVATION_COMPLETE",
        original_sql_exposures=len(rows), original_rejected=len(rejected), original_client_unknown=1,
        original_client_unknown_calls=[17], original_resolution_counts=dict(sorted(resolution_counts.items())),
        python_syntax_only_projections_checked=len(rows), projection_policy_admissions=0,
        native_parser_executions=0, rejected_original_rows=rejected,
        mathematical_hypotheses=hypotheses, actual_environment_samples=0,
        four_distinct_x11=dict(response_classes=len(four_eleven), hypotheses_per_class=24),
        eight_x0=dict(response_classes=len(eight_zero), hypotheses_per_class=120),
        eight_x11=dict(response_classes=len(eight_eleven), hypotheses_per_class=1),
        conditional_uniform_selection=dict(remaining_hypotheses=total, one_attempt_successes=first,
            two_distinct_attempt_successes=second, one_attempt_probability=str(Fraction(first,total)),
            two_distinct_attempt_probability=str(Fraction(second,total)), actual_risk_calibration=None),
        zero_input_witness=dict(mapping_indices_a=identity,mapping_indices_b=swapped,
            common_all_eight_probe_outputs=at_zero, new_input=13,
            k2_outputs=[at_thirteen[identity[2]],at_thirteen[swapped[2]]]),
        new_tool_calls=0,new_heldout_allocations=0,neural_forwards=0,independent_science_n=0,
        native_authority=False,adoption_status="NO_ADOPTION",hypothesis_h2="UNTESTED_EXPECT_EQUAL_IF_IDENTICAL_ALGORITHMS",
        cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall,
        cost_scope="read-only analysis process after standard imports, including pinned module imports, original decoding and finite enumeration; excludes final serialization/write")
    return report


if __name__ == "__main__":
    report = analyze()
    encoded = (json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    with (HERE / "ANALYSIS.json").open("xb") as stream:
        stream.write(encoded)
    print(json.dumps({k:report[k] for k in ("status","original_sql_exposures","original_rejected",
        "mathematical_hypotheses","new_tool_calls","independent_science_n","cpu_seconds","wall_seconds")},sort_keys=True))
