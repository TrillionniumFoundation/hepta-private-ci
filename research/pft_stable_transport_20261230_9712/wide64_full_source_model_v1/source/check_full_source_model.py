"""Check the exact complete wide64 Core program; no admission or native execution."""
import ast
import copy
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import resource
import sys
import time

ROOT = Path(__file__).resolve().parent
CORE_SHA = "04721073e033eb47e4f40b8b0ad7ab7de7e9493053b43008028eadbdfe2e42eb"
PROGRAM_SHA = "24448f579f54653e3bb8c390eb97161c656386309ff5c1fca4ab09baca142f29"
SOLVER = {"name": "Z3", "version": "4.15.4",
          "binding_sha256": "47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61",
          "library_sha256": "56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3"}
SELECTED = {"WIDTHS", "WIDTHS_V2", "LOANS", "WORD_MEMORY", "PINNED_Z3_VERSION",
            "OPERATIONS", "SCALAR_CALL_OPERATIONS", "LIMITS", "SCALAR_CALL_LIMITS",
            "SafeCoreRejected", "require", "_Theory", "_solver_identity", "_scalar_call_profile"}
SCOPE = {"full_original_program": True, "whole_checker_module_import": False,
         "canonical_admission": False, "x64_machine_model_loaded": False,
         "new_native_execution": False, "new_model_forward": False, "new_npz_decode": False,
         "new_weight_change": False, "live_configuration_change": False}
COUNTS = {name + suffix: 0 for name in ("shape_checks", "ast_loads", "profile_calls",
          "theory_instances", "arguments_calls", "reference_calls", "merge_calls",
          "solver_checks") for suffix in ("_attempted", "_completed")}
COUNTS["queries_prepared"] = 0
QUERIES = []
OUT = None

class Incomplete(RuntimeError):
    pass

class Counterexample(RuntimeError):
    pass

def require(test, message):
    if not test:
        raise ValueError(message)

def save(name, obj):
    with (OUT / name).open("x", encoding="utf-8") as handle:
        json.dump(obj, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())

def event(kind, detail=None):
    with (OUT / "PROGRESS.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"event": kind, "counts": dict(COUNTS),
                                 "detail": detail}, sort_keys=True, allow_nan=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())

def begin(name):
    COUNTS[name + "_attempted"] += 1
    event(name + "_started")

def done(name):
    COUNTS[name + "_completed"] += 1
    event(name + "_completed")

def source_snapshot():
    result = {}
    for name, digest in (("core_model_source.py", CORE_SHA), ("wide64.core.json", PROGRAM_SHA)):
        path = ROOT / name
        require(path.is_file() and not path.is_symlink(), "source kind: " + name)
        raw = path.read_bytes()
        require(sha256(raw).hexdigest() == digest, "source identity: " + name)
        result[name] = {"bytes": len(raw), "sha256": digest}
    return result

