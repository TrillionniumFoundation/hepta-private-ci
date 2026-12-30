"""Post-hoc clock decomposition. Same inputs and parent, no new held-out claim."""
from eval_growth import *
from itertools import product
from dataclasses import replace
ALT=('global1','global2','global3','local2','local3','birth3','old_at3','new_with2',
     'two_no_reinforce','two_no_decay','direct3','flat3')

def versions(streams,snapshots):
    """Reconstruct integer drives separately, then evaluate all short histories using native HIA."""
    seen=set()
    counts=[]
    for block in streams:
        u=Counter()
        for text in block:
            if fold(text) in seen:continue
            seen.add(fold(text))
            u.update(evidence([text]))
        counts.append(u)
    table={}
    calls=0
    for size in range(1,4):
        for history in product(range(3),repeat=size):
            h=ThetaMemory(backend='hia')
            direct=ThetaMemory(backend='q24')
            for z in history:
                x=np.asarray([z/2])
                y=h.step(x,dt=.27)
                require(np.array_equal(y,direct.step(x,dt=.27)))
            table[history]=int(np.rint(min(1.,float(y[0])*2)*65536))
            calls+=h.native_calls
    def history(key,t):return tuple(min(2,u[key]) for u in counts[:t])
    def assign(j,func):
        return Field(tuple((key,i,func(history(key,j),key,i)) for key,i,g in snapshots[j-1].rows))
    for j in range(1,4):require(assign(j,lambda h,k,i:table[h])==snapshots[j-1])
    def local(h,k,i):return table[tuple(z for z in h if z)]
    def birth(h,k,i):return table[(next(z for z in h if z),)]
    # Reuse second-generation addresses and apply third-generation strengths only there.
    s1,s2,s3=snapshots
    require(s1.address==s2.address)
    old_at3=assign(2,lambda h,k,i:s3.weights[i])
    new_with2=assign(3,lambda h,k,i:s2.weights.get(i,s3.weights[i]))
    # Partition generation 2 into the untouched and re-observed columns.
    no_reinf=assign(2,lambda h,k,i:s1.weights[i] if h[1] else s2.weights[i])
    no_decay=assign(2,lambda h,k,i:s2.weights[i] if h[1] else s1.weights[i])
    options=[s1,s2,s3,assign(2,local),assign(3,local),assign(3,birth),old_at3,new_with2,no_reinf,no_decay,s3,s3]
    return options,dict(history_count=len(table),history_sha=sha(pack(sorted(table.items()))),calls=calls,
        sources=[sha(pack(sorted(t.items()))) for t in counts],configs={k:v.version for k,v in zip(ALT,options)})

def audit(cache=None):
    locked()
    streams,archive=inputs(cache)
    # Regenerate with the host integer path and replay every old split and arm.
    orig=(HERE/'RESULTS.json').read_bytes()
    require(sha(orig)=='72f2905802bb38973c03d7f8da35dc18b11abf7ca13d4580f4dbcf6e8f0da5f1')
    published=json.loads(orig)
    snapshots,raw,check=grow(streams,'q24')
    require([s.version for s in snapshots]+[raw.version]==published['versions'])
    opts,clock=versions(streams,snapshots)
    require(clock['sources']==[s['support'] for s in published['editor']['stages']])
    corpus=json.loads(test_bytes(archive))['data']
    ref,docs,summary=infer(corpus,streams,snapshots,raw)
    require(sha(pack(ref))==published['predictions'])
    alt=[]
    group=Counter()
    ix=-1
    queries=[e for a in corpus for p in a['paragraphs'] for e in p['qas']]
    for (pi,novel,protected,flags,pos),e in zip(ref,queries,strict=True):
        if pi!=ix:obj=Relation(docs[pi]);ix=pi
        q=e['question']
        state=obj.scores(q)
        cand=[read(obj,q,v,mode='direct' if k=='direct3' else 'flat' if k=='flat3' else 'theta',
                   shared=state)[0] for k,v in zip(ALT,opts,strict=True)]
        require(cand[:3]==pos[2:5] and cand[-2:]==[pos[6],pos[5]])
        if protected:require(all(z==pos[1] for z in cand))
        if novel:
            # An old address always takes precedence over a later one.
            # Thus changing old gains and adding new addresses have disjoint effects here.
            for final,before,left,right in [(1,0,8,9),(2,1,6,7)]:
                x,y=cand[left]!=cand[before],cand[right]!=cand[before]
                require(not(x and y))
                require(cand[final]==(cand[left] if x else cand[right] if y else cand[before]))
                group[f'g{final+1}_left']+=x
                group[f'g{final+1}_right']+=y
        alt.append(cand)
    commitment=sha(pack(alt))
    require(rate(corpus,ref,docs)['results']==published['results'])
    out=defaultdict(Counter)
    comparisons=defaultdict(Counter)
    for (pi,novel,protected,flags,pos),p,e in zip(ref,alt,queries,strict=True):
        if not novel:continue
        choices=dict(zip(ALT,p))
        choices['old']=pos[1]
        refs={norm(v['text']) for v in e['answers']}
        got={}
        for k,(a,b) in choices.items():
            text=docs[pi][a:b]
            match,f=score(norm(text),refs)
            got[k]=int(match and bool(text))
            out[k].update(n=1,exact=got[k],f1=f)
        for after,before in [('global2','global1'),('global3','global2'),('two_no_reinforce','global1'),
            ('two_no_decay','global1'),('old_at3','global2'),('new_with2','global2'),('local2','global1'),
            ('local3','local2'),('local3','global3'),('local3','old'),('birth3','global1'),('birth3','old')]:
            comparisons[after+'__'+before].update(gain=int(got[after]>got[before]),loss=int(got[before]>got[after]),
                moved=int(choices[after]!=choices[before]))
    for c in out.values():c['f1']=round(100*c['f1']/c['n'],7)
    return dict(clock=clock,prior_predictions=published['predictions'],commitment=commitment,
            changed=group,scores=out,pairs=comparisons)
if __name__=='__main__':print(json.dumps(audit(),sort_keys=True,indent=1))
