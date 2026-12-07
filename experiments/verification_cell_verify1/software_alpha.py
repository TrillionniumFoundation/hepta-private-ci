"""Scope-correct alpha normalization for a deliberately restricted pure language.

The contract observes positional calls on JSON values, returned JSON values and
exception classes. It excludes resource limits, tracebacks, names, keyword-call
interfaces and object identities. It is not a sandbox or a correctness oracle.
Literal values, specification text and operation order are preserved.
"""

import ast
import copy
import hashlib
import json
import math

from .model_protocol import file_sha


PREFIX = "_hepta_alpha_"
BUILTINS = {"min", "max", "sum", "len", "range", "set", "sorted", "abs", "list"}
METHODS = {"append", "strip", "lower", "split", "lstrip", "replace", "startswith", "endswith"}
COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
NODES = {
    ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.Assign,
    ast.For, ast.If, ast.Expr, ast.Name, ast.Load, ast.Store, ast.Constant,
    ast.Call, ast.Attribute, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare,
    ast.IfExp, ast.Subscript, ast.Slice, ast.List, ast.Tuple, ast.Dict,
    ast.ListComp, ast.DictComp, ast.GeneratorExp, ast.comprehension,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.USub, ast.UAdd,
    ast.Not, ast.And, ast.Or, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
    ast.In, ast.NotIn,
}


def checked_tree(source):
    if type(source) is not str or not 1 <= len(source) <= 4096:
        raise ValueError("bounded public source required")
    tree = ast.parse(source)
    if len(tree.body) != 1 or type(tree.body[0]) is not ast.FunctionDef:
        raise ValueError("one standalone solve function required")
    function = tree.body[0]
    args = function.args
    if (function.name != "solve" or function.decorator_list or function.returns
            or getattr(function, "type_params", []) or function.type_comment
            or args.vararg or args.kwarg or args.kwonlyargs or args.defaults
            or args.kw_defaults or not 1 <= len(args.posonlyargs+args.args) <= 4):
        raise ValueError("plain positional solve interface required")
    nodes = list(ast.walk(tree))
    set_calls = [node for node in nodes if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name) and node.func.id == "set"]
    if set_calls:
        parameters = {arg.arg for arg in args.posonlyargs+args.args}
        if (len(function.body) != 1 or not isinstance(function.body[0], ast.Return)
                or any(isinstance(node, COMPREHENSIONS) or isinstance(node, ast.Attribute)
                       and node.attr == "append" for node in nodes)
                or any(len(call.args) != 1 or not isinstance(call.args[0], ast.Name)
                       or call.args[0].id not in parameters for call in set_calls)):
            raise ValueError("set ordering proof requires an unmodified original positional JSON input")
    parents = {id(child): node for node in nodes for child in ast.iter_child_nodes(node)}
    for node in nodes:
        if type(node) not in NODES or (isinstance(node, ast.FunctionDef) and node is not function):
            raise ValueError("construct outside the lexical alpha contract")
        if isinstance(node, ast.arg) and (node.annotation or node.type_comment):
            raise ValueError("annotations outside the lexical alpha contract")
        if isinstance(node, (ast.arg, ast.Name)):
            name = node.arg if isinstance(node, ast.arg) else node.id
            if name.startswith(PREFIX):
                raise ValueError("reserved alpha name collision")
        if isinstance(node, ast.Constant) and (type(node.value) not in (str, int, float, bool, type(None))
                or type(node.value) is float and not math.isfinite(node.value)):
            raise ValueError("finite primitive literals required")
        if isinstance(node, ast.Assign) and (len(node.targets) != 1 or type(node.targets[0]) is not ast.Name):
            raise ValueError("single local assignment target required")
        if isinstance(node, (ast.For, ast.comprehension)) and type(node.target) is not ast.Name:
            raise ValueError("single local loop target required")
        if isinstance(node, COMPREHENSIONS) and (len(node.generators) != 1 or node.generators[0].is_async):
            raise ValueError("one synchronous comprehension generator required")
        if isinstance(node, ast.Dict) and any(key is None for key in node.keys):
            raise ValueError("dictionary expansion outside the lexical contract")
        if isinstance(node, ast.Call) and (node.keywords or not (
                isinstance(node.func, ast.Name) and node.func.id in BUILTINS
                or isinstance(node.func, ast.Attribute) and node.func.attr in METHODS)):
            raise ValueError("registered positional builtin or primitive method call required")
        set_value = isinstance(node, (ast.Set, ast.SetComp)) or (
            isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "set")
        if set_value:
            parent = parents[id(node)]
            if (not isinstance(parent, ast.Call) or not isinstance(parent.func, ast.Name)
                    or parent.func.id != "sorted" or len(parent.args) != 1 or parent.args[0] is not node):
                raise ValueError("set values must be immediately sorted before any observation")
        if isinstance(node, ast.Attribute):
            parent = parents[id(node)]
            if not isinstance(parent, ast.Call) or parent.func is not node or node.attr not in METHODS:
                raise ValueError("method objects and reflective attributes cannot escape")
        if isinstance(node, ast.GeneratorExp):
            parent = parents[id(node)]
            if (not isinstance(parent, ast.Call) or not isinstance(parent.func, ast.Name)
                    or parent.func.id not in {"min", "max", "sum", "set", "sorted", "list"}
                    or len(parent.args) != 1 or parent.args[0] is not node):
                raise ValueError("generator must be immediately consumed by a registered builtin")
        if isinstance(node, ast.Name) and node.id in BUILTINS:
            parent = parents[id(node)]
            if not isinstance(node.ctx, ast.Load) or not isinstance(parent, ast.Call) or parent.func is not node:
                raise ValueError("builtin bindings cannot be replaced or observed as values")
    compile(tree, "alpha-contract.py", "exec")
    return tree


