"""Numerical and downstream checks of the finite online edit and selective alternatives."""
from pathlib import Path
import sys,json,base64
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_online import *
from process_diagnose import TRAIN,score as accuracy
def compile_gate(raw,depth=24):
    # Derive voltages from new raw F32 coefficients, including reference cancellation.
    from lexical_projection import masks
    q=json.loads(raw)
    bank=q['readout'][str(depth)]
    plain=base64.b64decode(bank['f32'],validate=True)
    require(digest(plain)==bank['sha'])
    f=np.frombuffer(plain,dtype='<f4')
    c=np.asarray(q['coefficients'])
    require(head(c,depth).tobytes()==plain)
    xs=masks()
    z=syn.seq(xs)
    channels=syn.rows({24:1024,30:2048,38:2560}[depth],depth)
    width=channels['drive.weight'].shape[1]
    x=z*np.float32(math.sqrt(width)/8)
    x/=np.sqrt((x*x).sum(-1,keepdims=True)/width+np.float32(1e-6))
    drive=x@channels['drive.weight'][:,:32].T+channels['drive.bias']
    gate=x@channels['gate.weight'][:,:32].T+channels['gate.bias']
    require((gate>100).all())
    b=r=np.full((4096,41),.5,dtype='f4')
    for tick in range(5):b,r=step(b,r,drive[:,tick])
    out=(6*(b-.375)@f)*np.float32(depth**-.5)
    ideal=np.array([feature(k)for k in range(4096)])@c
    err=float(abs(ideal-out).max())
    actual=np.rint(out).astype('<i2')
    require(err<.25 and np.array_equal(ideal,actual))
    return actual,dict(max_error=err,margin=float(min(abs(out[2048:]))),sha=digest(actual.tobytes()),layers=depth)
def build(parent,p,e):
    coeffs,rec=local(parent,p,e)
    new=freeze(coeffs)
    require(digest(new)=='081b89bf53c6b19ee7fb346ff00617b63da4d05a94a51a8f901c619a674811b4')
    checks=[]
    for depth in (24,30,38):
        values,info=compile_gate(new,depth)
        checks.append(info)
    require(len({x['sha'] for x in checks})==1)
    old,_=grid(ROOT/'process_readout.json')
    v=np.array([score(COEFS,k)for k in range(4096)],dtype='<i2')
    require(np.array_equal(old,v))
    # Freeze every original margin outside the reachable causal disagreement envelope.
    # A selective multiplexer changes only the stated subset of visible decisions.
    only_probe=v.copy()
    reach=v.copy()
    for k in range(4096):
        if k in rec['need']:only_probe[k]=values[k]
        if necessary(k):reach[k]=values[k]
    models=dict(short=Tracker(p,e,variant(parent,24),False),
            old=Gate(parent,p,e,v,False),raw=Tracker(p,e,variant(parent,63),False),
            current=Gate(parent,p,e,values,False),localgate=Gate(parent,p,e,only_probe,False),
            restricted=Gate(parent,p,e,reach,False),retro=Gate(parent,p,e,v,True),
            spilled=Gate(parent,p,e,values,True))
    return models,rec,checks
def run(path):
    parent,p,e=start(ROOT/'story_admitted.json',ROOT/'lexical_head.json',ROOT/'eventfield.b64')
    models,rec,checks=build(parent,p,e)
    b=path.read_bytes();require(digest(b)==TRAIN)
    from collections import Counter
    truth=[];outputs={k:[]for k in models}
    n=diff=0
    ab=Counter()
    # Recompute all prefixes and check the structural lemma on every divergent state.
    for z in map(json.loads,b.splitlines()):
        truth+=z.pop('states')
        for name in z['participants']:
            lines=z['sentence_texts']
            out={k:m.track(lines,name)for k,m in models.items()}
            require(out['short']==out['old'] and out['restricted']==out['current'])
            for k,y in out.items():outputs[k].append(y)
            for t,(a,c)in enumerate(zip(out['short'],out['raw'])):
                f=list(bits(p.extract(tuple(lines),name),out['raw'],False))[t]
                if a!=c:
                    require(necessary(f));diff+=1
                if a!=out['current'][t]:ab[f]+=1
                if t>0:
                    require(models['current'].track(lines[:t],name)==out['current'][:t+1])
                    n+=1
    scores={k:accuracy(truth,v,outputs['short'])for k,v in outputs.items()}
    return dict(training=TRAIN,certificate=rec,program=digest(Path(__file__).read_bytes()),
        physical=checks,prefix_checks=n,differences=diff,changed_inputs=ab,scores=scores)
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
