"""Fail-closed, compositional validation of scalar rewrites in HIA resource CFGs.

The admitted transformation preserves the exact CFG, interfaces and ordered
resource/call operations. At every effect barrier an independent bit-vector
encoding proves equal arguments and equal first-trap outcomes for *all* scalar
inputs; scalar outputs of the barrier are shared symbolic values. This permits
loops and resource programs without pretending to solve arbitrary equivalence.
Primitive v8/v9 uses a separate scalar-only profile with checked call DAGs.
Modern returned loans and word memory use a separate closed resource relation.
The encoder and Z3 are trusted components, not a proof of the whole compiler.
Serialized receipts are evidence only. Native admission rechecks actual bytes.
"""
from __future__ import annotations

from collections import Counter, deque
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time

from .hia_core_admission_sources import CORE_ADMISSION_SOURCE_FILES
from .hia_optimization_models import (
    expected_new_native_profile, resource_model, word_model_obligations,
)
from .hia_program import SCALARS, WIDTHS, HIAProgramRejected, verify_program


SCHEMA = "hepta.hia.optimization-verification.v1"
QUALIFIED_CORE_SCHEMAS = frozenset("hepta.hia.program.v" + str(version) for version in range(1, 8))
POLICY_SCHEMA = "hepta.hia.optimization-policy.v1"
TARGETS = frozenset({"x86_64-unknown-linux-gnu", "aarch64-unknown-linux-gnu",
                     "riscv64-unknown-linux-gnu"})
PINNED_Z3_VERSION = "4.15.4"
PURE = frozenset({"const", "select", "int.cast", "int.neg.checked", "bit.not",
                  "bit.and", "bit.or", "bit.xor", "bool.not", "bool.and", "bool.or",
                  *[f"compare.{x}" for x in ("eq", "ne", "lt", "le", "gt", "ge")],
                  *[f"int.{x}.{y}" for x in ("add", "sub", "mul") for y in ("wrap", "checked")],
                  *[f"int.{x}.checked" for x in ("div", "rem", "shl", "shr")]})
DEFAULT_POLICY = {"schema": POLICY_SCHEMA, "target": "x86_64-unknown-linux-gnu",
                  "timeout_ms": 5000, "max_scalar_operations": 4096,
                  "max_obligations": 1024, "preconditions": []}
CHECKER_SOURCE_FILES = tuple(sorted({
    *CORE_ADMISSION_SOURCE_FILES, "hia_optimization.py", "hia_optimization_models.py", "hia_program_runtime.py",
    "hia_bounded_memory.py", "hia_program_llvm.py",
}))


class OptimizationRejected(ValueError):
    pass


SCALAR_CFG_CORE_SCHEMAS = frozenset({"hepta.hia.program.v8", "hepta.hia.program.v9"})
RESOURCE_CFG_PROFILE = "hia.optimization.scalar-effects.v1-v7.v1"
SCALAR_CFG_PROFILE = "hia.optimization.scalar-cfg.v8-v9.v1"
RESOURCE_V89_PROFILE = "hia.optimization.scalar-resource-relations.v8-v9.v1"
SCALAR_CFG_TYPES = frozenset({f"{sign}{bits}" for sign in ("i", "u")
                              for bits in (8, 16, 32, 64)}) | {"usize", "isize", "bool", "unit"}


def optimization_profiles():
    """Detached descriptions of the actual structural proof admissions.

    The v8/v9 descriptor is not a blanket extension of the resource profile.
    Both programs still pass Core admission and the profile checks below.
    A description, retained report or backend target grants no proof authority.
    """
    common = {
        "checker": "hepta.hia_optimization.verify_optimization",
        "selection": "explicit hosted API or Agent structural equivalence fallback",
        "success": "verified", "other_outcomes": ["rejected", "unknown", "timeout"],
        "scalar_types": sorted(SCALAR_CFG_TYPES), "scalar_operations": sorted(PURE),
        "cfg": {"shape_preserved": True, "simultaneous_edges_checked": True,
                "loops_supported": True, "termination_proved": False},
        "resource_or_call_rewrites": False, "receipt_grants_admission": False,
        "backend_refinement_proved": False, "performance_proved": False,
        "vm_budget_stop_equivalence_proved": False,
    }
    rows = [
        {**common, "profile": RESOURCE_CFG_PROFILE,
         "core_schemas": sorted(QUALIFIED_CORE_SCHEMAS),
         "scope": "primitive v1-v7; whole module; unchanged CFG, interfaces and ordered resource/call skeleton",
         "effects": ["alloc", "read", "trap", "write"],
         "resource_types": ["buffer", "chain", "mutbuf", "readbuf"],
         "calls": {"ordered_skeleton_preserved": True,
                   "parameter_returned_loans_supported": False},
         "return_loans": "not present in primitive v1-v7",
         "v8_qualified": False, "v9_qualified": False},
        {**common, "profile": SCALAR_CFG_PROFILE,
         "core_schemas": sorted(SCALAR_CFG_CORE_SCHEMAS),
         "scope": "explicit primitive v8/v9; scalar-only functions and CFG; checked/wrapping integer semantics; unchanged acyclic scalar calls",
         "effects": ["trap"], "resource_types": [],
         "calls": {"ordered_skeleton_preserved": True, "acyclic": True,
                   "scalar_only": True, "all_callee_bodies_checked": True,
                   "parameter_returned_loans_supported": False},
         "return_loans": "all result contracts are null; no resource-bearing interfaces or local values",
         "v8_qualified": True, "v9_qualified": True},
        {**common, "profile": RESOURCE_V89_PROFILE,
         "core_schemas": sorted(SCALAR_CFG_CORE_SCHEMAS),
         "scope": "explicit primitive v8/v9; unchanged CFG, returned-loan contracts and closed resource/call barriers; scalar rewrites only",
         "effects": ["alloc", "read", "trap", "write"],
         "resource_types": ["buffer", "chain", "mutbuf", "readbuf"],
         "calls": {"ordered_skeleton_preserved": True,
                   "parameter_returned_loans_supported": True,
                   "all_callee_bodies_checked": True,
                   "recursive": True, "finite_call_prefix_relation": True},
         "return_loans": "exact formal-origin contracts and corresponding resource graphs preserved",
         "word_memory": "complete unsigned-u64 bounds, endian byte relation and atomic failed stores replayed",
         "model": "hepta.hia_optimization_models",
         "v8_qualified": True, "v9_qualified": True},
    ]
    return json.loads(_wire(rows))


