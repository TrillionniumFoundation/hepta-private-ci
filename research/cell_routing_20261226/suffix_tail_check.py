"""Replay actual endpoint packets locally. This program alone uses all three replicas."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from suffix_inputs import LANG,check,sha,body
from suffix_remote import Local,training,decode_request,valid_path
from suffix_tail import start,packet,read

ROOT = Path(__file__).resolve().parent


def conclude(rows,early,extra):
    combined = dict(early)
    for i,s in extra:
        check(i not in combined and valid_path(bytes(s)),"no replay")
        combined[i] = bytes(s)
    check(sorted(combined)==list(range(len(rows))),"coverage")
    return b"".join(combined[i] for i in range(len(rows)))


def run(batch,challenge,oracle,*files):
    check(len(files)==9,"paths")
    blob,other = read([batch,challenge])
    states,rows = decode_request(blob)
    q,early = start(blob,read(files[:3]),other,read(files[3:6]))
    initial = len(q["rows"])
    source = []
    for name,p,state in zip(LANG,files[6:],states["states"]):
        lang,version,c = training(p)
        check((lang,version)==(name,state),"replay source")
        source.append((Local(c),lang,version))
    tracked = json.loads((ROOT/"suffix_tail_steps.json").read_bytes())
    check(tracked["batch"]==sha(blob) and tracked["challenge"]==sha(other),"run identity")
    finished = []
    replies,requests,ties = 0,0,0
    with tempfile.TemporaryDirectory() as d:
        for n,step in enumerate(tracked["steps"]):
            query = body(q)
            check(len(step["received"])==3 and q["step"]==n==step["step"] and
                  len(q["rows"])==step["requests"] and len(query)==step["request_bytes"],"step")
            requests += 3*len(query)
            paths = []
            for j,(local,name,version) in enumerate(source):
                data = packet(local,name,version,blob,other,query)
                report = step["received"][j]
                chunks = [sha(data[i:i+65535]) for i in range(0,len(data),65535)]
                check(report["bytes"]==len(data) and report["digest"]==sha(data) and
                      report["query"]==sha(query) and report["chunks"]==chunks,"wire replay")
                replies += len(data)
                path = Path(d)/name
                path.write_bytes(data)
                paths.append(path)
            path = Path(d)/"q"
            path.write_bytes(query)
            raw = subprocess.check_output(["node",ROOT/"suffix_replay.cjs",path,
                                           json.dumps(states["states"]),*paths])
            result = json.loads(raw)
            check(len(result["done"])==step["done"] and result["ties"]==step["ties"],"step output")
            ties += result["ties"]
            finished.extend(result["done"])
            q = result["next"]
    check(not q["rows"] and len(finished)==initial,"termination")
    check(sha(body(finished))==tracked["decisions"],"live final")
    out = conclude(rows,early,finished)
    check(sha(out)==tracked["ordered_batch"],"live complete")
    check(out==Path(oracle).read_bytes(),"full replica decision agreement")
    return dict(total=len(rows),direct=len(early),refined=initial,steps=len(tracked["steps"]),
                step_rows=sum(s["requests"] for s in tracked["steps"]),
                terminal=sum(29 in s for i,s in finished),ties=ties,digest=sha(out),
                queries=requests,replies=replies,payload=requests+replies)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:])))
