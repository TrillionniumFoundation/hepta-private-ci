"""Independent reference by integer stepping. No labels cross into the Rust binary."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json,sys,subprocess
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from stage import B,init,independent,identity,weights,Q,PAGE
def sha(b):return sha256(b).hexdigest()
def prepare(head,panel):
    rows=[{}]
    tags=[]
    def put(a,d,k='plain',role=None,err=0,vision=False):
        row=dict(series=[a*(Q//1024),d*(Q//1024)])
        if role is not None:
            row.update(break_role=role,offset=err,paired=panel=='matched')
        if vision:
            row['stroke']=head.extra[len(rows)%len(head.extra)].tolist()
            row['holes']=[0]*9
        rows.append(row)
        tags.append((k,a,d,role,err))
    grid=[-999,-333,-123,-91,-73,-61,-41,-29,-17,-7,0,7,17,29,41,61,73,91,123,333,999]
    for i,a in enumerate(grid):
        for h,d in enumerate(grid[1:-1]):
            put(a,d,vision=(i+h)%2==0)
    errors=[64,-64,268,-268,269,-269,320,-320] if panel=='original' else [1,-1,2,-2,3,-3,270,-270]
    for j in range(7):
        for err in errors:
            put(0,0,'wrong_zero',j,err)
    for j in range(7):
        for err in [-128,128,-320,320]:
            put((-1 if err>0 else 1),0,'sign_flip',j,err)
    for i in range(12):
        tags.append(('absent',0,0,None,0))
        rows.append({'holes':[int(q==i%9)*Q for q in range(9)]})
    while len(tags)<512:
        i=len(tags)
        put(999 if i%2 else -999,999 if i%3 else -999,'extreme')
    assert len(tags)==512
    for i in range(8):
        put(11,97,'expired')
    return rows,tags

def reference(a,d):
    out=[]
    x=a
    total=0
    for i in range(1,65):
        total+=x
        if (i&(i-1))==0:
            out.append(64*(x if len(out)%2==0 else total))
        x+=d
    return out
def run_case(work,tree,panel,scale):
    page=np.fromfile(work/'binding/chain34.u8','u1').reshape(2560,28)
    head,w=weights(page)
    manifest=identity(w)
    rows,tags=prepare(head,panel)
    request=dict(scale=scale,page=PAGE,labels=head.ids.tolist(),cases=rows,**{k:a.ravel().tolist() for k,a in w.items()})
    msg=json.dumps(request,separators=(',',':')).encode()
    run=subprocess.run([tree/'target/debug/neuron-consumer'],cwd=tree,input=msg,stdout=subprocess.PIPE,check=True)
    actual=json.loads(run.stdout)
    assert actual['manifest']==manifest.hex() and actual['no_modalities']==1
    assert actual['calls']==len(tags)==len(actual['results'])
    assert len(set(actual['definitions']))==len(set(actual['heads']))==7
    counts=Counter()
    events=[Counter() for _ in range(7)]
    proof=set()
    stable=[]
    timed=[]
    scenarios={}
    decisions=bytearray()
    for n,(packet,(kind,a,d,role,err),observed) in enumerate(zip(rows[1:],tags,actual['results']),1):
        req={k:v for k,v in packet.items() if k in w}
        mask,_,key,values=independent(req,w,manifest)
        bits,stem,case=observed
        assert (mask,key)==(bits,stem) and len(case)==7
        for j,(expected,resp) in enumerate(zip(reference(a,d),case)):
            value,y,conf,ood,evidence,checkpoint,semantic,operation,output,latency=resp
            stable.append((value,y,conf,ood,checkpoint,semantic,operation))
            timed.append((evidence,output,latency))
            assert evidence not in proof and int(evidence,16)>0
            proof.add(evidence)
            e=err if j==role else 0
            assert value==expected+e,(n,j,resp,expected)
            loss=0 if panel=="matched" else abs(e)*1000000//scale
            assert (conf,ood)==((1000000-loss,loss) if n<=512 else (0,1000000)),(n,j,resp)
            in_domain=n<=512 and not mask&4
            wanted=2 if not in_domain or expected==0 else int(expected<0)
            predicted=2 if not in_domain or value==0 or loss>0 else int(value<0)
            assert y==predicted,(n,j,y,predicted)
            decisions.extend([wanted,y])
            events[j][['positive','negative','refused'][y]]+=1
            if e:
                detail=scenarios.setdefault(str(abs(e)),Counter())
                detail['trials']+=1
                if y==2:detail['rejected']+=1
                else:detail['wrong']+=int(y!=wanted)
                if y==2 and wanted!=2:detail['refuse_nonzero']+=1
                if y!=2 and y!=wanted:counts['wrong_injected']+=1
            else:
                assert y==wanted
                counts['unmodified']+=1
                if in_domain and y!=2:counts['nonzero_issued']+=1
                if in_domain and expected==0:counts['zero_refused']+=1
                if not in_domain:counts[kind]+=1
                if role is not None:counts['other_cells_preserved']+=1
    def summarise(data):
        return sha(json.dumps(data,separators=(',',':')).encode())
    effect='arithmetic-only synthetic calibration'
    return dict(shared=actual['calls'],definition=actual['definitions'],head=actual['heads'],
            page=PAGE,decisions=sha(decisions),identities=len(proof),registered_roles=7,
            arms=events,injections=scenarios,cases=counts,packet=sha(msg),expired_after=512,
            stable=summarise(stable),timing=dict(trace=sha(run.stdout),receipts=summarise(timed),latency_range=[min(v[2] for v in timed),max(v[2] for v in timed)]),external_effects=0,profiles=effect)
def test(work,tree):
    trials={}
    for panel in ('original','unit','matched'):
        a=run_case(work,tree,panel,16*Q)
        b=run_case(work,tree,panel,1000000)
        assert a['head']==b['head'] and not set(a['definition'])&set(b['definition'])
        assert a['cases']['unmodified']==b['cases']['unmodified']==3556
        if panel=='matched':
            assert a['decisions']==b['decisions'] and b['cases']['wrong_injected']>0
        else:
            assert a['cases']['wrong_injected']>0 and not b['cases'].get('wrong_injected')
            assert sum(v.get('rejected',0) for v in b['injections'].values())==84
        if panel=='original':assert a['cases']['wrong_injected']==36
        trials[panel]={'inherited':a,'exact':b}
    return trials

def compare(a,b):
    differences=[]
    for p,versions in a.items():
        for name,r in versions.items():
            other=b[p][name]
            for k,v in r.items():
                if k!='timing':assert v==other[k],(p,name,k)
            if r['timing']['trace']!=other['timing']['trace']:differences.append([p,name])
    return differences

def reproduce(work,source):
    with B.TemporaryDirectory(dir=B.ROOT) as p:
        tree=Path(p)
        init(tree,source)
        (tree/'src/main.rs').write_bytes((D/'main.rs').read_bytes())
        B.cargo(tree,'build','--locked','--quiet')
        return test(work,tree)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(reproduce(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,sort_keys=True))