def _scalar_cfg_profile(checked):
    """Admit actual modern scalar bodies, effects, loans and a closed call DAG.

    The unchanged scalar opcodes have explicit bit-vector/first-trap semantics
    in _Encoder. A call is a barrier, with its callee proved before its callers
    by the acyclic graph. No word-memory or returned-loan operation is hidden
    behind a barrier in this profile. Resource v8/v9 uses its separate relation.
    """
    document = checked.as_dict()
    if checked.structured_bytes is not None:
        raise OptimizationRejected("modern scalar-CFG proof requires explicit primitive v8/v9 Core; composite lowering is outside this profile")
    graph, reverse, types = {}, {}, set()
    counts = {"functions": len(document["functions"]), "blocks": 0,
              "scalar_operations": 0, "call_sites": 0}
    for fn in document["functions"]:
        name = fn["name"]
        interface = [p["type"] for p in fn["params"]] + fn["returns"]
        if any(typ not in SCALAR_CFG_TYPES for typ in interface):
            raise OptimizationRejected("modern scalar-CFG profile excludes resource-bearing function interfaces: " + name)
        if fn.get("return_loans", [None] * len(fn["returns"])) != [None] * len(fn["returns"]):
            raise OptimizationRejected("modern scalar-CFG profile requires null returned-loan contracts: " + name)
        if set(fn["effects"]) - {"trap"}:
            raise OptimizationRejected("modern scalar-CFG profile permits only scalar trap effects: " + name)
        types.update(interface)
        callees = set()
        for block in fn["blocks"]:
            counts["blocks"] += 1
            local_types = [p["type"] for p in block["params"]]
            if block["term"]["op"] not in {"ret", "jump", "branch", "trap"}:
                raise OptimizationRejected("modern scalar-CFG profile excludes this terminator")
            for op in block["ops"]:
                local_types.extend(p["type"] for p in op["out"])
                if op["op"] == "call":
                    callees.add(op["attrs"]["function"])
                    counts["call_sites"] += 1
                elif op["op"] in PURE:
                    counts["scalar_operations"] += 1
                else:
                    raise OptimizationRejected("modern scalar-CFG profile excludes operation " + op["op"])
            if any(typ not in SCALAR_CFG_TYPES for typ in local_types):
                raise OptimizationRejected("modern scalar-CFG profile excludes resource-bearing block/local values: " + name + "/" + block["id"])
            types.update(local_types)
        graph[name] = callees
        reverse[name] = set()
    for caller, callees in graph.items():
        for callee in callees:
            if callee not in graph:
                raise OptimizationRejected("modern scalar-CFG profile requires every callee body")
            reverse[callee].add(caller)
    pending = {name: len(callees) for name, callees in graph.items()}
    ready = deque(sorted(name for name, count in pending.items() if count == 0))
    order = []
    while ready:
        callee = ready.popleft()
        order.append(callee)
        for caller in sorted(reverse[callee]):
            pending[caller] -= 1
            if pending[caller] == 0:
                ready.append(caller)
    if len(order) != len(graph):
        raise OptimizationRejected("modern scalar-CFG profile requires an acyclic scalar call graph; recursive calls are outside this proof")
    return {"profile": SCALAR_CFG_PROFILE, "core_schema": document["schema"],
            **counts, "scalar_types": sorted(types), "effects": sorted({e for f in document["functions"] for e in f["effects"]}),
            "resource_values": 0, "returned_loans": 0,
            "call_graph": {name: sorted(graph[name]) for name in sorted(graph)},
            "callee_order": order}


def _optimization_core_profile(checked):
    document = checked.as_dict()
    if document["schema"] in QUALIFIED_CORE_SCHEMAS:
        return {"profile": RESOURCE_CFG_PROFILE, "core_schema": document["schema"]}
    if document["schema"] in SCALAR_CFG_CORE_SCHEMAS:
        resource_values = sum(typ not in SCALAR_CFG_TYPES
            for fn in document["functions"]
            for typ in ([p["type"] for p in fn["params"]] + fn["returns"]
                        + [p["type"] for block in fn["blocks"] for p in block["params"]]
                        + [p["type"] for block in fn["blocks"] for op in block["ops"] for p in op["out"]]))
        resource_operations = any(op["op"] not in PURE and op["op"] != "call"
                                  for fn in document["functions"] for block in fn["blocks"] for op in block["ops"])
        if resource_values or resource_operations:
            if checked.structured_bytes is not None:
                raise OptimizationRejected("modern resource relation requires explicit primitive Core")
            try:
                model = resource_model(document, PURE)
            except ValueError as exc:
                raise OptimizationRejected(str(exc)) from exc
            return {"profile": RESOURCE_V89_PROFILE, "core_schema": document["schema"],
                    "resource_values": resource_values, "resource_model": model}
        return _scalar_cfg_profile(checked)
    raise OptimizationRejected("Core schema outside the qualified primitive v1-v7 resource or v8/v9 scalar/resource profiles")


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _digest(value):
    return sha256(_wire(value)).hexdigest()


