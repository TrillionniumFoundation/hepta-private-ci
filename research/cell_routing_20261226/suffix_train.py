"""One Cell per source. Canonically encode sparse sufficient statistics per growth step."""
from collections import Counter
from pathlib import Path
import json
import platform
import sys
import time
import zlib

from suffix_inputs import body, check, sha

EOS, RADIX, ORDER = 29, 30, 6
MASK = (1 << (5*ORDER))-1


def stream(blob, manifest, name):
    spec = manifest["streams"][name]
    check(len(blob)==spec["bytes"] and sha(blob)==spec["sha256"],"wrong training stream")
    rows = zlib.decompress(blob).split(b"\xff")
    check(len(rows)==len(set(rows))==manifest["train_rows"],"row count")
    check(all(s and max(s)<EOS for s in rows),"symbol code")
    check(sum(len(s)+1 for s in rows)==spec["events"],"symbol count")
    return rows


def features(seq):
    # A leading 1 followed by k five-bit symbols keeps depths disjoint.
    acc = 0
    for j,char in enumerate(seq+b"\x1d"):
        for k in range(min(j,ORDER)+1):
            mark = 1 << (k*5)
            yield ((mark | (acc & (mark-1))) << 5) | char
        acc = ((acc << 5) | char) & MASK


def put(out,n):
    while n>=128:
        out.append((n&127)|128)
        n >>= 7
    out.append(n)


def take(src):
    n = shift = 0
    for byte in src:
        check(shift<=35,"integer width")
        n |= (byte&127)<<shift
        if byte<128:
            check(shift==0 or byte>0,"canonical integer")
            return n
        shift += 7
    raise ValueError("incomplete integer")


def pack(catalog):
    out = bytearray()
    put(out,len(catalog))
    last = 0
    for key in sorted(catalog):
        check(key>last and catalog[key]>0,"integer summaries")
        put(out,key-last)
        put(out,catalog[key])
        last = key
    return bytes(out)


def unpack(raw):
    src = iter(raw)
    last = 0
    rows = {}
    for _ in range(take(src)):
        delta,n = take(src),take(src)
        key = last+delta
        prefix = key>>5
        depth = (prefix.bit_length()-1)//5
        check(0<=depth<=ORDER and prefix>>(5*depth)==1,"prefix")
        check(all((prefix>>(5*i))&31 < EOS for i in range(depth)),"context")
        check(key & 31 < RADIX and delta>0 and n>0,"row")
        rows[key] = n
        last = key
    check(next(src,None) is None,"tail")
    return rows


def run(catalog, name, path, output, barrier):
    manifest = json.loads(Path(catalog).read_bytes())
    check(manifest["meaning"]=="suffix-stream-v1" and
          manifest["depth"]==ORDER and manifest["symbols"]==RADIX,"basis")
    rows = stream(Path(path).read_bytes(),manifest,name)
    dest = Path(output)
    dest.mkdir()
    delay = float(barrier)-time.time()
    check(delay<180,"barrier")
    if delay>0:
        time.sleep(delay)
    begin = time.time_ns()
    records = []
    previous = 0
    combined = Counter()
    packets = bytearray()
    for limit in manifest["sizes"]:
        check(previous<limit<=len(rows),"growth")
        t0 = time.perf_counter_ns()
        delta = Counter(k for s in rows[previous:limit] for k in features(s))
        combined.update(delta)
        t1 = time.perf_counter_ns()
        raw = pack(delta)
        data = zlib.compress(raw,9)
        t2 = time.perf_counter_ns()
        packets.extend(data)
        records.append(dict(limit=limit,events=sum(1+len(s) for s in rows[:limit]),
                            active=len(combined),increments=sum(delta.values()),
                            train_ns=t1-t0,encode_ns=t2-t1,raw_bytes=len(raw),
                            raw_sha256=sha(raw),sent_bytes=len(data),packet=sha(data)))
        previous = limit
    end = time.time_ns()
    # Keep this validation outside the learning and emission intervals.
    offset = 0
    rebuilt = Counter()
    for r in records:
        segment = packets[offset:offset+r["sent_bytes"]]
        decoded = unpack(zlib.decompress(segment))
        rebuilt.update(decoded)
        offset += len(segment)
        check(len(rebuilt)==r["active"],"merge")
        r["state"] = sha(pack(rebuilt))
    check(offset==len(packets) and rebuilt==combined,"decode")
    (dest/"blocks").write_bytes(packets)
    report = dict(name=name,stream=manifest["streams"][name]["sha256"],
                  input_manifest=sha(Path(catalog).read_bytes()),
                  python=platform.python_version(),cpu=platform.machine(),os=platform.system(),
                  zlib=zlib.ZLIB_RUNTIME_VERSION,begin_ns=begin,end_ns=end,
                  total_bytes=len(packets),digest=sha(packets),records=records)
    (dest/"report.json").write_bytes(body(report))
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:])))
