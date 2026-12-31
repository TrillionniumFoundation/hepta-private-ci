"""One replacement tensor per tier, read through both the projected and full physical runner."""
import json,sys,tempfile
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
J=D.parent/'joint_scale'
sys.path[:0]=[str(D),str(J)]
from dense import tensor,read_manifest,execute,probes,h,Layout,sources
from project import recover
SECOND='--correct' in sys.argv
if SECOND:from correct import field,body,VOCAB
else:from vocab import field,body,VOCAB

K='blocks.29.out.weight'
class Child:
    def __init__(self,r,x):
        self.r=r
        self.w=x
        self.tensors={**r.tensors,K:dict(r.tensors[K],payload_sha256=h(x.tobytes()))}
    def read_slice(self,k,s,n):
        if k==K:return self.w.ravel()[s:s+n].copy()
        return self.r.read_slice(k,s,n)
def save(p,b):
    if p.exists():
        if p.read_bytes()!=b:raise ValueError('failed replay')
    else:
        with p.open('xb') as f:f.write(b)
        p.chmod(0o444)
def test(work,key,prog,store,dense):
    g=Layout(key)
    folder=work/('qlang2' if SECOND else 'qlang')
    orig=work/'joint'
    fld=field()
    x=folder/('matrix'+key+'.f32')
    with read_manifest(store,g,work) as r:
        a=np.fromfile(orig/('read'+key+'.u8'),'u1').reshape(g.L,g.W,28)
        assert h(a.tobytes())==r.manifest['metadata']['target'] and not a[29,811:2048].any()
        b=a.copy()
        b[29,811:2048]=fld
        parent=tensor(r,K)
        q=prog.DirectProgram(g.size).basis[:,:60].copy()
        assert h(q.tobytes())==r.manifest['metadata']['basis']
        def encode(z):return (q[:,32:60]@g.encode(z[29])).astype('<f4')
        assert parent.tobytes()==encode(a).tobytes()
        save(x,encode(b).tobytes())
        modified=np.fromfile(x,'<f4').reshape(g.W,g.W)
        child=Child(r,modified)
        payload=child.tensors[K]['payload_sha256']
        if dense:
            ix=probes(g)
            ix=np.unique(np.r_[ix,29*g.W+np.arange(g.W)])
            full,_=execute(child,g,ix)
            save(folder/('dense'+key+'.f32'),full.tobytes())
            pro=np.fromfile(folder/('scores'+key+'.f32'),'<f4').reshape(-1,28)
            legal=ix<g.I
            ok=full[legal]
            result=dict(size=g.size,overlay=payload,score=h(full.tobytes()),read=len(ix),
                  tag29=int((ix//g.W==29).sum()),addresses=h(ix.astype('<i4').tobytes()),
                  tag29_errors=int(((full[ix//g.W==29]>0)!=b[29]).sum()),
                  legal_errors=int(((ok>0)!=b.reshape(-1,28)[ix[legal]]).sum()),
                  valid_min=float(abs(ok).min()),invalid_max=float(abs(full[~legal]).max()),
                  drift=float(abs(full-pro[ix]).max()))
            assert result['tag29']==g.W and result['legal_errors']==0
            assert result['valid_min']>.9 and result['invalid_max']<.01
            return result
        scores,_,_=recover(child,g)
        z=(scores[:g.I]>0).astype('u1').reshape(a.shape)
        prev=np.fromfile(orig/('project'+key+'.f32'),'<f4').reshape(-1,28)
        wrong=(z!=b).sum()
        unmodified=np.ones_like(a,bool)
        unmodified[29,811:2048]=False
        valid_min=float(abs(scores[:g.I]).min());invalid_max=float(abs(scores[g.I:]).max())
        assert not wrong and valid_min>.90 and invalid_max<.01
        assert np.array_equal(z[unmodified],a[unmodified])
        delta=scores[:g.I].reshape(a.shape)-prev[:g.I].reshape(a.shape)
        save(folder/('image'+key+'.u8'),z.tobytes())
        save(folder/('scores'+key+'.f32'),scores.tobytes())
        update={}
        if SECOND:
            ref=json.loads((D/'GRAFT.json').read_text())[key]
            src=work/'qlang'
            v1=np.fromfile(src/('matrix'+key+'.f32'),'<f4').reshape(modified.shape)
            old=np.fromfile(src/('image'+key+'.u8'),'u1').reshape(z.shape)
            assert h(v1.tobytes())==ref['overlay'] and h(old.tobytes())==ref['image']
            frozen=(old==z)
            previous=np.fromfile(src/('scores'+key+'.f32'),'<f4').reshape(-1,28)[:g.I].reshape(z.shape)
            drift=abs(scores[:g.I].reshape(z.shape)-previous)
            update=dict(previous_overlay=ref['overlay'],f32_changed=int((v1!=modified).sum()),
                   target_bits=int((z!=old).sum()),rows=int((z!=old).any(2).sum()),
                   unchanged_max_drift=float(drift[frozen].max()),
                   changed_columns=int((v1!=modified).any(0).sum()),max_update=float(abs(modified-v1).max()))
        return dict(size=g.size,revision=update,parent_image=r.manifest['metadata']['target'],tensor=K,
              previous=r.tensors[K]['payload_sha256'],overlay=payload,bytes=x.stat().st_size,
              f32_changed=int((parent!=modified).sum()),max_update=float(abs(parent-modified).max()),
              image=h(z.tobytes()),score=h(scores.tobytes()),field=h(fld.tobytes()),
              valid_min=valid_min,invalid_max=invalid_max,flips=int((z!=a).sum()),
              wrong=int(wrong),protected_bits=int(unmodified.sum()),
              protected_max_drift=float(abs(delta[unmodified]).max()),protected_flips=0)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    work=Path(sys.argv[1]);dense='--dense' in sys.argv
    with tempfile.TemporaryDirectory() as tmp:
        prog,store=sources(work/'base',Path(tmp))
        out={}
        for key in ('05','10'):
            out[key]=test(work,key,prog,store,dense)
            print(key,out[key],file=sys.stderr,flush=True)
        if not dense:out.update(forms=VOCAB.count('|'),packed_bytes=len(body()),control_cells=512)
        print(json.dumps(out,sort_keys=True,indent=1))