def checker_identity():
    """Bind admission's reviewed source closure and this checker's helpers.

    The LLVM module supplies the solver-library artifact reader here; hashing
    it does not invoke an emitter. The inventory does not attest loaded code
    or establish soundness of the checker or its external solver.
    """
    digest = sha256()
    for name in CHECKER_SOURCE_FILES:
        digest.update(name.encode() + b"\0" + Path(__file__).with_name(name).read_bytes() + b"\0")
    return digest.hexdigest()


def _solver_identity(z3):
    """Identify the actual ctypes library used by the pinned Python binding.

    This is a narrow qualified binding layout, not a search for any similarly
    named installed library. Unsupported binding layouts cannot grant admission.
    """
    from .hia_program_llvm import _read_artifact
    try:
        function = z3.z3core.Z3_get_version.__defaults__[0].f
        libraries = [v for v in function._objects.values() if hasattr(v, "_name")]
        if len(libraries) != 1:
            raise ValueError("ambiguous loaded SMT library")
        library = Path(libraries[0]._name).resolve(strict=True)
        package = Path(z3.__file__).parent
        bindings = sha256()
        for path in sorted(package.glob("*.py")):
            bindings.update(path.name.encode() + b"\0" + path.read_bytes() + b"\0")
        return {"name": "Z3", "version": z3.get_version_string(),
                "binding_sha256": bindings.hexdigest(), "library_path": str(library),
                "library_sha256": sha256(_read_artifact(library)).hexdigest()}
    except (AttributeError, IndexError, TypeError, OSError, ValueError) as exc:
        raise OptimizationRejected("E_HIA_OPT_SOLVER_IDENTITY: " + str(exc)) from exc


def _policy(value):
    """Admit an exact, detached policy; never ask caller subclasses to compare.

    Python list/str subclasses can spoof equality to [] or the schema string.
    Merely copying the outer mapping also retains its mutable list. Both are
    inappropriate for a proof receipt that asserts zero preconditions.
    """
    if value is not None and type(value) is not dict:
        raise OptimizationRejected("E_HIA_OPT_POLICY: built-in policy dictionary required")
    source = DEFAULT_POLICY if value is None else value
    try:
        # Capture a finite field snapshot once. Below, all scalar types are
        # exact built-ins, and the only permitted list is reconstructed empty.
        items = tuple(source.items())
    except RuntimeError as exc:
        raise OptimizationRejected("E_HIA_OPT_POLICY: policy changed during capture") from exc
    if (len(items) != len(DEFAULT_POLICY)
            or any(type(key) is not str for key, _ in items)):
        raise OptimizationRejected("E_HIA_OPT_POLICY: exact policy fields are required")
    result = dict(items)
    if (set(result) != set(DEFAULT_POLICY)
            or type(result["schema"]) is not str
            or result["schema"] != POLICY_SCHEMA):
        raise OptimizationRejected("E_HIA_OPT_POLICY: exact policy fields are required")
    if type(result["target"]) is not str or result["target"] not in TARGETS:
        raise OptimizationRejected("E_HIA_OPT_TARGET: unsupported target")
    for key, maximum in (("timeout_ms", 30000), ("max_scalar_operations", 65536),
                         ("max_obligations", 4096)):
        if type(result[key]) is not int or not 0 <= result[key] <= maximum:
            raise OptimizationRejected("E_HIA_OPT_POLICY: invalid " + key)
    if type(result["preconditions"]) is not list or len(result["preconditions"]) != 0:
        raise OptimizationRejected("E_HIA_OPT_PRECONDITION: unproved input assumptions are not admitted")
    return {"schema": POLICY_SCHEMA, "target": result["target"],
            "timeout_ms": result["timeout_ms"],
            "max_scalar_operations": result["max_scalar_operations"],
            "max_obligations": result["max_obligations"],
            "preconditions": []}


def _resource_inventory(document):
    return dict(sorted(Counter(op["op"] for fn in document["functions"] for b in fn["blocks"]
                               for op in b["ops"] if op["op"] not in PURE).items()))


def _skeleton(document):
    # Each barrier keeps its complete operands/results/attributes. Numeric
    # values of those operands are proved separately, not inferred from names.
    result = json.loads(json.dumps(document))
    for fn in result["functions"]:
        for b in fn["blocks"]:
            b["ops"] = [op for op in b["ops"] if op["op"] not in PURE]
    return result


def _segments(block):
    segment = []
    for op in block["ops"]:
        if op["op"] in PURE:
            segment.append(op)
        else:
            yield segment, op
            segment = []
    yield segment, None


def _term_names(term):
    if term["op"] == "ret":
        return term["values"]
    if term["op"] == "jump":
        return term["args"]
    if term["op"] == "branch":
        return [term["cond"], *term["then"]["args"], *term["else"]["args"]]
    return []


