"""Author a bounded HIA Core v9 Q24 moving-implicit phase step.

This generator samples the actual physical fields once. The authored native
numerical path contains no Python calls, sigmoid, field oracle or fallback.
"""

import base64
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hcsn_adapter import AnalyticHCSNBank

Q = 1 << 24
NX, NB = 129, 15
STATE_BYTES = 64
ITERATIONS = 32


class Block:
    def __init__(self, name, params):
        self.name, self.params, self.ops = name, params, []
        self.serial = 0

    def emit(self, code, args=(), kind="i64", attrs=None, name=None):
        self.serial += 1
        value = name or f"{self.name}_{self.serial}"
        out = [] if kind is None else [{"name": value, "type": kind}]
        self.ops.append(dict(op=code, args=list(args), out=out, attrs=attrs or {}))
        return value

    def const(self, value, kind="i64"):
        return self.emit("const", kind=kind, attrs={"value": int(value)})

    def cast(self, value, kind, mode="checked"):
        return self.emit("int.cast", [value], kind=kind, attrs={"mode": mode})

    def add(self, a, b):
        return self.emit("int.add.checked", [a, b])

    def sub(self, a, b):
        return self.emit("int.sub.checked", [a, b])

    def mul(self, a, b):
        return self.emit("int.mul.checked", [a, b])

    def div(self, a, b):
        return self.emit("int.div.checked", [a, b])

    def compare(self, code, a, b):
        return self.emit("compare." + code, [a, b], "bool")

    def select(self, condition, yes, no):
        return self.emit("select", [condition, yes, no])

    def require(self, condition):
        # A false domain predicate produces the declared checked divide trap.
        # It runs before any output writes, with no implicit producer optimizer.
        denominator = self.select(condition, self.const(1), self.const(0))
        self.div(self.const(1), denominator)

    def interval(self, value, low, high):
        left, right = self.compare("ge", value, low), self.compare("le", value, high)
        self.require(self.emit("bool.and", [left, right], "bool"))

    def qmul(self, a, b, scale):
        return self.div(self.mul(a, b), scale)

    def qdiv(self, a, b, scale):
        return self.div(self.mul(a, scale), b)

    def load(self, buffer, offset):
        raw = self.emit("buffer.load.u64.le", [buffer, self.const(offset, "usize")], "u64")
        return self.cast(raw, "i64", "wrap")

    def finish(self, term):
        return dict(id=self.name, params=[dict(name=n, type=t) for n, t in self.params],
                    ops=self.ops, term=term)


def table_fields(block, table, x, boundary, profile):
    q, zero = block.const(Q), block.const(0)
    lo, hi, upper = [block.const(profile[k]) for k in ("boundary_low_q24", "boundary_high_q24", "upper_q24")]
    clipped = block.select(block.compare("lt", x, boundary), boundary, x)
    clipped = block.select(block.compare("gt", clipped, upper), upper, clipped)
    # Direct scaled coordinate division avoids an intermediate rounded fraction.
    pc = block.qdiv(block.mul(block.sub(clipped, boundary), block.const(NX - 1)), block.sub(upper, boundary), q)
    bc = block.qdiv(block.mul(block.sub(boundary, lo), block.const(NB - 1)), block.sub(hi, lo), q)
    pi, bi = block.div(pc, q), block.div(bc, q)
    pi = block.select(block.compare("gt", pi, block.const(NX - 2)), block.const(NX - 2), pi)
    bi = block.select(block.compare("gt", bi, block.const(NB - 2)), block.const(NB - 2), bi)
    pt, bt = block.sub(pc, block.mul(pi, q)), block.sub(bc, block.mul(bi, q))
    block.interval(pt, zero, q)
    block.interval(bt, zero, q)
    cell_offset = block.mul(block.add(block.mul(bi, block.const(NX)), pi), block.const(16))
    q_unsigned = block.const(Q, "u64")

    def sample(offset):
        index = block.cast(block.add(cell_offset, block.const(offset)), "usize")
        raw = block.emit("buffer.load.u64.le", [table, index], "u64")
        block.emit("int.sub.checked", [q_unsigned, raw], "u64")
        return block.cast(raw, "i64")

    def lerp(a, b, t):
        return block.div(block.add(block.mul(a, block.sub(q, t)), block.mul(b, t)), q)

    result = []
    for channel in (0, 8):
        lower = lerp(sample(channel), sample(channel + 16), pt)
        higher = lerp(sample(channel + NX * 16), sample(channel + (NX + 1) * 16), pt)
        result.append(lerp(lower, higher, bt))
    return result


