"""Combine conservative step bounds. Use replica counts only for uncertified requests."""
from pathlib import Path
from time import perf_counter_ns
import json
import sys

from suffix_inputs import LANG, check, sha, body
from suffix_remote import WIDTH, EOS, decode_request, followup, number, open_packet
from suffix_challenge import propose, verified, read
from suffix_exact import tables_for, exact


def finish(request,first,second,responses,tables):
    early,chosen,expected = propose(request,first)
    # Compare decoded contents too, so compression differences do not change the protocol.
    check(open_packet(second)==open_packet(expected),"issued candidates")
    tag,rows = decode_request(request)
    meta,work = followup(second,request,rows)
    packs = verified(request,responses,second,len(work))
    late = {}
    remaining = {}
    at = 0
    for idx,path in work:
        passed = True
        for y in path:
            if y==255:
                break
            bound = sum(number(x[at:at+WIDTH]) for x in packs)
            passed = passed and bound>0
            at += WIDTH
        if passed:
            late[idx] = path
        else:
            remaining[idx] = path
    check(all(len(x)==at for x in packs),"margin length")
    check(len(rows)==len(early)+len(late)+len(remaining),"coverage")
    start = perf_counter_ns()
    full = {i:exact(tables,rows[i])[0] for i in remaining}
    fallback_ns = perf_counter_ns()-start
    result = {**early,**late,**full}
    trace = dict(winners=[chosen.count(k) for k in range(len(LANG))],
                 first=len(early),second=len(late),fallback=len(full),
                 changed=sum(remaining[i]!=v for i,v in full.items()),fallback_ns=fallback_ns,
                 query_bytes=[len(request),len(second)],replies_bytes=[list(map(len,v))
                 for v in (first,responses)],raw_reply_bytes=[sum(len(open_packet(p)[1]) for p in v)
                 for v in (first,responses)])
    return b"".join(result[i] for i in range(len(rows))),trace


def invert(raw,order):
    check(sorted(order)==list(range(len(order))) and len(raw)==8*len(order),"permutation")
    aligned = [None]*len(order)
    for i,j in enumerate(order):
        s = raw[i*8:i*8+8]
        aligned[j] = s.replace(bytes([EOS]),b"\xff")
    return b"".join(aligned)


def main(batch,challenge,order,oracle,greedy,folder,*paths):
    check(len(paths)==9,"three replicas and six replies")
    request,second = read([batch,challenge])
    start = perf_counter_ns()
    tables,rows = tables_for(request,folder,paths[:3])
    loaded = perf_counter_ns()
    out,trace = finish(request,read(paths[3:6]),second,read(paths[6:]),tables)
    end = perf_counter_ns()
    ref = Path(oracle).read_bytes()
    check(len(out)==len(ref),"complete oracle")
    locations = json.loads(Path(order).read_bytes())
    aligned = invert(out,locations)
    target = json.loads(Path(greedy).read_bytes())["other"]["reference"]
    diff = sum(out[i:i+8]!=ref[i:i+8] for i in range(0,len(out),8))
    trace.update(rows=len(rows),request=sha(request),challenge=sha(second),
                 raw_output=sha(out),oracle=sha(ref),mismatched=diff,
                 ordered=sha(aligned),float_reference=target,float_equal=sha(aligned)==target,
                 load_ns=loaded-start,finish_ns=end-loaded)
    with Path("received").open("xb") as f:
        f.write(out)
    sys.stdout.buffer.write(body(trace))


if __name__=="__main__":
    main(*sys.argv[1:])