class _Encoder:
    def __init__(self, z3, inputs, context=None):
        self.z3 = z3
        self.env = dict(inputs)
        self.context = context if context is not None else (
            next(iter(inputs.values()))[0].ctx if inputs else z3.main_ctx())
        self.trap = z3.IntVal(0, ctx=self.context)

    def fail(self, condition, code):
        self.trap = self.z3.If(self.trap == 0, self.z3.If(condition, code, 0), self.trap)

    def integer(self, value, typ):
        return self.z3.BV2Int(value, is_signed=typ.startswith("i"))

    def operation(self, ins):
        z = self.z3
        op, attrs = ins["op"], ins["attrs"]
        args = [self.env[name] for name in ins["args"]]
        values = [pair[0] for pair in args]
        out = ins["out"][0]
        typ = out["type"]
        a = values[0] if values else None
        b = values[1] if len(values) > 1 else None
        if op == "const":
            value = (z.BoolVal(attrs["value"], ctx=self.context) if typ == "bool" else
                     z.BitVecVal(0 if typ == "unit" else attrs["value"], WIDTHS.get(typ, 8), ctx=self.context))
        elif op == "select":
            value = z.If(a, b, values[2])
        elif op == "int.cast":
            old = args[0][1]
            old_width, new_width = WIDTHS[old], WIDTHS[typ]
            if new_width < old_width:
                value = z.Extract(new_width - 1, 0, a)
            else:
                extend = z.SignExt if old.startswith("i") else z.ZeroExt
                value = extend(new_width - old_width, a)
            if attrs["mode"] == "checked":
                self.fail(self.integer(a, old) != self.integer(value, typ), 1)
        elif op in {f"int.{k}.{m}" for k in ("add", "sub", "mul") for m in ("wrap", "checked")}:
            kind = op.split(".")[1]
            arithmetic = lambda x, y: x + y if kind == "add" else x - y if kind == "sub" else x * y
            value = arithmetic(a, b)
            if op.endswith("checked"):
                extend = z.SignExt if typ.startswith("i") else z.ZeroExt
                width = WIDTHS[typ]
                self.fail(arithmetic(extend(width, a), extend(width, b)) != extend(width, value), 1)
        elif op == "int.neg.checked":
            value = -a
            extend = z.SignExt if typ.startswith("i") else z.ZeroExt
            self.fail(-extend(WIDTHS[typ], a) != extend(WIDTHS[typ], value), 1)
        elif op in {"int.div.checked", "int.rem.checked"}:
            self.fail(b == 0, 2)
            if typ.startswith("i"):
                self.fail(z.And(a == -(1 << (WIDTHS[typ] - 1)), b == -1), 1)
                value = a / b if op == "int.div.checked" else z.SRem(a, b)
            else:
                value = z.UDiv(a, b) if op == "int.div.checked" else z.URem(a, b)
        elif op in {"int.shl.checked", "int.shr.checked"}:
            self.fail(z.UGE(b, WIDTHS[typ]), 1)
            value = a << b if op == "int.shl.checked" else (a >> b if typ.startswith("i") else z.LShR(a, b))
        elif op in {"bit.and", "bit.or", "bit.xor"}:
            value = a & b if op == "bit.and" else a | b if op == "bit.or" else a ^ b
        elif op == "bit.not":
            value = ~a
        elif op in {"bool.not", "bool.and", "bool.or"}:
            value = z.Not(a) if op == "bool.not" else z.And(a, b) if op == "bool.and" else z.Or(a, b)
        elif op.startswith("compare."):
            kind = op.split(".")[1]
            operand_type = args[0][1]
            if kind in {"eq", "ne"}:
                value = a == b if kind == "eq" else a != b
            elif operand_type.startswith("i"):
                value = {"lt": lambda: a < b, "le": lambda: a <= b,
                         "gt": lambda: a > b, "ge": lambda: a >= b}[kind]()
            else:
                value = {"lt": z.ULT, "le": z.ULE, "gt": z.UGT, "ge": z.UGE}[kind](a, b)
        else:
            raise OptimizationRejected("E_HIA_OPT_UNSUPPORTED: scalar instruction " + op)
        self.env[out["name"]] = (value, typ)


def _fresh(z3, name, typ, context=None):
    return (z3.Bool(name, ctx=context) if typ == "bool" else z3.BitVecVal(0, 8, ctx=context) if typ == "unit"
            else z3.BitVec(name, WIDTHS[typ], ctx=context), typ)


