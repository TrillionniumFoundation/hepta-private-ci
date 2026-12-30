"""Exploratory endogenous split. All selected predicates and polarities are read from the same HCSN head."""
from stream import *
from cell import Circuit,read,toggles,active,resume,raw,Native,parent
import sys
sys.path.insert(0,str(D))
from run import score,metric,write
from collections import defaultdict,Counter
from itertools import chain
import tempfile,sys,base64,zlib
GEO={131,159,19,20,276,740,36}
NATION={17,27,495,1376}
OFFICE={6,35,1037,1308}
PARENT={22,25}
MAKER={178,176,170,112,127}
def observable(result):
    p,h=result['bound']
    candidate=p['agree']
    assert candidate and h['winner']
    r=[edge[1] for edge in h['winner']]
    rg=set(r)
    flags=[len(r)>2,len(r)==4,h['groups']>h['winning'],h['winning']>1,h['eligible']>h['terminals'],h['eligible']>2,
           result['atoms'][0]['agree']==candidate,result['mixed'][0]['agree']==candidate,len(rg)<len(r),
           r[0] in GEO,r[-1] in GEO,r[0] in NATION or r[-1] in NATION,
           bool(rg&OFFICE),bool(rg&PARENT),bool(rg&MAKER)]
    return sum(int(v)<<j for j,v in enumerate(flags))
def visible(root,streams):
    public={}
    for tag in IDS:
        b=(root/'mq_world_blind'/(tag+'_answers.json')).read_bytes()
        tab=iter(observable(item) for item in json.loads(b) if item['bound'][0]['agree'])
        for env in streams[tag]:
            public[env]=tuple((a,next(tab)) for a,d in env.public)
            assert all((d>2)==bool(w&1) and (d==4)==bool(w&2) for (a,d),(s,w) in zip(env.public,public[env]))
        assert next(tab,None) is None
    return public
AUX=UNUSED[576:]
assert len(AUX)==896
def slot(a,lane):return a if lane==0 else UNUSED[INDEX[a]]
def route(flag,x):return 0 if flag==0 else ((x>>(flag-1))&1)
def encode_head(shadow,choices):
    if len(choices)>64:raise ValueError('selector capacity')
    values=set()
    for a in VALID:
        if a not in choices:
            if shadow[a]:values.update([slot(a,0),slot(a,1)])
        else:
            flag,z,o=choices[a]
            if z:values.add(slot(a,0))
            if o:values.add(slot(a,1))
    for i,(a,(flag,z,o)) in enumerate(sorted(choices.items())):
        assert 1<=flag<=15 and z!=o
        word=(flag<<10)+INDEX[a]
        values.update(AUX[14*i+j] for j in range(14) if (word>>j)&1)
    return toggles(values)
def scan(bit):
    mapping={}
    prev=-1
    for i in range(64):
        code=sum(int(bit(AUX[14*i+j]))<<j for j in range(14))
        if code==0:
            prev=1024
            continue
        rank=code&1023
        op=code>>10
        if not prev<rank<len(VALID) or not op:raise ValueError('invalid split code')
        a=VALID[rank]
        if bit(slot(a,0))==bit(slot(a,1)):raise ValueError('dead split')
        mapping[a]=op
        prev=rank
    for a in VALID:
        if a not in mapping and bit(slot(a,0))!=bit(slot(a,1)):raise ValueError('unbound branch')
    return mapping
def decoder(data):
    # No label, source ID, selected test, shadow head or protected record required at inference.
    mask,y=read(data)
    from cell import reference,words
    if reference(words(mask))!=data:raise ValueError('noncanonical weights')
    mapping=scan(lambda a:active(mask,a))
    def output(a,w):
        if type(a)!=int or a not in INDEX or type(w)!=int or not 0<=w<32768:raise ValueError('signal range')
        return active(mask,slot(a,route(mapping.get(a,0),w)))
    return output,mapping
def options(samples):
    # Return all single-predicate separators, no learned lookup of the full feature vector.
    for op in range(1,16):
        zero={y for w,y in samples if not route(op,w)}
        one={y for w,y in samples if route(op,w)}
        if len(zero)==len(one)==1 and zero!=one:yield op,next(iter(zero)),next(iter(one))
def direct(a,w,s,f):
    if a not in f:return s[a]
    op,z,o=f[a]
    return o if w&(1<<(op-1)) else z
def costs(samples):
    # Independent 32-way enumeration under a single bit, and unrestricted complete feature partition.
    c=Counter(samples)
    u={w for w,y in c}
    full=sum(min(c[w,0],c[w,1]) for w in u)
    single=min(sum(t for (w,y),t in c.items() if int(bool(w&(1<<j)))^polarity!=y)
               for j in range(15) for polarity in range(2))
    trivial=min(sum(n for (w,y),n in c.items() if y==q) for q in (0,1))
    return [trivial,min(trivial,single),full]
