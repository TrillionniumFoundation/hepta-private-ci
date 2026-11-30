"""Read reviewed original definitions and preprocessing without its top-level run.

Hash equality is an identity check, not an untrusted-code sandbox. The outer
owned protocol must approve the original source and explicit namespace first.
"""
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import stat

SOURCE_CAP = 2 << 20
MODEL_NAMES = ("Mix", "ScaleNet", "Phi", "chunks", "frame", "collect", "cca",
               "unit", "objective", "cached", "rank", "six", "decode_transport",
               "strict_same_wall_option")


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def verify(raw, expected, cap):
    if type(raw) is not bytes or len(raw) > cap or pin(raw) != expected:
        raise ValueError("complete original input pin differs")
    return raw


def read_original(path, expected, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size != expected["bytes"]:
            raise ValueError("complete regular original input required")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    now = os.stat(path, follow_symlinks=False)
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if identity(before) != identity(after) or identity(after) != identity(now):
        raise ValueError("original input changed during read")
    return verify(raw, expected, cap)


def parse_original(raw, expected):
    text = verify(raw, expected, SOURCE_CAP).decode("utf-8")
    return text, ast.parse(text, filename="original-model-source.py")


def function_contract(node):
    if not isinstance(node, ast.FunctionDef) or node.returns is not None:
        raise ValueError("reviewed ordinary function required")
    args = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
    args += [a for a in (node.args.vararg, node.args.kwarg) if a is not None]
    if any(a.annotation is not None for a in args):
        raise ValueError("no definition-time annotation evaluation")
    for default in [*node.args.defaults, *node.args.kw_defaults]:
        if default is not None:
            ast.literal_eval(default)
    for decorator in node.decorator_list:
        if (not isinstance(decorator, ast.Call) or decorator.args or decorator.keywords
                or not isinstance(decorator.func, ast.Attribute)
                or not isinstance(decorator.func.value, ast.Name)
                or decorator.func.value.id != "torch" or decorator.func.attr != "no_grad"):
            raise ValueError("only reviewed no_grad definition decorator")


def definition_contract(node):
    if isinstance(node, ast.FunctionDef):
        function_contract(node)
    elif isinstance(node, ast.ClassDef):
        base = ast.parse("nn.Module", mode="eval").body
        if (node.decorator_list or node.keywords or len(node.bases) != 1
                or ast.dump(node.bases[0]) != ast.dump(base)):
            raise ValueError("reviewed nn.Module class required")
        for statement in node.body:
            if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant) and isinstance(statement.value.value, str):
                continue
            function_contract(statement)
    else:
        raise ValueError("definition selection must exclude top-level execution")


def selected_definitions(raw, expected, names=MODEL_NAMES):
    text, tree = parse_original(raw, expected)
    names = tuple(names)
    if not names or len(names) > 32 or len(set(names)) != len(names):
        raise ValueError("unique bounded definition whitelist required")
    selected, found, records = [], set(), []
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in names:
            if node.name in found:
                raise ValueError("duplicate selected definition")
            definition_contract(node)
            found.add(node.name); selected.append(node)
            segment = ast.get_source_segment(text, node).encode()
            records.append(dict(name=node.name, kind=type(node).__name__,
                definition_segment=pin(segment), decorators=len(getattr(node, "decorator_list", []))))
    if found != set(names):
        raise ValueError("complete original definition set required")
    module = ast.Module(body=selected, type_ignores=[])
    return compile(module, "original-selected-definitions.py", "exec"), records


def execute_definitions(raw, expected, namespace, names=MODEL_NAMES):
    code, records = selected_definitions(raw, expected, names)
    exec(code, namespace)
    return dict(source=expected, definitions=records, original_top_level_executed=False)