def verify_optimization(base, candidate, policy=None):
    """Return verified/rejected/unknown/timeout; only verified may be built.

    All modeled inputs are quantified by an UNSAT counterexample query. CFG,
    resource transitions, calls and all exits retain their order. VM ticks and
    solver/CPU costs are not language observables and are reported separately.
    No profile supplied by a producer can turn UNKNOWN into VERIFIED.
    """
    started = time.monotonic_ns()
    policy = _policy(policy)
    report = {"schema": SCHEMA, "status": "unknown", "target": policy["target"],
              "policy": policy, "policy_sha256": _digest(policy), "checker_sha256": checker_identity(),
              "preconditions": [], "obligations": [], "model_obligations": [], "resource_delta": {},
              "profile": None, "core_profile_selection": None,
              "domain": "Structural Core equivalence; no qualified input profile has been established",
              "structural_preconditions": ["both inputs pass canonical core admission",
                  "identical signatures, CFG edges and ordered resource/call operations",
                  "all scalar inputs in their declared finite widths; no asserted input assumptions"],
              "target_constraints": {"triple": policy["target"], "pointer_width": 64,
                  "foreign_abi": "scalar-only exports", "resources": "preserve exact modeled trace",
                  "optimization_budget": "policy deadline and obligation/operation limits"},
              "claims": {"whole_language_soundness_proved": False, "backend_refinement_proved": False,
                         "native_execution_qualified": False, "arbitrary_rewrites_supported": False,
                         "deployment_authority": False}}

    def finish(status, reason):
        report.update(status=status, reason=reason, elapsed_ns=time.monotonic_ns() - started)
        report["verification_sha256"] = _digest(report)
        return report

    try:
        original, revised = verify_program(base), verify_program(candidate)
    except (HIAProgramRejected, ValueError) as exc:
        return finish("rejected", "Core admission failed: " + str(exc))
    report.update(base_sha256=original.sha256, candidate_sha256=revised.sha256,
                  base_input_sha256=original.input_sha256, candidate_input_sha256=revised.input_sha256)
    left, right = original.as_dict(), revised.as_dict()
    try:
        profiles = [_optimization_core_profile(p) for p in (original, revised)]
    except OptimizationRejected as exc:
        return finish("unknown", str(exc))
    report["core_profile_selection"] = {"base": profiles[0], "candidate": profiles[1]}
    if (profiles[0]["profile"] != profiles[1]["profile"]
            or profiles[0]["core_schema"] != profiles[1]["core_schema"]):
        return finish("unknown", "cross-schema or cross-profile optimization is not qualified")
    report["profile"] = profiles[0]["profile"]
    report["domain"] = next(row["scope"] for row in optimization_profiles()
                            if row["profile"] == report["profile"])
    if _skeleton(left) != _skeleton(right):
        return finish("unknown", "CFG, interface, ordered effects or resource operations differ")
    if report["profile"] == RESOURCE_V89_PROFILE:
        if profiles[0]["resource_model"] != profiles[1]["resource_model"]:
            return finish("unknown", "resource or returned-loan model differs")
        report["resource_model"] = profiles[0]["resource_model"]
    report["resource_delta"] = {"ordered_resource_operations_preserved": True,
                                "before": _resource_inventory(left), "after": _resource_inventory(right),
                                "allocation_failure_sequence_preserved_under_core_model": False,
                                "vm_tick_count_preserved": False, "native_cost_change_measured": False}
    count = sum(op["op"] in PURE for d in (left, right) for fn in d["functions"]
                for b in fn["blocks"] for op in b["ops"])
    if count > policy["max_scalar_operations"]:
        return finish("unknown", "scalar verification operation budget exceeded")
    if policy["timeout_ms"] == 0:
        return finish("timeout", "verification deadline exhausted before solving")
    try:
        import z3
    except ImportError:
        return finish("unknown", "optional pinned z3-solver is unavailable")
    if z3.get_version_string() != PINNED_Z3_VERSION:
        return finish("unknown", "SMT solver version differs from the qualified profile")
    try:
        report["solver"] = _solver_identity(z3)
    except OptimizationRejected as exc:
        return finish("unknown", str(exc))
    # Z3's default context cannot be concurrently manipulated. Every request
    # owns all its ASTs and solver in a separate context, including constants
    # and empty disjunctions. No process-global solver lock is assumed.
    context = z3.Context()
    deadline = started + policy["timeout_ms"] * 1_000_000
    # New word relations are replayed under the same per-request solver,
    # deadline and obligation limit as the scalar segments.
    word_operations = report.get("resource_model", {}).get("word_operations", [])
    for name, mismatch in word_model_obligations(z3, context, word_operations):
        if len(report["model_obligations"]) >= policy["max_obligations"]:
            return finish("unknown", "proof-obligation budget exceeded")
        remaining = (deadline - time.monotonic_ns()) // 1_000_000
        if remaining <= 0:
            return finish("timeout", "verification deadline exhausted in word model")
        solver = z3.Solver(ctx=context)
        solver.add(mismatch)
        smt = solver.to_smt2()
        solver.set(timeout=int(remaining))
        outcome = solver.check()
        obligation = {"model": name, "result": str(outcome),
                      "smt2_sha256": sha256(smt.encode()).hexdigest(), "smt2": smt}
        report["model_obligations"].append(obligation)
        if time.monotonic_ns() >= deadline:
            return finish("timeout", "verification deadline exhausted while solving word model")
        if outcome != z3.unsat:
            if outcome == z3.sat:
                obligation["counterexample"] = {str(k): str(solver.model()[k])
                                                for k in solver.model().decls()}
            else:
                obligation["reason_unknown"] = solver.reason_unknown()
            return finish("timeout" if outcome == z3.unknown and "timeout" in solver.reason_unknown()
                          else "unknown", "word-memory model relation not established")
    function_pairs = list(zip(left["functions"], right["functions"]))
    if report["profile"] == SCALAR_CFG_PROFILE:
        by_name = {lf["name"]: (lf, rf) for lf, rf in function_pairs}
        function_pairs = [by_name[name] for name in profiles[0]["callee_order"]]
    for fi, (lf, rf) in enumerate(function_pairs):
        for bi, (lb, rb) in enumerate(zip(lf["blocks"], rf["blocks"])):
            # Separate namespaces prevent an adversarial parameter such as
            # 's0_value' from aliasing a later effect output named 'value'.
            inputs = {p["name"]: _fresh(z3, f"f{fi}.b{bi}.input:{p['name']}", p["type"], context)
                      for p in lb["params"] if p["type"] in SCALARS}
            le, re = _Encoder(z3, inputs, context), _Encoder(z3, inputs, context)
            for si, ((ls, barrier), (rs, _)) in enumerate(zip(_segments(lb), _segments(rb))):
                if len(report["obligations"]) + len(report["model_obligations"]) >= policy["max_obligations"]:
                    return finish("unknown", "proof-obligation budget exceeded")
                remaining = (deadline - time.monotonic_ns()) // 1_000_000
                if remaining <= 0:
                    return finish("timeout", "total verification deadline exhausted")
                try:
                    for op in ls:
                        le.operation(op)
                    for op in rs:
                        re.operation(op)
                    observed = barrier["args"] if barrier is not None else _term_names(lb["term"])
                    differences = []
                    for name in observed:
                        if name not in le.env and name not in re.env:
                            continue  # exact resource operands already agree in the skeleton
                        if name not in le.env or name not in re.env or le.env[name][1] != re.env[name][1]:
                            return finish("unknown", "scalar effect operand correspondence is unavailable")
                        differences.append(le.env[name][0] != re.env[name][0])
                    different_values = z3.Or(*differences) if differences else z3.BoolVal(False, ctx=context)
                    mismatch = z3.Or(le.trap != re.trap,
                                     z3.And(le.trap == 0, re.trap == 0, different_values))
                except (KeyError, OptimizationRejected, z3.Z3Exception) as exc:
                    return finish("unknown", "unsupported symbolic correspondence: " + str(exc))
                solver = z3.Solver(ctx=context)
                solver.add(mismatch)
                smt = solver.to_smt2()
                if len(smt.encode()) > 2 * 1024 * 1024:
                    return finish("unknown", "symbolic query byte budget exceeded")
                remaining = (deadline - time.monotonic_ns()) // 1_000_000
                if remaining <= 0:
                    return finish("timeout", "verification deadline exhausted while encoding")
                solver.set(timeout=int(remaining))
                outcome = solver.check()
                obligation = {"function": lf["name"], "block": lb["id"], "segment": si,
                              "observed": observed, "result": str(outcome),
                              "smt2_sha256": sha256(smt.encode()).hexdigest(), "smt2": smt}
                report["obligations"].append(obligation)
                if time.monotonic_ns() >= deadline:
                    return finish("timeout", "total verification deadline exhausted during solving")
                if outcome == z3.sat:
                    obligation["counterexample"] = {str(k): str(solver.model()[k]) for k in solver.model().decls()}
                    return finish("rejected", "a scalar/effect/trap counterexample exists")
                if outcome != z3.unsat:
                    obligation["reason_unknown"] = solver.reason_unknown()
                    return finish("timeout" if "timeout" in solver.reason_unknown() else "unknown",
                                  "solver did not establish equivalence")
                # The barrier itself is identical, receives equal values, and
                # starts from the same memory/resource state. Its successful
                # outputs may be arbitrary but are shared by both executions.
                # If it traps, both executions stop at this same barrier.
                le.trap = re.trap = z3.IntVal(0, ctx=context)
                if barrier is not None:
                    for output in barrier["out"]:
                        if output["type"] in SCALARS:
                            shared = _fresh(z3, f"f{fi}.b{bi}.effect:{si}:{output['name']}", output["type"], context)
                            le.env[output["name"]] = re.env[output["name"]] = shared
    if checker_identity() != report["checker_sha256"]:
        return finish("unknown", "checker source changed during verification")
    try:
        if _solver_identity(z3) != report["solver"]:
            return finish("unknown", "SMT implementation changed during verification")
    except OptimizationRejected as exc:
        return finish("unknown", str(exc))
    if time.monotonic_ns() >= deadline:
        return finish("timeout", "verification deadline exhausted before final admission")
    report["claims"].update(core_scalar_effect_equivalence_checked=True,
                            all_scalar_inputs_in_declared_widths=True,
                            cfg_and_resource_protocol_preserved=True)
    if report["profile"] == SCALAR_CFG_PROFILE:
        report["claims"].update(scalar_only_cfg_composition_checked=True,
                                acyclic_scalar_call_composition_checked=True,
                                returned_loan_optimization_proved=False,
                                word_memory_optimization_proved=False,
                                termination_proved=False)
    elif report["profile"] == RESOURCE_V89_PROFILE:
        report["claims"].update(returned_loan_contracts_preserved=True,
                                closed_barrier_models_checked=True,
                                word_memory_model_relations_checked=bool(report["model_obligations"]),
                                resource_operation_rewrites_proved=False,
                                termination_proved=False)
    report["resource_delta"].update(allocation_failure_sequence_preserved_under_core_model=True,
                                    resource_trace_equivalence_checked=True,
                                    peak_live_bytes_change_under_core_model=0)
    return finish("verified", "all compositional scalar/effect/trap obligations are UNSAT")


