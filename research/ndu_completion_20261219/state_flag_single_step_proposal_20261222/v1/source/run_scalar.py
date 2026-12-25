"""Exactly three frozen-training-set scalar proposals; no optimizer or random sampling."""
from fractions import Fraction as F
from pathlib import Path
import math
import resource
import time
import traceback
import numpy as np
import torch
from interval_math import COUNTS,Interval as I,exp
from model_bridge import Work,need,data,load_model,identity,edit
from cache_io import load_seed,write_json,write_arrays,Journal
from law_validation import acceptance,COLUMNS
from batch_validation import replay

SEEDS=(7103,8207,9301)
RUN_PLAN={"seeds":[7103,8207,9301],"inputs_per_seed":512,"batch_size":32,
    "endpoints_per_seed":2,"continuous_c_range":[-32,32],"gamma":5,"Q":4503599627370496,
    "boundary_cases":31,"boundary_checks":71,"cached_npz_decodes":48,"old_input_npz_decodes":10,
    "selected_cached_members":576,"metric_rows":6144,"Pstar_node_visits":400896,
    "logical_node_requests":400896,"exact_path_pairs":983040,"leaf_quality_values":491520,
    "proposal_Pstar_node_vectors":216576,"combined_exact_Pstar_leaf_values":983040,
    "actual_edited_Pstar_leaves":491520,"upper_reward_exp_keys":56832,"upper_other_exp_calls":6,
    "upper_CE_interval_calls":7680,"body_batch_calls":48,"body_input_expansions":1536,
    "body_MAC":939835392,"actor_actual_MAC":106168320,"actor_audit_MAC":106168320,
    "total_forward_MAC":1152172032,"backward_calls":0,"optimizer_updates":0,"rng_calls":0,
    "max_science_seconds":900,"required_output_free_bytes":1073741824}


def failure(error):
    return dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())


def fit(bindings,seed,output,observations,prepared,work):
    started,cpu=time.perf_counter_ns(),time.process_time_ns()
    metrics=np.full((2,2,512,4),np.nan,dtype=np.float64);valid=np.zeros((2,2,512),dtype=np.bool_)
    model=alpha=beta=None;original=None;rows=[]
    journal=Journal(output/'INPUT_AUDIT.jsonl')
    result=dict(seed=seed,passed=False,candidate=prepared['proposal'],columns=list(COLUMNS),
                metric_axes=['arm_baseline_edited','law_Pstar_qplus','input','metric'],
                old_c_accept=0,deployment=False,scope='fixed 512 training inputs; no holdout claim')
    try:
        with work.phase('model_setup_and_STEP600_binding'):
            folder=Path(bindings['fixed_inputs']['inputs/'+str(seed)+'/actor.npz']['path']).parent
            model,metadata=load_model(folder,seed,work);original=identity(model)
            old=bindings['baseline_cache'][str(seed)]
            need(original==old['identity_before']==old['identity_after'],'original_model_saved_identity')
            need(metadata==old['source_checkpoint'],'complete_checkpoint_metadata')
            alpha,beta=model.alpha.detach().clone(),model.beta.detach().clone()
            result.update(identity_before=original,source_checkpoint=metadata)
        c=prepared['proposal']['c'];proposal_exp=exp(I.binary64(c))
        for index,start in enumerate(range(0,512,32)):
            replay(model,observations,start,prepared['batches'][index],prepared['values'],proposal_exp,
                   alpha,beta,c,original,output,work,journal,metrics,valid,rows)
            work.count('completed_validation_batches')
        need(valid.all() and np.isfinite(metrics).all(),'complete_fixed_endpoint_metrics')
        with work.phase('fixed_acceptance'):
            accepted=acceptance(prepared['proposal'],rows)
        result.update(passed=True,acceptance=accepted,complete_inputs=len(rows),
            endpoint_means={arm:{law:{name:float(math.fsum(metrics[a,l,:,k])/512)
                for k,name in enumerate(COLUMNS)} for l,law in enumerate(('Pstar','qplus'))}
                for a,arm in enumerate(('baseline','edited'))})
    except BaseException as error:result['failure']=failure(error)
    finally:
        if model is not None and alpha is not None:
            try:
                with work.phase('final_model_restoration'):
                    edit(model,alpha,beta,0.0);result['identity_after']=identity(model)
                    need(result['identity_after']==original,'final_model_identity')
            except BaseException as error:
                result['passed']=False;result['restoration_failure']=failure(error)
        try:journal.close()
        except BaseException as error:result['passed']=False;result['journal_close_failure']=failure(error)
        with work.phase('seed_final_arrays'):
            write_arrays(output/'METRICS.npz',dict(values=metrics,valid=valid,id=observations['id']))
        result.update(before_result_write_wall_ns=time.perf_counter_ns()-started,
                      before_result_write_cpu_ns=time.process_time_ns()-cpu,
                      completed_metric_rows=int(valid.sum()),completed_comparison_rows=len(rows))
        write_json(output/'RESULT.json',result)
    return result


