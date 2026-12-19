"""Internal fixed-TT batch: one verified byte snapshot, fresh original VM per call."""
from hepta.hia_program import HIAProgramRejected, verify_program
from hepta.hia_program_runtime import (
    HIAProgramTrap, HIAProgramBudgetExceeded, _Machine, RESOURCES,
    scalar_value_valid,
)


def prepare_scalar_batch(canonical_bytes):
    if type(canonical_bytes) is not bytes:
        raise HIAProgramRejected("batch requires exact immutable canonical bytes", "E_HIA_INPUT")
    checked = verify_program(canonical_bytes)
    if checked.structured_bytes is not None or checked.canonical_bytes != canonical_bytes:
        raise HIAProgramRejected("batch requires unchanged primitive canonical bytes", "E_HIA_INPUT")
    admission = {
        "schema": "hepta.tt-prepared-scalar-batch.admission.v1",
        "canonical_bytes": len(canonical_bytes),
        "program_sha256": checked.sha256,
        "input_sha256": checked.input_sha256,
        "factory_full_verifier_admissions": 1,
        "public_verifier_modified": False,
        "fresh_original_machine_each_call": True,
        "runtime_result_cache": False,
    }

    def execute(function, arguments, *, max_steps=1_000_000,
                max_heap_bytes=16 * 1024 * 1024, allocation_fail_at=None,
                max_call_depth=256, bounded_resource_limits=None):
        if (type(function) is not str or type(arguments) not in (list, tuple)
                or type(max_steps) is not int or not 1 <= max_steps <= 10_000_000
                or type(max_heap_bytes) is not int or not 0 <= max_heap_bytes <= 1024 * 1024 * 1024
                or type(max_call_depth) is not int or not 1 <= max_call_depth <= 256
                or allocation_fail_at is not None and
                   (type(allocation_fail_at) is not int or allocation_fail_at < 1)):
            raise HIAProgramRejected("invalid entry arguments/evaluator limits", "E_HIA_INPUT")
        # Validate and execute one immutable invocation. The caller may mutate an
        # exact list while scalar validation runs; rereading it after validation
        # could substitute an untyped value, change arity or alter an allocation
        # extent. Admitted scalar values themselves are immutable built-ins.
        arguments = tuple(arguments)
        if function not in checked.scalar_entrypoints:
            raise HIAProgramRejected("nominal/internal signatures are not public scalar entries", "E_HIA_INPUT")
        budget = None
        if bounded_resource_limits is not None:
            from hepta.hia_static_budget import HIAStaticBudgetRejected, qualify_bounded_resources
            budget = qualify_bounded_resources(checked, limits=bounded_resource_limits)
            row = next(row for row in budget["exports"] if row["function"] == function)
            # Smaller evaluator limits remain meaningful, but cannot silently
            # invalidate the finite profile promised for this invocation.
            if (max_steps < row["max_vm_ticks"] or max_heap_bytes < row["max_live_heap_bytes"]
                    or max_call_depth < row["max_call_depth"]):
                raise HIAStaticBudgetRejected("E_HIA_BUDGET_POLICY",
                    "evaluator limits are below the selected entry's qualified resource bounds")
            max_steps = min(max_steps, budget["limits"]["max_vm_ticks"])
            max_heap_bytes = min(max_heap_bytes, budget["limits"]["max_live_heap_bytes"])
            max_call_depth = min(max_call_depth, budget["limits"]["max_call_depth"])
        machine = _Machine(checked, max_steps, max_heap_bytes, allocation_fail_at, max_call_depth)

        def report(status, values=None, error=None):
            observed = machine.report(function, status, values, error)
            if budget is not None:
                observed["bounded_resources"] = budget
            return observed
        fn = machine.functions.get(function)
        if fn is None or len(fn["params"]) != len(arguments):
            raise HIAProgramRejected("unknown entry/wrong argument count", "E_HIA_INPUT")
        if any(p["type"] in RESOURCES for p in fn["params"]) or any(t in RESOURCES for t in fn["returns"]):
            raise HIAProgramRejected("public evaluator boundary cannot carry capabilities", "E_HIA_INPUT")
        if any(not scalar_value_valid(a, p["type"]) for p, a in zip(fn["params"], arguments)):
            raise HIAProgramRejected("entry arguments are not exactly typed machine values", "E_HIA_INPUT")
        try:
            values = machine.invoke(fn, arguments)
        except HIAProgramTrap as exc:
            exc.report = report("trapped", error=exc)
            raise
        except HIAProgramBudgetExceeded as exc:
            exc.report = report("budget_exceeded", error=exc)
            raise
        except RecursionError as exc:
            limit = HIAProgramBudgetExceeded("calls", "host recursion limit reached")
            limit.report = report("budget_exceeded", error=limit)
            raise limit from exc
        if machine.owners or machine.chains or machine.loans_started != machine.loans_ended:
            raise HIAProgramRejected("successful scalar entry leaked a verified resource", "E_HIA_RUNTIME_INVARIANT")
        return report("returned", values)

    return execute, admission