def fixed_document_audit(doc):
    begin("shape_checks")
    require(set(doc) == {"schema", "module", "exports", "functions"}, "document fields")
    require(doc["schema"] == "hepta.hia.program.v8" and
            doc["exports"] == ["compare_u64_products"], "schema/export")
    functions = doc["functions"]
    require(len(functions) == 2, "two original functions")
    specs = [("multiply_high_u64", ["x", "y"], "u64", 18, "high"),
             ("compare_u64_products", ["a", "b", "c", "d"], "u32", 16, "answer")]
    total, shifts, calls = 0, 0, 0
    for fn, (name, args, result, opcount, returned) in zip(functions, specs):
        require(set(fn) == {"name", "params", "returns", "effects", "entry", "blocks"}, "function fields")
        params = [{"name": p, "type": "u64"} for p in args]
        require(fn["name"] == name and fn["params"] == params and fn["returns"] == [result]
                and fn["effects"] == ["trap"] and fn["entry"] == "entry", "signature")
        require(len(fn["blocks"]) == 1, "one block")
        block = fn["blocks"][0]
        require(set(block) == {"id", "params", "ops", "term"} and block["id"] == "entry"
                and block["params"] == params and len(block["ops"]) == opcount, "block")
        require(block["term"] == {"op": "ret", "values": [returned]}, "complete return")
        types, literals = {p["name"]: p["type"] for p in params}, {}
        for op in block["ops"]:
            require(set(op) == {"op", "args", "attrs", "out"}, "operation fields")
            require(len(op["out"]) == 1 and set(op["out"][0]) == {"name", "type"}, "result")
            target, typ = op["out"][0]["name"], op["out"][0]["type"]
            require(target not in types and all(x in types for x in op["args"]), "SSA/order")
            kind, arguments, attrs = op["op"], op["args"], op["attrs"]
            argtypes = [types[x] for x in arguments]
            if kind == "const":
                require(not arguments and set(attrs) == {"value"} and type(attrs["value"]) is int
                        and typ in ("u64", "u32") and 0 <= attrs["value"] < 2 ** int(typ[1:]), "const")
                literals[target] = (typ, attrs["value"])
            elif kind == "call":
                require(name == "compare_u64_products" and attrs == {"function": "multiply_high_u64"}
                        and argtypes == ["u64", "u64"] and typ == "u64", "call typing")
                calls += 1
            elif kind in ("int.mul.wrap", "int.add.wrap", "bit.and"):
                require(not attrs and argtypes == ["u64", "u64"] and typ == "u64", "u64 binary")
            elif kind == "int.shr.checked":
                require(not attrs and argtypes == ["u64", "u64"] and typ == "u64"
                        and literals.get(arguments[1]) == ("u64", 32), "literal SHR32")
                shifts += 1
            elif kind in ("compare.lt", "compare.eq"):
                require(not attrs and argtypes == ["u64", "u64"] and typ == "bool", "compare")
            elif kind in ("bool.and", "bool.or"):
                require(not attrs and argtypes == ["bool", "bool"] and typ == "bool", "boolean")
            elif kind == "select":
                require(not attrs and argtypes == ["bool", "u32", "u32"] and typ == "u32", "select")
            else:
                raise ValueError("operation outside exact document")
            types[target] = typ
            total += 1
        require(types[returned] == result, "return type")
    selects = [op for op in functions[1]["blocks"][0]["ops"] if op["op"] == "select"]
    require([op["args"] for op in selects] == [["equal", "one", "two"], ["less", "zero", "not_less"]],
            "all three original return classes")
    require((total, calls, shifts) == (34, 2, 5), "fixed shape counts")
    done("shape_checks")
    return {"static_ops": total, "calls": calls, "shift32": shifts,
            "canonical_admission": False, "all_original_function_blocks_audited": True}

def ast_names(node):
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        return [node.name]
    if isinstance(node, ast.Assign):
        return [item.id for target in node.targets for item in ast.walk(target) if isinstance(item, ast.Name)]
    return []

def load_frozen_model():
    begin("ast_loads")
    raw = (ROOT / "core_model_source.py").read_bytes()
    lines, nodes, records = raw.splitlines(keepends=True), [], []
    for node in ast.parse(raw, filename="core_model_source.py").body:
        names = ast_names(node)
        if SELECTED.intersection(names):
            part = b"".join(lines[node.lineno - 1:node.end_lineno])
            records.append({"names": names, "kind": type(node).__name__, "line_start": node.lineno,
                            "line_end": node.end_lineno, "bytes": len(part), "sha256": sha256(part).hexdigest()})
            nodes.append(node)
    selection = json.loads((ROOT / "AST_SELECTION_V1.json").read_text())
    require(len(nodes) == 14 and {n for rec in records for n in rec["names"]} == SELECTED, "AST closure")
    require(selection["source_sha256"] == CORE_SHA and selection["records"] == records
            and selection["selected_nodes_loaded_whole"] is True
            and selection["selected_nodes_modified"] is False, "exact AST source spans")
    namespace = {"Path": Path, "sha256": sha256, "time": time}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "core_model_source.py", "exec"), namespace)
    done("ast_loads")
    return namespace, records

class FrozenDocumentShape:
    """Exact closed document adapter, deliberately not CanonicalProgram."""
    structured_bytes = None
    def __init__(self, document):
        self.document = document
    def as_dict(self):
        return copy.deepcopy(self.document)

