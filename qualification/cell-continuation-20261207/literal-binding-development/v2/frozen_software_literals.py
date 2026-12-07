"""Public literal binding, with an exact executable reconstruction witness.

This transform sees only the public specification and source. It does not see
family names, mutation positions, tests, parameters, outputs, or error labels.
The value-free view is a task-conditional abstraction, not an information-
preserving feature vector: the exact binding table must remain with the case.
"""

import ast
import copy
import re

from .model_protocol import digest, file_sha


PREFIX = "__hepta_literal_"
STRINGS = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"")
NUMBERS = re.compile(r"(?<![\w.])[-+]?\d+(?:\.\d+)?(?!\w)(?!\.\d)")


def literal_key(value):
    if type(value) not in (int, float, str):
        return None
    return type(value).__name__, repr(value)


def public_bindings(specification):
    spans, values = [], []
    for match in STRINGS.finditer(specification):
        value = ast.literal_eval(match.group())
        if type(value) is not str:
            raise ValueError("public string literal required")
        spans.append((match.start(), match.end()))
        values.append((match.start(), match.end(), value))
    for match in NUMBERS.finditer(specification):
        if any(start <= match.start() < end for start, end in spans):
            continue
        value = ast.literal_eval(match.group())
        if type(value) not in (int, float):
            raise ValueError("public finite numeric literal required")
        values.append((match.start(), match.end(), value))
    aliases, bindings, edits = {}, [], []
    for start, end, value in sorted(values):
        key = literal_key(value)
        if key not in aliases:
            alias = PREFIX+str(len(bindings))
            aliases[key] = alias
            bindings.append(dict(symbol=alias, kind=type(value).__name__, value=value,
                                 origin="public specification literal"))
        edits.append((start, end, aliases[key]))
    abstract_spec = specification
    for start, end, alias in reversed(edits):
        abstract_spec = abstract_spec[:start]+alias+abstract_spec[end:]
    # These aliases record exact public-string lengths. No rule identifies
    # which program is correct; a literal equal to such a length is replaced
    # pointwise even when that equality happens to be incidental.
    for binding in list(bindings):
        if binding["kind"] != "str":
            continue
        key = literal_key(len(binding["value"]))
        if key not in aliases:
            alias = PREFIX+str(len(bindings))
            aliases[key] = alias
            bindings.append(dict(symbol=alias, kind="int", value=len(binding["value"]),
                origin="public string length", length_of=binding["symbol"]))
    return abstract_spec, aliases, bindings


class LiteralRewrite(ast.NodeTransformer):
    def __init__(self, aliases):
        self.aliases = aliases
        self.replacements = []

    def replace(self, node, value):
        alias = self.aliases.get(literal_key(value))
        if alias is None:
            return None
        self.replacements.append(dict(symbol=alias, value=value,
            line=node.lineno, column=node.col_offset, node=type(node).__name__))
        return ast.copy_location(ast.Name(id=alias, ctx=ast.Load()), node)

    def visit_UnaryOp(self, node):
        if isinstance(node.operand, ast.Constant) and type(node.operand.value) in (int, float):
            value = node.operand.value
            if isinstance(node.op, ast.USub):
                value = -value
            elif not isinstance(node.op, ast.UAdd):
                return self.generic_visit(node)
            replacement = self.replace(node, value)
            if replacement is not None:
                return replacement
        return self.generic_visit(node)

    def visit_Constant(self, node):
        replacement = self.replace(node, node.value)
        return node if replacement is None else replacement


def normalize(public):
    if (type(public) is not dict or set(public) != {"schema", "context", "specification", "source"}
            or public["schema"] != "hepta.software-view.v1"):
        raise ValueError("exact public software view required")
    if any(type(public[key]) is not str or not 1 <= len(public[key]) <= 4096
           for key in ("source", "specification")):
        raise ValueError("bounded public source and specification required")
    tree = ast.parse(public["source"])
    # Reject capture rather than silently changing an existing program name.
    names = [node.id for node in ast.walk(tree) if isinstance(node, ast.Name)]
    names += [node.arg for node in ast.walk(tree) if isinstance(node, ast.arg)]
    names += [node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))]
    if any(name.startswith(PREFIX) for name in names):
        raise ValueError("reserved literal alias collision")
    if any(isinstance(node, (ast.Global, ast.Nonlocal)) for node in ast.walk(tree)):
        raise ValueError("global/nonlocal source outside the bounded reconstruction proof")
    abstract_spec, aliases, bindings = public_bindings(public["specification"])
    rewrite = LiteralRewrite(aliases)
    normalized_source = ast.unparse(ast.fix_missing_locations(rewrite.visit(copy.deepcopy(tree))))+"\n"
    descriptions = [binding["symbol"]+" is "+binding["kind"]+
        ("; equals length of "+binding["length_of"] if "length_of" in binding else "") for binding in bindings]
    view = dict(public, specification=abstract_spec+"\nLiteral roles: "+"; ".join(descriptions), source=normalized_source)
    assignments = "".join(binding["symbol"]+" = "+repr(binding["value"])+"\n" for binding in bindings)
    record = dict(schema="hepta.public-literal-binding.v1", original_public_sha256=digest(public),
        normalized_public=view, normalized_public_sha256=digest(view), bindings=bindings,
        replacements=rewrite.replacements, reconstructed_source=assignments+normalized_source,
        transform_source_sha256=file_sha(__file__),
        qualification="pointwise literal substitution; value-free prediction invariance requires separate evidence")
    record["sha256"] = digest(record)
    return record


def verify_record(record, public):
    # Replay the public-only transform; the stored binding values and witnesses
    # are not trusted merely because the record hashes to itself.
    if record != normalize(public):
        raise ValueError("public literal reconstruction witness changed")
    return True


class CanonicalRiskMemory:
    """Ordinary lookup control; counts actual TRAIN labels, never a neural gain."""

    def __init__(self):
        self.counts = {}
        self.source_ids = set()
        self.labels = []

    def observe(self, public, goal_error, source_id, split):
        if split != "train" or type(goal_error) is not bool or source_id in self.source_ids:
            raise ValueError("distinct actually observed TRAIN source required")
        key = normalize(public)["normalized_public_sha256"]
        count = self.counts.setdefault(key, [0, 0])
        count[0] += int(goal_error)
        count[1] += 1
        self.source_ids.add(source_id)
        self.labels.append(int(goal_error))

    def forecast(self, public):
        key = normalize(public)["normalized_public_sha256"]
        errors, seen = self.counts.get(key, [0, 0])
        risk = (errors+1)/(seen+2) if seen else (sum(self.labels)+1)/(len(self.labels)+2)
        return dict(score=risk, known=bool(seen), observed_labels=seen,
                    key=key, conflicts=0 < errors < seen,
                    authority=False, calibrated_risk=False)
