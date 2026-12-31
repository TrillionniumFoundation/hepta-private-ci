"""Append a signed 28-bit task bank in a previously empty layer, with two independent reads."""
from pathlib import Path
import json,tempfile,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from install import D,E,h,save,Child,read_manifest,tensor,probes,execute,recover,sources,Layout

def key(t):return f'blocks.{t}.out.weight'
def bank(label):
    if label=='entities':
        sys.path.insert(0,str(E/'quantity_entity'))
        from entity_field import field
        return (35,'roles','6fd62223de1b9180afc466c252598ee8e885a3d7fbaec1da67f9248098b425a8',
                '59174a2711685a410393d17baa7c803c63d03ccbd65f8590830c5fae40c08099',field)
    if label=='algebra':
        import importlib.util
        src=E/'quantity_algebra/program.py'
        assert h(src.read_bytes())=='5cf74eec9a919b5fa390221b6e371f3336b138d933c69ccf7a9d3bd990759496'
        spec=importlib.util.spec_from_file_location('frozen_algebra',src)
        m=importlib.util.module_from_spec(spec)
        sys.modules[spec.name]=m
        spec.loader.exec_module(m)
        return (34,'entities','59174a2711685a410393d17baa7c803c63d03ccbd65f8590830c5fae40c08099',
                '406db34e24043e556cc8a18cf26eac200aec6a1f454c29ff9964ea3345ee5aeb',m.field)
    raise ValueError('unregistered program')

def run(w,prog,store,label,dense):
    idx,prev,expected,pin,field=bank(label)
    folder=w/'binding'
    prefix='role' if prev=='roles' else prev
    g=Layout('10')
    ref=json.loads((D/(prev.upper()+'.json')).read_bytes())
    assert ref['installed']==expected
    original=(folder/(prefix+'_image.u8')).read_bytes()
    earlier=(folder/(prefix+'_scores.f32')).read_bytes()
    assert h(original)==ref['image'] and h(earlier)==ref['score']
    targets=np.frombuffer(original,'u1').copy().reshape(g.L,g.W,28)
    f=field()
    assert f.dtype==np.uint8 and f.max()==1 and h(f.tobytes())==pin
    assert not targets[idx].any() and key(idx) not in ref['layers']
    targets[idx]=f.reshape(g.W,28)
    prior={}
    for name,ident in ref['layers'].items():
        n=int(name.split('.')[1])
        path=(w/'qlang2/matrix10.f32') if n==29 else (folder/f'layer{n}.f32')
        b=path.read_bytes()
        assert h(b)==ident and key(n)==name
        prior[name]=np.frombuffer(b,'<f4').reshape(g.W,g.W)
    with read_manifest(store,g,w) as base:
        q=prog.DirectProgram(g.size).basis[:,:60].copy()
        assert h(q.tobytes())==base.manifest['metadata']['basis']
        def encode(t):return (q[:,32:]@g.encode(t)).astype('<f4')
        raw=tensor(base,key(idx))
        assert encode(np.zeros_like(targets[idx])).tobytes()==raw.tobytes()
        p=folder/f'layer{idx}.f32'
        save(p,encode(targets[idx]).tobytes())
        a=np.fromfile(p,'<f4').reshape(g.W,g.W)
        child=Child(base,{**prior,key(idx):a})
        z=dict(parent=ref['image'],image=h(targets.tobytes()),installed=pin,
               layers={k:child.tensors[k]['payload_sha256'] for k in child.changes},
               old=h(raw.tobytes()),changed=int((raw!=a).sum()),ones=int(f.sum()))
        if dense:
            ids=np.unique(np.r_[probes(g),idx*g.W+np.arange(g.W)])
            v,_=execute(child,g,ids)
            check=json.loads((D/(label.upper()+'.json')).read_bytes())
            assert all(check[k]==v0 for k,v0 in z.items())
            other=(folder/(label+'_scores.f32')).read_bytes()
            assert h(other)==check['score']
            z.update(method='all rows of appended layer and cross-layer probes',drift=float(
                abs(v-np.frombuffer(other,'<f4').reshape(-1,28)[ids]).max()))
        else:
            v,_,_=recover(child,g)
            ids=np.arange(len(v))
            other=ids//g.W!=idx
            delta=abs(v[other]-np.frombuffer(earlier,'<f4').reshape(-1,28)[other])
            z.update(method='all-address projection',old_max_drift=float(delta.max()))
        legal=ids<g.I
        observed=(v[legal]>0).astype('u1')
        assert np.array_equal(observed,targets.reshape(-1,28)[ids[legal]])
        extract=(v[ids//g.W==idx]>0).astype('u1')
        assert extract.shape==(g.W,28) and h(extract.tobytes())==pin
        z.update(legal=int(legal.sum()),illegal=int((~legal).sum()),score=h(v.tobytes()),
          minimum=float(abs(v[legal]).min()),invalid_peak=float(abs(v[~legal]).max()),wrong=0)
        assert z['minimum']>.9 and z['invalid_peak']<.01
        if not dense:
            save(folder/(label+'_image.u8'),observed.tobytes())
            save(folder/(label+'_scores.f32'),v.tobytes())
        save(folder/(label+('_dense' if dense else '')+'.u8'),extract.tobytes())
        return z
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    w=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        prog,store=sources(w/'base',Path(tmp))
        print(json.dumps(run(w,prog,store,sys.argv[2],'--dense' in sys.argv),sort_keys=True,indent=1))
