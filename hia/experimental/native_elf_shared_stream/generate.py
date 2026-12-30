"""Author bounded HIA ELF windows; production ELF bytes are never emitted here."""
import argparse
import ast
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
READERS = {"uint", "zero", "section", "names"}
NEED_WORKSPACE = {"hash_table", "program", "output_section", "output_names", "dynamic_name"}

LINK = r'''
def link(s:readbuf, o:mutbuf, w:mutbuf) -> u32:
    if length(s) > 1048576 or length(o) > 1048576 or length(w) > 1048576:
        return 4294967295
    if length(w) < 256:
        return 4294967294
    if control(w, 0) != 3544410200133945672:
        return 4294967295
    full = control(w, 8)
    if full < 64 or full > 1049600:
        return 4294967295
    prefix = full
    if prefix > 1048576:
        prefix = 1048576
    if length(s) != prefix:
        return 4294967295
    tail = full - prefix
    if length(w) < 256 + tail:
        return 4294967294
    if control(w, 48) != 0 or control(w, 56) != 0:
        return 4294967295
    put(w, 208, 0)
    put(w, 216, full)
    if uint(s, w, 0, 8) == 3544416762860751176:
        return fd_link(s, o, w)
    if admit(s, w) == 0 or admit_sections(s, w) == 0 or admit_symbols(s, w) == 0:
        return 4294967295
    return emit(s, o, w)
'''

EMIT = r'''
def emit(s:readbuf, o:mutbuf, w:mutbuf) -> u32:
    text = scratch_get(w, 0)
    string_size = scratch_get(w, 32)
    eh_frame = ((4096 + text + 4095) >> 12) << 12
    dynamic = eh_frame + 3888
    symbols = eh_frame + 4096
    strings = symbols + 72
    section_strings = strings + string_size + 9
    table = aligned(section_strings + 78)
    total = table + 640
    if total > 2097152:
        return 4294967295
    offset = control(w, 16)
    expected = control(w, 24)
    if offset > total or (expected != 0 and expected != total):
        return 4294967295
    amount = total - offset
    if amount > length(o):
        amount = length(o)
    if amount == 0 and offset != total:
        return 4294967294
    scratch_put(w, 88, eh_frame)
    scratch_put(w, 96, dynamic)
    scratch_put(w, 104, symbols)
    scratch_put(w, 112, strings)
    scratch_put(w, 120, section_strings)
    scratch_put(w, 128, table)
    scratch_put(w, 136, total)
    put(w, 32, total)
    put(w, 40, amount)
    fill_range(o, 0, amount, 0)
    headers(o, w)
    hash_table(s, o, scratch_get(w, 24), string_size, w)
    emit_symbols(s, o, w)
    emit_dynamic(o, w)
    emit_sections(o, w)
    out_copy(s, o, w, 64, 4096, text)
    return amount
'''

HELPERS = r'''
def control(w:mutbuf, at:u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(w, at + i) << (i * 8))
        i = i + 1
    return value

def scratch_get(w:mutbuf, at:u64) -> u64:
    return control(w, 64 + at)

def scratch_put(w:mutbuf, at:u64, value:u64) -> u64:
    return put(w, 64 + at, value)

def source_length(s:readbuf, w:mutbuf) -> u64:
    return control(w, 216)

def source_byte(s:readbuf, w:mutbuf, at:u64) -> u64:
    at = control(w, 208) + at
    if at < length(s):
        return byte(s, at)
    return byte(w, 256 + at - length(s))

def out_write(o:mutbuf, w:mutbuf, at:u64, value:u64, size:u64) -> u64:
    offset = control(w, 16)
    amount = control(w, 40)
    i = 0
    while i < size:
        location = at + i
        if location >= offset:
            relative = location - offset
            if relative < amount:
                store(o, relative, (value >> (i * 8)) & 255)
        i = i + 1
    return 0

def out_put(o:mutbuf, w:mutbuf, at:u64, value:u64) -> u64:
    return out_write(o, w, at, value, 8)

def out_copy(s:readbuf, o:mutbuf, w:mutbuf, source:u64, target:u64, size:u64) -> u64:
    offset = control(w, 16)
    amount = control(w, 40)
    if target < offset:
        delta = offset - target
        if delta >= size:
            return 0
        source = source + delta
        size = size - delta
        target = offset
    relative = target - offset
    if relative >= amount:
        return 0
    if size > amount - relative:
        size = amount - relative
    i = 0
    while i < size:
        store(o, relative + i, source_byte(s, w, source + i))
        i = i + 1
    return 0
'''