def program(profile):
    parameters = [("table", "readbuf"), ("state", "mutbuf"), ("drive", "i64"), ("target", "i64")]
    entry = Block("entry", parameters)
    for buffer, expected in (("table", profile["table_bytes"]), ("state", STATE_BYTES)):
        size = entry.emit("buffer.len", [buffer], "usize")
        wanted = entry.const(expected, "usize")
        entry.emit("int.sub.checked", [size, wanted], "usize")
        entry.emit("int.sub.checked", [wanted, size], "usize")
    x, v, b = [entry.load("state", offset) for offset in (0, 8, 16)]
    q = entry.const(Q)
    lo, hi = entry.const(profile["boundary_low_q24"]), entry.const(profile["boundary_high_q24"])
    low_state, high_state = entry.const(-32 * Q), entry.const(32 * Q)
    for value in (x, v):
        entry.interval(value, low_state, high_state)
    for value in (b, "target"):
        entry.interval(value, lo, hi)
    entry.interval("drive", entry.const(-8 * Q), entry.const(8 * Q))
    h, den, d, alpha = [entry.const(profile[k]) for k in ("h_q24", "den_q24", "d_q24", "alpha_q24")]
    bn = entry.add(b, entry.qmul(alpha, entry.sub("target", b), q))
    rhs = entry.sub(entry.add(x, entry.qmul(h, "drive", q)), entry.qdiv(entry.qmul(h, v, q), den, q))
    # Conservative normalized-field bracket, widened by eight integer units.
    low = entry.sub(entry.qdiv(entry.sub(rhs, entry.qmul(h, entry.const(2 * Q), q)), d, q), entry.const(8))
    high = entry.add(entry.qdiv(rhs, d, q), entry.const(8))
    start_args = ["table", "state", v, bn, rhs, low, high, entry.const(0)]
    entry_data = entry.finish({"op": "jump", "target": "solve", "args": start_args})

    solve_parameters = [("lt", "readbuf"), ("ls", "mutbuf"), ("lv", "i64"),
                        ("lb", "i64"), ("rhs", "i64"), ("low", "i64"),
                        ("high", "i64"), ("iteration", "i64")]
    solve = Block("solve", solve_parameters)
    mid = solve.div(solve.add("low", "high"), solve.const(2))
    call, risk = table_fields(solve, "lt", mid, "lb", profile)
    q, h, d = [solve.const(value) for value in (Q, profile["h_q24"], profile["d_q24"])]
    residual = solve.sub(solve.add(solve.qmul(d, mid, q), solve.qmul(h, solve.add(call, risk), q)), "rhs")
    nonnegative = solve.compare("ge", residual, solve.const(0))
    lower = solve.select(nonnegative, "low", mid)
    higher = solve.select(nonnegative, mid, "high")
    iteration = solve.add("iteration", solve.const(1))
    more = solve.compare("lt", iteration, solve.const(ITERATIONS))
    solve_data = solve.finish({"op": "branch", "cond": more,
                               "then": {"target": "solve", "args": ["lt", "ls", "lv", "lb", "rhs", lower, higher, iteration]},
                               "else": {"target": "done", "args": ["ls", "lv", "lb", mid, call, risk, residual, iteration]}})

    done = Block("done", [("output", "mutbuf"), ("old_v", "i64"), ("new_b", "i64"),
                          ("new_x", "i64"), ("call", "i64"), ("risk", "i64"),
                          ("residual", "i64"), ("count", "i64")])
    q, heps, den = [done.const(value) for value in (Q, profile["heps_q24"], profile["den_q24"])]
    vn = done.qdiv(done.add("old_v", done.qmul(heps, "new_x", q)), den, q)
    for value in ("new_x", vn):
        done.interval(value, done.const(-32 * Q), done.const(32 * Q))
    done.interval("residual", done.const(-32), done.const(32))
    margin = done.sub("new_x", "new_b")
    fields = ["new_x", vn, "new_b", margin, "call", "risk", "residual", "count"]
    for offset, value in enumerate(fields):
        encoded = done.cast(value, "u64", "wrap")
        done.emit("buffer.store.u64.le", ["output", done.const(offset * 8, "usize"), encoded], kind=None)
    result = done.const(0, "u32")
    done_data = done.finish({"op": "ret", "values": [result]})
    return {"schema": "hepta.hia.program.v9", "module": "hcsn_q24_moving_implicit_phase",
            "functions": [{"name": "phase_step", "params": [dict(name=n, type=t) for n, t in parameters],
                           "returns": ["u32"], "effects": ["read", "write", "trap"],
                           "entry": "entry", "blocks": [entry_data, solve_data, done_data]}]}


