"""Deterministic CPU tests. All probes are synthetic. No recording or label is needed."""
from array import array
import ctypes as C
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import tempfile

from drive import BIAS, BOUND, INPUT, Q, SOURCE, Reader, digest, need

D = (6*Q)**2
UNIT = 294912
HALF = UNIT//2
ROOT = Path(__file__).resolve().parent.parent
DISTANCE = "0155e33673a50b5ccc1c3801a5e0d4548787bf211be4c74b68124ea5fe8fe7bf"
DIST_DLL = "8b193eb71ddf16b1abacc210e54a1dd88ed590c17a0c7f527ba1e4f36d1de148"
CELL = "b6e25cf3090aceb0007e303c06e5de996ad40757fa7d0bd2e821b1db031a9d09"


def oracle(distances):
    # Unreduced rational operation with unbounded Python integers.
    minima = [min(distances[i:i+4]) for i in range(0, 40, 4)]
    result = []
    for i, own in enumerate(minima):
        m = min(minima[:i] + minima[i+1:]) - own
        v = (abs(m)*8*(1 << 24) + D//2)//D
        result.append((-1 if m < 0 else 1) * min(8 << 24, v))
    return tuple(result)


class Generator:
    def __init__(self, seed):
        self.x = seed

    def draw(self, n):
        self.x = (self.x*48271) % 2147483647
        a = self.x
        self.x = (self.x*48271) % 2147483647
        return ((a << 31) + self.x) % n


def probes(reader):
    h = sha256()
    stats = dict(cases=0, scalar_outputs=0, exact_ties=0, widened_max_sets=0,
                 first_argmax_changed=0, negative=0, positive=0, zero=0,
                 negative_limit=0, positive_limit=0)
    formats = ("list", "tuple", "q", "memoryview")

    def check(d):
        kind = formats[stats["cases"] % len(formats)]
        if kind == "list":
            values = list(d)
        elif kind == "tuple":
            values = tuple(d)
        elif kind == "q":
            values = array("q", d)
        else:
            values = memoryview(array("q", d))
        out = reader.drives(values)
        need(out == oracle(d), "differential")
        nearest = {i//4 for i, x in enumerate(d) if x == min(d)}
        chosen = {i for i, x in enumerate(out) if x == max(out)}
        need(nearest <= chosen, "lost nearest")
        stats["cases"] += 1
        stats["scalar_outputs"] += 10
        stats["exact_ties"] += len(nearest) > 1
        stats["widened_max_sets"] += nearest != chosen
        stats["first_argmax_changed"] += min(nearest) != min(chosen)
        for x in out:
            stats["negative" if x < 0 else "positive" if x > 0 else "zero"] += 1
            stats["positive_limit"] += x == BIAS
            stats["negative_limit"] += x == -BIAS
        h.update(struct.pack("<40Q10i", *d, *out))
        return out

    gaps = (0, 1, HALF-1, HALF, HALF+1, UNIT-1, UNIT, UNIT+1,
            UNIT+HALF-1, UNIT+HALF, UNIT+HALF+1,
            D-HALF-1, D-HALF, D-HALF+1, D-1, D, D+1, BOUND-1, BOUND)
    for j in range(40):
        for gap in gaps:
            d = [gap]*40
            d[j] = 0
            a = check(d)
            need(check([x+BOUND-gap for x in d]) == a, "translation invariance")
            d[j^1] = 0
            need(check(d) == a, "same-class duplicate")
            k = (j+4) % 40
            d[k] = 0
            b = check(d)
            need(b[j//4] == b[k//4] == max(b) == 0, "cross-class tie")
    stats["boundary_cases"] = stats["cases"]
    rng = Generator(177)
    for _ in range(256):
        for span in (BOUND, 2*D, D//256, UNIT):
            d = [rng.draw(span+1) for _ in range(40)]
            a = check(d)
            need(check([d[i^3] for i in range(40)]) == a, "speaker permutation")
            need(check(d[4:]+d[:4]) == a[1:]+a[:1], "class rotation")
    stats["random_and_permuted"] = stats["cases"] - stats["boundary_cases"]
    stats["sha256"] = h.hexdigest()
    need(stats["sha256"] == "ce8ff8a363a4eee7057d6a041f9560fcb2149b08b99a076cae12e784fca5cf5a",
         "independent BigInt oracle")
    stats["formats"] = formats
    return stats


def witness(reader):
    out = []
    for delta in (0, HALF-1, HALF, HALF+1, D-HALF-1, D-HALF, D, BOUND):
        d = [delta]*40
        d[39] = 0
        drive = reader.drives(d)
        need(oracle(d) == drive, "boundary witness")
        out.append(dict(gap=delta, nearest_first=d.index(min(d))//4,
                        drive_first=drive.index(max(drive)), drives=drive))
    return out


def invalid(reader):
    valid = INPUT.pack(*([0]*40))
    native = dict(length=0, distance=0)
    for n in (1, 8, 319):
        need(reader._call(valid[:n]) is None, "short input")
        native["length"] += 1
    for n in (1, 8, 79):
        need(reader._call(valid, n) is None, "short output")
        native["length"] += 1
    for j in range(40):
        for value in (BOUND+1, 2**64-1):
            bad = bytearray(valid)
            struct.pack_into("<Q", bad, j*8, value)
            need(reader._call(bytes(bad)) is None, "invalid distance")
            native["distance"] += 1
    cases = (None, [0]*39, [0]*41, [True]*40, [0.]*40, [-1]*40, [2**64]*40,
             [BOUND+1]*40, array("q", [-1]*40), array("i", [1]*40),
             array("d", [0.]*40), memoryview(array("q", [0]*80))[::2],
             memoryview(valid).cast("q", (10, 4)), valid)
    for d in cases:
        try:
            reader.drives(d)
        except ValueError:
            continue
        raise ValueError("accepted invalid vector")
    need(reader.drives([0]*40) == (0,)*10, "recovery")
    return dict(native_no_output_write=native, invalid_public_calls=len(cases))


def synthetic(seed):
    # Each half is an exactly normalized 16-sparse Q20 vector plus the offset Q.
    # Odd stride modulo 128 gives 16 distinct positions.
    rng = Generator(seed)
    v = [Q]*256
    for base in (0, 128):
        start = rng.draw(128)
        step = 1+2*rng.draw(64)
        for j in range(16):
            v[base+(start+step*j) % 128] += (1-2*rng.draw(2))*(Q//4)
        need(sum((x-Q)**2 for x in v[base:base+128]) == Q**2, "feature norm")
    return v


def chain(reader, directory, weights):
    # Bind the already validated Cell code and distance assembler by full identity.
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    path = ROOT/"spoken_digits_20261229"/"distance_v2.hepta"
    src = path.read_bytes()
    need(digest(src) == DISTANCE, "distance source")
    target = directory/"distance.so"
    info = build_core(assemble_program(src), target, backend="native", kind="shared",
                      foreign_buffer_exports=(("squared_distance", 2048),))
    need(info["ok"] and digest(target.read_bytes()) == info["artifact_sha256"] == DIST_DLL,
         "distance artifact")
    owner = C.CDLL(str(target))
    distance = owner.squared_distance
    distance.argtypes = (C.c_void_p, C.c_uint64)*3
    distance.restype = C.c_uint32
    folder = ROOT/"cell_joint_hia_20261229"
    check = (folder/"verify.py").read_bytes()
    need(digest(check) == CELL, "Cell verifier")
    cell = {"__name__": "cell_check"}
    exec(compile(check, "cell_verify.py", "exec"), cell)
    data = weights.read_bytes()
    rows = cell["table"](data)
    kernel = cell["Native"](data, (folder/"cell.hepta").read_bytes(), directory/"cell.so")

    prototypes = []
    for j in range(40):
        support = [synthetic(11+j//4)]*(6-j%4)
        support += [synthetic(1000+6*j+s) for s in range(j%4)]
        p = [sum(v) for v in zip(*support)]
        prototypes.append((p, struct.pack("<256Q", *p)))
    states = [cell["INIT"]]*10
    h = sha256()
    queries = list(range(11, 21)) + list(range(30, 36))
    low, high = BOUND, 0
    for seed in queries:
        q = [6*v for v in synthetic(seed)]
        query = struct.pack("<256Q", *q)
        buf = C.create_string_buffer(320)
        oracle_d = []
        for j, (p, proto) in enumerate(prototypes):
            rc = distance(query, 2048, proto, 2048, C.byref(buf, 8*j), 8)
            need(rc == 0, "native distance")
            oracle_d.append(sum((x-y)**2 for x, y in zip(q, p)))
        need(INPUT.unpack(buf.raw) == tuple(oracle_d), "distance reference")
        low, high = min(low, min(oracle_d)), max(high, max(oracle_d))
        # The buffer emitted by squared_distance is passed unchanged to distance_drives.
        codes = reader._call(buf.raw)
        drives = oracle(oracle_d)
        need(tuple(c-BIAS for c in codes) == drives, "drive reference")
        h.update(struct.pack("<40Q10i", *oracle_d, *drives))
        for j, (code, drive) in enumerate(zip(codes, drives)):
            # Copy the offset word directly into the Cell ABI, with its own persistent state.
            event = struct.pack("<9Q", code, *states[j])
            got = kernel._controlled(kernel.bank, event)
            need(got == cell["exact"](rows, drive, states[j]), "Cell reference")
            states[j], score = got
            h.update(struct.pack("<8Ii", *states[j], score))
    return dict(queries=len(queries), distance_calls=len(queries)*40,
                drive_calls=len(queries), cell_calls=len(queries)*10,
                min_distance=low, max_distance=high, sha256=h.hexdigest(),
                distance_assembly=DISTANCE, distance_artifact=DIST_DLL,
                cell_verifier=CELL, cell_artifact=cell["DLL"], weights=cell["ROWS"])


def main():
    if len(sys.argv) not in (2, 3):
        raise SystemExit("verify.py new_result.json [hcsn_weights.rs]")
    output = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as directory:
        reader = Reader(directory)
        obj = dict(schema="hepta.hcsn.spoken_drive.v1", source=SOURCE, build=reader.info,
                   bound=BOUND, denominator=D, step=UNIT, half=HALF, bias=BIAS,
                   tests=probes(reader), witness=witness(reader), rejection=invalid(reader))
        if len(sys.argv) == 3:
            obj["chain"] = chain(reader, Path(directory), Path(sys.argv[2]))
    payload = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with output.open("xb") as f:
        f.write(payload)
    need(output.read_bytes() == payload, "readback")
    print(digest(payload))


if __name__ == "__main__":
    main()
