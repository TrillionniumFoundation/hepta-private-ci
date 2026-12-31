"""Install the relation classifier in layer 37 and retain the physical layer-29 revision."""
from pathlib import Path
import sys,json,tempfile
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(E/x) for x in ('joint_scale','quantity_binding','quantity_language')]
from dense import h,tensor,read_manifest,execute,sources,Layout,probes
from project import recover
from weights import field
PIN='5f7026f24908d384edfd4e0d2814eb48e9b311539301827c3cbadb75fdb350b2'
OLD='blocks.29.out.weight'
NEW='blocks.37.out.weight'
class Child:
    def __init__(self,parent,changes):
        self.p=parent
        self.changes=changes
        self.tensors=parent.tensors.copy()
        for key,x in changes.items():
            sp=parent.tensors[key]
            assert list(x.shape)==sp['shape'] and x.dtype==np.float32
            self.tensors[key]=dict(sp,payload_sha256=h(x.tobytes()))
    def read_slice(self,name,s,n):
        if name not in self.changes:return self.p.read_slice(name,s,n)
        return self.changes[name].reshape(-1)[s:s+n].copy()
def save(p,b):
    if p.exists():assert p.read_bytes()==b
    else:
        with p.open('xb') as f:f.write(b)
        p.chmod(0o444)
def check(work,prog,storage,dense):
    g=Layout('10')
    folder=work/'binding';prior=work/'qlang2'
    ref=json.loads((E/'quantity_language/REVISION.json').read_bytes())['10']
    old=np.fromfile(prior/'matrix10.f32','<f4').reshape(g.W,g.W)
    prev=np.fromfile(prior/'image10.u8','u1').reshape(g.L,g.W,28)
    assert h(old.tobytes())==ref['overlay'] and h(prev.tobytes())==ref['image']
    target=field().reshape(g.W,28)
    assert not prev[37].any() and h(target.tobytes())==PIN
    path=folder/'layer37.f32'
    with read_manifest(storage,g,work) as r:
        parent=tensor(r,NEW)
        q=prog.DirectProgram(g.size).basis[:,:60].copy()
        assert h(q.tobytes())==r.manifest['metadata']['basis']
        def make(destination):return (q[:,32:60]@g.encode(destination)).astype('<f4')
        assert make(prev[37]).tobytes()==parent.tobytes()
        save(path,make(target).tobytes())
        z=np.fromfile(path,'<f4').reshape(g.W,g.W)
        new=Child(r,{OLD:old,NEW:z})
        report=dict(old=ref['image'],layer29=ref['overlay'],layer37=new.tensors[NEW]['payload_sha256'],
             old37=r.tensors[NEW]['payload_sha256'],controller=PIN,version=h((E/'quantity_binding/weights.py').read_bytes()))
        if not dense:
            scores,_,_=recover(new,g)
            bits=(scores[:g.I]>0).astype('u1').reshape(g.L,g.W,28)
            earlier=np.fromfile(prior/'scores10.f32','<f4').reshape(-1,28)
            assert h(earlier.tobytes())==ref['score']
            w=37*g.W
            assert np.array_equal(bits[:37],prev[:37]) and np.array_equal(bits[37],target)
            report.update(image=h(bits.tobytes()),score=h(scores.tobytes()),f32_changes=int((z!=parent).sum()),
                 signs_changed=int((bits!=prev).sum()),wrong=0,old_max_drift=float(abs(scores[:w]-earlier[:w]).max()),
                 valid_min=float(abs(scores[:g.I]).min()),invalid_max=float(abs(scores[g.I:]).max()))
            assert report['valid_min']>.9 and report['invalid_max']<.01
            save(folder/'image.u8',bits.tobytes())
            save(folder/'scores.f32',scores.tobytes())
            save(folder/'relations.u8',bits[37].tobytes())
        else:
            ids=np.unique(np.r_[probes(g),37*g.W+np.arange(g.W)])
            scores,_=execute(new,g,ids)
            labels=np.fromfile(folder/'image.u8','u1').reshape(-1,28)
            approx=np.fromfile(folder/'scores.f32','<f4').reshape(-1,28)
            ok=ids<g.I
            errors=int(((scores[ok]>0)!=labels[ids[ok]]).sum())
            sub=scores[ids//g.W==37]
            assert sub.shape==(g.W,28) and h((sub>0).astype('u1').tobytes())==PIN
            report.update(scores=h(scores.tobytes()),total=len(ids),legal=int(ok.sum()),wrong=errors,
                full_layer_rows=len(sub),valid_min=float(abs(scores[ok]).min()),
                invalid_max=float(abs(scores[~ok]).max()),drift=float(abs(scores-approx[ids]).max()))
            assert errors==0 and report['valid_min']>.9 and report['invalid_max']<.01
            save(folder/'dense.f32',scores.tobytes())
            save(folder/'dense.u8',(sub>0).astype('u1').tobytes())
    return report
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    work=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        prog,store=sources(work/'base',Path(tmp))
        print(json.dumps(check(work,prog,store,'--dense' in sys.argv),sort_keys=True,indent=1))