def require_verified(base, candidate, policy=None):
    result = verify_optimization(base, candidate, policy)
    if result["status"] != "verified":
        raise OptimizationRejected("E_HIA_OPT_NOT_VERIFIED: " + result["status"] + ": " + result["reason"])
    return result


def fold_constants(program):
    """An untrusted proposal generator; publication still requires verification.

    Only nontrapping, known-value scalar expressions are replaced. Resource
    operations remain barriers. The independent SMT encoder is not reused.
    """
    from .hia_program_runtime import _Machine, HIAProgramTrap
    checked = verify_program(program)
    data = checked.as_dict()
    replacements = 0
    for fn in data["functions"]:
        for block in fn["blocks"]:
            constants = {}
            evaluator = _Machine(checked, 1000000, 0, None, 64)
            for index, op in enumerate(block["ops"]):
                if op["op"] == "const":
                    constants[op["out"][0]["name"]] = op["attrs"]["value"]
                elif op["op"] in PURE and all(name in constants for name in op["args"]):
                    try:
                        evaluator.operation(op, constants, 0)
                    except HIAProgramTrap:
                        continue
                    value = constants[op["out"][0]["name"]]
                    constants[op["out"][0]["name"]] = value
                    block["ops"][index] = {"op": "const", "args": [], "out": op["out"], "attrs": {"value": value}}
                    replacements += 1
    return verify_program(data), {"rule": "constant-evaluation-proposal.v1", "replacements": replacements,
                                  "equivalence_authority": False}


