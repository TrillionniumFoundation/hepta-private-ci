#!/usr/bin/env python3
"""Read the frozen Cell birth evidence without importing or running its implementation."""
from collections import Counter
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
MAIN = "cell-birth-exact-main-v1/"
RUN = MAIN + "run/"
SOURCE = "6f1a3de34ddbdd160ecb5e1d84a964ab1bbc60e9"
PROTOCOL = "ed6437e7aafa8a388f76e97f9b405030d26d0af7e21532d055af29dce918ccce"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    manifest = json.loads((ROOT / "MANIFEST.json").read_bytes())
    packed = (ROOT / "RETAINED_EVIDENCE.zip").read_bytes()
    require(len(packed) == manifest["archive"]["bytes"], "archive size")
    require(digest(packed) == manifest["archive"]["sha256"], "archive digest")
    with zipfile.ZipFile(ROOT / "RETAINED_EVIDENCE.zip") as archive:
        members = archive.infolist()
        require(len(members) == len(manifest["files"]), "archive member count")
        require(len({x.filename for x in members}) == len(members), "no duplicate members")
        require(sum(x.file_size for x in members) < 8 << 20, "bounded retained evidence")
        files = {x.filename: archive.read(x) for x in members}
    require(set(files) == {x["path"] for x in manifest["files"]}, "exact archive inventory")
    for row in manifest["files"]:
        path = Path(row["path"])
        require(not path.is_absolute() and ".." not in path.parts, "relative member path")
        raw = files[row["path"]]
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], row["path"])
    doc = lambda name: json.loads(files[name])
    original = doc(RUN + "MANIFEST.json")
    for row in original["files"]:
        raw = files[RUN + row["path"]]
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "original main manifest")
    bound, result = doc(RUN + "BOUND_INPUT.json"), doc(RUN + "RESULT.json")
    protocol = bound["protocol"]
    require(result["passed"] is True and result["expected_source"] == SOURCE, "actual main terminal")
    require(bound["source"] == result["source_before"] == result["source_after"], "source before/after")
    require(bound["source"]["commit"] == SOURCE and len(bound["source"]["files"]) == 8, "eight frozen source files")
    for row in bound["source"]["files"]:
        raw = files["source/" + Path(row["path"]).name]
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "frozen source content")
    require(digest(files["source/PROTOCOL.json"]) == PROTOCOL, "original prospective protocol")
    require(doc("source/PROTOCOL.json") == protocol, "protocol equality")
    require(result["native_calls"] == result["external_models_called"] == 0, "reference-only main")
    for key in ("scheduler_executed", "online_training", "semantic_utility_measured", "live_birth",
                "production_owner", "performance_claim", "external_costs_complete", "retry_for_success"):
        require(result[key] is False, "limited scope: " + key)
    require(result["energy"] is None and result["main_runs"] == 1, "unknown energy and one main run")
    process, command = doc(MAIN + "PROCESS_RECEIPT.json"), doc(MAIN + "COMMAND.json")
    require(process["exit_code"] == 0 and process["failure"] is None, "whole child completion")
    require(process["main_attempt"] == command["main_attempt"] == 1 and process["retries"] == 0, "one attempt")
    require(command["retry_for_success"] is False and process["source"] == command["source"] == SOURCE, "main source")
    require(process["command"] == command["command"], "command binding")
    for name in ("stdout", "stderr"):
        raw = files[MAIN + name]
        require(len(raw) == process[name]["bytes"] and digest(raw) == process[name]["sha256"], "child log binding")
    require(process["overlaps_inner_phase_costs"] is True, "overlapping cost scopes")
    raw = files[RUN + "OBSERVATIONS.jsonl"]
    require(len(raw) == result["journal"]["bytes"] and digest(raw) == result["journal"]["sha256"], "journal binding")
    events = [json.loads(line) for line in raw.splitlines()]
    require(len(events) == result["journal_records"] == 1503, "complete original journal")

    vertices = list(itertools.product((F(-1), F(1)), repeat=4))
    uniforms = [(F(j, 8),) * 4 for j in range(9)]
    heterogeneous = list(itertools.product((F(0), F(1)), repeat=4))
    alpha = F(protocol["alpha"])
    scales = tuple(map(F, protocol["scales"]))
    require(alpha == F(5, 8) and scales == (F(1),) * 4, "registered norm")
    old_a = [tuple(map(F, row)) for row in protocol["old_A"]]
    new_a = [tuple(map(F, row)) for row in protocol["new_A"]]
    old_b, new_b = tuple(map(F, protocol["old_b"])), tuple(map(F, protocol["new_b"]))
    separations = tuple(abs(y-x) + sum(abs(b-a)*p for a, b, p in zip(u, v, scales))
                        for u, v, x, y in zip(old_a, new_a, old_b, new_b))
    require(separations == tuple(map(F, protocol["expected_row_separation"])), "row separation formula")

    def coefficients(gates):
        matrix = [[(1-g)*a+g*b for a, b in zip(u, v)] for g, u, v in zip(gates, old_a, new_a)]
        offset = [(1-g)*a+g*b for g, a, b in zip(gates, old_b, new_b)]
        return matrix, offset

    def image(gates, state):
        matrix, offset = coefficients(gates)
        return tuple(b + sum(a*x for a, x in zip(row, state)) for row, b in zip(matrix, offset))

    expected = dict(endpoint=32, uniform_blend=144, heterogeneous_blend=256,
                    fixed_point_solve=9, fixed_point_residual=9, fixed_point_pair_check=81)
    counts, pending, phases, active = Counter(), None, {}, None
    solves, cached, matrix_rows, stage, midpoint = [], 0, 0, None, None
    last_return = None
    for sequence, event in enumerate(events):
        require(event["sequence"] == sequence, "contiguous event sequence")
        kind, data = event["event"], event["data"]
        if kind == "phase_started":
            require(active is None and data["name"] not in phases, "fresh nonoverlapping phase")
            active = data["name"]
        elif kind == "phase":
            require(active == data["name"] and pending is None, "phase closes only completed work")
            values = {k: v for k, v in data.items() if k != "name"}
            require(values["complete"] is True and values["wall_ns"] >= 0 and values["process_cpu_ns"] >= 0,
                    "complete phase cost")
            phases[active], active = values, None
        elif kind == "request":
            require(active is not None and pending is None, "request before actual operation")
            name, ordinal = data["kind"], data["ordinal"]
            require(name in expected and ordinal == counts[name], "registered ordered request")
            pending = (name, ordinal, data["inputs"], sequence)
        elif kind == "returned":
            require(pending is not None, "return has prior request")
            name, ordinal, inputs, request_sequence = pending
            require(sequence == request_sequence + 1 and (data["kind"], data["ordinal"]) == (name, ordinal),
                    "actual ordered request/return pair")
            value = data["result"]
            if name in ("endpoint", "uniform_blend", "heterogeneous_blend", "fixed_point_residual"):
                state = tuple(map(F, inputs["state"]))
                if name == "endpoint":
                    require(state == vertices[ordinal // 2] and inputs["prefix"] == ("old", "new")[ordinal % 2],
                            "endpoint input order")
                    gates = (F(ordinal % 2),) * 4
                else:
                    gates = tuple(map(F, inputs["gates"]))
                    if name == "fixed_point_residual":
                        require(gates == uniforms[ordinal] and state == tuple(map(F, solves[ordinal]["state"])),
                                "residual checks retained solved state")
                    else:
                        choices = uniforms if name == "uniform_blend" else heterogeneous
                        require(gates == choices[ordinal // 16] and state == vertices[ordinal % 16],
                                "registered blend inputs")
                actual = tuple(map(F, value))
                require(actual == image(gates, state), "independent exact matrix readback")
                require(all(abs(x) <= 1 for x in actual), "common box")
                if name == "fixed_point_residual":
                    require(actual == state, "exact residual is zero")
            elif name == "fixed_point_solve":
                require(tuple(map(F, inputs["gates"])) == uniforms[ordinal], "solve gate order")
                require(len(value["pivot_rows"]) == 4 and all(type(row) is int and col <= row < 4
                        for col, row in enumerate(value["pivot_rows"])), "valid retained elimination pivots")
                solves.append(value)
            else:
                i, j = divmod(ordinal, 9)
                require(inputs == {"first": i, "second": j}, "all ordered fixed-point pairs")
                distance = max(abs(F(a)-F(b))/p for a, b, p in zip(solves[i]["state"], solves[j]["state"], scales))
                limit = max(d*abs(a-b) for d, a, b in zip(separations, uniforms[i], uniforms[j]))/(1-alpha)
                require(value["first"] == i and value["second"] == j and value["passed"] is True,
                        "pair identity and claim")
                require(F(value["distance"]) == distance and F(value["bound"]) == limit and distance <= limit,
                        "independent fixed-point continuity")
            counts[name] += 1
            last_return = (name, inputs, value, sequence)
            pending = None
        elif kind == "matrix_bounds":
            gates = tuple(map(F, data["gates"]))
            require(gates == (uniforms + heterogeneous)[matrix_rows], "matrix gate order")
            matrix, offset = coefficients(gates)
            radii = tuple(sum(abs(a)*p for a, p in zip(row, scales)) for row in matrix)
            require(radii == tuple(map(F, data["row_radii"])) and tuple(offset) == tuple(map(F, data["offset"])),
                    "independent row radii")
            require(all(r <= alpha*p and abs(b)+r <= p for r, b, p in zip(radii, offset, scales)), "gain and domain")
            matrix_rows += 1
        elif kind == "cached_endpoint_comparison":
            require(last_return is not None and sequence == last_return[3] + 1, "comparison follows actual return")
            require(last_return[0] in ("uniform_blend", "heterogeneous_blend"), "only cached blend comparisons")
            require(data["gates"] == last_return[1]["gates"] and data["state"] == last_return[1]["state"], "comparison inputs")
            require(data["actual"] == data["expected"] == last_return[2] and data["equal"] is True,
                    "cached comparison matches checked matrix result")
            require(data["new_endpoint_evaluations"] == 0, "no extra endpoint work in original main")
            cached += 1
        elif kind == "aggregate_stage_control":
            require(stage is None, "single stage control")
            stage = data
        elif kind == "weight_midpoint_counterexample":
            require(midpoint is None, "single weight control")
            midpoint = data
        else:
            raise ValueError("unregistered event: " + kind)
    require(pending is None and active is None and dict(counts) == expected, "all original operations complete")
    require(phases == result["phases"] and len(phases) == 7, "all seven retained phase costs")
    for name, count in expected.items():
        require(result["work"][name] == dict(attempted=count, returned=count, unfinished_internal_work=0), "work denominator")
    require(cached == 400 and matrix_rows == 25, "comparison and matrix counts")
    values = result["result"]
    require(values["fixed_points"] == [x["state"] for x in solves], "reported fixed points")
    require(values["total_vector_evaluations"] == 441 and values["total_scalar_row_evaluations"] == 1764,
            "main vector and row denominator")
    require(values["cached_comparison_coordinates"] == 4*cached and values["matrix_bound_checks"] == matrix_rows, "reported counts")
    for part in ("numerator", "denominator"):
        require(values["max_explicit_elimination_"+part+"_bits"] ==
                max(x["max_elimination_"+part+"_bits"] for x in solves), "reported elimination size")
    require(values["integer_implementation_temporaries_measured"] is False, "internal temporary size remains unknown")
    require(stage["active"] == ["0"]*4 and stage["first"] == values["first_stage"] and stage["second"] == values["second_stage"],
            "stage record binding")
    require(stage["first"]["accepted"] is True and stage["second"]["accepted"] is False, "aggregate refusal")
    require(stage["first"]["pending"] == stage["second"]["pending"] == ["1/1024"]*4, "first pending proposal retained")
    require(F(stage["first"]["drift"]) == F(11, 16384) and F(stage["second"]["drift"]) == F(11, 8192), "active-anchored drift")
    require(F(midpoint["endpoint_gain"]) == F(midpoint["functional_midpoint_gain"]) == F(1, 4), "stable endpoint maps")
    require(F(midpoint["raw_midpoint_gain"]) == ((F(4)+F(1, 16))/2)**2 == F(4225, 1024), "raw-weight midpoint instability")

    unit = doc("cell-birth-development-v1/UNIT_RECEIPT.json")
    focused = doc("cell-birth-journal-v2/focused-unit.json")
    require(unit["exit_code"] == focused["exit_code"] == 0, "development tests completed")
    require(b"Ran 11 tests" in files["cell-birth-development-v1/unit.stderr"] and
            b"Ran 2 tests" in files["cell-birth-journal-v2/focused-unit.stderr"], "separate test counts")
    for name in ("reference.py", "test_reference.py"):
        require(unit["source_before"]["research/cell_federation/cell_birth/"+name]["sha256"] ==
                digest(files["source/"+name]), "original reference test source unchanged")
    cases = "cell-birth-journal-v2/cases/"
    for name, returns in (
        ("test_comparison_failure_retains_prior_attempt_and_partial_phase", 0),
        ("test_successful_exact_comparison_has_one_real_return_and_complete_phase", 1)):
        case = doc(cases + name + "/CASE.json")
        records = [json.loads(x) for x in files[cases + name + "/EVENTS.jsonl"].splitlines()]
        require([x["sequence"] for x in records] == list(range(len(records))), "development journal sequence")
        require(sum(x["event"] == "request" for x in records) == 1, "actual development attempt retained")
        require(sum(x["event"] == "returned" for x in records) == returns, "actual development return count")
        require(case["work"]["fixed_point_pair_check"] == dict(attempted=1, returned=returns,
                unfinished_internal_work=0 if returns else None), "interrupted work stays unknown")
        phase = case["phases"]["fixed_point_pair_comparisons"]
        require(phase["complete"] is bool(returns) and phase["wall_ns"] > 0 and phase["process_cpu_ns"] > 0,
                "failed and successful phase costs retained")
    return dict(schema="hepta.cell.birth-independent-evidence-readback.v1", verified_members=len(files),
                source=SOURCE, journal_records=len(events), original_work=dict(counts), phases=len(phases),
                independently_checked_vector_records=441, independently_checked_pair_records=81,
                matrix_bounds=matrix_rows, cached_comparisons=cached, reference_tests=11, journal_tests=2,
                failed_operation_and_partial_cost_preserved=True, main_runs=1, native_calls=0,
                implementation_imported=False, main_experiment_rerun=False, exact_solver_replayed=False,
                readback_arithmetic_separate_from_main_counts=True,
                original_whole_child_wall_ns=process["whole_child_wall_ns"],
                original_cost_scopes_overlap=True, performance_claim=False, semantic_utility_measured=False,
                real_scheduler_executed=False, production_birth_executed=False, foundation_model_quality_claim=False)


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, sort_keys=True))
