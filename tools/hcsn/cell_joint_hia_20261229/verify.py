"""One CPU-only native HIA event, exact fixed-point checks and real-flow enclosures."""
import ctypes as C
from functools import lru_cache
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import tempfile

Q, M, D = 1 << 30, 1 << 20, 1 << 27
R, BIAS = 1 << 24, 3 << 24
INIT = (Q // 2,) * 8
EMIT = "c9f20e5f71a014c2ce77dc2f023e659d20631e64ffe41ea82b9e899ec14a0cda"
ROWS = "e8b0ec7d58234d3fc4f39441b7b53b701f6cbbfdeffac2009507ed7cae0cfc0c"
ASM = "495f5b8a1a0ca59342681ff4ae5becdc08d218dffdda6cd5cd5355f051c4cefa"
DLL = "dc2bfefb95820e9920e97b21cc7f658a77cd25009aba9fc8ac3f3890d4ff0542"
CORE = "744ccfe8fe26ce37b3dd49dd22a242531fcd68fe8b69e7be675875335cd19320"
SCHEMA = "hepta.hcsn.cell_joint.native_check.v1"
WIRE = struct.Struct("<9Q")
SENTINEL = bytes([165]) * WIRE.size


def need(cond, name):
    if not cond:
        raise ValueError(name)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def table(data):
    need(digest(data) == ROWS, "weight file")
    raw = re.findall(rb"^    \[([0-9, ]+)\],$", data, re.M)
    rows = tuple(tuple(map(int, row.split(b", "))) for row in raw)
    need(len(rows) == 514, "row count")
    for r in rows:
        need(len(r) == 5 and min(r) >= 0, "coefficient")
        need(max(sum(r[:3]), sum(r[3:])) <= Q - 3, "simplex")
    return rows


def pack(rows):
    return b"".join(struct.pack("<5Q", *r) for r in rows)


def check_event(drive, state):
    need(type(drive) is int and -D <= drive <= D, "signed Q24 drive")
    need(type(state) is tuple and len(state) == 8 and
         all(type(x) is int and 0 <= x <= Q for x in state), "Q30 state")


class Native:
    """Use only a locally built pinned HIA binary and preverified immutable bank."""

    def __init__(self, weights, src, dest):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        self.bank = pack(table(weights))
        need(digest(src) == ASM and not dest.exists(), "assembly or destination")
        info = build_core(assemble_program(src), dest, backend="native", kind="shared",
                          foreign_buffer_exports=(("event_step", 20560),))
        need(info["ok"] and info["core_sha256"] == CORE and
             info["artifact_sha256"] == digest(dest.read_bytes()) == DLL, "native artifact")
        self.build = {k: info[k] for k in ("target", "profile", "implementation_sha256",
                                          "artifact_sha256", "artifact_bytes", "core_sha256",
                                          "machine_text_bytes")}
        self.fn = C.CDLL(str(dest.resolve())).event_step
        self.fn.argtypes = [C.c_void_p, C.c_uint64] * 3
        self.fn.restype = C.c_uint32

    def _controlled(self, bank, frame, n=72):
        # Test-only ABI entry. Separate Python-owned buffers, exact allocated lengths.
        need(type(bank) is bytes and type(frame) is bytes and
             0 < len(bank) <= 20560 and 0 < len(frame) <= 72 and 0 < n <= 72, "extent")
        result = C.create_string_buffer(SENTINEL[:n], n)
        rc = self.fn(bank, len(bank), frame, len(frame), result, n)
        if rc:
            need(rc == 1 and result.raw == SENTINEL[:n], "rejected frame wrote output")
            return None
        decoded = WIRE.unpack(result.raw)
        return decoded[:8], decoded[8] - BIAS

    def event(self, drive, state=INIT):
        check_event(drive, state)
        result = self._controlled(self.bank, WIRE.pack(drive + D, *state))
        need(result is not None, "HIA rejection")
        s, score = result
        need(all(0 <= x <= Q for x in s) and abs(score) <= BIAS, "native result")
        return s, score


def half_up(x, scale):
    q, r = divmod(x, scale)
    return q + (2 * r >= scale)


def coeff(rows, clock, drive):
    # Upper endpoint is the final knot itself. No read of the next clock.
    j, f = divmod(D + drive, M)
    j += 257 * clock
    if f == 0:
        return rows[j]
    return tuple(a + half_up((b - a) * f, M) for a, b in zip(rows[j], rows[j + 1]))


def project(s):
    z = 3 * (s[0] - s[2] + s[4] - s[6])
    return (1 if z >= 0 else -1) * (abs(z) // 128)


def exact(rows, drive, state):
    out = []
    for i in range(0, 8, 2):
        b, u = state[i:i+2]
        a, x, c, h, j = coeff(rows, i // 4, drive if i % 4 == 0 else -drive)
        out.extend((c + half_up(a * b + x * u, Q), j + half_up(h * u, Q)))
    return tuple(out), project(out)


# Integer interval arithmetic. Bounds always point outward by construction.
P = 10 ** 48
DISPLAY = 10 ** 15


class I:
    __slots__ = ("lo", "hi")

    def __init__(self, lo, hi):
        need(type(lo) is int and type(hi) is int and lo <= hi, "enclosure")
        self.lo = lo
        self.hi = hi

    def __add__(self, y):
        y = value(y)
        return I(self.lo + y.lo, self.hi + y.hi)

    __radd__ = __add__

    def __neg__(self):
        return I(-self.hi, -self.lo)

    def __sub__(self, y):
        return self + (-y)

    def __rsub__(self, y):
        return (-self) + y

    def __mul__(self, y):
        if type(y) is int and y >= 0:
            return I(self.lo * y, self.hi * y)
        y = value(y)
        v = (self.lo*y.lo, self.hi*y.lo, self.lo*y.hi, self.hi*y.hi)
        return I(min(v) // P, -(-max(v) // P))

    __rmul__ = __mul__

    def __truediv__(self, y):
        if type(y) is int and y > 0:
            return I(self.lo // y, -(-self.hi // y))
        y = value(y)
        if y.hi < 0:
            return (-self) / (-y)
        need(y.lo > 0, "nonzero denominator")
        return self * I(P * P // y.hi, -(-(P * P) // y.lo))

    def magnitude(self):
        return max(abs(self.lo), abs(self.hi))


def value(x):
    if isinstance(x, I):
        return x
    need(type(x) is int, "integer constant")
    return I(x * P, x * P)


def negexp(x):
    need(0 <= x.lo <= x.hi <= 2 * P, "Taylor domain")
    term = acc = value(1)
    # At order 46 the even partial sum is an upper bound, order 47 a lower bound.
    for j in range(1, 47):
        term = (-term * x) / j
        acc = acc + term
    return I((acc - (term * x) / 47).lo, acc.hi)


@lru_cache(maxsize=4096)
def flow(clock, drive):
    # Analytic solution of u' = 1/2 - rate*u, b' = -3/4*(b-C) + 3/16*hit*u.
    t = value(91) / 100 if clock == 0 else value(27) / 200
    z = value(33) / 40 - value(drive) / (20 * R)
    e = negexp(z)
    e2 = e * e
    e3, e4 = e * e2, e2 * e2
    c0 = (469 * (2 - 3*e + e3) / 2474 + 2944 * (3 - 4*e + e4) / 11133
          + 640 * (z*e4 - 1 + e) / 3711)
    p0 = (1 + 3*z) * e3
    baseline = (3*c0 + 9*p0) / 16
    hit = (5 + 4*z) * e2 / 8
    lam = hit + value(1)/2
    k = value(3)/4
    a = negexp(k * t)
    h = negexp(lam * t)
    # For the tested drives the enclosing denominator excludes zero.
    x = (3 * hit / 16) * (a - h) / (lam - k)
    c = (1 - a) * baseline + ((1 - a) * hit / 4 - x) / (lam * 2)
    j = (1 - h) / (lam * 2)
    return a, x, c, h, j


def ceil_scaled(n, unit=P):
    return -(-(n * DISPLAY) // unit)


def verify_knots(rows):
    err = [0] * 5
    for j, row in enumerate(rows):
        weights = flow(j // 257, (j % 257 - 128) * M)
        for k, (x, y) in enumerate(zip(weights, row)):
            err[k] = max(err[k], (x * Q - y).magnitude())
    need(max(err) * 2 < P, "knot nearest rounding")
    return [ceil_scaled(x) for x in err]


def envelope():
    # Conservative rational suprema, valid even at lam == 3/4 by ODE variation.
    h0, h1, h2 = F(3, 8), F(53, 100), F(5, 8)
    k, g = F(3, 4), F(3, 16)
    c2 = F(7, 5)
    report = []
    bounds = []
    for t in (F(91, 100), F(27, 200)):
        u2 = h2*t + (h1*t)**2
        b2 = k*t*c2 + g*(u2 + h0*(h2*t*t/2 + h1*h1*t**3/3))
        rho = max(1/(1+k*t) + g*h0*t, 1/(1+t/2))
        need(0 < rho < 1, "contraction")
        radius = max(b2, u2) / (8 * 320**2) + F(7, 2*Q)
        bound = radius/(1-rho)
        bounds.append(bound)
        report.append(dict(t=str(t), rho=str(rho), b_zz=str(b2), u_zz=str(u2),
                           local=ceil_scaled(radius, 1), all_steps=ceil_scaled(bound, 1)))
    return dict(clocks=report, all_scores=ceil_scaled(3*sum(bounds) + F(1, R), 1))


def propagated(drive, past):
    out = []
    for i in range(4):
        a, x, c, h, j = flow(i // 2, (-1 if i % 2 else 1) * drive)
        b, u = past[2*i:2*i+2]
        out.extend((a*b + x*u + c, h*u + j))
    return tuple(out), 3*(out[0] - out[2] + out[4] - out[6])/2


def stress(kernel, rows):
    # Successful calls bind raw little-endian final states and projected outputs.
    h = hashlib.sha256()
    count = 0

    def case(d, before):
        nonlocal count
        out = kernel.event(d, before)
        need(out == exact(rows, d, before), "native/integer stress")
        h.update(struct.pack("<i8I8Ii", d, *before, *out[0], out[1]))
        count += 1
        return out

    # Include both ends, every interval and both sides of coefficient ties.
    grid = sorted({j*M + f for j in range(-128, 129)
                   for f in (0, 1, M//2-1, M//2, M//2+1, M-1)
                   if -D <= j*M + f <= D})
    for d in grid:
        for state in ((0,)*8, (Q,)*8, (0, Q)*4, (Q, 0)*4, INIT):
            case(d, state)
    x = 1234567

    def sample(limit):
        nonlocal x
        x = (1664525*x + 1013904223) % (1 << 32)
        return x % limit

    for _ in range(2048):
        state = tuple(sample(Q+1) for _ in range(8))
        drive = sample(2*D + 1) - D
        s, y = case(drive, state)

        def flip(p):
            return p[2:4] + p[:2] + p[6:] + p[4:6]

        need(case(-drive, flip(state)) == (flip(s), -y), "sign symmetry")
    return dict(unique_grid=len(grid), cases=count, paired_sign_tests=2048, sha256=h.hexdigest())


def traces(kernel, rows, bounds):
    endpoints = [-D, -D+1, -M-1, -M, -M//2, -1, 0, 1, M//2, M, M+1,
                 D-1, D, D, D//2, -D//2, 0]
    x = 17
    scatter = []
    for _ in range(128):
        x = (48271*x) % 2147483647
        scatter.append(x % (2*D+1) - D)
    cases = {
        "wire": endpoints, "steady": [D-M//2] * 1024, "alternating": [D, -D]*512,
        "ramp": [j*M//2 for j in range(-256, 257)], "irregular": scatter*8,
        "fade": [D] + [0]*1024, "zero": [0]*256
    }
    records = {}
    vectors = []
    for name, trace in cases.items():
        state = INIT
        phys = (value(1)/2,) * 8
        h = hashlib.sha256()
        peaks = [0] * 9
        for d in trace:
            nxt, score = kernel.event(d, state)
            need((nxt, score) == exact(rows, d, state), "native/integer trace")
            h.update(struct.pack("<i8Ii", d, *nxt, score))
            if name == "wire":
                vectors.append([d, *nxt, score])
            if name == "zero":
                need(score == 0, "neutral output")
            phys, truth = propagated(d, phys)
            gaps = [(value(n)/Q - a).magnitude() for n, a in zip(nxt, phys)]
            gaps.append((value(score)/R - truth).magnitude())
            peaks = list(map(max, peaks, gaps))
            state = nxt
        maxima = list(map(ceil_scaled, peaks))
        for i in range(2):
            need(max(maxima[4*i:4*i+4]) <= bounds["clocks"][i]["all_steps"], "state envelope")
        need(maxima[8] <= bounds["all_scores"], "score envelope")
        records[name] = dict(n=len(trace), sha256=h.hexdigest(), absolute_upper=maxima)
    return records, vectors


def rejection(kernel, weights):
    # Both direct rejection and Python type-domain checks are counted separately.
    rejected = {}
    bank = kernel.bank
    pos = D + 37*M
    frame = WIRE.pack(pos, *INIT)

    def reject(key, *args):
        need(kernel._controlled(*args) is None, "expected refusal " + key)
        rejected[key] = rejected.get(key, 0) + 1

    for n in (1, 71):
        reject("bank_length", bank[:n], frame)
        reject("frame_length", bank, frame[:n])
        reject("output_length", bank, frame, n)
    reject("bank_length", bank[:-1], frame)
    for p in (2*D + 1, 2**64 - 1):
        reject("drive", bank, WIRE.pack(p, *INIT))
    for j in range(8):
        for v in (Q+1, 2**64-1):
            s = list(INIT)
            s[j] = v
            reject("state", bank, WIRE.pack(pos, *s))
    # Distinct pairs for all four lanes, including the last one after three advances.
    for base in (165, 91, 422, 348):
        for col in range(10):
            for key, v in (("range", 2**64-1), ("simplex", Q)):
                replacement = bytearray(bank)
                struct.pack_into("<Q", replacement, 40*base+8*col, v)
                reject(key, bytes(replacement), frame)

    def expect_error(fn, *args):
        try:
            fn(*args)
        except ValueError:
            return
        raise ValueError("unexpected acceptance")

    bad_drive = [None, True, -D-1, D+1, 0., float("nan"), "1", 2**64]
    bad_state = [None, list(INIT), INIT[:-1], INIT + (0,), (True,)*8,
                 (-1,)*8, (Q+1,)*8, (1.,)*8]
    for d in bad_drive:
        expect_error(kernel.event, d)
    for s in bad_state:
        expect_error(kernel.event, 0, s)
    for invalid in (weights[:-1], weights.replace(b"542617612", b"542617613", 1)):
        expect_error(table, invalid)
    need(kernel.event(0)[1] == 0, "valid recovery")
    return dict(native_unchanged_output=rejected, host_drive=len(bad_drive),
                host_state=len(bad_state), host_artifact=2)


def local_edit(kernel, rows):
    # Test-only bank. The event API always uses the original verified bank.
    row = 257 + 128 + 37
    copied = [list(r) for r in rows]
    copied[row][2] += 65536
    need(sum(copied[row][:3]) <= Q-3, "edit budget")
    variant = pack(copied)
    before = digest(kernel.bank)

    def compare(d, s, t):
        a = kernel.event(d, s)
        b = kernel._controlled(variant, WIRE.pack(D + d, *t))
        need(a == exact(rows, d, s) and b == exact(copied, d, t), "paired edit")
        return a, b

    probes = {}
    for j in range(-256, 257):
        (a, x), (b, y) = compare(j*M//2, INIT, INIT)
        delta = abs(abs(j) - 74)
        expected = [0]*8
        if delta < 2:
            expected[4 if j > 0 else 6] = (2-delta)*32768
            probes[str(j)] = [*expected, y-x]
        need([v-u for u, v in zip(a, b)] == expected, "immediate support")
        need(y-x == project(expected), "immediate score")
    (a, x), (b, y) = compare(37*M, INIT, INIT)
    history = {"0": [b[4]-a[4], y-x]}
    for lag in range(1, 513):
        (a, x), (b, y) = compare(0, a, b)
        if lag in (1, 8, 32, 64, 128, 256, 512):
            history[str(lag)] = [b[4]-a[4], y-x]
    need(digest(kernel.bank) == before and kernel.event(37*M) == exact(rows, 37*M, INIT),
         "original bank unchanged")
    return dict(test_bank_sha256=digest(variant), test_sites=513,
                affected_half_step_indices=probes, after_zero_drives=history)


def verify(weights, emitter, assembly):
    need(digest(emitter) == EMIT, "generator file")
    rows = table(weights)
    knots = verify_knots(rows)
    limits = envelope()
    with tempfile.TemporaryDirectory() as tmp:
        kernel = Native(weights, assembly, Path(tmp)/"cell.so")
        numeric = stress(kernel, rows)
        runs, vectors = traces(kernel, rows, limits)
        refused = rejection(kernel, weights)
        edit = local_edit(kernel, rows)
    return dict(
        schema=SCHEMA, row_sha256=ROWS, emitter_sha256=EMIT, assembly_sha256=ASM,
        build=kernel.build, bank_sha256=digest(kernel.bank), rows=len(rows),
        max_b_row=max(sum(r[:3]) for r in rows), max_u_row=max(sum(r[3:]) for r in rows),
        peak_q30_knot_error_scaled=knots, units_per_one=DISPLAY,
        physical_upper=limits, native_integer=numeric, traces=runs, vectors=vectors,
        rejection=refused, test_only_edit=edit)


def main():
    if len(sys.argv) != 4:
        raise SystemExit("verify.py hcsn_weights.rs emit.py new_result.json")
    weights, emitter, output = map(Path, sys.argv[1:])
    assembly = Path(__file__).with_name("cell.hepta")
    report = verify(weights.read_bytes(), emitter.read_bytes(), assembly.read_bytes())
    payload = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with output.open("xb") as f:
        f.write(payload)
    need(output.read_bytes() == payload, "result readback")
    print(digest(payload))


if __name__ == "__main__":
    main()
