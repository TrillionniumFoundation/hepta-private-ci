"""Read the fixed public object, never forward labels or ordering metadata."""
from decimal import Decimal, ROUND_HALF_EVEN
import hashlib
import json
import sys

PIN = {"--sem": ("b0b2d77bfc1d82c1b127306dc5f917479c65bd4b", 2889702, 1593, "semcard.v1/image/"),
       "--usps": ("23735506553880da7c509fbf31e833fcdb11f082", 2029542, 2007, "inkshift.v1/image/")}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def key(x):
    return json.dumps(x, separators=(",",":"), allow_nan=False, sort_keys=True).encode("ascii")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pixels(line, mode):
    fields = line.split()
    sem = mode == "--sem"
    need(len(fields) == (266 if sem else 257), "columns")
    cells = fields[:256] if sem else fields[1:]
    values = [Decimal(x.decode("ascii")) for x in cells]
    if sem:
        need(all(v in (0,1) for v in values), "binary")
    else:
        need(all(-1 <= v <= 1 for v in values), "intensity")
        values = [(v+1)/2 for v in values]
    groups = [4*sum(values[i+j] for j in (0,1,16,17)) for y in range(0,256,32) for i in range(y,y+16,2)]
    return bytes(int(x.to_integral_value(rounding=ROUND_HALF_EVEN)) for x in groups)


def prepare(mode, data):
    digest, length, n, order = PIN[mode]
    if mode == "--sem" and len(data)==2888109:
        data = data.replace(b"\n",b"\r\n")
    need(len(data) == length, "size")
    git = b"blob "+str(len(data)).encode()+b"\0"+data
    need(hashlib.sha1(git).hexdigest() == digest, "public object")
    lines = data.splitlines()
    need(len(lines) == n, "rows")
    idx = sorted(range(n), key=lambda j:sha((order+str(j)).encode()))
    rows = [lines[j] for j in idx]
    signal = b"".join(pixels(line, mode) for line in rows)
    need(len(signal) == 64*n, "signal")
    return signal, rows


if __name__ == "__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==2 and sys.argv[1] in PIN,
         "use -IB [--sem|--usps]")
    sys.stdout.buffer.write(prepare(sys.argv[1],sys.stdin.buffer.read(3000001))[0])
