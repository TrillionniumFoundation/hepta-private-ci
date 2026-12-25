"""Ten predeclared functional cases; no retained training inputs or candidate proposal is evaluated."""
import time
import traceback
from check_geometry import run as geometry
from check_graph import run as graph

PLAN = dict(cases=10, checks=45, algebra_cases=9, algebra_checks=30, graph_cases=1, graph_checks=15,
            aggregate_rows=2560, aggregate_finishes=5, geometry_calls=9, full_architecture_trees=1,
            forward_Dense_calls=15, forward_MAC=646432, reverse_API_calls=3, reverse_MAC=None)


def execute(output, checkpoint):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    records, evidence, observed, first = [], {}, {}, None
    cases_write_attempted, arrays_write_attempted = False, False
    try:
        checkpoint()
        observed["geometry"] = geometry(records)
        checkpoint()
        observed["graph"] = graph(records, checkpoint, evidence)
        checkpoint()
        actual = {**observed["geometry"], **observed["graph"]}
        actual.update(cases=len(records), checks=sum(len(r["checks"]) for r in records),
                      algebra_cases=observed["geometry"]["cases"], algebra_checks=observed["geometry"]["checks"],
                      graph_cases=observed["graph"]["cases"], graph_checks=observed["graph"]["checks"])
        observed["combined"] = actual
        if any(actual.get(k) != v for k, v in PLAN.items()):
            raise ValueError("actual_qualification_work")
        if (len(records) != 10 or len({r["name"] for r in records}) != 10
                or sum(len(r["checks"]) for r in records) != 45
                or not all(r["passed"] and all(type(v) is bool and v for v in r["checks"].values())
                           for r in records)):
            raise ValueError("complete_fixed_qualification")
        arrays_write_attempted = True
        output.arrays("GRAPH_LITERAL_OUTPUTS.npz", evidence.pop("actual_arrays"))
        cases_write_attempted = True
        output.json("CASES.json", records)
    except BaseException as error:
        first = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    finally:
        if first is not None and not output.errors:
            try:
                if "actual_arrays" in evidence and not arrays_write_attempted:
                    arrays_write_attempted = True
                    output.arrays("PARTIAL_GRAPH_OUTPUTS.npz", evidence.pop("actual_arrays"))
                if not cases_write_attempted:
                    cases_write_attempted = True
                    output.json("PARTIAL_CASES.json", records)
            except BaseException as error:
                evidence["partial_failure"] = dict(type=type(error).__name__, message=str(error))
        evidence.pop("actual_arrays", None)
        output.close()
    return dict(schema="hepta.root-law-bias.functional-qualification.v1",
        passed=first is None and not output.errors, failure=first, planned=PLAN, observed=observed,
        actual_case_count=len(records), actual_check_count=sum(len(r["checks"]) for r in records),
        cases=records, graph_evidence=evidence, io_before_result=output.report(),
        elapsed_before_result_ns=time.perf_counter_ns() - wall, cpu_before_result_ns=time.process_time_ns() - cpu,
        retained_training_reads=0, STEP600_reads=0, optimizer_steps=0, sampler_draws=0,
        general_true_gradient_error_bound_established=False,
        scope="Finite geometry/rounding and one original-architecture scalar-chain fixture; no model-quality claim.")
