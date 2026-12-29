"""Independent complete mixture. Integer cross products remove normalization and float ties."""
from functools import lru_cache
from pathlib import Path
from time import perf_counter_ns
import sys

from suffix_inputs import check,body,sha
from suffix_merge import arrivals_from,collect,catalog
from suffix_remote import decode_request
from suffix_train import EOS,RADIX


def make_table(counts):
    # Independent enumeration: form integer keys by suffix extension to the left.
    @lru_cache(maxsize=32768)
    def row(tail):
        total = 30
        scores = (1,)*RADIX
        base = 0
        mult = 1
        for k in range(len(tail)+1):
            key = (mult+base)*32
            block = tuple(counts.get(key+j,0) for j in range(RADIX))
            size = sum(block)
            if size:
                scores = tuple(b*total+8*p for p,b in zip(scores,block))
                total *= size+8
            if k<len(tail):
                base += mult*tail[-1-k]
                mult *= 32
        check(sum(scores)==total,"full normalization")
        return scores,total
    return row


def exact(tables,prefix):
    weight = [1,1,1]
    den = [1,1,1]
    line = b""
    ties = 0
    for j in range(16):
        blocks = [table(line[-6:]) for table in tables]
        for i in range(3):
            den[i] *= blocks[i][1]
        if j<8:
            y = prefix[j]
        else:
            a,b,c = (block[0] for block in blocks)
            u = weight[0]*den[1]*den[2]
            v = weight[1]*den[0]*den[2]
            w = weight[2]*den[0]*den[1]
            scores = [u*a[k]+v*b[k]+w*c[k] for k in range(RADIX)]
            top = max(scores)
            ties += int(scores.count(top)>1)
            y = scores.index(top)
        line += bytes([y])
        if y==EOS:
            break
        for i in range(3):
            weight[i] *= blocks[i][0][y]
    return line[8:].ljust(8,b"\xff"),ties


def tables_for(request,folder,paths):
    head,rows = decode_request(request)
    a = arrivals_from(paths)
    check(head["states"]==[r["records"][-1]["state"] for r,b in a.values()],"replica versions")
    manifest = catalog(Path(folder)/"suffix_inputs.json")
    for n,models in collect(manifest,a):
        pass
    check(n==8192,"depth")
    return [make_table(c) for c in models.values()],rows


def main(batch,folder,*paths):
    request = Path(batch).read_bytes()
    tables,rows = tables_for(request,folder,paths)
    start = perf_counter_ns()
    out = [exact(tables,x) for x in rows]
    elapsed = perf_counter_ns()-start
    raw = b"".join(p for p,n in out)
    with Path("oracle").open("xb") as f:
        f.write(raw)
    sys.stdout.buffer.write(body(dict(rows=len(rows),digest=sha(raw),time_ns=elapsed,
                                      ties=sum(n for p,n in out),request=sha(request))))


if __name__=="__main__":
    main(*sys.argv[1:])
