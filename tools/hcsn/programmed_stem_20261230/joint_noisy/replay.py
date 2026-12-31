"""Retest the one-error bound using the recovered program and real HIA affine transitions."""
from pathlib import Path
import sys,json,tempfile
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_replay')]
from robust import Robust,evolve,CONTROL,START,COUNT
from field import h,Trace,check
from enumerate_paths import verify,certify
from host import Hidden
from operator_edit import start

def describe(p):
    nodes=[]
    for i in range(135):
        offset=CONTROL+3*i
        raw,z,o=map(int,p.words[offset:offset+3])
        nodes.append((z,o,raw&15,((raw>>4)&255)-1,((raw>>12)&255)-1,raw>>20))
    return nodes
def load(folder):
    stats=json.loads((D/'WRITE.json').read_bytes())['rounds']
    cells=[]
    for i,row in enumerate(stats):
        data=(folder/f'robust{i}.u8').read_bytes()
        assert h(data)==row['bits']
        cell=Robust(np.frombuffer(data,'u1').reshape(2560,28),i+5)
        cells.append(cell)
    dense=D/'DENSE.json'
    if dense.exists():
        raw=(folder/'robust_dense.u8').read_bytes()
        assert raw==cells[-1].bits.tobytes()
        assert h(raw)==json.loads(dense.read_bytes())['bits']
        cells[-1]=Robust(np.frombuffer(raw,'u1').reshape(2560,28),cells[-1].epoch)
    assert all(describe(p)==describe(cells[-1]) for p in cells)
    return cells
def test(w):
    cells=load(w/'expiry')
    host=Hidden()
    lines=[]
    with tempfile.TemporaryDirectory() as td:
        m,native=start(w/'main0157',w/'joint/read10.u8',w/'deps',Path(td))
        # Drive the real ancestor on a variable time stream once. Repeat its current-only pulses.
        rng=np.random.default_rng(6218056)
        seq=[]
        for c in range(COUNT):
            st=m.initial()
            sign=age=0
            s=[]
            for j in range(48):
                x=rng.uniform(-1,1,32)
                x[0]=int(rng.choice([-1,0,1],p=[.12,.76,.12]))
                dt=int(rng.choice([0,1,2,3,9,15,16,1074,1075,1000000]))
                y,st,_=m.step(x,st,elapsed=dt,native=native)
                act=int(np.argmax(y[20:24]))
                pulse=(-1,1,0)[act] if st.receipt_cursor==j else 0
                assert pulse==x[0]
                if pulse:age=0;sign=pulse
                else:age+=dt
                s.append((pulse,dt,host.score(c,age,sign)))
            seq.append(s)
        for i,p in enumerate(cells):
            counts=[0,0,0]
            true=[0,0,0]
            def add(a,v,t):
                a[0 if t==v else 1 if v==3 else 2]+=1
            for c in range(COUNT):
                stream=Trace(p,c,native)
                for s,dt,t in seq[c]:add(true,stream.step(p,c,s,dt),t)
                for sign in (-1,1):
                    obj=Trace(p,c,native)
                    for j in range(32):
                        out=obj.step(p,c,sign if j==0 else 0,int(j>0))
                        add(counts,out,host.score(c,j,sign))
            assert counts[-1]==true[-1]==0
            lines.append(dict(epoch=p.epoch,grid=counts,stream=true))
            if p is not cells[-1]:
                responses=[]
                for c in range(COUNT):
                    q=p.ask(c)
                    if q is not None:
                        _,b=host.respond(q)
                        responses.append((q,b!=(c%6==i)))
                assert evolve(p,responses).bits.tobytes()==cells[i+1].bits.tobytes()
        assert lines[-1]['grid'][0]==2048 and lines[-1]['stream'][0]==1536
        evidence=dict(ideal=certify(describe(cells[-1])),real=verify(cells[0]))
        assert evidence==json.loads((D/'ENUMERATION.json').read_text(),object_hook=lambda o:{int(k) if k.isdigit() else k:v for k,v in o.items()})
        return dict(stages=lines,hia=native.calls,dense=(D/'DENSE.json').exists(),nodes=evidence['ideal'],
                    version=cells[-1].version,deployed=False)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(test(Path(sys.argv[1])),indent=1,sort_keys=True))
