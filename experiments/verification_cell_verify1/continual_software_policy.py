"""Ordinary feature memory and a strong finite-public-domain arithmetic control."""

import ast
import re

from .event_scoped_memory import _receipt
from .model_protocol import canonical, digest
from .public_semantic_verifier import INT_DOMAIN, verify
from .source_memory_domain.contracts import fields, sha256


ARMS = ("adaptive_memory", "frozen_memory", "no_history", "public_analysis")
MODEL_SCHEMA = "hepta.continual-software-ordinary-model.v1"
CEIL = re.compile(r"Return the least integer q such that q \* ([0-9]+) is greater than or equal to the exact integer input x\.")
WRAP = re.compile(r"Return the unique integer y with 0 <= y < ([0-9]+) such that y - x - ([0-9]+) is divisible by ([0-9]+), for exact integer input x\.")


def specification(contract):
    family = contract.get("family")
    fields(contract, ("family", "divisor", "offset") if family == "wrap_shift" else ("family", "divisor"))
    m = contract["divisor"]
    if type(m) is not int or not 2 <= m <= 1000 or family not in ("ceil_div", "wrap_shift"):
        raise ValueError("registered bounded public integer contract required")
    if family == "ceil_div":
        return f"Return the least integer q such that q * {m} is greater than or equal to the exact integer input x."
    b = contract["offset"]
    if type(b) is not int or not 2 <= b < m:
        raise ValueError("distinct bounded public offset required")
    return f"Return the unique integer y with 0 <= y < {m} such that y - x - {b} is divisible by {m}, for exact integer input x."


def public_contract(public):
    match = CEIL.fullmatch(public["specification"])
    if match:
        result = dict(family="ceil_div", divisor=int(match[1]))
    else:
        match = WRAP.fullmatch(public["specification"])
        if not match or match[1] != match[3]:
            raise ValueError("exact public specification required")
        result = dict(family="wrap_shift", divisor=int(match[1]), offset=int(match[2]))
    if specification(result) != public["specification"]:
        raise ValueError("noncanonical public parameter binding")
    return result


def expression(public):
    fields(public, ("schema", "context", "specification", "source"))
    if (public["schema"] != "hepta.software-view.v1" or public["context"] != "bounded public integer tool"
            or any(type(v) is not str or not 1 <= len(v) <= 4096 for v in public.values())):
        raise ValueError("bounded public integer view required")
    tree = ast.parse(public["source"], type_comments=True)
    if len(tree.body) != 1 or tree.type_ignores or sum(1 for _ in ast.walk(tree)) > 128:
        raise ValueError("single bounded arithmetic function required")
    fn = tree.body[0]
    if (type(fn) is not ast.FunctionDef or fn.name != "solve" or fn.decorator_list or fn.returns
            or fn.type_comment or getattr(fn, "type_params", []) or len(fn.body) != 1 or type(fn.body[0]) is not ast.Return):
        raise ValueError("one unannotated return required")
    args = fn.args
    if (len(args.args) != 1 or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg
            or args.defaults or args.kw_defaults or args.args[0].annotation or args.args[0].type_comment):
        raise ValueError("one plain bound input required")
    name, node = args.args[0].arg, fn.body[0].value
    allowed = {ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod,
               ast.UnaryOp, ast.USub, ast.UAdd, ast.Name, ast.Load, ast.Constant}
    for child in ast.walk(node):
        if (type(child) not in allowed or type(child) is ast.Name and child.id != name
                or type(child) is ast.Constant and (type(child.value) is not int or abs(child.value) > 10000)):
            raise ValueError("unsupported arithmetic syntax or literal")
    return name, node


def feature(public):
    contract = public_contract(public)
    _, root = expression(public)
    def project(node):
        if type(node) is ast.Name:
            return ["input"]
        if type(node) is ast.Constant:
            binding = next((key for key in ("divisor", "offset") if contract.get(key) == node.value), None)
            return ["parameter", binding] if binding else ["integer", node.value]
        if type(node) is ast.UnaryOp:
            return [type(node.op).__name__, project(node.operand)]
        return [type(node.op).__name__, project(node.left), project(node.right)]
    return digest(dict(family=contract["family"], arithmetic_shape=project(root)))


