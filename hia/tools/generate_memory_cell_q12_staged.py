#!/usr/bin/env python3
"""Author three HIA kernels; this generator is never a runtime implementation."""
import argparse
import ast
from pathlib import Path
import sys

COMMON = r'''
def source16(s:readbuf, index:u64) -> u64:
    return byte(s, index * 2) + byte(s, index * 2 + 1) * 256

def features16(w:mutbuf, index:u64) -> u64:
    return byte(w, index * 2) + byte(w, index * 2 + 1) * 256

def word(w:mutbuf, index:u64) -> u64:
    return load_word(w, index * 8)

def put(w:mutbuf, index:u64, value:u64) -> u64:
    store_word(w, index * 8, value)
    return value

def accumulate(acc:u64, a:u64, b:u64) -> u64:
    am = a
    bm = b
    if a >= 32768:
        am = 65536 - a
    if b >= 32768:
        bm = 65536 - b
    product = am * bm
    if (a >= 32768 and b < 32768) or (a < 32768 and b >= 32768):
        return acc - product
    return acc + product

def hidden_value(acc:u64) -> u64:
    rounded = (acc + 2048) >> 12
    if rounded < 268431360:
        rounded = 268431360
    if rounded > 268439552:
        rounded = 268439552
    return (rounded - 268431360 + 61440) & 65535

def unbias(acc:u64) -> u64:
    if acc >= 1099511627776:
        return acc - 1099511627776
    magnitude = 1099511627776 - acc
    return 18446744073709551615 - magnitude + 1
'''

DOT = r'''
def dot(s:readbuf, o:mutbuf, w:mutbuf) -> u32:
    if length(w) < 2 or length(w) > 1024 or (length(w) & 1) != 0:
        return 4294967295
    if length(o) < 16 or length(o) > 8200 or (length(o) & 7) != 0:
        return 4294967295
    n = length(w) >> 1
    h = (length(o) >> 3) - 1
    if length(s) != n * h * 2:
        return 4294967295
    row = 0
    while row < n:
        feature = features16(w, row)
        if feature > 4096 and feature < 61440:
            return 4294967295
        row = row + 1
    column = 0
    while column < h:
        acc = 1099511627776
        row = 0
        while row < n:
            acc = accumulate(acc, features16(w, row), source16(s, row * h + column))
            row = row + 1
        put(o, column, acc)
        column = column + 1
    put(o, h, 0)
    return length(o)
'''

CLIP = r'''
def clip(s:readbuf, o:mutbuf, w:mutbuf) -> u32:
    if length(w) != 0 or length(s) < 2 or length(s) > 2048 or (length(s) & 1) != 0:
        return 4294967295
    h = length(s) >> 1
    if length(o) != (h + 1) * 8:
        return 4294967295
    if word(o, h) != 0:
        return 4294967295
    column = 0
    while column < h:
        acc = word(o, column)
        if acc < 1030792151040 or acc > 1168231104512:
            return 4294967295
        column = column + 1
    column = 0
    while column < h:
        acc = accumulate(word(o, column), 4096, source16(s, column))
        put(o, column, hidden_value(acc))
        column = column + 1
    put(o, h, 4096)
    return length(o)
'''

LOGITS = r'''
def logits(s:readbuf, o:mutbuf, w:mutbuf) -> u32:
    if length(w) < 16 or length(w) > 8200 or (length(w) & 7) != 0:
        return 4294967295
    if length(o) < 8 or length(o) > 256 or (length(o) & 7) != 0:
        return 4294967295
    h = (length(w) >> 3) - 1
    b = length(o) >> 3
    if length(s) != (h + 1) * b * 2:
        return 4294967295
    if word(w, h) != 4096:
        return 4294967295
    row = 0
    while row < h:
        value = word(w, row)
        if value > 65535 or (value > 4096 and value < 61440):
            return 4294967295
        row = row + 1
    bits = 0
    bit = 0
    while bit < b:
        acc = 1099511627776
        row = 0
        while row < h + 1:
            acc = accumulate(acc, word(w, row), source16(s, row * b + bit))
            row = row + 1
        put(o, bit, unbias(acc))
        if acc >= 1099511627776:
            bits = bits | (1 << bit)
        bit = bit + 1
    put(w, h, bits)
    return length(o)
'''


def document(source, name):
    from tools.generate_hia_selfhost import Builder, compact_authoring_cfg, total_scalar_functions

    class WordBuilder(Builder):
        def expr(self, node):
            if isinstance(node, ast.Call) and node.func.id in {"load_word", "store_word"}:
                args = [self.expr(value) for value in node.args]
                args[1] = self.cast(args[1], "usize")
                if node.func.id == "load_word":
                    return self.op("buffer.load.u64.le", args, "u64")
                return self.op("buffer.store.u64.le", args)
            return super().expr(node)

    nodes = ast.parse(source + COMMON).body
    names = {node.name: "f" + str(i) for i, node in enumerate(nodes)}
    signatures = {node.name: ([arg.annotation.id for arg in node.args.args], node.returns.id)
                  for node in nodes}
    total = total_scalar_functions(nodes)
    functions = []
    for node in nodes:
        builder = WordBuilder(node, names, signatures, total)
        builder.statements(node.body)
        for block in builder.blocks:
            for op in block["ops"]:
                if op["op"] in {"int.add.wrap", "int.sub.wrap", "int.mul.wrap"}:
                    op["op"] = op["op"].replace(".wrap", ".checked")
        functions.append({"name": names[node.name], "params": [builder.param(v) for v in builder.params],
                          "returns": [builder.returns], "effects": ["read", "write", "trap"],
                          "entry": "b0", "blocks": builder.blocks})
    return compact_authoring_cfg({"schema": "hepta.hia.program.v9", "module": name, "functions": functions})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.hepta_root.resolve()))
    from hepta.hia_agent_assembly import render_assembly, assemble_program

    args.output.mkdir(parents=True, exist_ok=True)
    for phase, source in (("dot", DOT), ("clip", CLIP), ("logits", LOGITS)):
        name = "memory_cell_q12_" + phase
        raw = render_assembly(document(source, name)).encode()
        assemble_program(raw)
        (args.output / (name + ".hepta")).write_bytes(raw)
        print(name, len(raw), flush=True)


if __name__ == "__main__":
    main()