def run(source,output,bindings):
    work=Work();started,cpu=time.perf_counter_ns(),time.process_time_ns();initial_counts=dict(COUNTS)
    journal=Journal(output/'RUN_JOURNAL.jsonl');fits=[];prepared={}
    result=dict(schema='hepta.scalar-c.single-step.results.v1',passed=False,plan=RUN_PLAN,
                backward_calls=0,optimizer_updates=0,rng_calls=0,proposals_fixed_before_body=False)
    try:
        need(np.__version__=='2.3.5' and torch.__version__=='2.14.0+cpu','fixed_package_versions')
        torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
        observations=data(Path(bindings['fixed_inputs']['inputs/data.npz']['path']),work)
        for seed in SEEDS:
            folder=output/str(seed);folder.mkdir(exist_ok=False)
            journal.append(dict(event='prepare_unique_proposal',seed=seed))
            prepared[seed]=load_seed(bindings,seed,observations,work)
            with work.phase('proposal_evidence_write'):
                write_json(folder/'PROPOSAL.json',prepared[seed]['proposal'])
                write_json(folder/'PROPOSAL_INPUTS.json',[dict(input_index=i,id=int(observations['id'][i]),
                    moment0=v.moment0.record(),CE0=v.ce0.record(),gradient=v.gradient.record(),
                    reward_exp_keys=v.exp_keys) for i,v in enumerate(prepared[seed]['values'])])
            journal.append(dict(event='proposal_frozen_before_body',seed=seed,
                                c_hex=prepared[seed]['proposal']['c_hex'],status=prepared[seed]['proposal']['status']))
        result['proposals_fixed_before_body']=True
        with torch.no_grad():
            for seed in SEEDS:
                row=fit(bindings,seed,output/str(seed),observations,prepared[seed],work);fits.append(row)
                journal.append(dict(event='seed_finished',seed=seed,passed=row['passed'],
                    accepted=row.get('acceptance',{}).get('accepted')))
                if not row['passed']:break
        need(len(fits)==3 and all(r['passed'] for r in fits),'three_completed_fits_required')
        macs=work.macs()
        need(macs==dict(body=RUN_PLAN['body_MAC'],actor_actual=RUN_PLAN['actor_actual_MAC'],
                       actor_audit=RUN_PLAN['actor_audit_MAC']) and all(r['returned'] for r in work.calls),
             'actual_forward_inventory')
        body_calls=[r for r in work.calls if r['kind']=='body' and r['name']=='encoder.0']
        need(len(body_calls)==48 and sum(r['rows'] for r in body_calls)==1536,'body_actual_calls')
        for key in ('cached_npz_decodes','old_input_npz_decodes','selected_cached_members','metric_rows',
                    'Pstar_node_visits','logical_node_requests','exact_path_pairs','leaf_quality_values',
                    'proposal_Pstar_node_vectors','actual_edited_Pstar_leaves'):
            need(work.counts.get(key)==RUN_PLAN[key],'fixed_work:'+key)
        used={k:COUNTS.get(k,0)-initial_counts.get(k,0) for k in set(COUNTS)|set(initial_counts)}
        need(used.get('Pstar_exact_leaves',0)+work.counts['actual_edited_Pstar_leaves']==983040,
             'baseline_reference_reuse_leaf_inventory')
        need(used.get('reward_exp_keys',0)<=56832 and used.get('exp_interval_calls',0)-used.get('reward_exp_keys',0)<=6
             and used.get('CE_interval_calls',0)<=7680 and used.get('T_prefix_terms',0)==153600,'interval_work_caps')
        result['passed']=True
    except BaseException as error:result['failure']=failure(error)
    finally:
        try:journal.close()
        except BaseException as error:result['passed']=False;result['journal_close_failure']=failure(error)
        used={k:COUNTS.get(k,0)-initial_counts.get(k,0) for k in set(COUNTS)|set(initial_counts)}
        result.update(results=fits,returned_forward_MAC=work.macs(),completed_work=work.counts,
            interval_algorithm_calls=used,before_final_artifacts_wall_ns=time.perf_counter_ns()-started,
            before_final_artifacts_cpu_ns=time.process_time_ns()-cpu,
            MaxRSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            timing_scope='This loop includes cache/model/score/output work; import, source hashes and final sealing are driver work.',
            scientific_scope='Frozen training-set Pstar-anchored one-step proposals; actual Pstar/qplus validated separately.')
        write_json(output/'WORK.json',dict(calls=work.calls,phases=work.timings,counts=work.counts,
            interval_algorithm_calls=used,counter_scope='Algorithm calls, not CPU instruction or limb counts.'))
        write_json(output/'RESULT.json',result)
    return result