def validate_public(task):
    fields(task, ("schema", "contract", "population", "candidates"))
    if task["schema"] != "hepta.continual-software-public-task.v1":
        raise ValueError("public-only task required")
    expected = specification(task["contract"])
    population, candidates = task["population"], task["candidates"]
    if (type(population) is not list or len(population) != 8
            or any(type(v) is not int or abs(v) > 10000 for v in population) or len(set(population)) != 8
            or type(candidates) is not list or len(candidates) != 2):
        raise ValueError("eight distinct exact integers and two candidates required")
    ids = []
    for candidate in candidates:
        fields(candidate, ("candidate_id", "view"))
        if candidate["candidate_id"] != digest(candidate["view"]) or candidate["view"]["specification"] != expected:
            raise ValueError("public source identity or specification mismatch")
        expression(candidate["view"])
        ids.append(candidate["candidate_id"])
    if len(set(ids)) != 2:
        raise ValueError("two distinct public sources required")
    return task


def new_model(arm):
    if arm not in ARMS:
        raise ValueError("registered ordinary control required")
    return dict(schema=MODEL_SCHEMA, arm=arm, seen_tasks=[], trained_operations=[])


def validate_model(model):
    fields(model, ("schema", "arm", "seen_tasks", "trained_operations"))
    if model["schema"] != MODEL_SCHEMA or model["arm"] not in ARMS:
        raise ValueError("registered ordinary model state required")
    for field, limit in (("seen_tasks", 16), ("trained_operations", 32)):
        items = model[field]
        if type(items) is not list or len(items) > limit or len(set(items)) != len(items):
            raise ValueError("distinct bounded model lineage required")
        for item in items:
            sha256(item)
    if model["arm"] in ("no_history", "public_analysis") and model["trained_operations"]:
        raise ValueError("stateless control cannot import learned parameters")


def advance(model, task, full_receipts):
    validate_model(model)
    validate_public(task)
    if digest(task) in model["seen_tasks"] or len(model["seen_tasks"]) == 16 or len(full_receipts) != 2:
        raise ValueError("one new actual task update required")
    wanted = {digest(c["view"]) for c in task["candidates"]}
    eligible, observed = [], set()
    for receipt in full_receipts:
        row, outcome = _receipt(receipt, digest(receipt))
        protocol = row["event"]["test_protocol"]
        if (digest(row["public"]) not in wanted or digest(row["public"]) in observed
                or protocol["planned_check_count"] != 8 or protocol["marginal"]["population_size"] != 8
                or protocol["joint_sampling"]["law"] != "uniform_without_replacement"):
            raise ValueError("complete-domain event source differs from current task")
        observed.add(digest(row["public"]))
        if len(row["checks"]) == 8 and outcome != "unknown":
            eligible.append(row["operation_id"])
    trained = model["trained_operations"]
    if model["arm"] == "adaptive_memory" or model["arm"] == "frozen_memory" and len(model["seen_tasks"]) < 4:
        trained = trained+eligible
    result = dict(model, seen_tasks=model["seen_tasks"]+[digest(task)], trained_operations=trained)
    validate_model(result)
    return result


def support(model, journal):
    validate_model(model)
    if not model["trained_operations"]:
        return dict(counts={}, original_event_identities=[])
    variants, withdrawn = {}, set()
    for entry in journal:
        if entry["kind"] == "retract":
            withdrawn.add(entry["operation_id"])
        else:
            row, state = _receipt(entry["receipt"], entry["receipt_sha256"])
            variants.setdefault(row["operation_id"], {})[entry["receipt_sha256"]] = (row, state)
    counts, identities = {}, []
    for operation in model["trained_operations"]:
        if operation not in variants:
            raise ValueError("trained operation missing from original event journal")
        values = variants[operation]
        if len(values) != 1 or operation in withdrawn:
            continue
        row, state = next(iter(values.values()))
        protocol = row["event"]["test_protocol"]
        if (protocol["planned_check_count"] != 8 or protocol["joint_sampling"]["law"] != "uniform_without_replacement"
                or protocol["marginal"]["population_size"] != 8):
            raise ValueError("learned support must retain its complete full-event identity")
        if state == "unknown" or len(row["checks"]) != 8:
            continue
        key = feature(row["public"])
        cell = counts.setdefault(key, dict(count=0, errors=0))
        cell["count"] += 1
        cell["errors"] += int(state == "failure")
        identities.append(dict(operation_id=operation, event_sha256=digest(row["event"]), receipt_sha256=digest(row)))
    return dict(counts=counts, original_event_identities=identities)


