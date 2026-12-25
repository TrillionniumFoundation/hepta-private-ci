"""One candidate: unroll only the fixed eight-byte word/put loops."""
from pathlib import Path
import runpy


def candidate_source(baseline_dir):
    original = (baseline_dir / "plasticity_q24.hepta").read_text()
    authoring = runpy.run_path(str(baseline_dir / "generate.py"))
    Function, parameters = authoring["Function"], authoring["p"]
    functions = authoring["functions"]
    header = "hia-asm.v1 hepta.hia.program.v8 cell_plasticity_q24\nexports(plasticity_step)\n"
    if header + "".join(f.source() for f in functions) != original:
        raise ValueError("baseline authoring does not reproduce qualified source")
    word = Function("word", parameters("b offset", "mutbuf u64"))
    word.const("acc", 0)
    for i in range(8):
        word.const("i", i)
        word.op("pos", "u64", "int.add.checked", ["offset", "i"])
        word.cast("index", "usize", "pos")
        word.op("byte", "u8", "buffer.load", ["b", "index"])
        word.cast("wide", "u64", "byte")
        word.const("shift", 8 * i)
        word.op("shifted", "u64", "int.shl.checked", ["wide", "shift"])
        word.op("acc", "u64", "bit.or", ["acc", "shifted"])
    word.ret("acc")
    put = Function("put", parameters("b offset value", "mutbuf u64 u64"))
    for i in range(8):
        put.const("i", i)
        put.op("pos", "u64", "int.add.checked", ["offset", "i"])
        put.cast("index", "usize", "pos")
        put.const("shift", 8 * i)
        put.op("shifted", "u64", "int.shr.checked", ["value", "shift"])
        put.cast("byte", "u8", "shifted")
        put.lines.append(f"  _ = buffer.store({put.vars['b']},{put.vars['index']},{put.vars['byte']})")
    put.const("zero", 0)
    put.ret("zero")
    suffix = "".join(f.source() for f in functions[2:])
    result = header + word.source() + put.source() + suffix
    if not original.endswith(suffix) or not result.endswith(suffix):
        raise ValueError("non-IO functions changed")
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(candidate_source(args.baseline_dir))