def data_wire(raw, expected):
    _, tree = parse_original(raw, expected)
    matches = []
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if (not isinstance(target, ast.Tuple)
                or [getattr(x, "id", None) for x in target.elts] != ["blob", "a"]):
            continue
        call = node.value
        if (not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name)
                or call.func.id != "decode_transport" or len(call.args) != 1 or call.keywords):
            raise ValueError("original transport call shape")
        inner = call.args[0]
        if (not isinstance(inner, ast.Call) or inner.keywords or len(inner.args) != 1
                or not isinstance(inner.func, ast.Attribute) or inner.func.attr != "b85decode"
                or not isinstance(inner.func.value, ast.Name) or inner.func.value.id != "base64"
                or not isinstance(inner.args[0], ast.Constant) or type(inner.args[0].value) is not str):
            raise ValueError("original static transport literal required")
        matches.append(inner.args[0].value)
    if len(matches) != 1:
        raise ValueError("one complete original transport literal")
    encoded = matches[0].encode("ascii")
    decoded = base64.b85decode(encoded)
    return decoded, dict(encoded=pin(encoded), decoded=pin(decoded),
        original_top_level_executed=False, transport_decompressed_here=False)


def financial_literal(raw, expected, literal_pin):
    _, tree = parse_original(raw, expected)
    matches = []
    for node in tree.body:
        if not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call):
            continue
        call = node.value
        if (not isinstance(call.func, ast.Name) or call.func.id != "exec"
                or call.keywords or len(call.args) != 2):
            continue
        target = call.args[1]
        if (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
                and target.value.id == "fin" and target.attr == "__dict__"):
            if not isinstance(call.args[0], ast.Constant) or type(call.args[0].value) is not str:
                raise ValueError("one static original financial module")
            matches.append(call.args[0].value.encode())
    if len(matches) != 1:
        raise ValueError("one original financial module literal")
    return verify(matches[0], literal_pin, 8192)


def preprocessing_nodes(raw, expected):
    """Select the original a->B/M block and original main normalization loop."""
    text, tree = parse_original(raw, expected)
    starts = [i for i,n in enumerate(tree.body) if isinstance(n, ast.Assert)
              and ast.get_source_segment(text,n).startswith("assert set(a)==")]
    ends = [i for i,n in enumerate(tree.body) if isinstance(n, ast.Assign)
            and any(isinstance(t,ast.Name) and t.id=="M" for t in n.targets)]
    if len(starts) != 1 or len(ends) != 1 or not starts[0] < ends[0]:
        raise ValueError("one original complete data block")
    block = tree.body[starts[0]:ends[0]+1]
    allowed = {"bits", "codes", "valid", "masktext", "B", "M"}
    for node in block:
        if isinstance(node, ast.Assert):
            continue
        if isinstance(node, ast.FunctionDef) and node.name == "frame":
            function_contract(node); continue
        if isinstance(node, ast.Assign) and all(isinstance(t,ast.Name) and t.id in allowed for t in node.targets):
            continue
        if isinstance(node, ast.AugAssign) and isinstance(node.target,ast.Name) and node.target.id=="codes":
            continue
        raise ValueError("unexpected execution in original preprocessing block")
    loops = []
    signature = ast.dump(ast.parse("enumerate(B)",mode="eval").body)
    for main in tree.body:
        if isinstance(main, ast.FunctionDef) and main.name=="main":
            for node in ast.walk(main):
                if (isinstance(node,ast.For) and ast.dump(node.iter)==signature
                        and isinstance(node.target,ast.Tuple)
                        and [getattr(x,"id",None) for x in node.target.elts]==["j","b"]):
                    loops.append(node)
    if len(loops) != 1:
        raise ValueError("one original normalization loop")
    def compile_nodes(nodes, name):
        receipt = [dict(node=type(n).__name__, source=pin(ast.get_source_segment(text,n).encode())) for n in nodes]
        return compile(ast.Module(body=nodes,type_ignores=[]),name,"exec"), receipt
    a, ar = compile_nodes(block, "original-data-block.py")
    b, br = compile_nodes(loops, "original-normalization-loop.py")
    return (a,b), dict(preprocessing=ar, normalization=br,
        original_main_executed=False, original_expression_order_preserved=True)
