"""Upgrade a leased child using five earlier task banks, no edits to their tensors."""
import sys,tempfile,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_expiry')]
from robust import Robust,evolve,extend,Program,COUNT
from field import START,h
from host import Hidden
from write import Child,sources,read_manifest,tensor,Layout,execute,probes,recover,save,KEY,FILE,PIN
from enumerate_paths import verify
def run(w,prog,store,dense):
    g=Layout('10')
    folder=w/'expiry'
    bp=w/'binding'
    ref=json.loads(FILE.read_bytes())
    history=json.loads((D.parent/'joint_expiry/WRITE.json').read_bytes())
    prev=history['steps'][-1]
    prior=(bp/'algebra_image.u8').read_bytes()
    assert h(prior)==ref['image']==PIN
    bits=np.frombuffer(prior,'u1').copy().reshape(38,g.W,28)
    bits[33]=np.fromfile(folder/'v4.u8','u1').reshape(g.W,28)
    assert h(bits.tobytes())==prev['image']
    s4=Program(bits[33],4)
    matrix=np.fromfile(folder/'final.f32','<f4').reshape(g.W,g.W)
    assert h(matrix.tobytes())==prev['matrix']
    others={}
    for key,sha in ref['layers'].items():
        i=int(key.split('.')[1])
        name=w/'qlang2/matrix10.f32' if i==29 else bp/f'layer{i}.f32'
        b=name.read_bytes()
        assert h(b)==sha
        others[key]=np.frombuffer(b,'<f4').reshape(g.W,g.W)
    host=Hidden()
    with read_manifest(store,g,w) as base:
        q=prog.DirectProgram(g.size).basis[:,:60].copy()
        assert h(q.tobytes())==base.manifest['metadata']['basis']
        if dense:
            stat=json.loads((D/'WRITE.json').read_bytes())['rounds'][-1]
            raw=(folder/'end.f32').read_bytes()
            assert h(raw)==stat['matrix']
            dense_model=Child(base,{**others,KEY:np.frombuffer(raw,'<f4').reshape(matrix.shape)})
            ids=np.unique(np.r_[probes(g),g.W*33+np.arange(g.W)])
            y,_=execute(dense_model,g,ids)
            rd=(y[ids//g.W==33]>0).astype('u1')
            bits[33]=rd
            assert h(bits.tobytes())==stat['image']
            legal=ids<g.I
            assert np.array_equal(y[legal]>0,bits.reshape(-1,28)[ids[legal]])
            lo=float(abs(y[legal]).min())
            peak=float(abs(y[~legal]).max())
            assert lo>.9 and peak<.01
            save(folder/'robust_dense.u8',rd.tobytes())
            return dict(legal=int(legal.sum()),illegal=int((~legal).sum()),minimum=lo,peak=peak,
                        image=stat['image'],score=h(y.tobytes()),errors=0,bits=h(rd.tobytes()))
        def rollback():
            scores,_,_=recover(Child(base,{**others,KEY:matrix}),g)
            assert h(scores.tobytes())==prev['score']
            return scores
        scores=rollback()
        last=matrix
        newbits=extend(s4)
        records=[]
        active=None
        for i in range(9):
            if i:
                questions=[active.ask(c) for c in range(COUNT)]
                observations=[host.respond(a) for a in questions if a is not None]
                corrupt=0
                for k,(req,b) in enumerate(observations):
                    if req.context%6==i-1:
                        observations[k]=(req,not b)
                        corrupt+=1
                if not observations:break
                newbits=evolve(active,observations).bits
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                name=Path(tmp)/'updated.f32'
                m=(q[:,32:]@g.encode(newbits)).astype('<f4')
                name.write_bytes(m.tobytes())
                a=np.fromfile(name,'<f4').reshape(g.W,g.W)
                assert a.tobytes()==m.tobytes()
            child=Child(base,{**others,KEY:a})
            y,_,_=recover(child,g)
            rec=(y[:g.I]>0).astype('u1').reshape(bits.shape)
            assert np.array_equal(rec[33],newbits)
            other=np.arange(len(y))//g.W!=33
            assert np.array_equal(y[other],scores[other])
            assert np.array_equal(rec[:33],bits[:33]) and np.array_equal(rec[34:],bits[34:])
            assert np.array_equal(rec[33,:START],bits[33,:START])
            previous=s4 if active is None else active
            active=Robust(rec[33],5+i)
            assert all(active.state(c) for c in range(COUNT))
            save(folder/f'robust{i}.u8',active.bits.tobytes())
            lo=float(abs(y[:g.I]).min());peak=float(abs(y[g.I:]).max())
            assert lo>.9 and peak<.01
            records.append(dict(round=i,remaining=sum(active.ask(k) is not None for k in range(COUNT)),
                observations=len(observations) if i else 0,lies=corrupt if i else 0,
                image=h(rec.tobytes()),score=h(y.tobytes()),bits=h(active.bits.tobytes()),matrix=h(a.tobytes()),
                logicalChanges=int((active.bits!=previous.bits).sum()),F32Changes=int((a!=last).sum()),
                minScore=lo,peak=peak))
            last=a
            print(i,records[-1]['remaining'],file=sys.stderr,flush=True)
        save(folder/'end.f32',last.tobytes())
        assert all(active.ask(c) is None for c in range(COUNT))
        assert all((active.index(c)%16>=age)==(host.score(c,age,1)==1) for c in range(COUNT) for age in range(17))
        assert sum(r['lies'] for r in records)==COUNT
        return dict(parent=prev['image'],rounds=records,restored=h(rollback().tobytes()),deployed=False)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    w=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        prog,store=sources(w/'base',Path(tmp))
        print(json.dumps(run(w,prog,store,'--dense' in sys.argv),indent=1,sort_keys=True))