def build_optimized_native(base, candidate, output, *, policy=None, clang="clang", kind="shared"):
    """Recheck equivalence, then compile and bind the exact final artifact.

    Neither a caller's receipt nor a claimed checksum is accepted as proof.
    Native compiler/loader correctness remains an explicit external assumption.
    """
    from .hia_program_llvm import build_program_native, _read_artifact
    from .artifact_publication import publish_verified, verify_published, withdraw_own_link
    # Freeze both caller-owned inputs before the proof. A concurrent mutation
    # of a producer dict cannot substitute another candidate after verification.
    original, program = verify_program(base), verify_program(candidate)
    verified = require_verified(original, program, policy)
    destination = Path(output).absolute()
    if destination.exists() or destination.is_symlink() or not destination.parent.is_dir():
        raise OptimizationRejected("E_HIA_OPT_OUTPUT: new path in an existing directory required")
    import z3

    def recheck():
        if (checker_identity() != verified["checker_sha256"]
                or _solver_identity(z3) != verified["solver"]):
            raise OptimizationRejected("E_HIA_OPT_STALE: checker or SMT implementation changed during build")

    with tempfile.TemporaryDirectory(prefix=".hia-optimized-", dir=destination.parent) as temporary:
        stage = Path(temporary) / ("verified.so" if kind == "shared" else "verified.o")
        native = build_program_native(program, stage, clang=clang, kind=kind, target=verified["target"])
        expected_profile = expected_new_native_profile(program.as_dict()["schema"], verified["target"])
        if (native["core_sha256"] != verified["candidate_sha256"]
                or native["target"] != verified["target"] or native["kind"] != kind
                or expected_profile is not None and native["profile"] != expected_profile):
            raise OptimizationRejected("E_HIA_OPT_BACKEND: native Core/target/profile relation differs")
        data = _read_artifact(stage)
        if sha256(data).hexdigest() != native["artifact_sha256"]:
            raise OptimizationRejected("E_HIA_OPT_ARTIFACT: staged native bytes changed")
        recheck()
        publish_verified(stage, destination, data)
        try:
            recheck()
            verify_published(stage, destination, data)
        except Exception:
            withdraw_own_link(stage, destination)
            raise
    native["output"] = str(destination)
    return {"schema": "hepta.hia.optimized-native.v1", "status": "verified_core_native_bound",
            "verification": verified, "native": native,
            "binding_sha256": _digest({"base": verified["base_sha256"], "candidate": program.sha256,
                                        "verification": verified["verification_sha256"],
                                        "artifact": native["artifact_sha256"],
                                        "compiler": native["toolchain"]["sha256"], "target": native["target"]}),
            "claims": {"unverified_candidate_published": False, "final_artifact_bound": True,
                       "performance_qualified": False, "backend_refinement_proved": False}}



