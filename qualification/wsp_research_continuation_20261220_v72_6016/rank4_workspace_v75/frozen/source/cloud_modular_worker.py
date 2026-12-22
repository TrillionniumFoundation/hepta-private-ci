"""One fixed modular arithmetic branch under the normal private CPU wrapper."""
import sys,time,traceback
from pathlib import Path
from modular_certificate import Budget,Unresolved,certify,residue_bytes,CAPS
from modular_cloud_binding import admit,recheck,sha
from evidence_store import Evidence,json_bytes,write_once

def experiment(np,protocol_path,input_root,source_root,output_root,outer_budget,counts):
    cpu0,wall0=time.process_time_ns(),time.monotonic_ns()
    q=original=raw=None; sink=None; index=None; state={}; budget=None
    status='FAILED'; decision=None; error=None; unchanged=False
    progress={'phase':'binding','active_column':None,'completed_pivots':0}
    class WholeSourceBudget(Budget):
        def check_time(self):
            outer_budget()
            super().check_time()
    try:
        counts['original_binding_intents']=counts.get('original_binding_intents',0)+1
        q,raw,original,_unused_A_bytes=admit(protocol_path,input_root,source_root)
        counts['original_binding_returns']=counts.get('original_binding_returns',0)+1
        if sys.byteorder!='little' or np.dtype('int64').itemsize!=8:
            raise ValueError('fixed little endian int64 primitive')
        budget=WholeSourceBudget()
        sink=Evidence(output_root)
        counts['modular_diagnostic_intents']=counts.get('modular_diagnostic_intents',0)+1
        decision=certify(np,original['scorer1_packed'],sink,budget,state,progress)
        counts['modular_diagnostic_returns']=counts.get('modular_diagnostic_returns',0)+1
        status='COMPLETED' if decision['real_full_column_rank_certified'] else 'UNRESOLVED_MODULAR_RANK'
    except Unresolved as exc:
        status='UNRESOLVED_RESOURCE_CAP'
        error={'type':type(exc).__name__,'message':str(exc)}
        decision={'decision':'UNRESOLVED','real_full_column_rank_certified':False,
                  'real_rank_claimed':None,'completed_working_pivots':progress['completed_pivots']}
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()[-10000:]}
    finally:
        try:
            if sink is not None:
                if state:
                    sink.object('L_RECT.u16le',residue_bytes(np,state['lower']))
                    sink.object('U_RECT.u16le',residue_bytes(np,state['u']))
                    perm=state['perm']
                    if perm.shape!=(768,) or sorted(int(x) for x in perm)!=list(range(768)):
                        raise ValueError('full original row permutation')
                    sink.object('ROW_PERMUTATION.u32le',perm.astype('<u4').tobytes())
                index=sink.finish()
                if status=='COMPLETED':
                    expected={'PRIME_REMAINDERS.u16le','INPUT_MODP.u16le','L_RECT.u16le','U_RECT.u16le',
                              'ROW_PERMUTATION.u32le','SELECTED_SOURCE_MODP.u16le',
                              'PLU_PRODUCT_EXACT.u64le','PLU_REDUCED.u16le'}
                    if sink.names!=expected or sink.pivots_returned!=504 or sink.pending is not None:
                        raise ValueError('full original proof objects/pivots')
                    if budget.attempted!=CAPS or budget.completed!=CAPS:
                        raise ValueError('all fixed successful logical operation counts')
            if original is not None:
                recheck(q,original,input_root,source_root)
                if Path(protocol_path).read_bytes()!=raw:raise ValueError('protocol changed')
                unchanged=True
        except BaseException as exc:
            status='FAILED_RETENTION_OR_IDENTITY'
            error={'type':type(exc).__name__,'message':str(exc),'previous':error}
            decision=None
    return {'schema':'pocket4.modular-fullrank.result.v1',
            'key':q['key'] if q is not None else None,'status':status,'decision':decision,
            'error':error,'progress':progress,'prime':65521,'protocol_sha256':sha(raw) if raw else None,
            'operation_attempts':budget.attempted if budget else None,
            'operation_completed_terms':budget.completed if budget else None,
            'operation_intents':budget.operation_intents if budget else None,
            'operation_returns':budget.operation_returns if budget else None,
            'input_source_pins_unchanged':unchanged,'evidence_complete_index_written':index is not None,
            'evidence_poison':sink.poison if sink else None,
            'new_target_dot_products':0,'new_Gram_matrices':0,'new_candidate_or_projector':0,
            'new_model_forward':0,'new_training':0,'new_native_HIA_calls':0,
            'different_primes_attempted':0,'old_key_replayed':0,
            'scope':'One sufficient exact full-column-rank test on fixed captured inputs; no real-rank negative, stored-weight or quality claim.',
            'branch_CPU_ns_before_outer_result':time.process_time_ns()-cpu0,
            'branch_wall_ns_before_outer_result':time.monotonic_ns()-wall0}
