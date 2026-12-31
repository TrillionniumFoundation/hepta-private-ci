"""Read-only extension of the failed candidate. Does not change the comparator or activation."""
from pathlib import Path
import tempfile,json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from install import D,E,h,save,Child,OLD,NEW,read_manifest,tensor,probes,execute,recover,sources,Layout
sys.path.insert(0,str(E/'quantity_roles'))
from role_field import field
PIN='6fd62223de1b9180afc466c252598ee8e885a3d7fbaec1da67f9248098b425a8'
def run(w,prog,store,dense):
    root=w/'binding'
    g=Layout('10')
    ref=json.loads((D/'PROJECT.json').read_bytes())
    targets=np.fromfile(root/'image.u8','u1').reshape(g.L,g.W,28)
    patch=field().reshape(g.W,28)
    assert h(targets.tobytes())==ref['image'] and not targets[36].any() and h(patch.tobytes())==PIN
    targets[36]=patch
    def matrix(p):return np.fromfile(p,'<f4').reshape(g.W,g.W)
    past={OLD:matrix(w/'qlang2/matrix10.f32'),NEW:matrix(root/'layer37.f32')}
    assert [h(a.tobytes()) for a in past.values()]==[ref['layer29'],ref['layer37']]
    with read_manifest(store,g,w) as base:
        name='blocks.36.out.weight'
        original=tensor(base,name)
        q=prog.DirectProgram(g.size).basis[:,:60].copy()
        assert h(q.tobytes())==base.manifest['metadata']['basis']
        def encode(t):return (q[:,32:]@g.encode(t)).astype('<f4')
        assert original.tobytes()==encode(np.zeros_like(patch)).tobytes()
        file=root/'layer36.f32'
        save(file,encode(patch).tobytes())
        past[name]=matrix(file)
        child=Child(base,past)
        z=dict(parent=ref['image'],image=h(targets.tobytes()),installed=PIN,
          layers={k:child.tensors[k]['payload_sha256'] for k in past},
          old36=h(original.tobytes()),changed=int((original!=past[name]).sum()),
          role_source=h((E/'quantity_roles/role_field.py').read_bytes()))
        if dense:
            ids=np.unique(np.r_[probes(g),g.W*36+np.arange(2*g.W)])
            v,_=execute(child,g,ids)
            before=np.fromfile(root/'role_scores.f32','<f4').reshape(-1,28)[ids]
            legal=ids<g.I
            assert np.array_equal(v[legal]>0,targets.reshape(-1,28)[ids[legal]])
            assert h((v[ids//g.W==36]>0).astype('u1').tobytes())==PIN
            save(root/'roles_dense.u8',(v[ids//g.W==36]>0).astype('u1').tobytes())
            z.update(method='full layers 36 and 37 plus cross-tag probes',drift=float(abs(v-before).max()))
        else:
            v,_,_=recover(child,g)
            legal=np.arange(g.numtypes*g.W)<g.I
            new=(v[legal]>0).astype('u1').reshape(g.L,g.W,28)
            assert np.array_equal(new,targets)
            before=np.fromfile(root/'scores.f32','<f4').reshape(-1,28)
            assert h(before.tobytes())==ref['score']
            other=np.arange(g.numtypes*g.W)//g.W!=36
            z.update(method='all addresses projection',old_max_drift=float(abs(v[other]-before[other]).max()))
            save(root/'roles.u8',new[36].tobytes())
            save(root/'role_image.u8',new.tobytes())
            save(root/'role_scores.f32',v.tobytes())
        z.update(legal=int(legal.sum()),illegal=int((~legal).sum()),score=h(v.tobytes()),
          minimum=float(abs(v[legal]).min()),invalid_peak=float(abs(v[~legal]).max()),wrong=0)
        assert z['minimum']>.9 and z['invalid_peak']<.01
        return z
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    w=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        prog,store=sources(w/'base',Path(tmp))
        print(json.dumps(run(w,prog,store,'--dense' in sys.argv),sort_keys=True,indent=1))