def build_optimized_direct(base, candidate, output, *, policy=None, kind="object",
                           linker="ld", machine_validation="none", timeout_seconds=60):
    """Prove Core equivalence and publish exact direct x86-64 bytes.

    The legacy LLVM builder above keeps its existing API. This explicit route
    has no compiler/assembler fallback: HIA emits an ELF object and, for shared
    output, the selected linker only links that object. Core equivalence alone
    does not prove machine refinement. machine_validation='safe-core'
    additionally requires the existing independent unsigned, acyclic,
    single-function final-ELF model before publication. Unsupported machine
    profiles and incomplete proofs fail, rather than dropping that requirement.
    Neither route loads or executes the resulting artifact.
    """
    import math
    started = time.monotonic()
    if (type(timeout_seconds) not in (int, float)
            or not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 300):
        raise OptimizationRejected("E_HIA_OPT_DIRECT_BUDGET: total build deadline must be in (0,300] seconds")
    deadline = started + timeout_seconds
    if type(kind) is not str or kind not in {"object", "shared"}:
        raise OptimizationRejected("E_HIA_OPT_DIRECT_KIND: object or shared output required")
    if (type(machine_validation) is not str
            or machine_validation not in {"none", "safe-core"}):
        raise OptimizationRejected("E_HIA_OPT_DIRECT_PROOF: explicit none or safe-core validation required")
    if machine_validation == "safe-core" and kind != "shared":
        raise OptimizationRejected("E_HIA_OPT_DIRECT_PROOF: Safe Core requires a final shared ELF")
    selected_policy = _policy(policy)
    from .hia_program_native import (
        TARGET, compile_program_machine, emit_program_machine, _implementation_hash,
    )
    if selected_policy["target"] != TARGET:
        raise OptimizationRejected("E_HIA_OPT_DIRECT_TARGET: direct optimized build requires " + TARGET)
    from .hia_program_llvm import _read_artifact
    from .artifact_publication import publish_verified, verify_published, withdraw_own_link
    from .native_tool_identity import digest_executable

    def remaining():
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise OptimizationRejected("E_HIA_OPT_DIRECT_BUDGET: total build deadline exhausted")
        return seconds

    original, program = verify_program(base), verify_program(candidate)
    verified = require_verified(original, program, selected_policy)
    remaining()
    destination = Path(output).absolute()
    if destination.exists() or destination.is_symlink() or not destination.parent.is_dir():
        raise OptimizationRejected("E_HIA_OPT_OUTPUT: new path in an existing directory required")
    image = emit_program_machine(program, target=TARGET)
    if (image.core_sha256 != verified["candidate_sha256"]
            or image.input_sha256 != verified["candidate_input_sha256"]):
        raise OptimizationRejected("E_HIA_OPT_DIRECT_BINDING: emitter input differs from proved candidate")
    import z3

    def recheck(native):
        remaining()
        if (checker_identity() != verified["checker_sha256"]
                or _solver_identity(z3) != verified["solver"]
                or _implementation_hash() != image.implementation_sha256):
            raise OptimizationRejected("E_HIA_OPT_DIRECT_STALE: checker, solver or direct backend changed during build")
        tool = native["toolchain"]
        if tool is not None and digest_executable(Path(tool["path"])) != tool["sha256"]:
            raise OptimizationRejected("E_HIA_OPT_DIRECT_STALE: linker changed during build")
        if machine_proof is not None:
            from .hia_safe_core import (
                _checker_source_identity as machine_checker_identity,
                _solver_identity as machine_solver_identity,
            )
            if (machine_checker_identity() != machine_proof["source_identity"]
                    or machine_solver_identity(z3) != machine_proof["solver"]):
                raise OptimizationRejected("E_HIA_OPT_DIRECT_STALE: final-image checker changed during publication")
        remaining()

    machine_proof = None
    with tempfile.TemporaryDirectory(prefix=".hia-optimized-direct-", dir=destination.parent) as temporary:
        stage = Path(temporary) / ("verified.so" if kind == "shared" else "verified.o")
        native = compile_program_machine(image, program=program, output=stage, kind=kind,
                                         linker=linker, timeout_seconds=remaining())
        data = _read_artifact(stage)
        if (sha256(data).hexdigest() != native["artifact_sha256"]
                or native["object_sha256"] != image.sha256
                or native["core_sha256"] != program.sha256
                or native["implementation_sha256"] != image.implementation_sha256):
            raise OptimizationRejected("E_HIA_OPT_DIRECT_BINDING: final direct artifact differs from the exact build")
        if machine_validation == "safe-core":
            from .hia_safe_core import validate_safe_core_artifact, SafeCoreRejected
            milliseconds = min(60000, int(remaining() * 1000))
            if milliseconds < 100:
                raise OptimizationRejected("E_HIA_OPT_DIRECT_BUDGET: no final-image proof budget remains")
            version = 3 if program.as_dict()["schema"] == "hepta.hia.program.v9" else 2
            try:
                machine_proof = validate_safe_core_artifact(
                    program, image.object_bytes, data, profile_version=version,
                    timeout_ms=milliseconds)
            except SafeCoreRejected as exc:
                raise OptimizationRejected("E_HIA_OPT_DIRECT_PROOF: final-image validation did not qualify: " + str(exc)) from exc
            if (machine_proof.get("ok") is not True or machine_proof.get("complete") is not True
                    or machine_proof.get("status") != "smt_validated"):
                raise OptimizationRejected("E_HIA_OPT_DIRECT_PROOF: incomplete final-image validation")
            subject = machine_proof.get("subject", {})
            if (subject.get("core_sha256") != program.sha256
                    or subject.get("input_sha256") != program.input_sha256
                    or subject.get("object_sha256") != image.sha256
                    or subject.get("final_image_sha256") != native["artifact_sha256"]
                    or machine_proof.get("validation_mode") != "independent_supplied_bytes"
                    or machine_proof.get("checker", {}).get("producer_reemission_used") is not False):
                raise OptimizationRejected("E_HIA_OPT_DIRECT_PROOF: final-image proof subject differs from this build")
        recheck(native)
        publish_verified(stage, destination, data)
        try:
            recheck(native)
            verify_published(stage, destination, data)
        except BaseException:
            withdraw_own_link(stage, destination)
            raise
    native["output"] = str(destination)
    binding = {"base_core_sha256": original.sha256, "base_input_sha256": original.input_sha256,
               "candidate_core_sha256": program.sha256, "candidate_input_sha256": program.input_sha256,
               "verification_sha256": verified["verification_sha256"], "profile": verified["profile"],
               "target": TARGET, "kind": kind, "backend_implementation_sha256": image.implementation_sha256,
               "object_sha256": image.sha256, "artifact_sha256": native["artifact_sha256"],
               "linker_sha256": None if native["toolchain"] is None else native["toolchain"]["sha256"],
               "machine_validation": machine_validation,
               "machine_validation_sha256": None if machine_proof is None else _digest(machine_proof)}
    return {"schema": "hepta.hia.optimized-direct-native.v1",
            "status": "verified_core_direct_native_bound", "backend": "native",
            "verification": verified, "native": native, "machine_validation": machine_proof,
            "binding": binding, "binding_sha256": _digest(binding),
            "elapsed_seconds": time.monotonic() - started,
            "claims": {"core_equivalence_checked": True, "unverified_candidate_published": False,
                       "final_artifact_bound": True, "direct_machine_code": True,
                       "llvm_codegen_used": False, "assembler_used": False, "fallback_used": False,
                       "independent_final_image_refinement_checked": machine_proof is not None,
                       "backend_refinement_proved": False, "whole_language_soundness_proved": False,
                       "native_execution_qualified": False, "loaded_bytes_bound": False,
                       "performance_qualified": False}}