def _interpret(node, x, operations):
    operations[0] += 1
    if operations[0] > 20000:
        raise ValueError("public analysis operation budget exceeded")
    if type(node) is ast.Name:
        return x
    if type(node) is ast.Constant:
        return node.value
    if type(node) is ast.UnaryOp:
        value = _interpret(node.operand, x, operations)
        return -value if type(node.op) is ast.USub else value
    a, b = _interpret(node.left, x, operations), _interpret(node.right, x, operations)
    if type(node.op) is ast.Add:
        result = a+b
    elif type(node.op) is ast.Sub:
        result = a-b
    elif type(node.op) is ast.Mult:
        result = a*b
    elif type(node.op) is ast.FloorDiv:
        result = a//b
    else:
        result = a % b
    if abs(result) > 10**12:
        raise ValueError("bounded public arithmetic required")
    return result


def choose(model, task, probes, journal):
    validate_model(model)
    validate_public(task)
    if set(probes) != {c["candidate_id"] for c in task["candidates"]}:
        raise ValueError("same original probe information required")
    memory = support(model, journal)
    rows, operations, evaluations = [], [0], 0
    for candidate in task["candidates"]:
        public, key = candidate["view"], feature(candidate["view"])
        checks = probes[candidate["candidate_id"]]
        if type(checks) is not list or len(checks) > 2:
            raise ValueError("bounded admitted probe checks required")
        for check in checks:
            if check.get("kind") == "returned":
                fields(check, ("kind", "input_sha256", "actual", "expected"))
                for value in (check["actual"], check["expected"]):
                    fields(value, ("type", "value"))
                    if value["type"] != "int" or type(value["value"]) is not int:
                        raise ValueError("exact integer probe observations required")
            elif check.get("kind") == "exception":
                fields(check, ("kind", "input_sha256", "exception_type"))
                if type(check["exception_type"]) is not str or not check["exception_type"].isidentifier():
                    raise ValueError("explicit probe exception required")
            else:
                raise ValueError("unknown child uses an empty observation, not invented labels")
            sha256(check["input_sha256"])
        probe_failure = any(c["kind"] == "exception" or c["kind"] == "returned" and canonical(c["actual"]) != canonical(c["expected"]) for c in checks)
        cell = memory["counts"].get(key, dict(count=0, errors=0))
        score = (cell["errors"]+1)/(cell["count"]+2)
        analysis_failures, analysis_unknown = None, 0
        if model["arm"] == "public_analysis":
            _, node = expression(public)
            failures, contract = [], task["contract"]
            for x in task["population"]:
                evaluations += 1
                try:
                    y, m = _interpret(node, x, operations), contract["divisor"]
                    valid = ((y-1)*m < x <= y*m if contract["family"] == "ceil_div"
                             else 0 <= y < m and (y-x-contract["offset"]) % m == 0)
                    failures.append(not valid)
                except ArithmeticError:
                    failures.append(True)
                except ValueError:
                    analysis_unknown += 1
            analysis_failures = sum(failures)
            if not analysis_unknown:
                score = sum(failures)/8
        rows.append(dict(candidate_id=candidate["candidate_id"], feature_sha256=key, score=score,
            probe_failure=probe_failure, probe_unknown=len(checks) < 2, training_support=cell,
            public_analysis_failures=analysis_failures, public_analysis_unknown=analysis_unknown,
            shared_verifier_status=verify(public, INT_DOMAIN)["status"]))
    selected = min(rows, key=lambda row: (row["probe_failure"], row["score"], row["candidate_id"]))
    return dict(schema="hepta.continual-software-ordinary-choice.v1", arm=model["arm"], candidate_id=selected["candidate_id"],
        candidates=rows, parameter_sha256=digest(model["trained_operations"]), source_event_support=memory["original_event_identities"],
        static_candidate_domain_evaluations=evaluations, static_scalar_operations=operations[0],
        analysis_scope="registered pure exact-int syntax on eight public inputs; no native authority",
        calibrated_risk=False, qualified_risk=None, native_authority=False, adoption_status="NO_ADOPTION")
