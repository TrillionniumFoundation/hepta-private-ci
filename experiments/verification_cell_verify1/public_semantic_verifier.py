"""Conditional value proofs for two exact public syntaxes; no source execution."""

import ast
from pathlib import Path
import re

from .model_protocol import digest, file_sha


DOMAIN_SCHEMA = "hepta.public-semantic-domain.v1"
INT_DOMAIN = dict(schema=DOMAIN_SCHEMA, argument=dict(type="exact_builtin_int"))
STRINGS_DOMAIN = dict(schema=DOMAIN_SCHEMA, argument=dict(type="exact_builtin_list", items="exact_builtin_str"))
INTEGER = r"(-?(?:0|[1-9][0-9]*))"
AFFINE_SPEC = re.compile(r"Compute "+INTEGER+r" times x plus "+INTEGER+r", then clamp the result to \["+INTEGER+r", "+INTEGER+r"\], including both bounds\.")
PREFIX_SPEC = re.compile(r"For each string in items, remove one exact leading occurrence of (.+), if present; otherwise leave it unchanged\. Matching is case-sensitive and order must be preserved\.", re.DOTALL)


def _domain(domain):
    if type(domain) is not dict or set(domain) != {"schema", "argument"} or type(domain["argument"]) is not dict:
        return None
    if any(type(value) is not str for value in domain["argument"].values()) or type(domain["schema"]) is not str:
        return None
    return "affine" if domain == INT_DOMAIN else "prefix" if domain == STRINGS_DOMAIN else None


def _integer(node):
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        if isinstance(node.operand, ast.Constant) and type(node.operand.value) is int:
            return node.operand.value * (-1 if isinstance(node.op, ast.USub) else 1)
    return None


def _name(node, name):
    return isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Load)


def _call(node, name):
    return isinstance(node, ast.Call) and _name(node.func, name) and len(node.args) == 2 and not node.keywords


def _function(source):
    tree = ast.parse(source, type_comments=True)
    if len(tree.body) != 1 or tree.type_ignores or sum(1 for _ in ast.walk(tree)) > 256:
        return None
    fn = tree.body[0]
    if (not isinstance(fn, ast.FunctionDef) or fn.name != "solve" or fn.decorator_list
            or fn.returns is not None or fn.type_comment is not None or getattr(fn, "type_params", [])
            or len(fn.body) != 1 or not isinstance(fn.body[0], ast.Return)):
        return None
    args = fn.args
    if (len(args.args) != 1 or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg
            or args.defaults or args.kw_defaults or args.args[0].annotation is not None
            or args.args[0].type_comment is not None or args.args[0].arg in {"min", "max"}):
        return None
    return args.args[0].arg, fn.body[0].value


def _affine(expression, parameter, values):
    a, b, lo, hi = values
    if lo > hi:
        return False
    for outer, inner, first, second in (("min", "max", hi, lo), ("max", "min", lo, hi)):
        if not _call(expression, outer) or _integer(expression.args[0]) != first:
            continue
        clamp = expression.args[1]
        if not _call(clamp, inner) or _integer(clamp.args[0]) != second:
            continue
        add = clamp.args[1]
        if not isinstance(add, ast.BinOp) or not isinstance(add.op, ast.Add) or _integer(add.right) != b:
            continue
        mul = add.left
        if isinstance(mul, ast.BinOp) and isinstance(mul.op, ast.Mult):
            if ((_integer(mul.left) == a and _name(mul.right, parameter))
                    or (_integer(mul.right) == a and _name(mul.left, parameter))):
                return True
    return False


def _prefix(expression, parameter, prefix):
    if not isinstance(expression, ast.ListComp) or len(expression.generators) != 1:
        return False
    generator = expression.generators[0]
    if (generator.is_async or generator.ifs or not isinstance(generator.target, ast.Name)
            or generator.target.id == parameter or not _name(generator.iter, parameter)):
        return False
    name, item = generator.target.id, expression.elt
    if not isinstance(item, ast.IfExp) or not _name(item.orelse, name):
        return False
    call, sliced = item.test, item.body
    if (not isinstance(call, ast.Call) or call.keywords or len(call.args) != 1
            or not isinstance(call.func, ast.Attribute) or call.func.attr != "startswith"
            or not _name(call.func.value, name) or not isinstance(call.args[0], ast.Constant)
            or type(call.args[0].value) is not str or call.args[0].value != prefix):
        return False
    return (isinstance(sliced, ast.Subscript) and _name(sliced.value, name)
            and isinstance(sliced.slice, ast.Slice) and _integer(sliced.slice.lower) == len(prefix)
            and sliced.slice.upper is None and sliced.slice.step is None)


def verify(public, domain):
    result = dict(schema="hepta.public-semantic-verdict.v1", status="UNKNOWN", rule=None,
                  public_sha256=None, domain_sha256=None, verifier_source_sha256=file_sha(Path(__file__)),
                  claim="normal-return value only under the stated assumptions",
                  assumptions=["standard Python builtins and builtin string methods", "exact declared builtin input types",
                               "sequential evaluation without external input-list mutation"],
                  qualified_risk=None, native_authority=False, effect_success=None, adoption_status="NO_ADOPTION")
    family = _domain(domain)
    if (family is None or type(public) is not dict or set(public) != {"schema", "context", "specification", "source"}
            or public["schema"] != "hepta.software-view.v1"
            or any(type(public[key]) is not str or not 1 <= len(public[key]) <= 4096 for key in ("context", "specification", "source"))
            or public["context"] != ("numeric" if family == "affine" else "text")):
        return dict(result, reason="unsupported_public_domain_or_view")
    result.update(public_sha256=digest(public), domain_sha256=digest(domain))
    try:
        function = _function(public["source"])
        if function is None:
            return dict(result, reason="unsupported_function_boundary")
        parameter, expression = function
        match = (AFFINE_SPEC if family == "affine" else PREFIX_SPEC).fullmatch(public["specification"])
        if match is None:
            return dict(result, reason="unsupported_specification")
        if family == "affine":
            matched = _affine(expression, parameter, tuple(int(x) for x in match.groups()))
        else:
            literal = ast.parse(match.group(1), mode="eval").body
            matched = isinstance(literal, ast.Constant) and type(literal.value) is str and _prefix(expression, parameter, literal.value)
    except (SyntaxError, ValueError, TypeError, RecursionError, UnicodeError):
        return dict(result, reason="unsupported_parse_or_literal")
    return dict(result, status="CONDITIONAL_VALUE_PROOF" if matched else "UNKNOWN",
                rule=family+"_ast_v1" if matched else None,
                reason="exact_whitelisted_value_derivation" if matched else "unmatched_syntax_is_not_an_error_label")
