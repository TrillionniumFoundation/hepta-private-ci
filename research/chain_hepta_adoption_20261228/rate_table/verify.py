"""Offline positive checks. Optional --source checks the original frozen 151 integers."""
from argparse import ArgumentParser
from base64 import b64decode
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import pack
import json
import re
import runpy

ROOT = Path(__file__).resolve().parent
m = runpy.run_path(str(ROOT/"rate_table.py"))
PIN = bytes.fromhex("dcc72c145d1690563b5dde4fea2772abbd0c17b0346b179d708055ac00def0f9")
ORIGINAL = "5fad5731611366823a1406c27543a63f71237747d7d30aee506ad24f26aeae5b"
VECTOR = "c4431cf5713db4e1ed9f2a531aae9052603d1745765c227b890c6e2d782d8957"
CTX = tuple(sha256(b).digest() for b in (b"head",b"normalizer",b"weights"))+(1,)


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def canonical(values):
    # Independent construction of the Rust config preimage and original BE table.
    words = b"".join(pack(">QQ",r >> 64,r % 2**64) for r in values)
    blob = (b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1"
            + b"".join(CTX[:3])+pack(">QQ",1,len(values))+words)
    return words,sha256(blob).digest()


def small():
    count = 0
    for values in product((0,1,255,1<<128), repeat=4):
        costs = []
        for cuts in range(8):
            positions = [0]+[i+1 for i in range(3) if cuts & (1<<i)]+[4]
            costs.append(sum(2 + ((hi-lo)*max(values[lo:hi]).bit_length()+7)//8
                             for lo,hi in zip(positions,positions[1:])))
        check(min(costs) == len(m["segments"](values)), "small segmented optimum")
        count += len(costs)
    return count


def assess(values):
    words,pin = canonical(values)
    cases = m["alternatives"](CTX,values,pin)
    chosen = m["encode"](CTX,values,pin)
    name = m["MODES"][chosen[4]]
    check(chosen == cases[name] and len(chosen)==min(map(len,cases.values())), "shortest")
    for data in cases.values():
        ctx,rates=m["decode"](data,pin)
        check(ctx==CTX and rates==values, "all coordinates")
        check(m["raw"](rates)==words and canonical(rates)==(words,pin), "identity")
    check(m["encode"](*m["decode"](chosen,pin),pin)==chosen, "deterministic")
    snap=317+26*len(values)
    return dict(width=len(values), distinct=len(set(values)), raw_table=len(words),
                config_sha256=pin.hex(), raw_sha256=sha256(words).hexdigest(),
                candidate_bytes={k:len(v) for k,v in cases.items()},
                chosen=name, sidecar=len(chosen), payload=len(chosen)-m["HEADER"].size,
                sidecar_sha256=sha256(chosen).hexdigest(),
                net_saved_vs_bare_table=len(words)-len(chosen),
                saved_vs_equal_header=len(cases["raw"])-len(chosen),
                checkpoint=snap, sum_bytes=snap+len(chosen),
                hypothetical_margin_8192=8192-snap-len(chosen))


def main():
    p=ArgumentParser()
    p.add_argument("--source",type=Path)
    opt=p.parse_args()
    data=b64decode((ROOT/"rates151.b64").read_bytes().strip(),validate=True)
    check(sha256(data).hexdigest()=="ce144562cbbfc7e6d93774f6b441f4e4b113bb0c111e268271210365dc5af8c5","fixture")
    ctx,r=m["decode"](data,PIN)
    check(ctx==CTX and len(r)==151 and sha256(canonical(r)[0]).hexdigest()==VECTOR,"151 raw")
    check(data==m["encode"](ctx,r,PIN),"fixture re-encoding")
    if opt.source:
        src=opt.source.read_bytes()
        check(sha256(src).hexdigest()==ORIGINAL,"source pin")
        block=re.search(rb"const RATES: \[u128; 151\] = \[([0-9,\s]+)\];",src)
        check(block and tuple(map(int,re.findall(rb"\d+",block[1])))==r,"source comparison")
        check(b"rates.resize(256, 0);" in src,"owner padding")
    unique=tuple(int.from_bytes(sha256(b"HRQ1/grid/"+bytes([i])).digest()[:16],"big")
                 for i in range(256))
    check(len(set(unique))==256,"distinct")
    a,b=r[0],r[-1]
    tables={"spectrum151":r, "owner256":r+(0,)*105,
            "uniform256":(b,)*256, "alternating256":(a,b)*128,
            "runs256":(a,)*128+(b,)*128, "distinct256":unique,
            "edge256":(0,1,2**128-1,0)*64, "single":(0,)}
    cases={k:assess(v) for k,v in tables.items()}
    out=dict(source_sha256=ORIGINAL, header=m["HEADER"].size,
             checked_candidates=sum(len(c["candidate_bytes"]) for c in cases.values()),
             exhaustive_small_partitions=small(), cases=cases)
    print(json.dumps(out,sort_keys=True,indent=2))


if __name__=="__main__":
    main()
