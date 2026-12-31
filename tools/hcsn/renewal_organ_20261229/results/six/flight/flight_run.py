"""Strict paths and fallback transcript certification for the frozen 459-way head."""
import os,sys,json,tempfile
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from flight_load import load,sha,inputs,need,PINS

def certify(op,w,z,full=False):
    from flight_path import Graph,tuple_guard,G
    from flight_score import Selected,host,paired_ref,TEMP
    from six_viterbi import search
    from six_curve import decode
    from voice_ops import word
    k=op.k
    before=k.engine.calls+k.stats['hdiff_adds']
    x=op.clip(z);t=len(x)
    front=k.engine.calls+k.stats['hdiff_adds']-before
    graph=Graph(w)
    n=Selected(k,w)
    val,lo,hi=host(x,w)
    v=paired_ref(x,w)
    need(np.all((lo<=v)&(v<=hi)),'paired interval')
    best,score,path=graph.best(val)
    ref,end=search(val.reshape(1,t,51,9),np.asarray([t]),w['leave'],w['gaps'])
    system=decode(x,np.array([0,t]),np.array([True]),w,TEMP,1.)
    need(np.array_equal(system[0],ref[0])and ref[0].tolist()==best and word(score)==word(end[0]),'graph equivalence')
    rec=dict(frames=t,affine_front_calls=front,decoded=best,baseline_full_head=Selected.cost(t,t*G),
        reachable_emissions=G*max(t-53,0),rank_head_calls=Selected.cost(t,G*(t-53))if t>=54 else 0,
        num_states=t*G,paired_vs_blas_changed=int((v!=val).sum()),max_nominal_delta=float(np.max(abs(v-val))),
        max_interval_width=float(np.max(hi-lo)),features_sha=sha(x.tobytes()))
    if not path:
        need(t<54,'minimal length')
        rec.update(reason='too_short',actual_head_calls=0,active_frames=0,path_adds=0)
        return rec
    active=sum(j<G for j in path)
    steps=np.array([n.frame(a,[j])[0] if j<G else 0. for j,a in zip(path,x)])
    read=np.array([a[j]if j<G else 0. for j,a in zip(path,v)])
    need(np.array_equal(steps.view('<u8'),read.view('<u8')),'witness score')
    verified,adds=graph.witness(path,steps,k.engine.ready)
    allowed=graph.strict(path,lo,hi)
    need(allowed['lower']<=verified,'candidate interval')
    tuple_gate=tuple_guard(best,lo,hi,w)
    if allowed['ok']:need(tuple_gate['ok']or verified>tuple_gate['alternative_upper'],'strict subset')
    from flight_order import wider,blocked
    r=dict(active_frames=active,actual_head_calls=Selected.cost(active,active),path_adds=adds,
          host_score=score,verified_score=verified,strict=allowed,tuple_gate=tuple_gate,
          path_sha=sha(np.asarray(path,dtype='<i4').tobytes()),widened=wider(graph,best,path,val,lo,hi,w))
    # One independent HIA sum/DP audit for every class of the shortest legal input.
    if full:
        r['blocked_node_verifications']=blocked(graph,path,hi,allowed)
        dense=np.asarray([n.frame(a,range(G)) for a in x])
        need(np.array_equal(dense.view('<u8'),v.view('<u8')),'full direct')
        p0=k.stats['path_adds']
        actual,cost=k.search(dense.reshape(t,51,9),w['leave'],w['gaps'])
        other,other_score,other_path=graph.best(dense)
        need(actual==other and word(other_score)==word(cost),'all native graph')
        if allowed['ok']:need(path==other_path and word(cost)==word(verified),'all path')
        if tuple_gate['ok']:need(actual==best,'all words')
        r['dense_control']=dict(checked=t*G,sha256=sha(dense.tobytes()),answer=actual,
               terminal=cost,native_path_adds=k.stats['path_adds']-p0)
    rec.update(r)
    return rec

def main(base):
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir=HERE)as d:
        op,w=load(base,Path(d))
        from six_wave import analysis
        from flight_order import ties
        out={name:certify(op,w,analysis(raw),name=='pulse54')for name,raw in inputs()}
        from flight_api import forward_wave
        calls={}
        for name,raw in inputs():
            check=forward_wave((op,w),raw)
            if name in ('short','blank'):need(check['certified']is None,'API refusal')
            else:
                need(check['certified']==out[name]['decoded'] and
                     check['witness']==out[name]['verified_score'],'API consistency')
            calls[name]=check['reason']
        rows=[r for r in out.values()if r['active_frames']]
        cost=sum(r['actual_head_calls']for r in rows)
        basecost=sum(r['baseline_full_head']for r in rows)
        stats=dict(legal=len(rows),front_calls_legal=sum(r['affine_front_calls']for r in rows),
              verified_emissions=sum(r['active_frames']for r in rows),full_emissions=sum(r['num_states']for r in rows),
              nominal_calls=basecost,selected_calls=cost,path_adds=sum(r['path_adds']for r in rows),
              reduction=basecost/cost,reachable_calls=sum(r['rank_head_calls']for r in rows),
              reachable_reduction=sum(r['rank_head_calls']for r in rows)/cost,strict=sum(int(r['strict']['ok'])for r in rows),
              same_tuple=sum(int(r['tuple_gate']['ok'])for r in rows))
        return dict(pins=PINS,environment=[sys.version.split()[0],np.__version__],tests=out,
            prior_replay=op.rows,stats=stats,synthetic_only=ties(),api_checks=calls)
if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
