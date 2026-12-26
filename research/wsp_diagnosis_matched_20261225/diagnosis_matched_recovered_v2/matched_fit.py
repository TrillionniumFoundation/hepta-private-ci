"""Finite matched fits with each candidate durable before the next arm."""
from fractions import Fraction
import json
import time
import numpy as np
import matched_core as c
from torch_baseline import projected_adam
from execution_io import dump,save_array,sha

def fit_case(folder,activity,persist):
    receipt=json.loads((folder/'COMMON_INPUT_RECEIPT.json').read_text());path=folder/'COMMON_REPAIR_INPUTS.npz'
    assert sha(path.read_bytes())==receipt['common_bank_sha256']
    with np.load(path,allow_pickle=False) as b:H=b['H'];T=b['T'];W=b['source_weight'];Z=b['source_logits'];y=b['repair_labels']
    assert H.dtype==W.dtype==Z.dtype==np.float32 and T.dtype==np.float64
    assert H.shape==(200,32) and T.shape==Z.shape==(200,10) and W.shape==(10,32)
    other=Z.astype(np.float64);other[np.arange(200),y]=-np.inf;target=np.zeros_like(T)
    target[np.arange(200),y]=np.maximum(0.,other.max(1)+3.-Z[np.arange(200),y].astype(np.float64));assert target.tobytes()==T.tobytes()
    row=min(range(10),key=lambda r:float((Z.argmax(1)[y==r]==r).mean()));assert row==receipt['diagnosed_row']
    start=time.process_time();wall=time.perf_counter();before=W.tobytes()
    stats=c.exact_statistics(H,T);info=c.shared_radius(W,stats,row);R=info['radius']
    result={'case':receipt['case'],'radius':info,'candidates':{},'pairs':{},'completed':False,'real_updates':0,
            'common_statistics_CPU_seconds':stats['statistics_CPU_seconds'],'common_bank_sha256':receipt['common_bank_sha256']}
    dump(folder/'EXACT_STATISTICS.json',{k:stats[k] for k in ['G_exact','N_exact','C_exact','g2','n2_rows','H_sha256','T_sha256']})
    dump(folder/'FIT_PROGRESS.json',result);weights={}
    for domain,rows in [('full',tuple(range(10))),('row',(row,))]:
        serial={};direct=None;da=None;LB=None
        for method in ['direct','Adam']:
            name=domain+'_'+method;activity['phase']='fit:'+receipt['case']+':'+name;persist()
            count_before=activity['completed_Adam_updates']
            def progress(event):
                activity['inflight']={'case':receipt['case'],'arm':name,**event}
                activity['completed_Adam_updates']=count_before+event['actual_updates_completed'];persist()
            if method=='direct':
                D,audit=c.direct_solve(stats,rows,R);direct=D;da=audit
                LB=c.exact_dual_lower_bound(stats,D,rows,audit['mu'],R) if R else stats['C_exact']
            else:
                D,audit=projected_adam(stats,rows,R,progress=progress)
                activity['completed_Adam_updates']=count_before+audit['actual_updates'];activity['inflight']=None
                result['real_updates']+=audit['actual_updates'];persist()
            vstart=time.process_time();vwall=time.perf_counter()
            J=c.objective_exact(stats,D,rows);gap=J-LB;assert gap>=0
            if method=='direct':assert gap<=Fraction(1,1<<32)*max(1,stats['C_exact']),'DIRECT_GAP'
            edited,s=c.serialize_candidate(W,D,rows,info)
            actualJ=c.objective_rational(stats,c.effective_delta_exact(W,edited,rows),rows)
            physical=c.exact_dual_lower_bound_radius2(stats,direct,rows,da['mu'],info['physical_cap2_exact']) if R else None
            assert physical is None or physical<=actualJ
            verification={'CPU_seconds':time.process_time()-vstart,'wall_seconds':time.perf_counter()-vwall}
            istart=time.process_time();iwall=time.perf_counter();file=folder/(name+'.npz')
            pin=save_array(file,continuous_delta=D,classifier_weight=edited)
            with np.load(file,allow_pickle=False) as saved:
                assert saved['continuous_delta'].tobytes()==D.tobytes() and saved['classifier_weight'].tobytes()==edited.tobytes()
            item={'rows':list(rows),'method':method,'fit':audit,'continuous_J_exact':J,'continuous_LB_exact':LB,
                  'continuous_gap_exact':gap,'stored_F32_J_exact':actualJ,'physical_cap_LB_exact':physical,
                  'stored_physical_cap_gap_exact':None if physical is None else actualJ-physical,
                  'serialization':s,'artifact':file.name,'artifact_SHA256':pin,'exact_verification':verification,
                  'artifact_save_CPU_seconds':time.process_time()-istart,'artifact_save_wall_seconds':time.perf_counter()-iwall}
            serial[method]=s;weights[name]=edited;result['candidates'][name]=item
            assert W.tobytes()==before;dump(folder/(name+'.json'),item);dump(folder/'FIT_PROGRESS.json',result)
        result['pairs'][domain]=c.matching_pair(R,serial['direct'],serial['Adam'])
    result.update(completed=True,CPU_seconds=time.process_time()-start,wall_seconds=time.perf_counter()-wall,
                  eligible_real_update_ceiling=2048 if R else 0)
    dump(folder/'FIT_RESULT.json',result);return result,weights
