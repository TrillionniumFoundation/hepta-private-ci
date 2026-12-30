"""Post-hoc variant: closest feasible retrospective repair with hard protection of every acquired success."""
from split import *
def pick(a,entries,defaults,current):
    # Enumerate all 30 nonconstant tests. Keeping the shadow constant is the only other relevant option.
    old=current.get(a)
    prior=defaults[a]
    def outcome(v,c):
        if c is None:return prior
        op,x,y=c
        return y if (v>>(op-1))&1 else x
    choices=[None]+[(i,q,1-q) for i in range(1,16) for q in (0,1)]
    best=None
    for j,version in enumerate(choices):
        if any(outcome(w,old)==truth and outcome(w,version)!=truth for w,truth in entries):continue
        new_good=new_block=0
        for (w,truth),n in entries.items():
            if outcome(w,old)!=truth and outcome(w,version)==truth:
                if truth:new_good+=n
                else:new_block+=n
        merit=(new_good+new_block,new_good+4*new_block,int(old==version),-j)
        if best is None or merit>best[0]:best=(merit,version)
    assert best is not None
    return best
def trial(k,initial,root,streams,schedule,v):
    c=Circuit(k,initial,2)
    review=Receipts(root)
    shadow={a:int(source(a%16,a//16)) for a in VALID}
    samples=defaultdict(Counter)
    n=Counter()
    selected={}
    c.update(encode_head(shadow,selected),'reserve')
    pre=metric()
    trail=[]
    for step,part in enumerate(schedule,1):
        public=[v[x] for x in part]
        flat=list(chain.from_iterable(public))
        before,mapping=decoder(c.snap().raw)
        answers=[before(a,w) for a,w in flat]
        assert answers==[direct(a,w,shadow,selected) for a,w in flat]
        base=[int(source(a%16,a//16)) for a,w in flat]
        legacy=[shadow[a] for a,w in flat]
        token=sha(pack((flat,answers,legacy)))
        feedback=review.reveal(part,dict(hcsn=answers,shadow=legacy))
        pre.update(score(list(chain.from_iterable(feedback)),answers,base))
        for row,labels in zip(public,feedback,strict=True):
            n.update(set(a for a,w in row))
            for (a,w),y in zip(row,labels,strict=True):samples[a][w,y]+=1
        changes=[]
        gains=0
        for a,evidence in sorted(samples.items()):
            truths={g for w,g in evidence}
            old=source(a%16,a//16)
            if len(truths)==1:
                if n[a]>=3:shadow[a]=next(iter(truths))
            elif shadow[a]!=old:
                credit,choice=pick(a,evidence,shadow,selected)
                if choice!=selected.get(a):
                    assert choice is not None and credit[0]>0
                    changes.append([a,*choice])
                    selected[a]=choice
                    gains+=credit[0]
        # No capacity competition. If this check fails, a joint routing optimization would be needed.
        assert sum(y!=source(a%16,a//16) for a,y in shadow.items())<=64
        j=len(c.actions)
        c.update(encode_head(shadow,selected),'issued')
        after,table=decoder(c.snap().raw)
        short=0
        failed=[]
        for a,evidence in sorted(samples.items()):
            bad=False
            for (w,y),z in evidence.items():
                p=after(a,w)
                assert p==direct(a,w,shadow,selected)
                if before(a,w)==y:assert p==y
                if shadow[a]!=source(a%16,a//16) and p!=y:
                    short+=z
                    bad=True
            if bad:failed.append(a)
        trail.append(dict(batch=step,token=token,steps=c.actions[j:],edits=changes,failures=failed,
                          shortfall=short,version=c.snap().serial,improved=gains))
    review.close(streams)
    ys,pred,base=[],[],[]
    cases={}
    for a,evidence in sorted(samples.items()):
        if shadow[a]!=source(a%16,a//16) and len({y for w,y in evidence})>1:
            cases[a]=dict(losses=costs(list(evidence.elements())),selector=selected.get(a))
        for (w,y),z in evidence.items():
            ys.extend([y]*z)
            pred.extend([after(a,w)]*z)
            base.extend([int(source(a%16,a//16))]*z)
    head,undo=c.close()
    return (dict(pre=pre,final=score(ys,pred,base),cases=cases,selectors=len(selected),
                  end_shortfall=short,work=c.footprint),
            dict(head=head,trail=trail,undo=undo,setup=c.actions[:2]))
def run_all(root,out):
    streams={tag:index(tag,groups(root,tag)[0]) for tag in IDS}
    v=visible(root,streams)
    report={'plan':sha((D/'REFINE_PLAN_ZH.md').read_bytes()),'streams':{}}
    archive={}
    with tempfile.TemporaryDirectory(dir=D) as t:
        kernel=Native(root/'deps',Path(t))
        for name,(schedule,boundary) in schedules(streams).items():
            print(name,flush=True)
            report['streams'][name],archive[name]=trial(kernel,parent(root),root,streams,schedule,v)
    write(out,'REFINE.json',pack(report)+b'\n')
    write(out,'REFINE.z.base64',base64.b64encode(zlib.compress(pack(archive),9))+b'\n')
if __name__=='__main__':
    assert __debug__
    run_all(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve() if len(sys.argv)>2 else D)
