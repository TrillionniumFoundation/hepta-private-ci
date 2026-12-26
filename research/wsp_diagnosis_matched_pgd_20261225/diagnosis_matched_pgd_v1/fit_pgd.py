"""Six new PGD finals; original direct candidates are verified, never refit."""
from fractions import Fraction
import json
import time
import numpy as np
import matched_core as core
from pgd_baseline import projected_gd
from execution_io import dump, save_array, sha

def rational(value):
    return Fraction(int(value['numerator']), int(value['denominator']))

def fit_case(base, folder, pin, activity, persist):
    common = json.loads((folder / 'COMMON_INPUT_RECEIPT.json').read_text())
    with np.load(folder / 'COMMON_REPAIR_INPUTS.npz', allow_pickle=False) as bank:
        H=bank['H']; T=bank['T']; W=bank['source_weight']
    assert sha(H.tobytes())==pin['H_F32_SHA256'] and sha(T.tobytes())==pin['T_F64_SHA256']
    assert common['source_tensor_identity']==pin['source_tensor_identity']
    start=time.process_time();wall=time.perf_counter();stats=core.exact_statistics(H,T)
    info=core.shared_radius(W,stats,pin['diagnosed_row']);R=info['radius']
    assert R==pin['radius']['radius']
    for name in ['physical_cap2_exact','rounding_guard2_exact']:
        assert info[name]==rational(pin['radius'][name])
    result={'case':pin['case'],'radius':info,'candidates':{},'pairs':{},'retained_direct':{},
            'new_direct_solves':0,'new_Adam_updates':0,'new_PGD_updates':0,'completed':False,
            'common_statistics_CPU_seconds':stats['statistics_CPU_seconds']}
    dump(folder/'EXACT_STATISTICS.json',{k:stats[k] for k in ['G_exact','N_exact','C_exact','g2','n2_rows','H_sha256','T_sha256']})
    weights={};source_bytes=W.tobytes()
    for domain,rows in [('full',tuple(range(10))),('row',(pin['diagnosed_row'],))]:
        old_name=domain+'_direct';name=domain+'_PGD';old=base/'retained_v2'/pin['case']
        retained_start=time.process_time();retained_wall=time.perf_counter()
        assert sha((old/(old_name+'.json')).read_bytes())==pin['direct_candidates'][old_name]['metadata_SHA256']
        metadata=json.loads((old/(old_name+'.json')).read_text())
        assert sha((old/(old_name+'.npz')).read_bytes())==pin['direct_candidates'][old_name]['artifact_SHA256']
        with np.load(old/(old_name+'.npz'),allow_pickle=False) as bank:
            direct=bank['continuous_delta'].copy();old_weight=bank['classifier_weight'].copy()
        check_weight,check_serial=core.serialize_candidate(W,direct,rows,info)
        assert check_weight.tobytes()==old_weight.tobytes()
        lower=core.exact_dual_lower_bound(stats,direct,rows,metadata['fit']['mu'],R) if R else stats['C_exact']
        assert lower==rational(metadata['continuous_LB_exact'])
        physical=core.exact_dual_lower_bound_radius2(stats,direct,rows,metadata['fit']['mu'],info['physical_cap2_exact']) if R else None
        if physical is not None:assert physical==rational(metadata['physical_cap_LB_exact'])
        weights[old_name]=old_weight
        result['retained_direct'][old_name]={'original_fit_metadata':metadata['fit'],
            'original_candidate_JSON_SHA256':pin['direct_candidates'][old_name]['metadata_SHA256'],
            'original_candidate_NPZ_SHA256':pin['direct_candidates'][old_name]['artifact_SHA256'],
            'original_choice':pin['direct_candidates'][old_name]['choice'],
            'new_verification_CPU_seconds':time.process_time()-retained_start,
            'new_verification_wall_seconds':time.perf_counter()-retained_wall,
            'refit':False}
        before=activity['completed_PGD_updates'];activity['phase']='fit:'+pin['case']+':'+name;persist()
        def progress(event):
            activity['inflight']={'case':pin['case'],'arm':name,**event}
            activity['completed_PGD_updates']=before+event['actual_updates_completed'];persist()
        D,audit=projected_gd(stats,rows,R,progress=progress)
        activity['completed_PGD_updates']=before+audit['actual_updates'];activity['inflight']=None;persist()
        result['new_PGD_updates']+=audit['actual_updates']
        verify_start=time.process_time();verify_wall=time.perf_counter()
        value=core.objective_exact(stats,D,rows);assert value>=lower
        edited,serial=core.serialize_candidate(W,D,rows,info)
        stored=core.objective_rational(stats,core.effective_delta_exact(W,edited,rows),rows)
        assert physical is None or stored>=physical
        pair=core.matching_pair(R,check_serial,serial)
        verify={'CPU_seconds':time.process_time()-verify_start,'wall_seconds':time.perf_counter()-verify_wall}
        save_start=time.process_time();save_wall=time.perf_counter()
        path=folder/(name+'.npz');artifact_sha=save_array(path,continuous_delta=D,classifier_weight=edited)
        with np.load(path,allow_pickle=False) as bank:
            assert bank['continuous_delta'].tobytes()==D.tobytes() and bank['classifier_weight'].tobytes()==edited.tobytes()
        item={'rows':list(rows),'method':'PGD','fit':audit,'continuous_J_exact':value,'continuous_LB_exact':lower,
              'continuous_gap_exact':value-lower,'stored_F32_J_exact':stored,'physical_cap_LB_exact':physical,
              'stored_physical_cap_gap_exact':None if physical is None else stored-physical,
              'serialization':serial,'artifact':path.name,'artifact_SHA256':artifact_sha,'exact_verification':verify,
              'artifact_save_CPU_seconds':time.process_time()-save_start,'artifact_save_wall_seconds':time.perf_counter()-save_wall}
        result['candidates'][name]=item;result['pairs'][domain]=pair;weights[name]=edited
        assert W.tobytes()==source_bytes
        dump(folder/(name+'.json'),item);dump(folder/'FIT_PROGRESS.json',result)
    result.update(completed=True,CPU_seconds=time.process_time()-start,wall_seconds=time.perf_counter()-wall,
                  eligible_real_update_ceiling=2048 if R else 0)
    dump(folder/'FIT_RESULT.json',result)
    return result,weights
