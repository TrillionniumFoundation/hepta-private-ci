"""Reconstruct all 39 endpoint messages and re-run the HIA receiver with the locked images."""
from pathlib import Path
import sys
import json

from suffix_inputs import body,check,sha,LANG
from suffix_remote import Local,decode_request,training
from suffix_tail import start,read,packet
from suffix_tail_check import conclude
from suffix_wire_peer import q8
from suffix_wire_hub import accept,advance


def replay(image,batch,challenge,oracle,*paths):
    root = Path(__file__).resolve().parent
    live = json.loads((root/"suffix_wire_steps.json").read_bytes())
    trial = json.loads((root/"suffix_quant_trial.json").read_bytes())
    first,second = read([batch,challenge])
    header,rows = decode_request(first)
    check(live["batch"]==sha(first) and live["challenge"]==sha(second),"panel")
    states = header["states"]
    q,early = start(first,read(paths[:3]),second,read(paths[3:6]))
    sources = []
    for name,state,folder in zip(LANG,states,paths[6:],strict=True):
        label,v,c = training(folder)
        check((label,v)==(name,state),"source")
        sources.append((Local(c),label,v))
    completed = []
    total = requests = replies = native = uncertain = 0
    for i,(r,prior) in enumerate(zip(live["steps"],trial["steps"],strict=True)):
        check(i==r["n"]==q["step"]==prior["step"] and r["rows"]==len(q["rows"])==prior["rows"],
              "row sequence")

        def collect(mode,query,build,targets):
            nonlocal total,requests,replies
            stats = r[mode]
            raw = body(query)
            check(stats["rows"]==len(query["rows"]) and stats["sent"]==3*len(raw),"queries")
            requests += stats["sent"]
            answer = []
            for src,log,goal in zip(sources,stats["replies"],targets,strict=True):
                data = build(*src,first,second,raw)
                check(log["name"]==src[1] and log["query"]==sha(raw) and log["bytes"]==len(data)
                      and log["digest"]==sha(data)==goal,"payload")
                check(all(type(log[k]) is int and log[k]>=0 for k in ("prepare_ns","reply_ns")),
                      "elapsed")
                replies += len(data)
                total += 1
                answer.append(data)
            return answer

        direct = collect("quant",q,q8,prior["compressed"])
        saved,follow,elapsed = accept(image,states,body(q),direct)
        check(("exact" in r)==bool(follow) and len(saved["pending"])==prior["defer"],"fallback")
        uncertain += len(saved["pending"])
        extra = collect("exact",follow,packet,prior["refined"]) if follow else []
        q,done = advance(states,body(q),saved,extra)
        check(len(done)==r["completed"] and type(r["native_ns"]) is int and r["native_ns"]>0,
              "step closure")
        completed.extend(done)
        native += r["native_ns"]
    check(not q["rows"] and sha(body(completed))==live["decisions"],"result")
    out = conclude(rows,early,completed)
    check(sha(out)==trial["output"] and out==Path(oracle).read_bytes(),"reference")
    check(requests+replies==trial["total"]["new_bytes"],"accounting")
    return dict(messages=total,requests=requests,replies=replies,combined=requests+replies,
                output=sha(out),confirmed=trial["total"]["rows"]-uncertain,
                uncertain=uncertain,elapsed_ns=native)


if __name__=="__main__":
    sys.stdout.buffer.write(body(replay(*sys.argv[1:])))
