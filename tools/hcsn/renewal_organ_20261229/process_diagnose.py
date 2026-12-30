"""Exploratory training-grid diagnostics, with exact identities separate from admission."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_search import *
TRAIN='4abd2bc218ff1486b77652088b7ae5142ce15ef94c222a1ecb9cf861f9d7334c'
def norm(z):return ' '.join(z.casefold().split())
def typ(z):return z if z in ('-','?')else '@'
def switch(a,b):
    if a==b:return 'same'
    if a=='-':return 'create'
    if b=='-':return 'destroy'
    if '?'in (a,b):return 'resolution'
    return 'move'
def score(labels,guesses,base):
    from collections import Counter
    c=Counter()
    for x,y,seed in zip(labels,guesses,base,strict=True):
        x,y,seed=([norm(j)for j in q]for q in (x,y,seed))
        c['trajectory']+=x==y
        c['endpoint']+=x[-1]==y[-1]
        c['start']+=x[0]==y[0]
        for j,(z,v,t)in enumerate(zip(x,y,seed,strict=True)):
            if j==0:continue
            old=seed[j]==z
            hit=v==z
            event=switch(x[j-1],z)
            pred=switch(y[j-1],v)
            c['n']+=1
            c['post']+=hit
            c['same_type']+=typ(z)==typ(v)
            c['location']+=hit and typ(z)=='@'
            c['changed_post']+=hit and event!='same'
            c['change_event']+=event!='same' and event==pred
            c['all_events']+=event==pred
            c['gain']+=hit and not old
            c['loss']+=old and not hit
            c['typed_'+typ(z)+'_'+typ(v)]+=1
    return dict(c)
def run(train,path):
    parent,parser,engine=start(ROOT/'story_admitted.json',ROOT/'lexical_head.json',ROOT/'eventfield.b64')
    chosen,audit=search(parent,parser,engine)
    b=train.read_bytes()
    require(digest(b)==TRAIN)
    data=list(map(json.loads,b.splitlines()))
    labels=[s for z in data for s in z['states']]
    inputs=[(z['sentence_texts'],n)for z in data for n in z['participants']]
    require(len(labels)==len(inputs)==1439)
    table=[]
    prior=None
    def arm(m):
        w=variant(parent,m)
        cell=Tracker(parser,engine,w,verify=m in (0,31,63))
        return [cell.track(s,n)for s,n in inputs]
    for m in range(64):
        guesses=arm(m)
        if not m:prior=guesses
        scores=score(labels,guesses,prior)
        table.append(dict(mask=m,cost=audit['trials'][m]['cost'],**scores))
    ranked={metric:max(range(64),key=lambda j:table[j][metric])for metric in ['post','endpoint','location','change_event','trajectory']}
    show=sorted({0,3,31,60,63,*ranked.values()})
    out=dict(training=TRAIN,source=digest(Path(__file__).read_bytes()),masks=table,oracle=ranked,rows=engine.rows,
         self=audit['winner']['sha'],inputs=len(inputs),labels=sum(len(x)-1 for x in labels),calls=engine.calls)
    with path.open('xb')as f:f.write(encode(out))
    return {**out,'masks':[{k:v for k,v in table[m].items()if not k.startswith('typed_')}for m in show]}
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