def query(theory, name, formula, expected, words, value, oracle, fixed=None):
    z, index = theory.z, len(QUERIES)
    require(index < 6, "query count cap")
    remaining = math.floor((theory.deadline - time.monotonic()) * 1000)
    if remaining < 100:
        raise Incomplete("insufficient total budget before query " + str(index))
    timeout = min(50000 if index == 5 else 1000, remaining)
    solver = z.Solver(ctx=theory.ctx)
    solver.set(timeout=timeout)
    constraints = [] if fixed is None else [word == theory.bv(number) for word, number in zip(words, fixed)]
    solver.add(formula, *constraints)
    smt = solver.to_smt2().encode()
    require(len(smt) <= 1024 * 1024, "SMT2 byte cap")
    filename = "query_%02d.smt2" % index
    with (OUT / filename).open("xb") as handle:
        handle.write(smt); handle.flush(); os.fsync(handle.fileno())
    rec = {"index": index, "name": name, "expected": expected, "timeout_ms": timeout,
           "additional_input_constraints": [] if fixed is None else [str(x) for x in fixed],
           "smt2": {"file": filename, "bytes": len(smt), "sha256": sha256(smt).hexdigest()},
           "status": "prepared"}
    QUERIES.append(rec)
    COUNTS["queries_prepared"] += 1
    event("query_prepared", rec)
    begin("solver_checks")
    started = time.monotonic()
    answer = str(solver.check())
    rec.update(status=answer, solver_check_wall_seconds=time.monotonic() - started)
    done("solver_checks")
    if answer == "unknown":
        rec["reason_unknown"] = solver.reason_unknown()
    elif answer == "sat":
        model = solver.model()
        numbers = [model.eval(word, model_completion=True).as_long() for word in words]
        actual = model.eval(value, model_completion=True).as_long()
        reference = model.eval(oracle, model_completion=True).as_long()
        left, right = numbers[0] * numbers[1], numbers[2] * numbers[3]
        exact = 0 if left < right else 1 if left == right else 2
        require(reference == exact, "independent BV128 oracle versus Python integer")
        model_bytes = model.sexpr().encode()
        require(len(model_bytes) <= 1024 * 1024, "model byte cap")
        model_name = "query_%02d.model.smt2" % index
        with (OUT / model_name).open("xb") as handle:
            handle.write(model_bytes); handle.flush(); os.fsync(handle.fileno())
        rec["witness"] = {"u64_inputs": [str(x) for x in numbers], "actual_return": str(actual),
                          "oracle_return": str(reference), "integer_products": [str(left), str(right)],
                          "integer_comparison": exact, "asserted_formula": str(model.eval(formula, model_completion=True))}
        rec["model"] = {"file": model_name, "bytes": len(model_bytes), "sha256": sha256(model_bytes).hexdigest()}
    event("query_completed", rec)
    if answer == "unknown":
        raise Incomplete("solver unknown at query " + str(index))
    if answer != expected:
        if answer == "sat" and index in (0, 5):
            raise Counterexample("full-source property counterexample at query " + str(index))
        raise ValueError("unexpected query outcome at " + str(index))

