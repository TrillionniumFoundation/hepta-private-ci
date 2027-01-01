"""Strict v8/v9 call-DAG Core equivalence using the existing direct-call encoder.

The older public v1-v7 validator is unchanged. No producer or native code runs.
"""
from __future__ import annotations
from hashlib import sha256
import importlib
from pathlib import Path
import time
from .hia_agent_store import digest, reject
from .hia_program import verify_program
from .hia_scalar_call_validation import _Calls, _closure, _observe, MAX_CALL_EXPANSIONS
from .hia_scalar_proof_contract import _source_identity as scalar_source_identity
from .hia_safe_core import _scalar_call_profile, _checker_source_identity, SCALAR_CALL_LIMITS, SafeCoreRejected
from .hia_optimization import PINNED_Z3_VERSION, _solver_identity

METHOD = "independent_scalar_call_core_equivalence"
PROFILE = "hia.agent.nontrapping-scalar-call-core-equivalence.v1"
CHECKER = "hepta.hia_scalar_call_equivalence.validate_equivalence"
DOMAIN = (PROFILE + ": exact primitive v8/v9 base and candidate Core; one common exported "
          "unsigned scalar ABI, two to four reachable straight-line functions per side, "
          "acyclic direct calls, pure wrapping operations, no resources or traps. "
          "Every well-typed ABI argument tuple is compared using shared symbolic inputs.")
PROPERTY = ("All inputs to the exact common exported Core ABI reach normal returns with "
            "identical complete returned values in both nontrapping call closures. "
            "This relates candidate Core to the retained baseline Core; it does not "
            "establish a human specification, machine refinement, performance or execution authority.")
OBLIGATIONS = (
    ("well_typed_input_domain_nonempty", "sat"),
    ("both_call_closures_return_for_all_inputs", "unsat"),
    ("complete_exported_return_values_equal", "unsat"),
)
MAX_WALL_MS = 10000
MAX_QUERY_BYTES = 2 * 1024 * 1024

class OutsideProfile(ValueError):
    pass

class Deadline(ValueError):
    pass

def source_identity():
    return {"adapter_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
            "call_encoder": scalar_source_identity("validate_scalar_calls"),
            "closed_admission": _checker_source_identity()}

def limits():
    return {"functions": SCALAR_CALL_LIMITS["functions"], "blocks_per_function": 1,
        "source_operations": SCALAR_CALL_LIMITS["operations"],
        "source_call_sites": SCALAR_CALL_LIMITS["source_call_sites"],
        "expanded_operations": SCALAR_CALL_LIMITS["expanded_operations"],
        "expanded_calls": SCALAR_CALL_LIMITS["expanded_calls"],
        "symbolic_call_expansions_per_side": MAX_CALL_EXPANSIONS,
        "abi_argument_values": 6, "query_bytes_total": MAX_QUERY_BYTES,
        "maximum_wall_ms": MAX_WALL_MS}

def admit(program):
    program = verify_program(program)
    try:
        _fn, _blocks, expanded = _scalar_call_profile(program)
    except SafeCoreRejected as error:
        raise OutsideProfile(str(error)) from error
    document = program.as_dict()
    for fn in document["functions"]:
        if fn["effects"] != [] or fn["blocks"][0]["term"]["op"] != "ret":
            raise OutsideProfile("nontrapping_return_functions_required")
        for op in fn["blocks"][0]["ops"]:
            if (op["op"].endswith(".checked")
                    or op["op"] == "int.cast" and op["attrs"].get("mode") != "wrap"):
                raise OutsideProfile("checked_operations_outside_core_equivalence_profile")
    entry = document["exports"][0]
    fn = next(fn for fn in document["functions"] if fn["name"] == entry)
    abi = {"entry": entry, "params": [p["type"] for p in fn["params"]],
           "returns": fn["returns"], "effects": []}
    return program, abi, expanded

