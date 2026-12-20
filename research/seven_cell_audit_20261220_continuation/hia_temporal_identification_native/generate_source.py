"""Emit native bounded rot2 identification; Python emits no estimated values."""

import argparse
import hashlib
from pathlib import Path
from types import ModuleType

MODULE = "temporal_identification_q8"
G_SHA = "1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189"
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
VALIDATE = BUFFERS + ["u64", "u64", "u64"]
FOLD = BUFFERS + ["u64", "u64"]


def load_bytes(path, name, expected=None):
    path = Path(path).resolve()
    raw = path.read_bytes()
    if expected is not None and hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"source identity: {path}")
    module = ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def emitter_path():
    return (
        Path(__file__).resolve().parents[2]
        / "seven_cell_audit_20261219/hia_diagonal_state/generate_source.py"
    )


def norm(f, op, x, y):
    return op.signed(
        f,
        "int.add.checked",
        op.signed(f, "int.mul.checked", x, x),
        op.signed(f, "int.mul.checked", y, y),
    )


def entry(function, op):
    f = function("f0", BUFFERS, "u32")
    source, output, workspace = f.args
    exact = [
        f.compare("eq", f.cast(f.op("usize", f"buffer.len({buffer})")), f.const(size))
        for buffer, size in ((workspace, 16), (output, 80))
    ]
    f.branch(f.both(*exact), "b1", f.args, "b99", [])
    source, output, workspace = f.block("b1", BUFFERS)
    count = f.call("f3", workspace, f.const(0))
    lam = f.call("f4", workspace, f.const(8))
    omg = f.cast(f.cast(f.call("f4", workspace, f.const(10)), "i16"), "i64")
    version = f.call("f5", workspace, f.const(12))
    valid = f.both(
        f.compare("le", count, f.const(512)),
        f.compare("ge", lam, f.const(64)),
        f.compare("le", lam, f.const(512)),
        f.compare("le", f.call("f9", omg), f.const(768)),
        f.compare("eq", version, f.const(1)),
    )
    f.branch(valid, "b2", [source, output, workspace, count], "b99", [])
    source, output, workspace, count = f.block("b2", BUFFERS + ["u64"])
    actual = f.cast(f.op("usize", f"buffer.len({source})"))
    valid = f.compare("eq", actual, f.calc("int.mul.checked", count, f.const(22)))
    f.branch(
        valid,
        "b3",
        [source, output, workspace, count, f.const(0), f.const(0)],
        "b99",
        [],
    )
    source, output, workspace, count, index, informative = f.block("b3", VALIDATE)
    args = [source, output, workspace, count, index, informative]
    f.branch(f.compare("ge", index, count), "b5", args, "b4", args)
    source, output, workspace, count, index, informative = f.block("b4", VALIDATE)
    hx, hy, zx, zy, tick, ux, uy = op.row(f, source, index)
    valid = f.both(
        *[
            f.compare("le", f.call("f9", value), f.const(bound))
            for value, bound in (
                (hx, 1 << 27),
                (hy, 1 << 27),
                (zx, 1 << 27),
                (zy, 1 << 27),
                (ux, 4096),
                (uy, 4096),
            )
        ],
        f.compare("le", tick, f.const(512)),
    )
    f.branch(
        valid, "b41", [source, output, workspace, count, index, informative], "b99", []
    )
    source, output, workspace, count, index, informative = f.block("b41", VALIDATE)
    hx, hy, zx, zy, tick, _, _ = op.row(f, source, index)
    hnorm, znorm = norm(f, op, hx, hy), norm(f, op, zx, zy)
    valid = f.both(
        f.compare("le", hnorm, op.integer(f, 1 << 54)),
        f.compare("le", znorm, op.integer(f, 1 << 54)),
    )
    excitation = f.both(
        f.compare("ne", tick, f.const(0)), f.compare("ne", znorm, op.integer(f, 0))
    )
    next_flag = op.choose(f, "u64", excitation, f.const(1), informative)
    next_index = f.calc("int.add.checked", index, f.const(1))
    f.branch(
        valid,
        "b3",
        [source, output, workspace, count, next_index, next_flag],
        "b99",
        [],
    )
    source, output, workspace, count, index, informative = f.block("b5", VALIDATE)
    f.branch(
        f.compare("eq", informative, f.const(0)),
        "b98",
        [],
        "b6",
        [source, output, workspace, count],
    )
    source, output, workspace, count = f.block("b6", BUFFERS + ["u64"])
    for offset in range(0, 80, 8):
        f.call("f8", output, f.const(offset), f.const(0))
    f.jump("b7", [source, output, workspace, count, f.const(0)])
    source, output, workspace, count, index = f.block("b7", FOLD)
    f.branch(
        f.compare("ge", index, count),
        "b9",
        [output, count],
        "b8",
        [source, output, workspace, count, index],
    )
    source, output, workspace, count, index = f.block("b8", FOLD)
    hx, hy, zx, zy, tick, ux, uy = op.row(f, source, index)
    drive_scale = op.signed(
        f, "int.mul.checked", f.cast(tick, "i64"), op.integer(f, 16)
    )
    rx = op.signed(
        f,
        "int.sub.checked",
        op.signed(f, "int.sub.checked", zx, hx),
        op.signed(f, "int.mul.checked", drive_scale, ux),
    )
    ry = op.signed(
        f,
        "int.sub.checked",
        op.signed(f, "int.sub.checked", zy, hy),
        op.signed(f, "int.mul.checked", drive_scale, uy),
    )
    dot = op.signed(
        f,
        "int.add.checked",
        op.signed(f, "int.mul.checked", zx, rx),
        op.signed(f, "int.mul.checked", zy, ry),
    )
    cross = op.signed(
        f,
        "int.sub.checked",
        op.signed(f, "int.mul.checked", zx, ry),
        op.signed(f, "int.mul.checked", zy, rx),
    )
    denominator_factor = f.calc("int.mul.checked", tick, tick)
    numerator_factor = f.calc("int.mul.checked", tick, f.const(65536))
    f.call(
        "f11",
        output,
        f.const(16),
        f.cast(norm(f, op, zx, zy)),
        denominator_factor,
        f.const(0),
    )
    f.call(
        "f12",
        output,
        f.const(40),
        f.const(32),
        op.signed(f, "int.sub.checked", op.integer(f, 0), dot),
        numerator_factor,
    )
    f.call("f12", output, f.const(64), f.const(56), cross, numerator_factor)
    f.jump(
        "b7",
        [
            source,
            output,
            workspace,
            count,
            f.calc("int.add.checked", index, f.const(1)),
        ],
    )
    output, count = f.block("b9", ["mutbuf", "u64"])
    lam = op.call(
        f,
        "i64",
        "f15",
        output,
        f.const(16),
        f.const(40),
        f.const(32),
        op.integer(f, 64),
        op.integer(f, 512),
    )
    omg = op.call(
        f,
        "i64",
        "f15",
        output,
        f.const(16),
        f.const(64),
        f.const(56),
        op.integer(f, -768),
        op.integer(f, 768),
    )
    for offset, value in ((0, f.const(1)), (4, f.const(1)), (12, count)):
        f.call("f7", output, f.const(offset), value)
    f.call("f6", output, f.const(8), f.cast(lam))
    f.call("f6", output, f.const(10), f.cast(omg))
    f.ret(f.cast(f.const(80), "u32"))
    f.block("b98", [])
    f.ret(f.cast(f.const(0), "u32"))
    f.block("b99", [])
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    return f.finish()


def render(emitter=None):
    here = Path(__file__).resolve().parent
    function = load_bytes(
        emitter or emitter_path(), "pinned_hia_emitter", G_SHA
    ).Function
    ops = load_bytes(here / "emitter_ops.py", "wide_emit_ops")
    limbs = load_bytes(here / "limb_emitter.py", "wide_emit_limbs")
    functions = [
        entry(function, ops),
        *ops.functions(function),
        *limbs.functions(function, ops),
    ]
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + "\n".join(functions) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emitter", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    raw = render(args.emitter)
    if args.output is None:
        print(raw, end="")
    else:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(raw)


if __name__ == "__main__":
    main()
