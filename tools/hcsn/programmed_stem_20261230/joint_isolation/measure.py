"""Read all physical F32 tensors. Contract and measure scalar errors, without dense address sweeps."""
from pathlib import Path
import json,sys,tempfile
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
J=E/"joint_scale"
LANG=E/"quantity_language"
sys.path[:0]=[str(D),str(J)]
from dense import Layout,HEADS,ETA,C,h,tensor,probes,sources,read_manifest
from geometry import ASK,bank
from feedback import PairProbe

PATCH="blocks.29.out.weight"
def metadata(p):return json.loads(p.read_bytes())
def read(p,digest,dtype,shape):
    data=p.read_bytes()
    if h(data)!=digest:raise ValueError("changed "+p.name)
    return np.frombuffer(data,dtype).reshape(shape)
def peak(x):return float(np.abs(x).max())
def colnorm(x):return float(np.sqrt(np.sum(x*x,axis=0)).max())
def rowsum(x):return float(np.abs(x).sum(axis=1).max())

def edits(parent,child,g):
    t=29
    delta=2*(child[t].astype("i4")-parent[t].astype("i4")).reshape(g.N,128,C)
    unchanged=np.ones((g.W,C),bool)
    unchanged[811:2048]=False
    outside=unchanged.reshape(g.N,128,C)
    assert not delta[outside].any() and delta.min()==0 and delta.max()==2
    nhood=np.asarray([(bank.HAM==j).astype("i4")@(delta//2) for j in range(8)])
    counts=[int(np.max(a[outside])) for a in nhood]
    def witness(selection):
        # A higher-priority count dominates the whole tail (shown separately with rational weights).
        flat=nhood[:,selection]
        best=np.lexsort(tuple(flat[::-1]))[-1]
        return [int(a) for a in flat[:,best]]
    k=np.array([129/128/(1+128.**(2*j-1)) for j in range(8)])[bank.HAM]
    drift=k@delta
    retained=delta==0
    return dict(protected=int(parent.size-1237*C),tag29_outside=int(outside.sum()),
        bit_flips=int((delta!=0).sum()),distance_max=counts,nearest_profile=witness(outside),
        retained_profile=witness(retained),ideal_protected=peak(drift[outside]),
        ideal_any_retained=peak(drift[retained]),ideal_changed_min=float(drift[~retained].min()),
        edited_quartets=int(np.count_nonzero(delta.reshape(-1,7,4).any(2))))

def observed(work,g,parent,child,patch):
    key=g.key
    s=work/"joint";t=work/"qlang"
    shape=(g.numtypes,g.W,C)
    a=metadata(J/("PROJECT_"+key+".json"))
    b=metadata(J/("PROBE_"+key+".json"))
    c=metadata(LANG/"DENSE.json")[key]
    pp=read(s/("project"+key+".f32"),a["score"],"<f4",shape)
    pc=read(t/("scores"+key+".f32"),patch["score"],"<f4",shape)
    assert np.array_equal(pp[:g.L]>0,parent) and np.array_equal(pc[:g.L]>0,child)
    # The independent-per-tag projection omits cross-layer residuals by construction.
    mask=np.arange(g.numtypes)!=29
    assert np.array_equal(pp[mask],pc[mask])
    ix=probes(g)
    jx=np.unique(np.r_[ix,29*g.W+np.arange(g.W)])
    assert h(ix.astype("<i4").tobytes())==b["ids"]
    assert h(jx.astype("<i4").tobytes())==c["addresses"]
    p=read(s/("probe"+key+".f32"),b["scores"],"<f4",(len(ix),28))
    q=read(t/("dense"+key+".f32"),c["score"],"<f4",(len(jx),28))
    assert np.array_equal(q[jx<g.I]>0,child.reshape(-1,C)[jx[jx<g.I]])
    assert np.array_equal(p[ix<g.I]>0,parent.reshape(-1,C)[ix[ix<g.I]])
    aligned=q[np.searchsorted(jx,ix)]
    far=ix//g.W!=29
    outside=np.ones((g.W,C),bool)
    outside[811:2048]=False
    same=child[29]==parent[29]
    protected=float(peak((pp[29]-pc[29])[outside]))
    assert protected==patch["protected_max_drift"]
    return dict(projection_parent_floor=float(abs(pp[:g.L]).min()),projection_child_floor=float(abs(pc[:g.L]).min()),
        projection_protected=protected,projection_retained=peak((pp[29]-pc[29])[same]),
        dense_cross_tag_pairs=int(far.sum()),dense_cross_tag_difference=peak((aligned-p)[far]),
        dense_cross_valid_flips=int(np.count_nonzero(((aligned>0)!=(p>0))[far&(ix<g.I)])),
        dense_parent_projection_drift=peak(p-pp.reshape(-1,C)[ix]),
        dense_child_projection_drift=peak(q-pc.reshape(-1,C)[jx]),
        dense_child_addresses=len(jx),dense_parent_addresses=len(ix),
        dense_child_floor=float(abs(q[jx<g.I]).min()),dense_child_illegal_peak=peak(q[jx>=g.I]))

def measure(work,store,key):
    g=Layout(key)
    ref=metadata(J/"GEOMETRY.json")[key]["response"]
    expected=ref[1]+np.eye(g.N)*(ref[0]-ref[1])
    expected[0,-1]=expected[-1,0]=ref[-1]
    assert np.max(abs(g.U-expected))<1e-15
    patch=metadata(LANG/"GRAFT.json")[key]
    dims=(g.L,g.W,C)
    parent=read(work/"joint"/("read"+key+".u8"),patch["parent_image"],"u1",dims)
    child=read(work/"qlang"/("image"+key+".u8"),patch["image"],"u1",dims)
    assigned=np.zeros_like(parent,bool)
    assigned[29,811:2048]=True
    assert np.array_equal(parent[~assigned],child[~assigned]) and not parent[assigned].any()
    assert h(child[assigned].tobytes())==patch["field"]
    assert max(parent.max(),child.max())==1
    modified=read(work/"qlang"/("matrix"+key+".f32"),patch["overlay"],"<f4",(g.W,g.W))
    metrics={}
    def update(k,x):metrics[k]=max(metrics.get(k,0.),float(x))
    with read_manifest(store,g,work) as r:
        assert r.manifest["metadata"]["target"]==patch["parent_image"]
        assert r.tensors[PATCH]["payload_sha256"]==patch["previous"]
        used=set()
        def take(k):
            assert k not in used
            used.add(k)
            v=tensor(r,k)
            assert np.isfinite(v).all()
            return v
        def zero(k):assert not take(k).any()
        lift=take("input_projection.weight").astype("f8")
        zero("input_projection.bias")
        reader=np.vstack([take("heads."+name+".weight") for name in HEADS]).astype("f8")
        for name in HEADS:zero("heads."+name+".bias")
        blend=reader.T*ETA
        s=np.unique(g.source.nonzero()[1])
        q=np.r_[g.tags,ASK]
        gram=lift.T@lift-np.eye(32)
        update("source_gram",peak(gram[s,s]))
        update("query_gram_l1",np.abs(gram[np.ix_(q,q)]).sum())
        update("blend_gram_row",rowsum(blend.T@blend-np.eye(C)))
        update("input_output_overlap",peak(lift.T@blend))
        update("head_base",rowsum(reader@lift[:,q]))
        update("reader_row_norm",colnorm(reader.T))
        probe=PairProbe(g,lift,reader,parent,child,bank)
        responses=[]
        def contraction(w,t,layer):
            mat=w.astype("f8")
            folded=(reader@mat)/np.sqrt(g.L)
            update("column_norm",colnorm(mat))
            # Residual outside the axes selected by the heads, including blend nonorthogonality.
            mat-=blend@(folded*(np.sqrt(g.L)*ETA))
            update("unread_column_norm",colnorm(mat))
            del mat
            f=folded.reshape(C,g.N,128)
            target=2*t[layer].astype("f8").reshape(g.N,128,C).transpose(2,0,1)-1
            calibrated=g.U@f
            residual=peak(calibrated-target*(129/128))
            update("storage_residual",residual)
            update("kernel_l1",float(np.abs(f).sum(1).max()))
            update("kernel_entry",peak(f))
            responses.append(residual)
            return f
        for i in range(g.L):
            params={}
            prefix="blocks."+str(i)+"."
            for label in ("drive","time","gate"):
                key_name=prefix+label
                time=label=="time"
                gate=label=="gate"
                def rows(w):
                    v=w.reshape(g.N,128,-1)
                    a=v[:1] if gate else v[:,:1]
                    assert np.array_equal(np.broadcast_to(a,v.shape),v)
                    return a.reshape(-1,v.shape[-1]).astype("f8")
                z=rows(take(key_name+".weight"))
                b=rows(take(key_name+".bias")).ravel()
                params[label]=(z,b)
                expected=g.tb if time else g.gb if gate else 0.
                update(label+"_bias",peak(b-expected))
                ideal=g.gate(i) if gate else g.time if time else g.drive
                residual=z@lift-ideal
                update(label+"_norm_source",colnorm(z.T)/g.rx)
                update(label+"_norm_query",colnorm(z.T)/g.rq)
                update(label+"_source",peak(residual[:,s])/g.rx)
                update(label+"_query",rowsum(residual[:,q])/g.rq)
            zero(prefix+"out.bias")
            raw=take(prefix+"out.weight")
            probe.layer(i,params,raw,modified)
            ker=contraction(raw,parent,i)
            if i==29:
                assert np.count_nonzero(raw!=modified)==patch["f32_changed"]
                delta=contraction(modified,child,i)-ker
                delta_t=2*(child[i].astype("f8")-parent[i].astype("f8"))
                target=delta_t.reshape(g.N,128,C).transpose(2,0,1)
                update("delta_kernel_l1",np.abs(delta).sum(1).max())
                update("delta_storage_residual",peak(g.U@delta-target*(129/128)))
            del raw
        assert used==set(r.tensors)
        count=sum(r.tensors[k]["numel"] for k in used)
    return dict(tier=g.size,width=g.W,layers=g.L,tensors=len(used),scalars=count,
       patch=patch["overlay"],parent=patch["parent_image"],child=patch["image"],
       measured=metrics,storage_by_layer=responses,feedback64=probe.record(),
       edit=edits(parent,child,g),observed=observed(work,g,parent,child,patch))

def main(work):
    with tempfile.TemporaryDirectory() as td:
        _,store=sources(work/"base",Path(td))
        result={key:measure(work,store,key) for key in ("05","10")}
    print(json.dumps(result,indent=1,sort_keys=True))

if __name__=="__main__":
    if not __debug__:raise RuntimeError
    main(Path(sys.argv[1]).resolve())
