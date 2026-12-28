"""Emit fixed-frame validators. The caller admits buffer lengths before loads."""
from emitter import Function
from wire import Q, MAX_WORD, INPUT_MAGIC, STATE_MAGIC, BIRTH, ADVANCE, READ
from wire import TRANSITION, COUNTER, FULL


def load(f, source, offset, *, signed=False):
    if type(offset) is int:
        offset = f.const(offset)
    return f.load_int(source, offset) if signed else f.load_word(source, offset)


def all_zero(f, values):
    return f.conjunction(f.compare("eq", x, f.const(0)) for x in values)


def either(f, a, b):
    return f.op("bool", f"bool.or({a},{b})")


def within(f, value, low, high, kind="u64"):
    return f.conjunction([
        f.compare("ge", value, f.const(low, kind)),
        f.compare("le", value, f.const(high, kind)),
    ])


def scalar_function():
    f = Function("scalar_ok", ["readbuf"], "u64")
    source = f.args[0]
    header = (int.from_bytes(INPUT_MAGIC, "little"), 1, 1, 8, 1, 1, 24, 1)
    checks = [f.compare("eq", load(f, source, i), f.const(x)) for i, x in enumerate(header)]
    for start in (8, 12, 16, 20):
        value = load(f, source, start)
        for i in range(start + 1, start + 4):
            value = f.calc("bit.or", value, load(f, source, i), kind="u64")
        checks.append(f.compare("ne", value, f.const(0)))
    checks += [
        within(f, load(f, source, 24), 1, 3),
        within(f, load(f, source, 26), 0, 9),
        all_zero(f, [load(f, source, i) for i in (27, 30, 31)]),
        within(f, load(f, source, 28, signed=True), -Q // 4, Q // 4, "i64"),
        within(f, load(f, source, 29, signed=True), -Q, Q, "i64"),
    ]
    for i, value in enumerate((int.from_bytes(STATE_MAGIC, "little"), 1, 1)):
        checks.append(f.compare("eq", load(f, source, 32 + i), f.const(value)))
    for offset, limit in ((35, 128), (36, 136), (37, 8), (38, 7), (39, 7)):
        checks.append(within(f, load(f, source, offset), 0, limit))
    for j in range(8):
        base = 40 + 8 * j
        for offset, limit in ((0, 8), (1, 128), (3, 128), (4, 16), (6, 2)):
            checks.append(within(f, load(f, source, base + offset), 0, limit))
        retirement = load(f, source, base + 2)
        checks.append(either(f, f.compare("le", retirement, f.const(128)),
                             f.compare("eq", retirement, f.const(MAX_WORD))))
        checks += [
            within(f, load(f, source, base + 5, signed=True), -Q - 2, Q + 2, "i64"),
            f.compare("eq", load(f, source, base + 7), f.const(0)),
        ]
    f.ret(f.select(f.conjunction(checks), f.const(1), f.const(0), kind="u64"))
    return f


def slot_function():
    """Internal j is one of the eight literal indices; scalar_ok already passed."""
    f = Function("slot_ok", ["readbuf", "u64"], "u64")
    source, j = f.args
    v = load(f, source, 37)
    f.branch(f.compare("lt", j, v), "b_used", [source, j], "b_empty", [source, j])
    source, j = f.block("b_empty", ["readbuf", "u64"])
    base = f.calc("int.add.checked", f.const(40),
                  f.calc("int.mul.checked", j, f.const(8), kind="u64"), kind="u64")
    empty = [load(f, source, f.calc("int.add.checked", base, f.const(k), kind="u64"))
             for k in range(8)]
    f.ret(f.select(all_zero(f, empty), f.const(1), f.const(0), kind="u64"))
    source, j = f.block("b_used", ["readbuf", "u64"])
    f.branch(f.compare("eq", j, f.const(0)), "b_active", [source],
             "b_retired", [source, j])
    source, = f.block("b_active", ["readbuf"])
    birth, t = load(f, source, 41), load(f, source, 35)
    f.branch(f.compare("le", birth, t), "b_active_safe", [source], "b_bad", [])
    source, = f.block("b_active_safe", ["readbuf"])
    birth, t, count = (load(f, source, k) for k in (41, 35, 44))
    v, age, e = load(f, source, 37), load(f, source, 43), load(f, source, 45)
    checks = [
        f.compare("eq", load(f, source, 40), v),
        f.compare("eq", load(f, source, 42), f.const(MAX_WORD)),
        f.compare("eq", age, f.const(0)),
        f.compare("eq", count, f.calc("int.sub.checked", t, birth, kind="u64")),
        f.compare("eq", load(f, source, 46), f.const(1)),
        either(f, f.compare("ne", count, f.const(0)), f.compare("eq", e, f.const(0))),
        either(f, f.compare("ne", v, f.const(1)), f.compare("eq", birth, f.const(0))),
    ]
    f.ret(f.select(f.conjunction(checks), f.const(1), f.const(0), kind="u64"))
    source, j = f.block("b_retired", ["readbuf", "u64"])
    base = f.calc("int.add.checked", f.const(40),
                  f.calc("int.mul.checked", j, f.const(8), kind="u64"), kind="u64")
    birth = load(f, source, f.calc("int.add.checked", base, f.const(1), kind="u64"))
    retire = load(f, source, f.calc("int.add.checked", base, f.const(2), kind="u64"))
    t = load(f, source, 35)
    bounds = f.conjunction([f.compare("le", birth, retire), f.compare("le", retire, t)])
    f.branch(bounds, "b_retired_safe", [source, j], "b_bad", [])
    source, j = f.block("b_retired_safe", ["readbuf", "u64"])
    base = f.calc("int.add.checked", f.const(40),
                  f.calc("int.mul.checked", j, f.const(8), kind="u64"), kind="u64")
    fields = [load(f, source, f.calc("int.add.checked", base, f.const(k), kind="u64"))
              for k in range(8)]
    version, birth, retire, age, count, _, kind, _ = fields
    previous = f.calc("int.sub.checked", j, f.const(1), kind="u64")
    previous_birth = load(f, source, f.calc("int.add.checked", f.const(41),
        f.calc("int.mul.checked", previous, f.const(8), kind="u64"), kind="u64"))
    t, v = load(f, source, 35), load(f, source, 37)
    checks = [
        f.compare("eq", version, f.calc("int.sub.checked", v, j, kind="u64")),
        f.compare("eq", kind, f.const(2)),
        f.compare("ge", count, f.const(1)),
        f.compare("eq", count, f.calc("int.sub.checked", retire, birth, kind="u64")),
        f.compare("eq", age, f.calc("int.sub.checked", t, retire, kind="u64")),
        f.compare("eq", previous_birth, retire),
        either(f, f.compare("ne", version, f.const(1)), f.compare("eq", birth, f.const(0))),
    ]
    f.ret(f.select(f.conjunction(checks), f.const(1), f.const(0), kind="u64"))
    f.block("b_bad", []); f.ret(f.const(0))
    return f


def state_function():
    f = Function("state_ok", ["readbuf"], "u64")
    source = f.args[0]
    f.branch(f.compare("eq", load(f, source, 37), f.const(0)),
             "b_genesis", [source], "b_used", [source])
    source, = f.block("b_genesis", ["readbuf"])
    f.ret(f.select(all_zero(f, [load(f, source, i) for i in range(35, 104)]),
                   f.const(1), f.const(0), kind="u64"))
    source, = f.block("b_used", ["readbuf"])
    t, revision, v, retained, total = [load(f, source, i) for i in range(35, 40)]
    retired = f.calc("int.sub.checked", v, f.const(1), kind="u64")
    checks = [
        f.compare("eq", retained, retired), f.compare("eq", total, retired),
        f.compare("eq", revision, f.calc("int.add.checked", v, t, kind="u64")),
    ]
    count_sum = f.const(0)
    for j in range(8):
        checks.append(f.compare("eq", f.call("slot_ok", source, f.const(j), kind="u64"),
                                f.const(1)))
        count_sum = f.calc("int.add.checked", count_sum, load(f, source, 44 + 8 * j),
                           kind="u64")
    checks.append(f.compare("eq", t, count_sum))
    f.ret(f.select(f.conjunction(checks), f.const(1), f.const(0), kind="u64"))
    return f


def transition_function():
    f = Function("transition_status", ["readbuf"], "u64")
    source = f.args[0]
    op, expected, target = [load(f, source, i) for i in (24, 25, 26)]
    b, g = load(f, source, 28), load(f, source, 29)
    revision, v, count = [load(f, source, i) for i in (36, 37, 44)]
    is_birth = f.compare("eq", op, f.const(BIRTH))
    wanted = f.select(is_birth, f.calc("int.add.checked", v, f.const(1), kind="u64"),
                      v, kind="u64")
    checks = [
        f.compare("eq", expected, revision), f.compare("eq", target, wanted),
        either(f, f.compare("ne", op, f.const(BIRTH)), all_zero(f, [b, g])),
        either(f, f.compare("ne", op, f.const(ADVANCE)), f.compare("eq", g, f.const(0))),
        either(f, f.compare("ne", op, f.const(READ)), f.compare("eq", b, f.const(0))),
        either(f, f.compare("ne", v, f.const(0)), is_birth),
        either(f, f.compare("ne", op, f.const(BIRTH)),
               either(f, f.compare("eq", v, f.const(0)), f.compare("ge", count, f.const(1)))),
    ]
    f.branch(f.conjunction(checks), "b_limit", [source], "b_bad", [])
    source, = f.block("b_limit", ["readbuf"])
    op, t, revision, count = [load(f, source, i) for i in (24, 35, 36, 44)]
    allowed = f.conjunction([
        either(f, f.compare("eq", op, f.const(READ)), f.compare("lt", revision, f.const(136))),
        either(f, f.compare("ne", op, f.const(ADVANCE)), f.conjunction([
            f.compare("lt", count, f.const(16)), f.compare("lt", t, f.const(128))
        ])),
    ])
    f.branch(allowed, "b_capacity", [source], "b_over", [])
    source, = f.block("b_capacity", ["readbuf"])
    full = f.conjunction([f.compare("eq", load(f, source, 24), f.const(BIRTH)),
                          f.compare("eq", load(f, source, 37), f.const(8))])
    f.ret(f.select(full, f.const(FULL), f.const(0), kind="u64"))
    f.block("b_bad", []); f.ret(f.const(TRANSITION))
    f.block("b_over", []); f.ret(f.const(COUNTER))
    return f
