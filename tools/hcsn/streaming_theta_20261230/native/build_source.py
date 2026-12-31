"""Build the scalar Q48 positive-memory step with checked u64 arithmetic."""

from pathlib import Path

SCALE = 1 << 48
MAX_STATE = 1 << 60


def source():
    lines = [
        "hia-asm.v1 hepta.hia.program.v8 theta_mode_q48",
        "fn theta_mode(q:u64,decay:u64,drive:u64,gain:u64) -> (u64) effects(trap) entry(entry)",
        "block entry(q:u64,decay:u64,drive:u64,gain:u64)",
    ]

    def op(name, opcode, *args):
        lines.append(f"  {name}:u64 = {opcode}({','.join(args)})")

    for name, value in (("scale", SCALE), ("limit", MAX_STATE),
                        ("limb_mask", (1 << 24) - 1),
                        ("fraction_mask", SCALE - 1), ("s24", 24), ("s48", 48)):
        lines.append(f'  {name}:u64 = const() {{"value":{value}}}')
    for value, bound in (("q", "limit"), ("decay", "scale"),
                         ("drive", "scale"), ("gain", "scale")):
        op("guard_" + value, "int.sub.checked", bound, value)
    for tag, x, y in (("l", "q", "decay"), ("r", "drive", "gain")):
        # xy = high*2^48 + cross*2^24 + low; every temporary fits u64.
        for label, value in (("x", x), ("y", y)):
            op(tag + label + "h", "int.shr.checked", value, "s24")
            op(tag + label + "l", "bit.and", value, "limb_mask")
        op(tag + "high", "int.mul.checked", tag + "xh", tag + "yh")
        op(tag + "c1", "int.mul.checked", tag + "xh", tag + "yl")
        op(tag + "c2", "int.mul.checked", tag + "xl", tag + "yh")
        op(tag + "cross", "int.add.checked", tag + "c1", tag + "c2")
        op(tag + "ch", "int.shr.checked", tag + "cross", "s24")
        op(tag + "cl", "bit.and", tag + "cross", "limb_mask")
        op(tag + "shifted", "int.shl.checked", tag + "cl", "s24")
        op(tag + "low", "int.mul.checked", tag + "xl", tag + "yl")
        op(tag + "mid", "int.add.checked", tag + "shifted", tag + "low")
        op(tag + "carry", "int.shr.checked", tag + "mid", "s48")
        op(tag + "base", "int.add.checked", tag + "high", tag + "ch")
        op(tag + "quot", "int.add.checked", tag + "base", tag + "carry")
        op(tag + "rem", "bit.and", tag + "mid", "fraction_mask")
    op("quot", "int.add.checked", "lquot", "rquot")
    op("rem", "int.add.checked", "lrem", "rrem")
    op("carry", "int.shr.checked", "rem", "s48")
    op("answer", "int.add.checked", "quot", "carry")
    op("guard_next", "int.sub.checked", "limit", "answer")
    lines.extend(("  ret(answer)", "end", ""))
    return "\n".join(lines)


if __name__ == "__main__":
    Path(__file__).with_name("theta_mode_q48.hepta").write_text(source())
