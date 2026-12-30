"""Causal source-to-destination evidence for HIA feedback rows.

Pure lexical evidence is required as before. The old proposed class now
addresses a second field. No switch is inferred from another class's error.
"""
from collections import defaultdict
from pathlib import Path
import argparse
import json
import feedback_cells as base
from transfer_seal import clinc, source, SNIPS, M7, M64
import home_field
import terminal_cpu

ROOT=Path(__file__).resolve().parent
POLICIES=("unconditional","match","replicated","disjoint")
check=base.check


def spans(tokens):
    return [(base.address(tokens[i:i+k]),i,i+k) for k in (1,2) for i in range(len(tokens)+1-k)
            if all(w.isalpha() for w in tokens[i:i+k]) and
            sum(map(len,tokens[i:i+k]))>=4 and k<len(tokens)]


class Directional:
    def __init__(self,width):
        self.width=width
        self.book=base.Registry(width)
        self.distinct=defaultdict(set)
        self.blocks=defaultdict(set)
        self.seen_batches=set()

    def observe(self,records,block):
        check(block not in self.seen_batches,"replayed block")
        self.seen_batches.add(block)
        for s,p,y in records:
            if p==y:
                continue
            tok=base.canonical(s)
            key=base.address(tok)
            for cue in base.cues(tok):
                take=cue,int(p)
                if key not in self.distinct[take]:
                    self.distinct[take].add(key)
                    self.blocks[take].add(block)
        self.book.observe(records)

    def table(self):
        # Only store a directional binding when an error was actually observed.
        active=self.book.compile(base.DEFAULT)
        allowed=defaultdict(dict)
        for (cue,p),blocks in self.blocks.items():
            if cue in active:
                allowed[cue][str(p)]=[len(blocks),len(self.distinct[cue,p])]
        check(set(active)==set(allowed),"eligibility without witness")
        return {cue:[target,allowed[cue]] for cue,(target,_) in active.items()}


def nominations(line,p,field):
    tokens=base.canonical(line)
    entries=[(field[k][0],field[k][1].get(str(p),(0,0))[0],a,b)
             for k,a,b in spans(tokens) if k in field]
    votes={v[0] for v in entries}
    if len(votes)!=1:
        # Conflicting votes are never resolved by dropping a dissenter.
        return [-2 if votes else -1]*len(POLICIES)
    (j,)=votes
    related=[v for v in entries if v[1]]
    separate=any(u[3]<=v[2] for u in related for v in related)
    return [j,j if related else -1,j if any(v[1]>=2 for v in related) else -1,
            j if separate else -1]


def predict(text,prior,field,width,engine):
    arms={k:[] for k in POLICIES}
    for line,p in zip(text,prior,strict=True):
        for policy,d in zip(POLICIES,nominations(line,p,field),strict=True):
            arms[policy].append(base.hia_vote(engine,int(p),d,width) if d!=p else p)
    return arms


def assess(truth,prior,arms):
    raw=arms["unconditional"]
    return {k:dict(vs_base=base.compare(truth,prior,v),vs_raw=base.compare(truth,raw,v))
            for k,v in arms.items()}


def generate(batches,width,engine):
    model=Directional(width)
    trace=[]
    all_gold,all_prior=[],[]
    outputs={k:[] for k in POLICIES}
    for batch,rows in batches:
        text,prior,truth=base.unpack(rows)
        # No rows from the current block are observable until after prediction.
        f=model.table()
        arms=predict(text,prior,f,width,engine)
        prev=[base.triggered(s,f) for s in text]
        check([v if v>=0 else p for v,p in zip(prev,prior)]==arms["unconditional"],
              "different base nominations")
        model.observe(rows,batch)
        trace.append(dict(block=batch,counts=assess(truth,prior,arms)))
        all_gold+=truth
        all_prior+=prior
        for key,pred in arms.items():
            outputs[key]+=pred
    final=model.table()
    previous=json.loads((ROOT/"weights/feedback_cells.json").read_text())["fields"][str(width)]
    check({k:v[0] for k,v in final.items()}=={k:v[0] for k,v in previous.items()},"field drift")
    return final,dict(stream=assess(all_gold,all_prior,outputs),batches=trace,
                      addresses=len(final),directed=sum(len(v[1]) for v in final.values()),
                      replicated=sum(w[0]>=2 for v in final.values() for w in v[1].values()))


def replay(fields,folder,engine):
    # These two partitions were already scored and are diagnostics only.
    results={}
    for source_id in ("snips","clinc"):
        record=json.loads((ROOT/"results"/("seal_"+source_id+".json")).read_text())
        heads=record["heads"]
        is_c=source_id=="clinc"
        if is_c:
            text,classes=map(list,zip(*clinc(folder/"data_full.json"),strict=True))
        else:
            text=source(folder/"seq.in",SNIPS[0]).splitlines()
            classes=source(folder/"label",SNIPS[1]).splitlines()
        for width in ((7,64) if is_c else (7,)):
            names=terminal_cpu.NAMES if width==7 else home_field.build()[0]
            mapping=(M7 if width==7 else M64) if is_c else {x:x for x in names}
            prior=heads["v2" if width==7 else "home"]
            arms=predict(text,prior,fields[str(width)],width,engine)
            check(arms["unconditional"]==heads["v3" if width==7 else "adapted"],"sealed prior")
            eligible=[i for i,t in enumerate(classes) if t in mapping]
            y=[names.index(mapping[classes[i]]) for i in eligible]
            results[source_id+str(width)]=assess(y,[prior[i] for i in eligible],
                {k:[v[i] for i in eligible] for k,v in arms.items()})
    return results


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("known","second","more","evaluated","output"):
        p.add_argument(k,type=Path)
    p.add_argument("--native",action="store_true")
    args=p.parse_args()
    e=base.h.CarryNative() if args.native else base.h.CarryAssembly()
    fields={}
    report={}
    for width,batches in ((7,base.batches7(args.known,args.second)),(64,base.batches64(args.more))):
        fields[str(width)],report[str(width)]=generate(batches,width,e)
    with args.output.open("x") as file:
        json.dump(fields,file,sort_keys=True,separators=(",",":"))
        file.write("\n")
    tests=replay(fields,args.evaluated,e)
    print(json.dumps(dict(script=base.sha(Path(__file__)),weights=base.sha(args.output),
        feedback=report,seen=tests,calls=e.calls,device_actions=0,production_admission=False),
        indent=2,sort_keys=True))
