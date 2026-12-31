import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
"""Create private predictions and public receipts without opening answer fields."""
from grammar import *
from session import *
from cells import weight
from collections import Counter
import os
NARMS=NAMES+("q24","depth1","depth2","depth4")
def verify_lock():
    for line in (D/"FROZEN.sha256").read_text().splitlines():
        digest,name=line.split("  ")
        need(Path(name).name==name and sha((D/name).read_bytes())==digest)
    need(all(os.getenv(s)=="1" for s in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS")))
def infer(driver,w,raw):
    # Taint test. Destroy every non-visible field before evaluating the view.
    perm=b"\n".join(s.partition(b"\t")[0]+b"\tMASK\tMASK" for s in raw.splitlines())
    sequences=list(visible(raw))
    need(sequences==list(visible(perm)))
    records=[];packets=[];stats=Counter()
    rows={k:Counter() for k in NAMES}
    for story in sequences:
        start=time.perf_counter_ns()
        events,rooms,view=parse(story,True)
        stats["parse_ns"]+=time.perf_counter_ns()-start
        need(parse(view)[0]==events)
        stats.update(stories=1,parsed_commands=len(events),parse_failures=int(len(story)!=len(events)))
        out={m:[] for m in NARMS}
        if events:
            cmd=pack(events)
            packets.append(cmd)
            for name in NAMES:
                state,values,cost=driver.run(name,cmd)
                out[name]=values
                rows[name].update(dict(zip(("writes","reads","products"),cost)))
                rows[name]["max_writes"]=max(rows[name]["max_writes"],cost[0])
                if name=="hia":end=state
            need(out["dictionary"]==out["attention"] and out["dictionary8"]==out["attention8"])
            cells=Cells(w)
            journal=Journal(driver.hia)
            marks=[]
            for event in events:
                marks.append(journal.mark())
                got=journal.step(event);out["q24"].append(cells.apply(event))
                need(got==out["q24"][-1] and journal.state==cells.dump() and journal.failed==cells.failed)
            need(out["q24"]==out["hia"] and end==cells.dump())
            stats["writes"]+=sum(len(z) for z,_ in journal.undo)
            stats["peak_story_updates"]=max(stats["peak_story_updates"],sum(len(z) for z,_ in journal.undo))
            stats["conflicts"]+=int(journal.failed)
            for i in reversed(range(len(marks))):
                journal.reset(marks[i]);cells.rollback(i)
                need(journal.state==cells.dump() and journal.failed==cells.failed)
            need(not any(journal.state))
            for cap in (1,2,4):
                ablate=Cells(w,cap)
                out["depth"+str(cap)]=[ablate.apply(ev) for ev in events]
        for j,s in enumerate(story):
            if not s.endswith("?"):continue
            parsed=j<len(events)
            if parsed:
                causal,labels,_=parse(story[:j+1])
                need(causal==events[:j+1] and causal[-1][0]==4)
                need(all(not out[m][j] or out[m][j] in labels for m in NARMS))
            pred={m:labels.get(out[m][j]) if parsed else None for m in NARMS}
            records.append(dict(pred=pred,signature=signature(events,j) if parsed else None,
                           parsed=parsed,conflict=255 in out["hia"][:j+1]))
    seconds=stats.pop("parse_ns")
    return records,packets,dict(checks=dict(stats),counts=rows),seconds

def main():
    verify_lock()
    seen,training_data=training()
    w,metadata=weight()
    need(w==load() and encode(metadata)==(D/"WEIGHT.json").read_bytes())
    base=TEMP/"predictions"
    base.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        driver=Driver(w,tmp)
        checks=controlled(driver,w)
        source={}
        times={}
        for group in ("en","en-10k"):
            packets=[];parse_ns=0
            for i,path,raw in tasks(group,"test"):
                tag=group+"_"+str(i)
                records,cmds,diag,t=infer(driver,w,raw)
                packets+=cmds
                parse_ns+=t
                h=encode(records)
                exclusive(base/tag,h)
                source[tag]=dict(task=i,predictions=sha(h),source=sha(raw),questions=len(records),**diag)
                print(tag,len(records),diag["checks"],flush=True)
            if packets:
                times[group]=driver.benchmark(packets)
                times[group]["parse_ns"]=parse_ns
        seal=dict(sources=source,training=training_data,training_signatures=len(seen),arms=NARMS,
                 compiler=driver.hia.id,synthetic=checks,freeze=sha((D/"FROZEN.sha256").read_bytes()))
        exclusive(base/"SEALED.json",encode(seal))
        exclusive(base/"TIMES.json",encode(times))
        print("receipt",sha(encode(seal)))
if __name__=="__main__":main()
