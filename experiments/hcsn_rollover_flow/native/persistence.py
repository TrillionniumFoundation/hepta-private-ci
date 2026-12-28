"""Attach an autonomous multi-class latch to all test outputs of a fitted network."""
import os,subprocess,sys,json,csv,tempfile
from pathlib import Path
from scipy.special import softmax
import numpy as np
from theory.return_map import candidate
from flow.paired import load, SEEDS

D=Path(__file__).resolve().parent


def table():
    o=candidate()
    x=np.arange(-2048,2049)/2048
    k,r,kx,rx=o.terms(x+o.b)
    def co(a,b):
        u,d,v=a[:-1],np.diff(a),b/2048
        return np.column_stack([u,v[:-1],3*d-2*v[:-1]-v[1:],v[:-1]+v[1:]-2*d])
    return np.c_[co(k,kx),co(r/o.gain,rx/o.gain)].astype('<f8')


def experiment(root,scores,variant="base"):
    raw=table().tobytes()
    x,y,who,n,t=load(root,'av',13)
    packed=np.load(scores,allow_pickle=False)
    p=np.vstack([packed['hx_direct_'+str(s)] for s in SEEDS])
    y=np.tile(y[t:].argmax(1),len(SEEDS))
    label=p.argmax(1)
    out=[]
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'hold'
        subprocess.run([os.environ.get('RUSTC','rustc'),'--edition=2024','-O',str(D/'hold.rs'),'-o',str(exe)],check=True)
        grid = [(.025,'hx',5,0),(.001,'hx',5,0),(.001,'hx',10,0),(.001,'no_run',5,0),(.001,'no_call',5,0),(.001,'cubic',5,0),(.001,'hx',5,.0002),(.001,'cubic',5,.0002),(.001,'hx',5,.002),(.001,'cubic',5,.002)]
        if variant=='guard':
            grid=[(.001,m,5,d) for d in [0,.0002,.002,.004] for m in ['quiet','guard']]
        if variant=='replicate':
            grid=[(.001,m,5,d) for d in [.002,.004] for m in ['hx','guard','cubic','reinforced']]
            grid+= [(.001,'reinforced',10,.004)]
        if variant=='boost':
            grid=[(.001,'reinforced',5,d) for d in [0,.002,.004]]
        if variant=='peak':
            grid=[(.001,m,5,d) for d in [0,.002,.004] for m in ['hx','reinforced','strong']]
        if variant=='speed':
            grid=[(.001,m,5,d) for d in [0,.002,.004] for m in ['fast','strong']]
        assert variant in ('base','guard','replicate','boost','speed','peak')
        for tau,kind,steps,sigma in grid:
            kicks=.09*softmax(p/tau,axis=1)
            inp=raw+kicks.astype('<f8').tobytes()
            r=subprocess.run([str(exe),kind,str(steps),str(sigma),str(8218751 if variant in ('replicate','speed','peak') else 0x41ead65)],input=inp,capture_output=True,check=True)
            z=np.fromstring(r.stdout.decode(),sep=' ').reshape(*p.shape,3,2)
            if not np.isfinite(z).all(): raise ArithmeticError
            # Transmit two readings, each measured in units of 1/4096.
            for j,age in enumerate([20,120,600]):
                m=z[:,:,j,:]
                q=np.rint(4096*np.abs(m)).astype(np.int64)
                energy=np.sum(q*q,axis=-1)
                assert q.max()<65536
                # RMS radius 0.004 + nearest-grid half unit, conservative guards
                hi=energy>int(np.ceil(2*(4096*(.0187+.004)+.5)**2))
                lo=energy<int(np.floor(2*(4096*(.0187-.004)-.5)**2))
                if variant=='peak':
                    hi=q.max(axis=-1)>90
                    lo=q.max(axis=-1)<=58
                accept=(hi.sum(1)==1)&(lo.sum(1)==3)
                btn=hi.argmax(1)
                read=energy.argmax(1)
                hit=read==label
                row=dict(tau=tau,hold=kind,dt=1/steps,noise=sigma,age=age,N=len(p),before=int(sum(label==y)),
                        changed=int(sum(~hit)),after=int(sum(read==y)),accepted=int(sum(accept)),
                        wrong_accepted=int(sum(accept&(btn!=label))),valid_correct=int(sum(accept&(btn==y))),
                        max_quant=int(q.max()),immediate_ties=int(sum((energy==energy.max(1,keepdims=True)).sum(1)>1)))
                print(row,flush=True)
                out.append(row)
                if (tau,kind,steps,sigma,age)==(.001,'hx',5,0,600):
                    first=q
                elif (tau,kind,steps,sigma,age)==(.001,'hx',10,0,600):
                    print('refined read maximum quantization difference',np.max(abs(first-q)),flush=True)
            with (D/('hold.csv' if variant=='base' else variant+'.csv')).open('w',newline='')as fd:
                writer=csv.DictWriter(fd,list(row),lineterminator="\n")
                writer.writeheader();writer.writerows(out)


if __name__=='__main__':
    experiment(*sys.argv[1:])
