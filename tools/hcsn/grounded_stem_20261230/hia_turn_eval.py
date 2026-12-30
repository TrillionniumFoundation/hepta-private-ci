"""Trace frozen Python, then compare 23 numeric outputs at every real synthetic turn."""
from collections import Counter
import inspect
import re
import sys
import json
from pathlib import Path
from time import monotonic_ns
if __package__:
    from . import hia_turn_controls as m
else:
    import hia_turn_controls as m
h,p,c=m.h,m.p,m.c
need=c.need
HERE=Path(__file__).resolve().parent


def encode(domain,mode,start,speaker,words):
    # No host role score, anchor, target, bound, confirmation, pending bit or expected state.
    norm=p.tm.norm(words)
    ids=set(p.ev.lookup(norm))
    values=p.tm.candidates(words)
    last,firm=values[-1] if values else (h.NONE,False)
    ambiguous=len({n for n,_ in values})>1
    term=(r"\b(?:available|free time|am i free|show me|check my)\b" if domain=="calendar"
          else r"\b(?:what time|when|how many|do i have|have i|are there|any alarms|my alarms|which alarms|tell me|check|show me|give me a list)\b")
    bonus=bool(re.search(term,norm))
    emphasis=bool(re.search(r"\b(?:what|when|how many|already|check|have i|do i have|show)\b",norm))
    flags=[speaker=="USER","?" in words,firm,ambiguous,bonus,emphasis]
    return [int(start),h.MODES.index(mode),c.DOMAINS.index(domain),*map(int,flags),last]+[
            int(i in ids) for i in range(len(p.WEIGHTS))]


def snapshot(locals_):
    d=locals_
    active=bool(d["anchor"] and not d["conflict"])
    user=d["user"]
    updated=user and active
    target=(None,"set","query","other").index(d["target"])
    bound=h.NONE if d["bound"] is None else d["bound"]
    reply=(None,"accept","reject").index(d["answer"]["reply"]) if updated else 0
    commit=bool(updated and d["answer"]["commit"])
    corrected=bool(updated and d["answer"]["correct"])
    bits=list(d["bits"]) if updated else [0]*8
    pulse=active and (d["direct"] or ((target==1 and (d["has_clock"] or commit)) if user else d["pending"]))
    flags=[d[x] for x in ("pending","live","done","offered")]
    row=[*d["state"],*flags,target,bound,d["attached"],reply,corrected,commit,*bits,active,pulse]
    need(len(row)==h.OUT,"status width")
    return list(map(int,row))


def references(suite):
    # Observe the previous loop iteration at entry to the next, and the last at return.
    lines,origin=inspect.getsourcelines(p.evaluate)
    turn_start=next(origin+i for i,s in enumerate(lines) if s.strip()=='user=speaker=="USER"')
    visits=[]
    def trace(frame,event,arg):
        if frame.f_code is not p.evaluate.__code__:
            return None
        if event=="line" and frame.f_lineno==turn_start:
            d=frame.f_locals
            if "user" in d:
                visits.append(snapshot(d))
            else:
                need(tuple(d["state"])==(0,0,0) and not d["live"],"initial")
        if event=="return" and arg is not None:
            visits.append(snapshot(frame.f_locals))
        return trace
    prev=sys.gettrace()
    try:
        sys.settrace(trace)
        for domain,name,lines,mode in suite:
            before=len(visits)
            need(lines[-1][0]=="USER","final speaker")
            result=p.evaluate(lines[:-1],lines[-1][1],domain,mode)
            need(len(visits)-before==len(lines),"turn trace")
            end=visits[-1]
            final=dict(intent=(None,"set","query","other")[end[7]],time=p.tm.fmt(None if end[8]==h.NONE else end[8]),
                       reply=(None,"accept","reject")[end[10]],correct=bool(end[11]),commit=bool(end[12]))
            need(result==final,"final answer")
    finally:
        sys.settrace(prev)
    return visits