def one(kernel,initial,schedule,root,streams,v):
    processor=Circuit(kernel,initial,2)
    shadow={a:int(source(a%16,a//16)) for a in VALID}
    groups_seen=Counter()
    seen=defaultdict(Counter)
    f={}
    processor.update(encode_head(shadow,f),'reserve')
    pre=metric()
    runs=[]
    reader=Receipts(root)
    progress=[]
    failed=Counter()
    for step,part in enumerate(schedule,1):
        xs=[v[r] for r in part]
        flat=list(chain.from_iterable(xs))
        raw_before=processor.snap().raw
        predict,mapping=decoder(raw_before)
        given=[predict(a,w) for a,w in flat]
        assert given==[direct(a,w,shadow,f) for a,w in flat]
        old=[int(source(a%16,a//16)) for a,w in flat]
        baseline=[shadow[a] for a,w in flat]
        # Additional digest explicitly binds the full exogenous feature bits, not just the old address.
        token=sha(pack((flat,given,baseline)))
        opened=reader.reveal(part,dict(hcsn=given,shadow=baseline))
        y=list(chain.from_iterable(opened))
        pre.update(score(y,given,old))
        for rec,replies in zip(xs,opened,strict=True):
            groups_seen.update(set(a for a,w in rec))
            for (a,w),q in zip(rec,replies,strict=True):seen[a][w,q]+=1
        changed=[]
        incompatible=[]
        for a,samples in sorted(seen.items()):
            classes={q for w,q in samples}
            if len(classes)==1 and groups_seen[a]>=3:shadow[a]=next(iter(classes))
            if shadow[a]==source(a%16,a//16) or len(classes)==1:continue
            if a in f and all(direct(a,w,shadow,f)==q for w,q in samples):continue
            pick=next(options(samples),None)
            if pick is None:
                incompatible.append(a)
                failed['incompatible_steps']+=1
            elif a not in f and len(f)>=64:
                incompatible.append(a)
                failed['capacity_steps']+=1
            else:
                changed.append([a,*pick])
                f[a]=pick
        start=len(processor.actions)
        processor.update(encode_head(shadow,f),'issued')
        after,chosen=decoder(processor.snap().raw)
        assert chosen=={a:spec[0] for a,spec in f.items()}
        shortfall=0
        for a,samples in seen.items():
            for (w,q),n in samples.items():
                out=after(a,w)
                assert out==direct(a,w,shadow,f)
                if predict(a,w)==q:assert out==q
                if shadow[a]!=source(a%16,a//16) and out!=q:shortfall+=n
        assert bool(shortfall)==bool(incompatible)
        runs.append(dict(batch=step,token=token,steps=processor.actions[start:],edits=changed,
              failures=incompatible,shortfall=shortfall,version=processor.snap().serial))
        progress.append(shortfall)
    reader.close(streams)
    # Re-evaluate bounds only after all blocks have been processed.
    evidence={}
    ys,ps,baseline=[],[],[]
    for a,samples in sorted(seen.items()):
        if shadow[a]!=source(a%16,a//16) and len({q for w,q in samples})>1:
            evidence[a]=dict(losses=costs(list(samples.elements())),selector=f.get(a),feasible=len(list(options(samples))))
        for (w,y),n in samples.items():
            ys.extend([y]*n)
            ps.extend([after(a,w)]*n)
            baseline.extend([int(source(a%16,a//16))]*n)
    # Verify metadata and outputs by independently executing the two events for every occupied address.
    from cell import events,request,np
    vectors,queries=events(16)
    W=np.frombuffer(processor.snap().raw,'<f4').reshape(16,128)
    def event(t):
        z=request(2048,30,16,W,vectors[t%16],queries[t//16])
        assert abs(z)>.94
        return int(z>0)
    assert scan(event)==chosen
    end,undo=processor.close()
    receipt=dict(pre=pre,final=score(ys,ps,baseline),cases=evidence,selectors=len(f),
         ever_shortfall=max(progress),end_shortfall=progress[-1],failed=failed,work=processor.footprint)
    trace=dict(head=end,trail=runs,undo=undo,setup=processor.actions[:2])
    return receipt,trace
def run(root,out):
    streams={tag:index(tag,groups(root,tag)[0]) for tag in IDS}
    v=visible(root,streams)
    report={'plan':sha((D/'SPLIT_PLAN_ZH.md').read_bytes()),'streams':{}}
    archive={}
    with tempfile.TemporaryDirectory(dir=D) as t:
        kernel=Native(root/'deps',Path(t))
        for name,(schedule,boundary) in schedules(streams).items():
            print(name,flush=True)
            report['streams'][name],archive[name]=one(kernel,parent(root),schedule,root,streams,v)
    write(out,'SPLIT.json',pack(report)+b'\n')
    write(out,'SPLIT.z.base64',base64.b64encode(zlib.compress(pack(archive),9))+b'\n')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve() if len(sys.argv)>2 else D)
