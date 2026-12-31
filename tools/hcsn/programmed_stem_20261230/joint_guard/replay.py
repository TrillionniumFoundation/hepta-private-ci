"""Consume the actual bridge parameters from the dual-speech and exact-math layer."""
from pathlib import Path
import sys,json,struct,subprocess
from hashlib import sha256
from collections import Counter
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_role'))
from trials import prepare,reference
from stage import init,B,Q,weights,identity,independent,PAGE

def h(v):return sha256(v).hexdigest()
def binding(work,edition,version):
    ref=json.loads((D.parent/'joint_patch/CIRCUIT.json').read_bytes())
    expect=next(x for x in ref[edition]['changes'] if x['version']==version)
    data=(work/'signal'/edition/(version+'34.u8')).read_bytes()
    assert len(data)==71680 and h(data)==expect['page']
    b=np.frombuffer(data,'u1')
    assert b.max()==1
    raw=np.packbits(b[70328:70816],bitorder='little').tobytes()
    assert not b[70816:].any() and len(raw)==61 and h(raw)==expect['code']
    magic,scale,duration,limit=struct.unpack('<4sIHH',raw[:12])
    commands=[list(t) for t in struct.iter_unpack('<BBbbbbb',raw[12:])]
    assert magic==b'JRC1' and len(commands)==7
    cfg=dict(scale=scale,duration=duration,limit=limit,heads=commands)
    assert cfg==expect['view']
    # Underlying stroke and series coefficients are identical in these two encoders.
    # The other fields, including the 6,000-bit temporal slice, are not consumed here.
    origin=np.fromfile(work/'binding/chain34.u8','u1')
    assert h(origin)==PAGE
    for start,stop in [(35840,44336),(50336,56296)]:
        assert np.array_equal(b[start:stop],origin[start:stop])
    restored=origin.copy()
    restored[35840:44336]=b[35840:44336]
    restored[50336:56296]=b[50336:56296]
    return cfg,weights(restored.reshape(2560,28)),h(data)

def run(work,tree,edition,version):
    cfg,(head,w),page=binding(work,edition,version)
    manifest=identity(w)
    rows,tags=prepare(head,'matched')
    # Append an intentional input substitution, before either reader sees the input.
    rows[1:1]=[{'series':[i*(Q//1024),0]} for i in [-19,23,-31,37]]
    tags[0:0]=[('common_source',i,0,None,0) for i in [-19,23,-31,37]]
    del rows[513:517];del tags[512:516]
    assert len(tags)==520
    msg=dict(control=cfg,page=page,labels=head.ids.tolist(),cases=rows,
             **{k:v.ravel().tolist() for k,v in w.items()})
    raw=json.dumps(msg,separators=(',',':')).encode()
    r=json.loads(subprocess.run([tree/'target/debug/neuron-consumer'],input=raw,
                stdout=subprocess.PIPE,check=True,cwd=tree).stdout)
    assert r['manifest']==manifest.hex() and r['calls']==len(r['results'])==len(tags)
    assert r['no_modalities']==1
    stats=Counter()
    evidence=set()
    masked=set()
    trace=sha256()
    for n,(tag,row,out) in enumerate(zip(tags,rows[1:],r['results']),1):
        kind,a,d,j,err=tag
        source={k:v for k,v in row.items() if k in w}
        mask,_,stem,values=independent(source,w,manifest)
        m,key,rec=out
        assert (m,key)==(mask,stem) and len(rec)==7
        for role,(normal,item) in enumerate(zip(reference(a,d),rec)):
            v,y,conf,ood,proof,checkpoint,semantic,op,result,latency,rejected=item
            assert proof not in evidence and latency>=0 and int(checkpoint,16)
            evidence.add(proof)
            fault=role==j
            blocked=fault and version=='source'
            assert rejected==blocked
            valid=n<=512 and mask&4==0
            target=2 if not valid or normal==0 else int(normal<0)
            drive=normal+(err if fault else 0)
            if blocked:
                assert v==0 and conf==0 and ood==1000000 and y==2
                masked.add((n,role))
                stats['caught']+=1
                stats['nonzero_missed']+=int(target!=2)
            else:
                assert v==drive
                assert y==(2 if not valid or v==0 else int(v<0))
                if fault:
                    assert conf==1000000
                    stats['undetected']+=1
                    stats['wrong']+=int(y!=target and y!=2)
                elif kind=='common_source':
                    intended=1-int(normal<0)
                    assert y!=intended and y!=2
                    stats['wrong_vs_original_input']+=1
                else:
                    assert y==target
                    stats['clean']+=1
                    stats['clean_issued']+=int(y!=2)
                    stats['other_role']+=int(j is not None)
            trace.update(bytes([y,int(rejected)]))
    assert stats['clean']==3528 and len(evidence)==3640 and stats['other_role']==504
    return dict(page=page,program=cfg,report=stats,unique_evidence=len(evidence),
                calls=len(tags),read=h(raw),decisions=trace.hexdigest(),
                masked=h(json.dumps(sorted(masked)).encode()))
def test(work,tree):
    reports={}
    for e in ('parent','linked'):
        r={k:run(work,tree,e,k) for k in ('wide','exact','source')}
        assert r['wide']['decisions']==r['exact']['decisions']!=r['source']['decisions']
        reports[e]=r
    for k in reports['parent']:
        assert reports['parent'][k]['decisions']==reports['linked'][k]['decisions']
    return reports
def reproduce(work,source):
    with B.TemporaryDirectory(dir=B.ROOT) as p:
        tree=Path(p)
        init(tree,source)
        (tree/'src/main.rs').write_bytes((D/'main.rs').read_bytes())
        B.cargo(tree,'build','--locked','--quiet')
        return test(work,tree)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    print(json.dumps(reproduce(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=1))
