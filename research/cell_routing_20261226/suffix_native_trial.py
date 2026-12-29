"""Compare raw source increments and cumulative states, not model quality or compression."""
from collections import Counter
from pathlib import Path
import platform
import sys
import time
import zlib

from suffix_native import NativeSuffix
from suffix_inputs import body,check,sha
from suffix_train import pack,stream,features
from suffix_merge import catalog,collect,arrivals_from


def run(image,folder,*sources):
    base = Path(folder)
    manifest = catalog(base/"suffix_inputs.json")
    arrivals = arrivals_from(sources)
    engine = NativeSuffix(image)
    whole = []
    blocks = []
    for lang,(report,data) in arrivals.items():
        rows = stream((base/(lang+".train")).read_bytes(),manifest,lang)
        previous = cursor = 0
        tape = b""
        for record in report["records"]:
            limit = record["limit"]
            end = cursor+record["sent_bytes"]
            delta = zlib.decompress(data[cursor:end])
            portion = rows[previous:limit]
            raw = b"".join(x+b"\x1d" for x in portion)
            tape += raw
            blocks.append((lang,limit,portion,raw,delta))
            code,state,duration = engine.train(tape)
            check(code==0 and sha(state)==record["state"] and
                  len(tape)==record["events"],"native cumulative")
            whole.append(dict(lang=lang,limit=limit,events=len(tape),state=sha(state),
                              bytes=len(state),elapsed_ns=duration))
            previous,cursor = limit,end
    for _,_ in collect(manifest,arrivals):
        pass
    # A and B each start from already separated records, before any count updates.
    # Cycle once as warm-up, then two ABBA quadruples. The safety wrapper is timed.
    probe = []
    for turn,method in enumerate("ABABBAABBA"):
        total = kernel = 0
        digests = []
        for lang,level,rows,raw,expected in blocks:
            t = time.perf_counter_ns()
            if method=="A":
                encoded = pack(Counter(k for x in rows for k in features(x)))
            else:
                tape = b"".join(x+b"\x1d" for x in rows)
                code,encoded,elapsed = engine.train(tape)
                kernel += elapsed
                check(code==0,"kernel status")
            total += time.perf_counter_ns()-t
            check(encoded==expected,"increment differs")
            digests.append(sha(encoded))
        probe.append(dict(method=method,warmup=turn<2,total_ns=total,
                          kernel_ns=kernel if method=="B" else None,output=sha(body(digests))))
    check(len(set(p["output"] for p in probe))==1,"repeat")
    return dict(machine=platform.machine(),version=platform.python_version(),kernel=engine.image,
                manifest=sha(body(manifest)),cumulative=whole,measurements=probe,
                blocks=[dict(lang=k,limit=l,bytes=len(e),events=len(t),digest=sha(e))
                        for k,l,r,t,e in blocks])


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:])))
