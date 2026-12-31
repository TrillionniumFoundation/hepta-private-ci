"""Write each proposal to the actual F32 matrix, solve back through the common 1B readout."""
import sys,tempfile,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_relations')]
from field import Program,verify_transition,compile_base,START,COUNT
from host import Hidden
from install import Child,sources,read_manifest,tensor,Layout,execute,probes,recover,h,save
KEY='blocks.33.out.weight'
FILE=D.parent/'joint_relations/ALGEBRA.json'
PIN='94a2a33a87c8054a5abaf275fe1793935839efa4fcc9cebb9159bcf575f500cc'

def evaluate(w,prog,store,dense):
    root=w/'binding'
    folder=w/'expiry'
    folder.mkdir(exist_ok=True)
    g=Layout('10')
    ref=json.loads(FILE.read_bytes())
    img=(root/'algebra_image.u8').read_bytes()
    scores=(root/'algebra_scores.f32').read_bytes()
    assert h(img)==ref['image']==PIN and h(scores)==ref['score']
    before=np.frombuffer(img,'u1').reshape(g.L,g.W,28)
    assert not before[33,START:].any()
    refscores=np.frombuffer(scores,'<f4').reshape(-1,28)
    others={}
    for k,a in ref['layers'].items():
        n=int(k.split('.')[1])
        p=w/'qlang2/matrix10.f32' if n==29 else root/f'layer{n}.f32'
        b=p.read_bytes()
        assert h(b)==a
        others[k]=np.frombuffer(b,'<f4').reshape(g.W,g.W)
    host=Hidden()
    stats=[]
    with read_manifest(store,g,w) as base:
        q=prog.DirectProgram(g.size).basis[:,:60].copy()
        assert h(q.tobytes())==base.manifest['metadata']['basis']
        def encode(bits):return (q[:,32:]@g.encode(bits)).astype('<f4')
        old=tensor(base,KEY)
        assert np.array_equal(old,encode(before[33]))
        if dense:
            expected=json.loads((D/'WRITE.json').read_bytes())['steps'][-1]
            a=(folder/'final.f32').read_bytes()
            assert h(a)==expected['matrix']
            model=Child(base,{**others,KEY:np.frombuffer(a,'<f4').reshape(old.shape)})
            ids=np.unique(np.r_[probes(g),g.W*33+np.arange(g.W)])
            y,_=execute(model,g,ids)
            target=before.copy()
            target[33]=np.fromfile(folder/'v4.u8','u1').reshape(g.W,28)
            assert h(target.tobytes())==expected['image']
            assert np.array_equal(y[ids<g.I]>0,target.reshape(-1,28)[ids[ids<g.I]])
            got=(y[ids//g.W==33]>0).astype('u1')
            assert h(got.tobytes())==expected['bits']
            legal=float(abs(y[ids<g.I]).min())
            peak=float(abs(y[ids>=g.I]).max())
            assert legal>.9 and peak<.01
            save(folder/'dense.u8',got.tobytes())
            return dict(probes=len(ids),valid=int(sum(ids<g.I)),invalid=int(sum(ids>=g.I)),
                      bits=h(got.tobytes()),score=h(y.tobytes()),minimum=legal,peak=peak,wrong=0)
        previous=None
        prevmat=old
        prevbits=before[33]
        for gen in range(5):
            if gen==0:
                bits=compile_base()
                bits[:START]=before[33,:START]
            else:
                obs=[host.respond(previous.ask(c)) for c in range(COUNT)]
                bits=previous.propose(obs)
            if gen:verify_transition(previous,Program(bits,gen),obs)
            a=encode(bits)
            name=folder/f'v{gen}.f32'
            save(name,a.tobytes())
            a=np.fromfile(name,'<f4').reshape(old.shape)
            instance=Child(base,{**others,KEY:a})
            y,_,_=recover(instance,g)
            target=before.copy()
            target[33]=bits
            rec=(y[:g.I]>0).astype('u1').reshape(target.shape)
            assert np.array_equal(rec,target)
            other=np.arange(len(y))//g.W!=33
            assert np.array_equal(y[other],refscores[other])
            lo=float(abs(y[:g.I]).min())
            hi=float(abs(y[g.I:]).max())
            assert lo>.9 and hi<.01
            frozen=np.arange(g.W*33,g.W*33+START)
            current=Program(rec[33],gen)
            if gen:assert verify_transition(previous,current,obs)==COUNT
            save(folder/f'v{gen}.u8',current.bits.tobytes())
            stats.append(dict(generation=gen,matrix=h(a.tobytes()),image=h(rec.tobytes()),score=h(y.tobytes()),
                              version=current.version,bits=h(rec[33].tobytes()),
                              bitWrites=int(np.sum(prevbits!=bits)),floatWrites=int(np.sum(prevmat!=a)),
                              observations=0 if gen==0 else len(obs),wrong=0,minimum=lo,peak=hi,
                              protectedMaxDrift=float(abs(y[frozen]-refscores[frozen]).max()),
                              maxRemaining=int(max(current.index(c)//16-current.index(c)%16+1 for c in range(COUNT)))))
            print(gen,stats[-1]['maxRemaining'],current.version,file=sys.stderr,flush=True)
            previous=current
            prevmat=a
            prevbits=bits
        save(folder/'final.f32',prevmat.tobytes())
        assert all(previous.ask(c) is None for c in range(COUNT))
        def restore(matrix,expected):
            inst=Child(base,{**others,KEY:matrix})
            y,_,_=recover(inst,g)
            assert h(y.tobytes())==expected
            return h(y.tobytes())
        earlier=restore(np.fromfile(folder/'v2.f32','<f4').reshape(old.shape),stats[2]['score'])
        initial=restore(tensor(base,KEY),ref['score'])
        return dict(steps=stats,base=PIN,restoredV2=earlier,restoredInitial=initial,activated=False,
                    valid=g.I,invalid=g.numtypes*g.W-g.I)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    w=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        prog,store=sources(w/'base',Path(tmp))
        print(json.dumps(evaluate(w,prog,store,'--dense' in sys.argv),indent=1,sort_keys=True))