def build(directory):
    directory.mkdir(parents=True, exist_ok=True)
    bank = AnalyticHCSNBank(risk_weight=1.0, dt=0.1)
    operator = bank.operator
    low, high = operator.phase.boundary_box
    loq, hiq = math.ceil(low * Q), math.floor(high * Q)
    profile = {"schema": "hepta.hcsn.native-phase-profile.v1", "q_fractional_bits": 24,
               "position_points": NX, "boundary_points": NB, "iterations": ITERATIONS,
               "boundary_low_q24": loq, "boundary_high_q24": hiq,
               "upper_q24": round(operator.phase.model.upper * Q),
               "h_q24": round(operator.h * Q), "den_q24": round(operator.constants["denominator"] * Q),
               "d_q24": round(operator.constants["d"] * Q), "alpha_q24": round(operator.constants["alpha"] * Q),
               "heps_q24": round(operator.h * operator.phase.epsilon * Q),
               "risk_weight": 1.0, "restoring_weight": 1.0,
               "state_abs_limit": 32, "drive_abs_limit": 8,
               "integer_division": "signed truncation toward zero; unsigned table lerps floor",
               "target_input": "physical boundary, preprocessed by caller; no native sigmoid",
               "state_layout": ["x", "v", "b", "margin", "call", "risk", "root_residual_q24", "iterations"],
               "state_bytes": STATE_BYTES,
               "reset_semantics": "reset/refractory-corrected Risk table; no hard phase reset",
               "source_configuration": operator.configuration()}
    boundaries = np.linspace(loq / Q, hiq / Q, NB)
    fractions = np.linspace(0, 1, NX)
    x = boundaries[:, None] + fractions[None, :] * (operator.phase.model.upper - boundaries[:, None])
    call, risk = bank.channels(x, boundaries[:, None])
    fields = np.stack((call, risk), axis=-1)
    if np.any(fields < -4 * np.finfo(float).eps) or np.any(fields > 1 + 4 * np.finfo(float).eps):
        raise ArithmeticError("physical field is outside the declared table domain")
    values = np.rint(np.clip(fields, 0, 1) * Q).astype("<u8")
    data = values.tobytes()
    profile["table_bytes"] = len(data)
    profile["table_sha256"] = hashlib.sha256(data).hexdigest()
    profile["table_source_range_roundoff"] = float(max(0.0, np.max(fields) - 1, -np.min(fields)))
    core = program(profile)
    (directory / "phase_step.core.json").write_text(json.dumps(core, separators=(",", ":")))
    (directory / "profile.json").write_text(json.dumps(profile, indent=2) + "\n")
    (directory / "field_table.u64le.base64").write_text(base64.b64encode(data).decode() + "\n")

    middle = (loq + hiq) // 2
    cases = []
    scenarios = [(0, 0, middle, 0, middle),
                 (round(0.8 * Q), round(-0.2 * Q), loq, round(1.4 * Q), hiq),
                 (round(-1.1 * Q), round(0.3 * Q), hiq, round(-0.7 * Q), loq)]
    for sx, sv, sb, drive, target in scenarios:
        state = struct.pack("<8q", sx, sv, sb, 0, 0, 0, 0, 0)
        cases.append({"function": "phase_step", "arguments": [{"bytes_hex": data.hex()}, {"bytes_hex": state.hex()}, drive, target],
                      "expected": {"status": "returned", "values": [0]}})
    state = struct.pack("<8q", 0, 0, middle, 0, 0, 0, 0, 0)
    cases.append({"function": "phase_step", "arguments": [{"bytes_hex": ""}, {"bytes_hex": state.hex()}, 0, middle],
                  "expected": {"status": "trapped"}})
    # One complete physical table snapshot occupies 61,920 hex characters.
    # Keep this UTF-8 retained workload below the exact 65,536-character contract.
    # Complete long trajectories are checked separately on the identical ELF.
    workload = {"schema": "hepta.hia.agent.workload.v2", "foreign_buffer_exports": [{"function": "phase_step", "max_buffer_bytes": 1048576}],
                "cases": [cases[0], cases[-1]], "warmup_iterations": 0, "repetitions": 1}
    (directory / "workload.json").write_text(json.dumps(workload, separators=(",", ":")))
    result = {"source_sha256": hashlib.sha256((directory / "phase_step.core.json").read_bytes()).hexdigest(),
              "table_sha256": profile["table_sha256"], "table_bytes": len(data),
              "operations": sum(len(b["ops"]) for b in core["functions"][0]["blocks"]),
              "workload_bytes": (directory / "workload.json").stat().st_size}
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    build(Path(__file__).parent)