class LocalBindings(ast.NodeVisitor):
    def __init__(self, arguments):
        self.names = list(arguments)

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Store) and node.id not in self.names:
            self.names.append(node.id)

    def visit_ListComp(self, node):
        # The leftmost iterable is in the outer scope; this restricted grammar
        # has no assignment expressions, so it introduces no outer binding.
        return None

    visit_SetComp = visit_ListComp
    visit_DictComp = visit_ListComp
    visit_GeneratorExp = visit_ListComp


class AlphaRewrite(ast.NodeTransformer):
    def __init__(self, names):
        self.scopes, self.stack = [], []
        self.enter(names, "function")

    def enter(self, names, kind):
        if len(names) != len(set(names)) or any(name in BUILTINS for name in names):
            raise ValueError("distinct local binders must not shadow registered builtins")
        scope = len(self.scopes)
        mapping = {name: f"{PREFIX}{scope}_{index}" for index, name in enumerate(names)}
        self.scopes.append(dict(scope=scope, kind=kind, parent=self.stack[-1][0] if self.stack else None,
                                bindings=[dict(original=name, canonical=alias) for name, alias in mapping.items()]))
        self.stack.append((scope, mapping))

    def lookup(self, name):
        for _, mapping in reversed(self.stack):
            if name in mapping:
                return mapping[name]
        if name in BUILTINS:
            return name
        raise ValueError("unregistered free name outside the pure input contract")

    def visit_Name(self, node):
        node.id = self.lookup(node.id)
        return node

    def visit_arg(self, node):
        node.arg = self.lookup(node.arg)
        return node

    def visit_ListComp(self, node):
        generator = node.generators[0]
        # Crucially visit iterable BEFORE adding the comprehension binder.
        generator.iter = self.visit(generator.iter)
        self.enter([generator.target.id], "comprehension")
        generator.target = self.visit(generator.target)
        generator.ifs = [self.visit(condition) for condition in generator.ifs]
        if isinstance(node, ast.DictComp):
            node.key, node.value = self.visit(node.key), self.visit(node.value)
        else:
            node.elt = self.visit(node.elt)
        self.stack.pop()
        return node

    visit_SetComp = visit_ListComp
    visit_DictComp = visit_ListComp
    visit_GeneratorExp = visit_ListComp


def alpha_source(source):
    tree = checked_tree(source)
    function = tree.body[0]
    bindings = LocalBindings([arg.arg for arg in function.args.posonlyargs+function.args.args])
    for statement in function.body:
        bindings.visit(statement)
    rewrite = AlphaRewrite(bindings.names)
    canonical_tree = ast.fix_missing_locations(rewrite.visit(copy.deepcopy(tree)))
    compile(canonical_tree, "alpha-contract.py", "exec")
    canonical_source = ast.unparse(canonical_tree)+"\n"
    return dict(schema="hepta.restricted-alpha-source.v1", original_source_sha256=hashlib.sha256(source.encode()).hexdigest(),
        canonical_source=canonical_source, canonical_source_sha256=hashlib.sha256(canonical_source.encode()).hexdigest(),
        scope_witness=rewrite.scopes, transform_source_sha256=file_sha(__file__),
        authority=False, target="positional JSON return values and exception classes; no timing or identity claim")


def observation_contract(outcome):
    """Classify observer evidence; syntax admission alone never certifies it.

    Timeout, process/serialization failure and malformed/nonfinite observations
    are outside the alpha-credit contract, even if both programs fail alike.
    Callers still validate actual source/test/outcome identity independently.
    """
    observations = outcome.get("observed")
    if type(outcome.get("returncode")) is not int or outcome["returncode"] != 0:
        return dict(status="OUTSIDE_OBSERVATION_CONTRACT", reason="process_or_serialization_failure")
    if (type(observations) is not list or type(outcome.get("checked_cases")) is not int
            or len(observations) != outcome["checked_cases"] or not observations):
        return dict(status="OUTSIDE_OBSERVATION_CONTRACT", reason="incomplete_observation_rows")
    for row in observations:
        if type(row) is not dict or not (set(row) == {"value"} or set(row) == {"error"}
                and type(row["error"]) is str and row["error"].isidentifier()):
            return dict(status="OUTSIDE_OBSERVATION_CONTRACT", reason="unsupported_observation_schema")
    try:
        json.dumps(observations, allow_nan=False, check_circular=True)
    except (ValueError, TypeError, OverflowError, RecursionError):
        return dict(status="OUTSIDE_OBSERVATION_CONTRACT", reason="nonfinite_or_nonjson_observation")
    return dict(status="OBSERVED_IN_CONTRACT", reason=None,
                checked_cases=len(observations), function_exceptions=sum("error" in row for row in observations))


def alpha_public(public):
    if type(public) is not dict or set(public) != {"schema", "context", "specification", "source"} or public["schema"] != "hepta.software-view.v1":
        raise ValueError("exact public software observation required")
    witness = alpha_source(public["source"])
    return dict(public, source=witness["canonical_source"]), witness


def verify_alpha(witness, source):
    if witness != alpha_source(source):
        raise ValueError("alpha witness differs from replayed original public source")
    return True