class Budget:
    def __init__(self, timeout_ms, *, started_ns=None):
        if type(timeout_ms) is not int or not 1 <= timeout_ms <= MAX_WALL_MS:
            raise OutsideProfile("invalid_total_wall_budget")
        self.started = time.monotonic_ns() if started_ns is None else started_ns
        self.deadline = self.started + timeout_ms * 1_000_000
    def check(self):
        if time.monotonic_ns() >= self.deadline:
            raise Deadline("single_core_equivalence_wall_budget_exhausted")
    def remaining_ms(self):
        remaining = (self.deadline - time.monotonic_ns()) // 1_000_000
        if remaining < 1:
            raise Deadline("no_original_solver_budget_remains")
        return int(remaining)

class _BoundedCalls(_Calls):
    def __init__(self, z, budget):
        self.budget = budget
        super().__init__(z)
    def function(self, *args):
        self.budget.check()
        result = super().function(*args)
        self.budget.check()
        return result
    def operation(self, *args):
        self.budget.check()
        result = super().operation(*args)
        self.budget.check()
        return result


def validate_equivalence(before, after, *, timeout_ms=MAX_WALL_MS):
    """Return original model observations and full SMT2 under one wall budget."""
    started = time.monotonic_ns()
    report = {"schema": "hepta.hia.scalar-call-core-equivalence.v1", "method": METHOD,
        "profile": PROFILE, "outcome": "unknown", "complete": False, "deadline_met": False,
        "timeout_ms": timeout_ms, "base_sha256": None, "candidate_sha256": None,
        "base_input_sha256": None, "candidate_input_sha256": None,
        "source_identity": None, "checker_sha256": None, "solver": None,
        "limits": limits(), "queries": [], "native_code_executed": False,
        "execution_authority_granted": False,
        "claims": {"all_input_core_equivalence": False, "normal_return_totality": False,
                   "machine_refinement_proved": False, "specification_authority_proved": False}}
    budget = None
    try:
        budget = Budget(timeout_ms, started_ns=started)
        before, after = verify_program(before), verify_program(after)
        report.update(base_sha256=before.sha256, candidate_sha256=after.sha256,
            base_input_sha256=before.input_sha256, candidate_input_sha256=after.input_sha256)
        budget.check()
        identity = source_identity()
        report.update(source_identity=identity, checker_sha256=digest(identity))
        budget.check()
        admitted = [admit(p) for p in (before, after)]
        if admitted[0][1] != admitted[1][1]:
            raise OutsideProfile("exact_exported_ABI_required")
        abi = admitted[0][1]
        report.update(abi=abi, call_profiles=[row[2] for row in admitted],
            input_binding={"shared_by_abi_position": True, "single_encoder": True,
                           "types": abi["params"]})
        closures = [_closure(p.as_dict(), abi["entry"]) for p in (before, after)]
        budget.check()
        z = importlib.import_module("z3")
        if z.get_version_string() != PINNED_Z3_VERSION:
            raise OutsideProfile("pinned_solver_required")
        report["solver"] = _solver_identity(z)
        budget.check()
        encoder = _BoundedCalls(z, budget)
        # Both actual closures use this one input list and Z3 context.
        inputs = [encoder.input(index, typ) for index, typ in enumerate(abi["params"])]
        encoded, incomplete, expansions = [], [], []
        for functions, graphs in closures:
            encoder.configure(functions, graphs)
            encoded.append(encoder.function(functions[abi["entry"]], inputs, *graphs[abi["entry"]]))
            incomplete.extend(encoder.incomplete)
            expansions.append(encoder.expansions)
        (left_tag, left_values), (right_tag, right_values) = encoded
        difference = encoder.any(a != b for a, b in zip(left_values, right_values))
        formulas = (
            z.BoolVal(True, ctx=encoder.context),
            z.Or(encoder.any(incomplete), left_tag != 0, right_tag != 0),
            z.Or(left_tag != right_tag, z.And(left_tag == 0, right_tag == 0, difference)),
        )
        report.update(call_expansions=expansions,
            call_closures=[sorted(graphs) for _, graphs in closures])
        retained_bytes = 0
        for index, ((name, expected), formula) in enumerate(zip(OBLIGATIONS, formulas)):
            budget.check()
            solver = z.Solver(ctx=encoder.context)
            solver.add(formula)
            query = solver.to_smt2()
            raw = query.encode("utf-8")
            retained_bytes += len(raw)
            if retained_bytes > MAX_QUERY_BYTES:
                raise OutsideProfile("query_retention_budget_exceeded")
            row = {"name": name, "expected": expected, "result": "not_run",
                "query_file": f"{index:02d}-{name}.smt2",
                "query_sha256": sha256(raw).hexdigest(), "query_bytes": len(raw), "smt2": query}
            report["queries"].append(row)
            solver.set(timeout=budget.remaining_ms())
            query_started = time.monotonic_ns()
            verdict = solver.check()
            row.update(result=str(verdict), elapsed_ns=str(time.monotonic_ns() - query_started))
            budget.check()
            if str(verdict) == expected:
                continue
            if verdict == z.sat and expected == "unsat":
                model = solver.model()
                arguments = [encoder.concrete(model, value, typ)
                             for value, typ in zip(inputs, abi["params"])]
                observations = [_observe(p, abi["entry"], arguments) for p in (before, after)]
                budget.check()
                if name == OBLIGATIONS[-1][0] and observations[0] != observations[1]:
                    report.update(outcome="refuted", counterexample={
                        "obligation": name, "arguments": arguments,
                        "before": observations[0], "after": observations[1]})
                else:
                    report["reason"] = "model_violation_not_confirmed_by_concrete_Core_replay"
            else:
                report["reason"] = solver.reason_unknown() if verdict == z.unknown else "input_domain_not_established"
            break
        else:
            report.update(outcome="proved", complete=True)
            report["claims"].update(all_input_core_equivalence=True, normal_return_totality=True)
        budget.check()
        if source_identity() != identity or _solver_identity(z) != report["solver"]:
            raise ValueError("checker_or_solver_identity_changed")
        budget.check()
        report["deadline_met"] = True
    except OutsideProfile as error:
        report.update(outcome="unsupported", complete=False, reason=str(error))
    except Exception as error:
        report.update(outcome="unknown", complete=False, reason=str(error), error_type=type(error).__name__)
    finally:
        report["elapsed_ns"] = str(time.monotonic_ns() - started)
        if budget is not None and time.monotonic_ns() >= budget.deadline:
            report.update(outcome="unknown", complete=False, deadline_met=False,
                          reason="single_core_equivalence_wall_budget_exhausted")
        if report["outcome"] != "proved":
            report["claims"].update(all_input_core_equivalence=False, normal_return_totality=False)
    return report


