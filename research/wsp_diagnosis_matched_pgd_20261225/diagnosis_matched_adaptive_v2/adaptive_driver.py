"""Six new trajectories with one final state each; no pre-seal reference reads."""
import time
import numpy as np
import matched_core as core
import checkpoint_reader
from adaptive_fit import adaptive_projected_gd
from checkpoint_check import make_check
from io_utils import dump,save_array,sha


def fit_case(prepared,result_root,activity,persist):
    pin,source,W,stats,info=prepared
    case=pin['case'];folder=result_root/case;R=info['radius'];assert R>0
    start=time.process_time();wall=time.perf_counter()
    source_identity=checkpoint_reader.identity(source)
    result={'case':case,'radius':info,'candidates':{},'new_model_calls':0,
            'new_direct_solves':0,'preseal_reference_reads':0,'completed':False}
    for domain,rows in [('full',tuple(range(10))),('row',(pin['diagnosed_row'],))]:
        name=domain+'_adaptive_PGD';before=activity['completed_real_updates']
        activity['phase']='fit:'+case+':'+domain;persist();last_check={}
        def progress(event):
            activity['inflight']={'case':case,'arm':name,**event}
            activity['completed_real_updates']=before+event['actual_updates_completed'];persist()
        check=make_check(case,name,rows,stats,W,info,folder,result_root,activity,persist,last_check)
        D,fit=adaptive_projected_gd(stats,rows,R,check=check,progress=progress,steps=1024)
        assert fit['actual_updates'] in (1,2,4,8,16,32,64,128,256,512,1024)
        assert fit['checked_steps']==[1<<i for i in range(fit['actual_updates'].bit_length())]
        assert last_check['continuous_D_SHA256']==sha(D.tobytes())
        activity['completed_real_updates']=before+fit['actual_updates'];activity['inflight']=None;persist()
        c=time.process_time();w=time.perf_counter()
        edited,serialization=core.serialize_candidate(W,D,rows,info)
        value=core.objective_exact(stats,D,rows)
        assert value==last_check['scalars']['exact_objective']
        stored=core.objective_rational(stats,core.effective_delta_exact(W,edited,rows),rows)
        assert sha(edited.tobytes())==last_check['candidate_head_SHA256']
        full_state={key:np.ascontiguousarray(v).copy() for key,v in source.items()}
        full_state['classifier.weight']=edited.copy()
        assert all(full_state[k].tobytes()==source[k].tobytes() for k in source if k!='classifier.weight')
        assert checkpoint_reader.identity(source)==source_identity
        verification={'CPU_seconds':time.process_time()-c,'wall_seconds':time.perf_counter()-w}
        c=time.process_time();w=time.perf_counter()
        artifact=folder/(name+'.npz');artifact_sha=save_array(artifact,continuous_delta=D,classifier_weight=edited)
        state_artifact=folder/(name+'_full_state.npz');state_sha=save_array(state_artifact,**full_state)
        with np.load(state_artifact,allow_pickle=False) as bank:
            assert set(bank.files)==set(source)
            assert all(bank[k].tobytes()==full_state[k].tobytes() for k in source)
        item={'rows':list(rows),'fit':fit,'continuous_J_exact':value,'stored_F32_J_exact':stored,
              'serialization':serialization,'candidate_tensor_identity':checkpoint_reader.identity(full_state),
              'source_tensor_identity':source_identity,'unchanged_bias_and_features':True,
              'artifact':artifact.name,'artifact_SHA256':artifact_sha,
              'full_state_artifact':state_artifact.name,'full_state_artifact_SHA256':state_sha,
              'last_proof_file':fit['check_records'][-1]['evidence_file'],
              'postfit_verification':verification,
              'artifact_save_CPU_seconds':time.process_time()-c,
              'artifact_save_wall_seconds':time.perf_counter()-w,
              'preseal_reference_reads':0,'new_model_calls':0}
        dump(folder/(name+'.json'),item);result['candidates'][name]=item
        activity['completed_domains']+=1;persist();dump(folder/'FIT_PROGRESS.json',result)
    result.update(completed=True,CPU_seconds=time.process_time()-start,wall_seconds=time.perf_counter()-wall)
    dump(folder/'FIT_RESULT.json',result)
    return result
