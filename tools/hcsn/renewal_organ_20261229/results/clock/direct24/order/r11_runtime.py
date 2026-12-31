"""Official process-local action checks after, never inside, a calibration block."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import numpy as np
import r11_deploy as d
import r11_monitor as m
import r9_slice as sim
import r10_load as r10
from r11_tail import SELECT
from r11_test import fields,next_table
from r11_deploy import need,sha
s=sim.s
SEED=int(sha(b'r11/real-cell/calibration-then-holdout/v1')[:8],16)
B=8192
N=1<<19
CAL=1<<20
def main():
    rng=np.random.Generator(np.random.PCG64(SEED))
    def draw(n,hold=False):
        for start in range(0,n,B):
            X,Y,E=m.batch(rng,min(B,n-start),800,180)
            if hold:X[:,63]=E[:,63]*Y[:,62]
            yield X
    base,child,seed=s.run.load()
    gate=d.Controller(child)
    candidate=d.field(child)
    before=r10.load(child)
    W=d.f.origin()
    need(W[0]==seed and sha(before)==r10.receipt()['after'],'parent')
    v9,v10=fields()
    tables=(v9,v10,next_table(v10,[SELECT,[],[]]))
    need(gate.run([1]*64)is None,'uninitialized')
    deny=gate.calibrate([],assumptions=False)
    need(deny=='unidentified'and gate.active is None,'contract')
    opened=gate.calibrate(draw(CAL),assumptions=True)
    need(opened=='eligible'and gate.active==candidate,'calibration')
    qa,qb=[np.array(s.run.patch.m.table(c))for c in (base,child)]
    rows=[];tested=0;changed=0
    for j in range(N//B):
        X,Y,E=m.batch(rng,B,800,180)
        a=s.batch.old.reference(X,qa);b=s.batch.old.reference(X,qb)
        prev,ix=sim.predict(X,b,W,None)
        outputs=[np.where(np.isin(ix,z[0]),-prev[-1],prev[-1])for z in tables]
        need(np.array_equal(outputs[1]!=outputs[2],np.isin(ix,SELECT)),'support')
        paths=set(range(6)if not j else ())
        diff=np.flatnonzero(outputs[1]!=outputs[2])[:8-changed]
        paths.update(diff.tolist());changed+=len(diff)
        for i in sorted(paths):
            x=X[i].tolist()
            need(gate.run(x)==outputs[-1][i],'official guarded answer')
            state=s.run.start(child)
            for u in x:state=d.live.step(child,state,u)
            need(d.live.query(child,state,before)==outputs[1][i],'official R10')
            need(s.run.run(base,x,None)==a[i],'official parent')
            tested+=1
        rows.append(np.stack([Y[:,-1],a,*outputs]))
    failed=gate.calibrate(draw(32768,True),assumptions=True)
    need(failed=='reject'and gate.active is None and gate.run([1]*64)is None,'terminal rejection')
    held=gate.calibrate(draw(64),assumptions=True)
    need(held=='uncertain'and gate.active is None,'underdetermined')
    truth,old,p9,p10,p11=np.concatenate(rows,axis=1)
    grade=lambda o:s.batch.old.grade(truth,o,p11)
    return dict(seed=SEED,batch=B,n=N,calibration=CAL,decision=[deny,opened,failed,held],
        target=sha(candidate),before=sha(before),paths=tested,changed=changed,
        vs_r9=grade(p9),vs_r10=grade(p10),vs_original=grade(old))
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
