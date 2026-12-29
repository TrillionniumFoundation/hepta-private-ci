"""Probe only the hand-coded drive and clock program. The bank corpus is absent here."""
import importlib.util
from pathlib import Path
from hashlib import sha1,sha256
import json,sys
import numpy as np
from ..multihop_20261229.facts import check
from ..intent77_20261228.field import rules,WIDTH

R=Path(__file__).resolve().parents[3]/'research/hcsn_main_delta6_20261229'


def upstream(folder):
    meta=json.loads((R/'SOURCES.json').read_bytes())
    digest={}
    for item in meta['changes']:
        path=Path(folder)/item['filename']
        raw=path.read_bytes()
        check(sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==item['sha'],path.name)
        digest[path.name]=sha256(raw).hexdigest()
    def module(name):
        path=Path(folder)/'tools/parameter_field'/f'{name}.py'
        spec=importlib.util.spec_from_file_location(name,path)
        m=importlib.util.module_from_spec(spec)
        sys.modules[name]=m
        spec.loader.exec_module(m)
        return m
    return module('mergeable_readout'),module('observable_readout'),digest


def build_tree(q,items,balanced=True):
    messages=[]
    def both(a,b):
        messages.extend([x.r.nbytes+x.rhs.nbytes+8 for x in (a,b)])
        return q.merge(a,b)
    if balanced:
        while len(items)>1:
            items=[both(a,b) for a,b in zip(items[0::2],items[1::2],strict=True)]
        return items[0],sum(messages)
    acc=items[0]
    for x in items[1:]:acc=both(acc,x)
    return acc,sum(messages)


def solve_one(q,obs,w,with_reference,field):
    y=np.concatenate([w,np.zeros((1,WIDTH))]) if with_reference else w
    # Each of 75 local basis coordinates is probed with both signs and two magnitudes.
    x=np.vstack([k*np.eye(WIDTH) for k in (1,-1,2,-2)])
    z=x@y.T
    logp=z-np.logaddexp.reduce(z,axis=1,keepdims=True)
    d=logp-logp.mean(axis=1,keepdims=True)
    coord=sha256(f'hcsn/intent77/75/{field}/v1/ref={with_reference}'.encode()).hexdigest()
    leaves=[q.leaf(x[j::8],d[j::8],range(j,len(d),8),coord) for j in range(8)]
    root,size=build_tree(q,leaves)
    fold,size_fold=build_tree(q,leaves,False)
    recovered,diag=q.recover(root)
    alt,_=q.recover(fold)
    central=obs.solve_observable_readout(x,logp).field
    unobserved=x[:,1]==0
    partial,partial_diag=q.recover(q.leaf(x[unobserved],d[unobserved],
                                     np.where(unobserved)[0],coord))
    # Fresh row identity but a conflicting score. The loss is retained.
    bad=d[:1].copy()
    bad[0,0]+=1
    bad[0,1]-=1
    inconsistent=q.merge(root,q.leaf(x[:1],bad,[len(x)],coord))
    compromise,conflict=q.recover(inconsistent)
    rejected=0
    for u in [leaves[0],q.leaf(x[:1],d[:1],[len(x)],coord+'-wrong')]:
        try:q.merge(root,u)
        except ValueError:rejected+=1
    target=y-y.mean(axis=0,keepdims=True)
    check(diag['rank']==75 and partial_diag['rank']==74 and rejected==2,'qualification')
    check(max(np.max(abs(a-recovered)) for a in (target,alt,central))<1e-10,'geometry')
    check(conflict['squared_objective']>0.1,'lost conflict')
    metric=dict(anchored=with_reference,rows=len(x),leaf_sizes=[len(t.row_ids) for t in leaves],
          direct_score_and_features_bytes=d.nbytes+x.nbytes,total_balanced_bytes=size,
          total_fold_bytes=size_fold,qr_vs_direct=float(abs(recovered-central).max()),
          topology=float(abs(recovered-alt).max()),centered_error=float(abs(recovered-target).max()),
          gauge_error_before=float(abs(recovered-y).max()),rank=diag['rank'],
          degrees_left=diag['remaining_dimensions'],root_bytes=diag['summary_numeric_bytes'],
          objective=diag['squared_objective'],missing_one_rank=partial_diag['rank'],
          missing_one_error=float(abs(partial-target).max()),duplicate_and_basis_rejected=rejected,
          conflicting_residual=conflict['squared_objective'],
          conflicting_recovered_error=float(abs(compromise-target).max()),
          contradictory_leaf_accepted_numerically=True)
    return recovered,metric


def solve(folder,writer):
    merge,obs,digests=upstream(folder)
    restored=[]
    unanchored=[]
    results=[]
    for key,w,scale in zip(('drive','time'),rules(),(40,2)):
        target=w.reshape(154,WIDTH)
        unref,base=solve_one(merge,obs,target,False,key)
        withref,add=solve_one(merge,obs,target,True,key)
        via_hia=writer.restore(withref,scale)
        check(np.array_equal(via_hia,target),'hand-program lattice')
        negative=0
        for k in (1/(155*scale),(65-target[0,0]*scale)/scale,1e-5):
            bad=withref.copy()
            bad[0,0]+=k
            try:writer.restore(bad,scale)
            except ValueError:negative+=1
        check(negative==3,'lattice failures')
        results.append(dict(name=key,base=base,reference=add,negative=negative,
                 nonzero=int(np.count_nonzero(via_hia)),dense_i8_bytes=via_hia.size,
                 sparse_i16_coordinate_and_i8_value_bytes=int(np.count_nonzero(via_hia))*3))
        unanchored.append(unref)
        restored.append(via_hia)
    return restored,unanchored,dict(source_sha256=digests,method=results,hia=writer.meta)
