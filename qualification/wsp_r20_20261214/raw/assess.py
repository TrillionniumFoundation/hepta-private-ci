"""No automatic repair of the blind answer. Consume only one reply per blinded scope."""
import sys
from pathlib import Path
import json
from prompts import ARMS, prompt, coordinates, Circuit, np, norm, SCALE
from route import parse, RADIUS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'agent'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dormant'))
from native import Engine, prepare_tape, digest
from program import quality, control, law

HERE=Path(__file__).parent
def decode(c,name,pairs):
    ids=coordinates(c,name)
    assert name in ARMS and len(pairs)==7
    assert all(len(t)==2 and all(type(x) is int for x in t)
               and 0<=t[0]<len(ids) and abs(t[1])<=1000 for t in pairs)
    s=np.array([ids[i] for i,_ in pairs])
    assert len(set(s))==7
    a=np.array([i for _,i in pairs],dtype=float)/1000
    return s[np.argsort(s)],a[np.argsort(s)].astype('<f4')

def inspect(c,d,engine,S,x):
    a=c.a
    guard=np.float32(SCALE)
    A=c.A.astype('<f4')
    A[S]=x
    row=A.astype(float)*float(guard)-c.p
    raw=float(np.hypot(norm(A-c.A),guard-c.B))
    report=dict(raw=raw,radius=float(norm(row)),rule_of_thumb=float(norm(A[S].astype(float))**2),
                protected_margin=float(c.delta+c.D@row))
    if raw>1. or norm(row)>RADIUS or norm(row)>c.rmax:
        return dict(**report,status='rejected')
    target=bytearray(a.raw)
    target[a.spans['3.A']]=A.tobytes()
    target[a.spans['3.B']]=np.array([guard],'<f4').tobytes()
    key=digest(target)
    tape=prepare_tape(a.raw,bytes(target),S.tolist(),key)
    def observe(w):
        P,spans=parse(w)
        assert spans==a.spans and w==target
        v=P['3.A'].ravel()*P['3.B'].item()-c.p
        assert np.array_equal(v,row)
        z=a.Hcur@(a.w+v)+a.bias
        np.testing.assert_allclose(z,a.z0+a.Hcur@(v-c.v0),rtol=0.,atol=1e-11)
        return dict(**report,sha=key,fit=quality(a,z,c.fit),dev=quality(a,z,c.dev),
               test=quality(a,z,c.tst),changed=int(np.sum(z.argmax(1)!=a.z0.argmax(1))),
               status='preview',control=control(d,z))
    return engine.preview(a.raw,tape,key,observe)

def main(path,objects):
    c=Circuit(path)
    engine=Engine(objects)
    d=law.load(path/'R13/control/sample.npz')
    pins=json.loads((HERE/'pins.json').read_text())
    answers=json.loads((HERE/'replies.json').read_text())
    assert set(pins)==set(answers)==set(ARMS)
    out={}
    plan_cache={}
    for name in ARMS:
        assert digest(prompt(c,name).encode())==pins[name]
        S,x=decode(c,name,answers[name])
        v=inspect(c,d,engine,S,x)
        skey=digest(S.astype('<i8').tobytes())
        if skey not in plan_cache:
            controls={}
            for method in ('direction','protected_direction','energy','pair','ce'):
                guarded=method=='protected_direction'
                if method in ('direction','protected_direction'):
                    proposal,r,h,const=c.region(S,preserve=guarded)
                    proposal[S]=c.project(-c.g[S],r,h,const,linear=True)
                else:proposal=c.adam(S,False,method)
                value=((proposal[S]+c.p[S])/float(np.float32(SCALE))).astype('<f4')
                controls[method]=inspect(c,d,engine,S,value)
            plan_cache[skey]=controls
        out[name]=dict(support_sha=skey,reply=v)
    assert engine.inverses==engine.forwards
    return dict(agent=out,matched_controls=plan_cache,writes=engine.forwards,inverses=engine.inverses,
                base=quality(c.a,c.a.z0,c.tst),registered=False)

if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