def _require(condition, message):
    if not condition:
        reject("E_HIA_PROOF_SCOPE", message, "verification")

def rebind_programs(evidence, before, after):
    """Recheck actual retained Core, not just hashes named inside a report."""
    before, after = verify_program(before), verify_program(after)
    _require(evidence.get("base_sha256") == before.sha256
        and evidence.get("candidate_sha256") == after.sha256
        and evidence.get("base_input_sha256") == before.input_sha256
        and evidence.get("candidate_input_sha256") == after.input_sha256,
        "scalar Core equivalence actual program identity differs")
    if evidence.get("outcome") in {"proved", "refuted"}:
        admitted = [admit(program) for program in (before, after)]
        _require(admitted[0][1] == admitted[1][1] == evidence.get("abi")
            and evidence.get("call_profiles") == [row[2] for row in admitted],
            "scalar Core equivalence actual ABI or call closure differs")
        if evidence["outcome"] == "refuted":
            counterexample = evidence.get("counterexample", {})
            actual = [_observe(program, admitted[0][1]["entry"], counterexample["arguments"])
                      for program in (before, after)]
            _require(actual[0] != actual[1] and actual == [
                counterexample.get("before"), counterexample.get("after")],
                "scalar Core counterexample no longer matches actual Core replay")

def consume(status, subject, evidence):
    """Consume exact source/solver, shared-input scope and complete raw queries."""
    _require(type(evidence) is dict
        and evidence.get("schema") == "hepta.hia.scalar-call-core-equivalence.v1"
        and evidence.get("method") == METHOD and evidence.get("profile") == PROFILE
        and evidence.get("outcome") == status and status in {"proved", "refuted", "unknown", "unsupported"}
        and subject.get("kind") == "core" and subject.get("base_program") is not None
        and evidence.get("base_sha256") == subject.get("base_core_sha256")
        and evidence.get("candidate_sha256") == subject.get("candidate_core_sha256"),
        "scalar Core equivalence conclusion or exact base/candidate binding differs")
    _require(evidence.get("limits") == limits()
        and evidence.get("native_code_executed") is False
        and evidence.get("execution_authority_granted") is False,
        "scalar Core equivalence exceeds its scope")
    claims = {"all_input_core_equivalence": status == "proved",
              "normal_return_totality": status == "proved",
              "machine_refinement_proved": False, "specification_authority_proved": False}
    _require(evidence.get("claims") == claims, "scalar Core evidence claims differ")
    identity = evidence.get("source_identity")
    if identity is None:
        _require(status in {"unknown", "unsupported"} and evidence.get("solver") is None
            and evidence.get("queries") == [] and type(evidence.get("reason")) is str
            and evidence.get("complete") is False, "absent checker identity cannot establish a proof")
        return METHOD
    _require(identity == source_identity() and evidence.get("checker_sha256") == digest(identity),
             "scalar Core equivalence checker source differs")
    rows = evidence.get("queries")
    _require(type(rows) is list and len(rows) <= len(OBLIGATIONS)
        and all(type(row) is dict for row in rows)
        and tuple((row.get("name"), row.get("expected")) for row in rows) == OBLIGATIONS[:len(rows)],
        "scalar Core equivalence query order or coverage differs")
    retained_bytes = 0
    for index, row in enumerate(rows):
        _require(type(row.get("smt2")) is str, "scalar Core query text is missing")
        raw = row["smt2"].encode("utf-8")
        retained_bytes += len(raw)
        _require(row.get("query_file") == f"{index:02d}-{row['name']}.smt2"
            and row.get("query_sha256") == sha256(raw).hexdigest()
            and row.get("query_bytes") == len(raw) and retained_bytes <= MAX_QUERY_BYTES,
            "scalar Core raw query bytes differ or exceed their bound")
    solver = evidence.get("solver")
    if solver is not None:
        z = importlib.import_module("z3")
        _require(z.get_version_string() == PINNED_Z3_VERSION and solver == _solver_identity(z),
                 "scalar Core solver binding or native library differs")
    _require(not rows or solver is not None, "scalar Core queries lack the original solver identity")
    if status in {"proved", "refuted"}:
        abi = evidence.get("abi")
        _require(type(abi) is dict and set(abi) == {"entry", "params", "returns", "effects"}
            and abi["effects"] == []
            and evidence.get("input_binding") == {"shared_by_abi_position": True,
                "single_encoder": True, "types": abi["params"]}
            and evidence.get("deadline_met") is True and solver is not None
            and type(evidence.get("timeout_ms")) is int and 1 <= evidence["timeout_ms"] <= MAX_WALL_MS
            and type(evidence.get("elapsed_ns")) is str and evidence["elapsed_ns"].isdigit()
            and int(evidence["elapsed_ns"]) <= evidence["timeout_ms"] * 1_000_000,
            "scalar Core shared inputs, identity or original deadline differs")
    if status == "proved":
        _require(evidence.get("complete") is True and "counterexample" not in evidence
            and len(rows) == len(OBLIGATIONS)
            and all(row.get("result") == row["expected"] for row in rows),
            "incomplete or failing scalar Core obligations cannot prove equivalence")
    elif status == "refuted":
        counterexample = evidence.get("counterexample")
        _require(evidence.get("complete") is False and len(rows) == len(OBLIGATIONS)
            and all(row.get("result") == row["expected"] for row in rows[:-1])
            and rows[-1].get("result") == "sat"
            and type(counterexample) is dict and counterexample.get("obligation") == OBLIGATIONS[-1][0]
            and type(counterexample.get("arguments")) is list
            and counterexample.get("before") != counterexample.get("after"),
            "scalar Core refutation lacks the original differing replay")
    else:
        _require(evidence.get("complete") is False and type(evidence.get("reason")) is str,
                 "unestablished scalar Core result cannot become a completed proof")
    return METHOD