def replay(core,rows):
    xs=rows.copy()
    xs+=[encode("alarm","theta",True,"USER","")] * (-len(xs)%h.SLOTS)
    state=list(h.INITIAL)
    outputs=[]
    ticks=[]
    start=monotonic_ns()
    for pos in range(0,len(xs),h.SLOTS):
        raw,n=m.execute(core,"stream",state+sum(xs[pos:pos+h.SLOTS],[]))
        need(len(raw)==h.SLOTS*h.OUT,"stream width")
        batch=[raw[j:j+h.OUT] for j in range(0,len(raw),h.OUT)]
        outputs.extend(batch)
        ticks.append(n)
        state=batch[-1][:9]
    return outputs[:len(rows)],dict(calls=len(ticks),ticks=sum(ticks),peak=max(ticks),
               padding=len(xs)-len(rows),elapsed_ns=monotonic_ns()-start)


def analyze(suite,outputs):
    tally={mode:Counter() for mode in c.MODES}
    pulse={}
    times={mode:[] for mode in c.MODES}
    offset=0
    for domain,label,lines,mode in suite:
        trace=outputs[offset:offset+len(lines)]
        offset+=len(lines)
        stats=tally[mode]
        stats.update(dict(turns=len(lines),episodes=1,final_commits=trace[-1][12]))
        stamps=[]
        for k,((speaker,_),row) in enumerate(zip(lines,trace,strict=True)):
            if row[12]:
                need(speaker=="USER" and mode!="never" and all(row[13:21]) and row[5]==1,"commit order")
                stamps.append(k)
            if speaker=="SYSTEM":
                need(not any(row[10:21]),"system result")
            stats.update(dict(anchors=row[21],inactive=1-row[21],recalled=row[9],pulses=row[22],
                              proposals=row[3],commit=row[12],corrected=row[11],
                              fully_permitted=int(all(row[13:21]))))
        times[mode].append(stamps)
        if label.startswith("pulse_"):
            code=label[6:]
            anchor=trace[-3]
            if mode=="recent":
                need("".join(str(r[22]) for r in trace[:-2])==code,"pulse generation")
            info=dict(before=anchor[:3],attached=trace[-2][9],pending=trace[-2][3],commit=trace[-1][12])
            row=pulse.setdefault(code,{})
            need(row.setdefault(mode,info)==info,"domain difference")
    need(offset==len(outputs),"complete")
    return dict(arms={k:dict(v) for k,v in tally.items()},pulse=pulse,timing={k:c.fp(v) for k,v in times.items()},
                unequal_timing={a+"_"+b:sum(x!=y for x,y in zip(times[a],times[b],strict=True))
                                for a,b in (("theta","single"),("theta","recent"),("single","recent"))})


def test(vm):
    pins=m.verify(vm)
    core,about=m.build(False)
    suite=list(c.suite())
    rows=[encode(domain,mode,i==0,s,w) for domain,name,lines,mode in suite for i,(s,w) in enumerate(lines)]
    outputs,cost=replay(core,rows)
    independent=references(suite)
    for i,(a,b) in enumerate(zip(outputs,independent,strict=True)):
        if a!=b:
            raise ValueError(("differential",i,a,b))
    stats=analyze(suite,outputs)
    inputs=list(h.INITIAL)+encode("alarm","theta",True,"USER","")[1:]
    bad=[]
    for k,v in ((3,2),(7,-1),(8,1441),(9,4),(10,2),(11,2),(17,-1),(18,2),(-1,-1)):
        x=inputs.copy()
        x[k]=v
        bad.append((str((k,v)),"turn",x))
    files={k:m.digest(HERE/k) for k in ("hia_turn.py","hia_turn_cases.py","hia_turn_controls.py","hia_turn_eval.py")}
    return dict(schema="hia.turn.v1",pins=pins,program=about,episodes=len(suite),rows=len(rows),
                code=files,suite=c.fp(suite),encoded=c.fp(rows),observed=c.fp(outputs),reference=c.fp(independent),
                stats=stats,cost=cost,traps=m.trapped(core,bad),python=sys.version.split()[0],production=False,
                device_actions=0,physical_trunk_rerun=False,real_dialogues=0)


if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1])),sort_keys=True,indent=2))
