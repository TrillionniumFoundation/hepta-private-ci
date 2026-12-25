"""Generate a bounded HIA Q32.32 research-utility selection kernel."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "native"))
from hia_builder import Builder

TARGET = "hia_ndu_budget_select_q32_v1"
MAGIC_IN = int.from_bytes(b"NDU32IN1", "little")
MAGIC_OUT = int.from_bytes(b"NDU32OU1", "little")
HEADER, ROW, OUT_HEADER, OUT_ROW = 320, 128, 128, 96
MAX_Q = 1 << 40
MAX_COEFFICIENT = 65535


def source_text():
    b = Builder()
    b.lines[0] = "hia-asm.v1 hepta.hia.program.v9 ndu_budget_select_q32_v1"
    spec = [("g", "readbuf"), ("out", "mutbuf")]
    c = b.fn(TARGET, spec, ["read", "write", "trap"])
    c["glen"] = b.op("buffer.len", [c["g"]], "usize")
    c["olen"] = b.op("buffer.len", [c["out"]], "usize")
    c = b.guard(b.cmp("ge", c["glen"], b.const(HEADER)), 10, c)

    def sel(test, yes, no):
        return b.op("select", [test, yes, no], yes.typ)

    def load(g, offset, signed=False):
        value = b.load(g, b.const(offset))
        return b.cast(value, "i64") if signed else value

    def bounded(value, nonnegative=False):
        return b.all(b.cmp("ge", value, b.const(0 if nonnegative else -MAX_Q, "i64")),
                     b.cmp("le", value, b.const(MAX_Q, "i64")))

    def digest_words(g, offset):
        return [load(g, offset + j * 8) for j in range(4)]

    def nonzero_digest(words):
        return b.any(*[b.cmp("ne", x, b.const(0, "u64")) for x in words])

    h = [load(c["g"], j * 8) for j in range(40)]
    c["n"] = b.cast(h[2], "usize")
    conditions = [b.cmp("eq", h[j], b.const(v, "u64")) for j, v in
                  [(0, MAGIC_IN), (1, 1), (3, ROW), (4, OUT_ROW), (5, 32), (7, 0), (39, 0)]]
    conditions += [b.cmp("ge", h[2], b.const(1, "u64")),
                   b.cmp("le", h[2], b.const(128, "u64")),
                   b.any(b.cmp("eq", h[6], b.const(7, "u64")),
                         b.cmp("eq", h[6], b.const(15, "u64")))]
    for j in (8, 9, 10, 11):
        conditions.append(b.cmp("le", h[j], b.const(MAX_COEFFICIENT, "u64")))
    for j in (9, 11):
        conditions.append(b.cmp("ge", h[j], b.const(1, "u64")))
    for j in range(12, 22):
        conditions.append(bounded(b.cast(h[j], "i64"), j in (12, 20, 21)))
    conditions.append(bounded(b.cast(h[38], "i64"), True))
    for lo, hi in ((16, 17), (18, 19), (20, 21)):
        conditions.append(b.cmp("le", b.cast(h[lo], "i64"), b.cast(h[hi], "i64")))
    for offset in (176, 208, 240, 272):
        conditions.append(nonzero_digest(digest_words(c["g"], offset)))
    c = b.guard(b.all(*conditions), 11, c)
    c = b.guard(b.all(
        b.cmp("eq", c["glen"], b.add(b.const(HEADER), b.mul(c["n"], b.const(ROW)))),
        b.cmp("eq", c["olen"], b.add(b.const(OUT_HEADER), b.mul(c["n"], b.const(OUT_ROW))))), 12, c)
    common = spec + [("n", "usize")]
    validation = common + [("i", "usize")]
    b.jump("validate_loop", [c[k] for k, _ in common] + [b.const(0)])
    c = b.block("validate_loop", validation)
    b.branch(b.cmp("lt", c["i"], c["n"]), "validate_row", list(c.values()),
             "validated", [c[k] for k, _ in common])
    c = b.block("validate_row", validation)
    at = b.add(b.const(HEADER), b.mul(c["i"], b.const(ROW)))
    row = [b.load(c["g"], at, 8 * j) for j in range(16)]
    numbers = [b.cast(row[j], "i64") for j in range(4, 12)]
    checks = [bounded(x, j >= 4) for j, x in enumerate(numbers)]
    checks += [b.cmp("le", numbers[j], numbers[j + 1]) for j in (0, 2, 4, 6)]
    checks += [nonzero_digest(row[:4]),
               b.any(*[b.cmp("ne", row[j], load(c["g"], 240 + 8 * j)) for j in range(4)]),
               b.cmp("le", row[12], b.const(15, "u64")),
               b.cmp("eq", row[13], b.add(b.cast(c["i"], "u64"), b.const(1, "u64"))),
               b.cmp("eq", row[14], b.const(0, "u64")),
               b.cmp("eq", row[15], b.const(0, "u64"))]
    b.branch(b.all(*checks), "duplicate_start", list(c.values()), "bad_row", [c["i"]])
    # Raw-wire callers cannot give one parameter identity conflicting rows.
    # Check every earlier identity before any output store, including a final
    # or non-adjacent duplicate. At most 128 candidates keep this bounded.
    c = b.block("duplicate_start", validation)
    duplicate = validation + [("j", "usize")]
    b.jump("duplicate_loop", list(c.values()) + [b.const(0)])
    c = b.block("duplicate_loop", duplicate)
    b.branch(b.cmp("lt", c["j"], c["i"]), "duplicate_check", list(c.values()),
             "validate_next", [c[k] for k, _ in validation])
    c = b.block("duplicate_check", duplicate)
    current_at = b.add(b.const(HEADER), b.mul(c["i"], b.const(ROW)))
    previous_at = b.add(b.const(HEADER), b.mul(c["j"], b.const(ROW)))
    different = b.any(*[b.cmp("ne", b.load(c["g"], current_at, 8 * j),
                             b.load(c["g"], previous_at, 8 * j)) for j in range(4)])
    b.branch(different, "duplicate_next", list(c.values()), "bad_row", [c["i"]])
    c = b.block("duplicate_next", duplicate)
    b.jump("duplicate_loop", [c[k] for k, _ in validation] + [b.add(c["j"], b.const(1))])
    c = b.block("validate_next", validation)
    b.jump("validate_loop", [c[k] for k, _ in common] + [b.add(c["i"], b.const(1))])
    c = b.block("validated", common)
    apply = common + [("i", "usize"), ("best", "u64"), ("score", "i64"), ("eligible", "u64")]
    b.jump("apply_loop", [c[k] for k, _ in common] +
           [b.const(0), b.const(0, "u64"), b.const(0, "i64"), b.const(0, "u64")])
    c = b.block("apply_loop", apply)
    finish = common + [("best", "u64"), ("score", "i64"), ("eligible", "u64")]
    b.branch(b.cmp("lt", c["i"], c["n"]), "apply_row", list(c.values()),
             "finish", [c[k] for k, _ in finish])
    c = b.block("apply_row", apply)
    at = b.add(b.const(HEADER), b.mul(c["i"], b.const(ROW)))
    row = [b.load(c["g"], at, 8 * j) for j in range(16)]
    x = [b.cast(row[j], "i64") for j in range(4, 12)]
    dm = b.binary("int.sub.checked", x[0], load(c["g"], 136, True))
    dr = b.binary("int.sub.checked", x[3], load(c["g"], 144, True))
    dc = b.binary("int.sub.checked", x[5], load(c["g"], 160, True))

    def ceil_product(value, numerator, denominator):
        product = b.mul(value, numerator)
        quotient = b.binary("int.div.checked", product, denominator)
        remainder = b.binary("int.rem.checked", product, denominator)
        # HIA signed division truncates toward zero; for a positive denominator
        # only a positive remainder requires the additional ceiling unit.
        return b.add(quotient, sel(b.cmp("gt", remainder, b.const(0, "i64")),
                                   b.const(1, "i64"), b.const(0, "i64")))

    risk_penalty = ceil_product(dr, load(c["g"], 64, True), load(c["g"], 72, True))
    call_penalty = ceil_product(dc, load(c["g"], 80, True), load(c["g"], 88, True))
    score = b.binary("int.sub.checked", b.binary("int.sub.checked",
                        b.binary("int.sub.checked", dm, risk_penalty), call_penalty), x[7])
    required = load(c["g"], 48)
    refusal = [
        (b.cmp("ne", b.binary("bit.and", row[12], required), required), 1),
        (b.cmp("lt", dm, load(c["g"], 104, True)), 2),
        (b.cmp("gt", dr, load(c["g"], 112, True)), 4),
        (b.cmp("gt", dc, load(c["g"], 120, True)), 8),
        (b.cmp("le", score, load(c["g"], 96, True)), 16),
        (b.cmp("gt", x[7], load(c["g"], 304, True)), 32),
    ]
    reasons = b.const(0, "u64")
    for test, bit in refusal:
        reasons = b.add(reasons, sel(test, b.const(bit, "u64"), b.const(0, "u64")))
    eligible = b.cmp("eq", reasons, b.const(0, "u64"))
    better = b.all(eligible, b.cmp("gt", score, c["score"]))
    dst = b.add(b.const(OUT_HEADER), b.mul(c["i"], b.const(OUT_ROW)))
    output = row[:4] + [row[13], reasons] + [b.cast(y, "u64") for y in
               (score, dm, dr, dc, risk_penalty, call_penalty)]
    for j, value in enumerate(output):
        b.op("buffer.store.u64.le", [c["out"], b.add(dst, b.const(8 * j)), value])
    b.jump("apply_loop", [c[k] for k, _ in common] + [b.add(c["i"], b.const(1)),
           sel(better, row[13], c["best"]), sel(better, score, c["score"]),
           b.add(c["eligible"], sel(eligible, b.const(1, "u64"), b.const(0, "u64")))])
    c = b.block("finish", finish)
    header = [b.const(MAGIC_OUT, "u64"), b.const(1, "u64"), b.cast(c["n"], "u64"),
              c["best"], b.cast(c["score"], "u64"), c["eligible"],
              b.const(OUT_ROW, "u64"), b.const(32, "u64")]
    header += digest_words(c["g"], 176) + digest_words(c["g"], 208)
    for j, value in enumerate(header):
        b.op("buffer.store.u64.le", [c["out"], b.const(j * 8), value])
    b.ret(b.const(0, "u32"))
    c = b.block("bad_row", [("i", "usize")])
    b.ret(b.add(b.cast(c["i"], "u32"), b.const(1000, "u32")))
    b.end()
    return "\n".join(b.lines) + "\n"


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(source_text())
