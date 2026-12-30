"""Bounded transition scenarios. Commands use a historical cursor to exercise stale messages."""
if __package__:
    from . import hia_generation_logic as l
else:
    import hia_generation_logic as l

# a(issued_at,source,operation[,mutation]) or r(issued_at,target[,mutation]).
# A process opens one session, applies the listed commands, then closes or exits abruptly.
STAGES=[
    ("before",[["a",0,0,0]]),
    ("after",[["a",0,0,0]]),
    ("close",[["a",0,0,0],["a",1,0,0],["a",1,0,1],["a",1,0,2]]),
    ("close",[["a",2,2,1]]),
    ("close",[["a",3,0,1]]),
    ("close",[["a",4,5,0]]),
    ("close",[["a",5,2,0],["a",5,2,0,"counts"],["a",5,0,0]]),
    ("close",[["r",6,2,"target"],["r",6,2]]),
    ("close",[["r",6,2],["a",2,2,1],["a",7,2,1]]),
    ("close",[["a",8,5,0]]),
    ("close",[["a",9,1,0]]),
    ("close",[["r",10,2]]),
    ("close",[["r",11,7],["a",11,0,2]])]


def proposal(plan,history,spec):
    kind,version=spec[:2]
    expected=history[version]
    if kind=="a":
        source,op=spec[2:4]
        data=expected+[source,op]+l.evidence(plan,source,op)
        if spec[-1]=="counts":
            data[-1]+=1
        return "advance",data
    l.need(kind=="r","request kind")
    archive=history[spec[2]]
    request=archive.copy()
    if spec[-1]=="target":
        request[-1]=(request[-1]+1)%13
    return "restore",expected+archive+request


def simulate(plan,core):
    head=l.origin(core,plan)
    entries=[]
    history=[l.ZERO]
    cases=[]
    for phase,commands in STAGES:
        rows=[]
        for spec in commands:
            method,data=proposal(plan,history,spec)
            answer=l.judge(plan,history[-1],method,data)
            duplicate=any([method,data]==x[:2] for x in entries)
            rows.append(dict(spec=spec,kind=method,request=l.fp(data),answer=answer,duplicate=duplicate))
            if answer["status"]=="apply" and phase!="before":
                head=l.receipt(l.origin(core,plan),head,method,data,answer)
                entries.append([method,data,answer,head])
                history.append(answer["state"])
        cases.append(dict(phase=phase,rows=rows,head=head,final=history[-1]))
    l.validate(core,plan,entries)
    return cases,entries
