"""Supplement: minimum returned semantics under one possible false unit.
One strong use plus an adaptive binary ratification. Test-only. No authority is delegated.
"""
from pathlib import Path
import sys,hashlib,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import pizza_ask as a
def choose(x,ask):
    m=x['possible'];w=x['focus']
    if m.bit_count()not in (2,4)or x['text'].split().count(w)!=1:raise ValueError('public shape')
    key=a.ask_best(m)if m.bit_count()==2 else a.FULL
    capacity=m.bit_count().bit_length()-1
    q1=a.challenge(x,1,key)
    r1=a.parse(ask(q1),q1)
    if not r1:return 0,1,capacity
    solved,code=a.read(m,r1)
    if not code:return 0,1,capacity
    q2=a.challenge(x,2,'confirm/'+str(code))
    frame=ask(q2)
    if type(frame)is not list or len(frame)!=5 or any(type(t)is not type(v)or t!=v for t,v in zip(frame,q2)):
        return 0,2,capacity+1
    yes='yes use '+w+' in that sense'
    if frame[-1]!=yes:return 0,2,capacity+1
    return code,2,capacity+1
def proof():
    # Independent family-count audit. With at most one false unit, no truthful first-response collisions are admissible.
    # Each mask is tested against the complete allowed public role set and every alternative first report.
    from itertools import product
    checks={}
    for k in (2,4):
        sub={}
        for n in range(1,k+1):
            injective=0;count=0
            for answers in product(range(n),repeat=k):
                count+=1
                if all(len({j for j,v in enumerate(answers)if v==a})==1 for a in answers):injective+=1
            sub[n]=dict(all=count,injective=injective)
            if n<k and injective:raise ValueError('lower bound')
        valid=0;rejected=0
        for actual in range(k):
            for first,ack in product(range(k),(0,1)):
                errors=(actual!=first)+(ack!=int(actual==first))
                if errors>1:continue
                if ack:
                    if actual!=first:raise ValueError('robustness')
                    valid+=1
                else:rejected+=1
        checks[k]=dict(first=sub,correct=valid,refused=rejected,minimum_return_bits=(k-1).bit_length()+1)
    return checks
def run(deps):
    import pizza_panel_control as c
    from pizza_ask_predict import send,receive,ask_once
    W=c.s.weights();lex=c.s.lexicon()
    vm=c.h.Engine(deps)
    cache={};n=0;positive=0
    while True:
        x=receive()
        if x is None:break
        role,count,cap=choose(x,ask_once)
        if role:
            positive+=1
            k=x['text'],x['focus'],role
            if k not in cache:
                original=c.m.lex(x['text'],lex)
                events=list(original)
                j=events.index((0,(x['focus'],)))
                f=c.np.array(c.a.bits(role),dtype='<f4')
                events[j]=(c.s.route(f),events[j][1])
                y=c.h.batch(vm,[events],W)[0]
                signal=c.trace(events,W)
                answer=c.read_signal(dict(text=k[0],focus=k[1]),signal,y)
                c.demand(y==c.s.streams([events],lambda ids:W[ids])[0])
                c.demand(answer==[c.NAMES[role],x['focus'].upper()])
                cache[k]=role
            role=cache[k]
        send(['finish',[role,count,cap]])
        n+=1
    send(dict(logic=c.sha(Path(__file__).read_bytes()),n=n,positive=positive,unique=len(cache),hia=vm.details()))
if __name__=='__main__':run(sys.argv[1])
