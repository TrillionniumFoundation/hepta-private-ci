"""Fixed HIA numeric profile: probability guards, F32 consumption and entrypoint."""

import hashlib
from pathlib import Path

from .native_full_math import math_source
from .native_full_ssa import Function, f32_bits


OLD_SOURCE_SHA256 = "ff8b0e022ae146dbf08920e39cf7c48ba4ebbc869c8f087525b2775b52277172"
HEADER = "hia-asm.v1 hepta.hia.program.v9 hcsn_phase4_full_binary64_v1"


def prior_guard_source():
    f = Function("full_valid_p4", ["u64"] * 4, ["bool"])
    checks = [f.compare("le", value, f.real(1.0)) for value in f.args]
    f.branch(f.both(checks), "mass", f.args, "bad")
    f.block("bad")
    f.ret([f.const(False, "bool")])
    prior = f.block("mass", ["u64"] * 4)
    mass = f.call("sum4_64", prior)
    difference = f.call("add64", [mass, f.real(-1.0)])
    absolute = f.op("bit.and", [difference, f.const((1 << 63) - 1)])
    f.ret([f.compare("le", absolute, f.real(1e-12))])
    return f.text()


def sensor_guard_source():
    f = Function("full_valid_sensor", ["readbuf", "usize"], ["bool"])
    data, base = f.args
    values, checks = [], []
    lo, hi = f.const(f32_bits(2 ** -24)), f.const(f32_bits(1 - 2 ** -24))
    for index in range(8):
        at = f.op("int.add.checked", [base, f.const(8 * index, "usize")], ["usize"])
        value = f.op("buffer.load.u64.le", [data, at])
        values.append(value)
        checks.extend([f.compare("ge", value, lo), f.compare("le", value, hi)])
    for left, right in ((0, 1), (2, 3), (4, 5), (6, 7), (0, 6), (2, 4)):
        checks.append(f.compare("eq", values[left], values[right]))
    f.branch(f.both(checks), "complements", values, "bad")
    f.block("bad")
    f.ret([f.const(False, "bool")])
    values = f.block("complements", ["u64"] * 8)
    checks = []
    for phase in range(4):
        neg = f.call("full_lift_f32", [values[phase]])
        pos = f.call("full_lift_f32", [values[phase + 4]])
        checks.append(f.compare("eq", f.call("add64", [neg, pos]), f.real(1.0)))
    f.ret([f.both(checks)])
    return f.text()


def sensor_source():
    f = Function("full_sensor4", ["readbuf", "usize"] + ["u64"] * 5, ["u64"] * 4)
    data, base, code, *prior = f.args
    f.branch(f.compare("eq", code, f.const(1)), "absent", prior,
             "observed", [data, base, code] + prior)
    prior = f.block("absent", ["u64"] * 4)
    f.ret(prior)
    data, base, code, *prior = f.block("observed", ["readbuf", "usize"] + ["u64"] * 5)
    positive = f.compare("eq", code, f.const(2))
    offset = f.op("select", [positive, f.const(32, "usize"), f.const(0, "usize")], ["usize"])
    base = f.op("int.add.checked", [base, offset], ["usize"])
    weighted = []
    for phase in range(4):
        at = f.op("int.add.checked", [base, f.const(phase * 8, "usize")], ["usize"])
        bits = f.op("buffer.load.u64.le", [data, at])
        weighted.append(f.call("mul64", [prior[phase], f.call("full_lift_f32", [bits])]))
    f.ret(weighted)
    return f.text()


def entry_source():
    f = Function("phase_full_step", ["readbuf", "mutbuf"], ["u32"])
    data, output = f.args
    lengths = [f.op("buffer.len", [loan], ["usize"]) for loan in (data, output)]
    valid = f.both([f.compare("eq", lengths[0], f.const(200, "usize")),
                    f.compare("eq", lengths[1], f.const(72, "usize"))])
    f.branch(valid, "domain", [data, output], "bad_shape")
    f.block("bad_shape")
    f.ret([f.const(1, "u32")])
    data, output = f.block("domain", ["readbuf", "mutbuf"])
    prior = [f.load(data, 8 * n) for n in range(4)]
    rate = f.load(data, 32)
    checks = [f.call("full_valid_p4", prior, typ="bool"),
              f.compare("ge", rate, f.const(f32_bits(1e-6))),
              f.compare("le", rate, f.const(f32_bits(1e6)))]
    for base in (40, 104):
        checks.append(f.call("full_valid_sensor", [data, f.const(base, "usize")], typ="bool"))
    for offset in (168, 176):
        checks.append(f.compare("le", f.load(data, offset), f.const(2)))
    for offset in (184, 192):
        checks.append(f.compare("le", f.load(data, offset), f.const(2 ** 53 - 1)))
    f.branch(f.both(checks), "run", [data, output], "bad_domain")
    f.block("bad_domain")
    f.ret([f.const(2, "u32")])
    data, output = f.block("run", ["readbuf", "mutbuf"])
    prior = [f.load(data, 8 * n) for n in range(4)]
    rate = f.call("full_lift_f32", [f.load(data, 32)])
    posterior = f.call("full_propagate4", prior + [rate, f.load(data, 184)], count=4)
    for base, code_at in ((40, 168), (104, 176)):
        posterior = f.call("full_sensor4", [data, f.const(base, "usize"),
                                           f.load(data, code_at)] + posterior, count=4)
    evidence = f.call("sum4_64", posterior)
    posterior = f.call("full_normalize4", posterior, count=4)
    forecast = f.call("full_propagate4", posterior + [rate, f.load(data, 192)], count=4)
    checks = [f.call("full_valid_p4", posterior, typ="bool"),
              f.call("full_valid_p4", forecast, typ="bool"),
              f.compare("gt", evidence, f.const(0)),
              f.compare("le", evidence, f.real(1 + 1e-12))]
    f.branch(f.both(checks), "write", [output] + posterior + [evidence] + forecast,
             "bad_numeric")
    f.block("bad_numeric")
    f.ret([f.const(3, "u32")])
    output, *values = f.block("write", ["mutbuf"] + ["u64"] * 9)
    for index, value in enumerate(values):
        f.op("buffer.store.u64.le", [output, f.const(8 * index, "usize"), value], [])
    f.ret([f.const(0, "u32")])
    return f.text()


def generate_source():
    old = Path(__file__).with_name("phase_step.hepta").read_bytes()
    if hashlib.sha256(old).hexdigest() != OLD_SOURCE_SHA256:
        raise ValueError("the frozen scalar HIA source has changed")
    body = "\n".join(old.decode("ascii").splitlines()[2:]) + "\n"
    return (HEADER + "\n" + body + math_source() + prior_guard_source()
            + sensor_guard_source() + sensor_source() + entry_source())