def workspace_argument():
    return ast.arg(arg="w", annotation=ast.Name(id="mutbuf", ctx=ast.Load()))


def workspace_name():
    return ast.Name(id="w", ctx=ast.Load())


class Windowed(ast.NodeTransformer):
    def visit_FunctionDef(self, node):
        if node.name in READERS:
            node.args.args.insert(1, workspace_argument())
        elif node.name in NEED_WORKSPACE:
            node.args.args.append(workspace_argument())
        return self.generic_visit(node)

    def visit_Call(self, node):
        node = self.generic_visit(node)
        if not isinstance(node.func, ast.Name):
            return node
        name = node.func.id
        first = node.args[0].id if node.args and isinstance(node.args[0], ast.Name) else None
        if name in READERS:
            node.args.insert(1, workspace_name())
        elif name in NEED_WORKSPACE:
            node.args.append(workspace_name())
        elif name == "byte" and first == "s":
            node.func.id = "source_byte"
            node.args.insert(1, workspace_name())
        elif name == "length" and first == "s":
            node.func.id = "source_length"
            node.args.append(workspace_name())
        elif name == "get":
            node.func.id = "scratch_get"
        elif name == "put" and first == "w":
            node.func.id = "scratch_put"
        elif name in {"put", "write"} and first == "o":
            node.func.id = "out_" + name
            node.args.insert(1, workspace_name())
        elif name == "copy":
            node.func.id = "out_copy"
            node.args.insert(2, workspace_name())
        return node

    def visit_Compare(self, node):
        node = self.generic_visit(node)
        if (isinstance(node.left, ast.Name) and node.left.id == "string_size"
                and len(node.ops) == 1 and isinstance(node.ops[0], ast.Gt)
                and isinstance(node.comparators[0], ast.Constant)
                and node.comparators[0].value == 129):
            node.comparators[0].value = 257
        return node


def source_program():
    path = HERE.parent / "native_elf_shared/generate.py"
    spec = importlib.util.spec_from_file_location("closed_single_shared_authoring", path)
    original = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    source = original.source_program()
    source = source.replace("    if zero(s, table, 64) == 0:",
        "    if named == 0 and source_length(s, w) > 1048576:\n        return 0\n"
        "    if zero(s, table, 64) == 0:")
    nodes = ast.parse(source).body
    transformed = []
    for node in nodes:
        if node.name == "link":
            transformed.extend(ast.parse(LINK).body)
        elif node.name == "emit":
            transformed.extend(ast.parse(EMIT).body)
        elif node.name in {"get", "copy"}:
            continue
        elif node.name in {"write", "put"}:
            transformed.append(node)
        else:
            transformed.append(Windowed().visit(node))
    transformed.extend(ast.parse(HELPERS).body)
    from fd_profile import source_program as fd_source_program
    transformed.extend(ast.parse(fd_source_program()).body)
    document = ast.fix_missing_locations(ast.Module(body=transformed, type_ignores=[]))
    return ast.unparse(document) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.hepta_root.resolve(strict=True)))
    from hepta.hia_agent_assembly import render_assembly
    from tools.generate_hia_selfhost import Builder, compact_authoring_cfg, total_scalar_functions
    nodes = ast.parse(source_program()).body
    names = {node.name: "f" + str(index) for index, node in enumerate(nodes)}
    signatures = {node.name: ([arg.annotation.id for arg in node.args.args], node.returns.id) for node in nodes}
    functions = []
    for node in nodes:
        builder = Builder(node, names, signatures, total_scalar_functions(nodes))
        builder.statements(node.body)
        functions.append({"name": names[node.name], "params": [builder.param(p) for p in builder.params],
                          "returns": [builder.returns], "effects": ["read", "write", "trap"],
                          "entry": "b0", "blocks": builder.blocks})
    document = compact_authoring_cfg({"schema": "hepta.hia.program.v8",
                                     "module": "codex_native_elf_shared_stream", "functions": functions})
    raw = render_assembly(document).encode()
    path = HERE / "link_shared_stream.hepta"
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError("stream source differs from deterministic authoring input")
    else:
        path.write_bytes(raw)
    print(path, len(raw))


if __name__ == "__main__":
    main()