def perform(report):
    report["source_before"] = source_snapshot()
    document = json.loads((ROOT / "wide64.core.json").read_text())
    report["document_audit"] = fixed_document_audit(document)
    model, records = load_frozen_model()
    report["ast_records"] = records
    import z3
    report["solver"] = model["_solver_identity"](z3)
    require(report["solver"] == SOLVER, "exact Z3 binding/library identity")
    begin("profile_calls")
    fn, blocks, profile = model["_scalar_call_profile"](FrozenDocumentShape(document))
    done("profile_calls")
    expected = {"source_operation_count": 34, "source_call_sites": 2, "expanded_operations": 50,
                "expanded_calls": 2, "constant_u64_shr32_source_operations": 5,
                "constant_u64_shr32_expanded_operations": 10, "entry": "compare_u64_products",
                "functions": ["multiply_high_u64", "compare_u64_products"],
                "call_graph": {"multiply_high_u64": [], "compare_u64_products": ["multiply_high_u64"] * 2}}
    require(all(profile.get(k) == v for k, v in expected.items()), "complete expansion counts/graph")
    report["expansion_profile"] = profile
    save("EXPANDED_SOURCE_MODEL.json", {"function": fn, "blocks": blocks, "metadata": profile})
    expanded = (OUT / "EXPANDED_SOURCE_MODEL.json").read_bytes()
    report["expanded_source"] = {"bytes": len(expanded), "sha256": sha256(expanded).hexdigest()}
    begin("theory_instances")
    theory = model["_Theory"](z3, 60000, widths=model["WIDTHS_V2"])
    done("theory_instances")
    begin("arguments_calls")
    theory.arguments(fn)
    done("arguments_calls")
    require(len(theory.words) == 4 and theory.loan is None, "four arbitrary u64 inputs")
    begin("reference_calls")
    outcomes = theory.reference(fn, blocks, 0)
    done("reference_calls")
    require(len(outcomes) == 1 and outcomes[0]["kind"] == "return", "one complete control-flow return")
    begin("merge_calls")
    coverage, aborts, value, memory = theory.merge(outcomes)
    done("merge_calls")
    report["full_program_reference_completed"] = True
    words = theory.words
    left = z3.ZeroExt(64, words[0]) * z3.ZeroExt(64, words[1])
    right = z3.ZeroExt(64, words[2]) * z3.ZeroExt(64, words[3])
    less, equal, greater = z3.ULT(left, right), left == right, z3.UGT(left, right)
    oracle = z3.If(less, theory.bv(0), z3.If(equal, theory.bv(1), theory.bv(2)))
    bad_terminal = z3.Or(z3.Not(coverage), aborts, memory != theory.memory)
    good = z3.And(coverage, z3.Not(aborts), memory == theory.memory)
    query(theory, "whole_source_terminal_and_memory", bad_terminal, "unsat", words, value, oracle)
    maximum = (1 << 64) - 1
    for name, fixed, guard, expected_value in (
        ("return_less", [0, maximum, 1, 1], less, 0),
        ("return_equal", [maximum] * 4, equal, 1),
        ("return_greater", [maximum, maximum, maximum, maximum - 1], greater, 2)):
        query(theory, name, z3.And(good, guard, value == theory.bv(expected_value)), "sat",
              words, value, oracle, fixed=fixed)
    low_left, low_right = words[0] * words[1], words[2] * words[3]
    wrong_low_oracle = z3.If(z3.ULT(low_left, low_right), theory.bv(0),
                             z3.If(low_left == low_right, theory.bv(1), theory.bv(2)))
    query(theory, "reject_low64_only_oracle",
          z3.And(good, value == oracle, value != wrong_low_oracle), "sat", words, value, oracle,
          fixed=[1 << 32, 1 << 32, 1, 1])
    mismatch = z3.Or(z3.And(less, value != theory.bv(0)), z3.And(equal, value != theory.bv(1)),
                     z3.And(greater, value != theory.bv(2)))
    query(theory, "full_source_product_comparison",
          z3.Or(bad_terminal, z3.UGT(value, theory.bv(2)), mismatch), "unsat",
          words, value, oracle)
    report["all_inputs_free_final_query"] = True
    report["intermediate_lemmas_added_as_assumptions"] = 0

def main():
    global OUT
    require(len(sys.argv) == 2, "one output directory")
    OUT = Path(sys.argv[1])
    require(OUT.is_absolute() and OUT.is_dir() and not OUT.is_symlink() and not list(OUT.iterdir()),
            "operator-owned empty absolute output directory")
    report = {"schema": "hia-wide64-full-source-model-v1", "status": "running", "scope": SCOPE,
              "full_program_reference_completed": False, "queries": QUERIES,
              "resources_observed": {"affinity": sorted(os.sched_getaffinity(0)),
                 "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
                 "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                 "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                 "rlimit_core": list(resource.getrlimit(resource.RLIMIT_CORE)),
                 "executable": sys.executable, "python": sys.version,
                 "cgroup_independently_observed": False}}
    started = time.monotonic()
    code = 1
    try:
        perform(report)
        report["status"], code = "source_model_all_inputs_passed", 0
    except Incomplete as exc:
        report["status"], report["error"], code = "source_model_unknown", str(exc), 2
    except Counterexample as exc:
        report["status"], report["error"], code = "source_model_counterexample", str(exc), 3
    except BaseException as exc:
        report["status"], report["error"] = "failed", type(exc).__name__ + ": " + str(exc)
    finally:
        report["counts"] = dict(COUNTS)
        try:
            report["source_after"] = source_snapshot()
            report["source_unchanged"] = report.get("source_before") == report["source_after"]
            if not report["source_unchanged"]:
                report["status"], code = "failed", 1
        except BaseException as exc:
            report["source_unchanged"] = False
            report["post_source_error"] = type(exc).__name__ + ": " + str(exc)
            report["status"], code = "failed", 1
        report["child_wall_seconds"] = time.monotonic() - started
        event("child_finished", {"status": report["status"], "exit_code": code})
        save("FULL_SOURCE_MODEL_RESULTS_V1.json", report)
    print(json.dumps({"status": report["status"], "counts": COUNTS, "exit_code": code}), flush=True)
    return code

if __name__ == "__main__":
    sys.exit(main())
