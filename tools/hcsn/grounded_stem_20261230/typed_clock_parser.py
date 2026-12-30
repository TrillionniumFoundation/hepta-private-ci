"""Controlled Chinese fixtures and information-loss pairs. No corpus, learned model or live requests."""
from hashlib import sha256
import json,re
from time import perf_counter_ns
if __package__:
    from . import typed_clock as c,typed_clock_cases as cases
else:
    import typed_clock as c,typed_clock_cases as cases

OWNER=("甲端","乙端")
FIELD=("分钟","数量","分区")
ACTION=("等待","设为","改述为","丢弃","清空","全部重置","读取","询问","同意","拒绝")


def render(event):
    c.valid(event)
    op,j,v,t=event
    action=ACTION[op]
    if op in (c.RESET,c.WAIT):
        return action
    owner=OWNER[j//3]
    if op==c.CLEAR:
        return owner+action
    head=owner+FIELD[j%3]+action
    if t:
        head+=str(t)+"号"
    if v:
        head+=("并复述" if op==c.YES else "")+str(v-1)
    return head


def parse(text):
    if text in ("等待","全部重置"):
        return (c.WAIT if text=="等待" else c.RESET,0,0,0)
    match=re.fullmatch(r"(甲端|乙端)(.*)",text)
    if not match:
        raise ValueError("source")
    source,tail=match.groups()
    j=3*OWNER.index(source)
    if tail=="清空":
        return (c.CLEAR,j,0,0)
    match=re.fullmatch(r"(分钟|数量|分区)(设为|改述为|丢弃|读取|询问|同意|拒绝)(?:([1-3])号)?(并复述)?(0|[1-9][0-9]{0,3})?",tail)
    if not match:
        raise ValueError("field")
    field,action,t,echo,v=match.groups()
    op=ACTION.index(action)
    if bool(echo)!=(op==c.YES and v is not None):
        raise ValueError("unbound echo")
    e=(op,j+FIELD.index(field),int(v)+1 if v is not None else 0,int(t or 0))
    c.valid(e)
    return e


def collisions():
    a=(c.PUT,0,5,0)
    b=(c.PUT,3,7,0)
    p=(c.ASK,0,0,1)
    return {
        "source":([a,b],(c.GET,0,0,0),(c.GET,3,0,0),"甲端|乙端"),
        "field":([(c.PUT,1,5,0),(c.PUT,2,7,0)],(c.GET,1,0,0),(c.GET,2,0,0),"数量|分区"),
        "ticket":([a,p],(c.YES,0,0,1),(c.YES,0,0,2),r"[1-3]号"),
        "restatement":([a,p],(c.YES,0,5,1),(c.YES,0,6,1),r"并复述[0-9]+"),
    }


def full():
    for i in range(6):
        yield (c.GET,i,0,0)
        yield (c.NO,i,0,0)
        yield (c.DROP,i,0,0)
        for t in (1,2,3):
            yield (c.ASK,i,0,t)
            yield (c.YES,i,0,t)
        for v in range(1,c.CAP[i]+1):
            yield (c.PUT,i,v,0)
            yield (c.ECHO,i,v,0)
            for t in (1,2,3):
                yield (c.YES,i,v,t)
    yield c.IDLE
    yield (c.CLEAR,0,0,0)
    yield (c.CLEAR,3,0,0)
    yield (c.RESET,0,0,0)


def run():
    all_rows=list(full())
    clean=[render(e) for e in all_rows]
    c.need(len(set(clean))==len(clean)==15178 and list(map(parse,clean))==all_rows,"alphabet")
    groups,_=cases.groups()
    rows=[e for v in groups.values() for seq in v for e in seq]
    texts=[render(e) for e in rows]
    start=perf_counter_ns()
    result=list(map(parse,texts))
    elapsed=perf_counter_ns()-start
    c.need(rows==result,"grammar")
    bad=["分钟设为1","甲端设为1","甲端数量设为64","甲端分钟设为1440","甲端分区同意",
         "乙端分区读取8","甲端分钟设为09","甲端分钟同意1号12","甲端分钟读取并复述3","甲端或乙端清空"]
    for text in bad:
        try:
            parse(text)
        except ValueError:
            pass
        else:
            raise ValueError("accepted out-of-grammar input")
    conflicts={}
    for label,(prefix,x,y,pattern) in collisions().items():
        pair=[prefix+[item] for item in (x,y)]
        projected=[[re.sub(pattern,"",render(e)) for e in seq] for seq in pair]
        targets=[list(c.oracle(seq))[-1][-2:] for seq in pair]
        c.need(projected[0]==projected[1] and targets[0]!=targets[1],"indistinguishable pair")
        conflicts[label]=targets
    return dict(grammar_size=len(clean),tested=len(rows),text_sha=sha256("\n".join(texts).encode()).hexdigest(),
                parser_ns=elapsed,rejected=len(bad),lossy_examples=conflicts)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
