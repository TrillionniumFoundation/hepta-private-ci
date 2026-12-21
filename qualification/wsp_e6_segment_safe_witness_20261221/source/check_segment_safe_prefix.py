"""One preordered small exact-real obstruction scan; no new model or weights."""
import gzip
import hashlib
import json
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path
import affine_dominance
import durable
import dyadic_endpoint_forms
import target_rows


def main(path,output):
    durable.checks_enabled()
    protocol=json.loads(path.read_bytes())
    assert protocol['review_complete'] and protocol['maximum_candidates']==protocol['maximum_solver_calls']==0
    assert sys.version.split()[0]==protocol['python_version']
    started_cpu,started_wall=time.process_time(),time.monotonic()
    counts,files={},[];journal=output/'WORK_EVENTS.jsonl'
    result=dict(scientific_key=protocol['scientific_key'],scientific_completed=False,
        counts=counts,status='ADMISSION_STARTED',witness_found=False,
        native_head_calls=0,floating_head_matvecs=0,new_argmax_calls=0,Actor_calls=0,
        value_DP_calls=0,solver_calls=0,training_steps=0,new_weight_candidates=0,
        new_advantage_rows=0,Fresh6_read=False,blind_data_read=False,
        RN32_or_new_weight_points_created=False,whole_Q147_domain_exclusion_claimed=False,
        actual_numpy_execution_domain_exclusion_claimed=False)
    def event(kind,**fields):
        durable.event(journal,kind,counts=counts.copy(),**fields)
    def save(name,value):
        raw=durable.json_bytes(value)
        if name.endswith('.gz'):raw=gzip.compress(raw,mtime=0)
        event('ARTIFACT_WRITE_INTENT',name=name,**durable.pin(raw))
        durable.write_bytes(output/name,raw)
        item=dict(name=name,**durable.pin(raw));files.append(item)
        event('ARTIFACT_WRITE_COMPLETED',**item)
    def budget(stage,index):
        result['last_stage'],result['last_index']=stage,index
        if time.process_time()-started_cpu > protocol['resource']['cpu_seconds']-5:
            raise TimeoutError('frozen CPU budget')
        if time.monotonic()-started_wall > protocol['resource']['wall_seconds']-5:
            raise TimeoutError('frozen parent-wait safety margin')
    def identity(rec):return {k:rec[k] for k in ('bytes','sha256')}
    exit_code=1
    try:
        counts['witness_analysis_started']=1
        event('PREFIX_ANALYSIS_INTENT',maximum_groups=protocol['maximum_groups_checked'],
              maximum_exact_Q_forms=protocol['maximum_exact_Q_endpoint_forms'])
        data={name:durable.checked(rec) for name,rec in protocol['shared_inputs'].items()}
        old_protocol=json.loads(data['segment_protocol']);safe_protocol=json.loads(data['full_safe_protocol'])
        old_result=json.loads(data['segment_result']);safe_result=json.loads(data['full_safe_result'])
        for prefix,prior,prior_result in [('segment',old_protocol,old_result),('full_safe',safe_protocol,safe_result)]:
            receipt=json.loads(data[prefix+'_parent'])
            assert prior_result['scientific_key']==prior['scientific_key']
            assert prior_result['scientific_completed'] is True and prior_result['exit_code']==0
            assert receipt['key']==prior['scientific_key'] and receipt['protocol_sha256']==hashlib.sha256(data[prefix+'_protocol']).hexdigest()
            assert receipt['work_accounting']=='complete_result_and_durable_intents' and receipt['child_reaped'] is True and receipt['exit_code']==0
        assert old_result['status']=='ORIGINAL_ENDPOINT_AND_PROTECTION_INTERVAL_COMPLETE'
        assert old_result['all_segment_box_and_R4_by_convexity'] is True and old_result['original_B49_unchanged'] is True
        assert old_result['original_fixed_predicates']['all_saved_scalar_predicates_passed'] is True
        assert old_result['original_total_conditions_including_full196_R4']==46686
        assert safe_result['status']=='COMPLETE_FULL_SIX_ACTION_SAFE_SET_EXTENSION'
        assert safe_result['complete_groups']==protocol['complete_input_groups'] and safe_result['complete_states']==protocol['states']
        for oldname,newname in [('SHARED_PARAMETERS.f64le','shared_parameters'),('e6_lift','e6_lift')]:
            assert identity(old_protocol['shared_inputs'][oldname])==identity(protocol['shared_inputs'][newname])
        assert identity(safe_protocol['shared_inputs']['groups'])==identity(protocol['shared_inputs']['groups'])
        for old,artifact,key in [(old_result,'ORIGINAL_PROTECTION_LINE_INTERVAL.json','segment_interval'),
                                 (safe_result,'FULL_GROUP_ALLOWED_MASK.u8','full_safe_masks')]:
            found=[rec for rec in old['artifacts'] if rec['name']==artifact]
            assert len(found)==1 and identity(found[0])==identity(protocol['shared_inputs'][key])
        interval=json.loads(data['segment_interval'])
        assert interval==old_result['original_protection_line_interval']
        assert interval['nonempty'] is True and interval['lower_closed'] is True and interval['upper_closed'] is True
        lower,upper=F(interval['lower_exact']),F(interval['upper_exact'])
        assert F(0)<=lower<=upper==F(1)
        records=target_rows.load_group_records(Path(protocol['shared_inputs']['groups']['path']),protocol['shared_inputs']['groups'])
        groups,mask=records['groups'],data['full_safe_masks']
        assert len(mask)==len(groups)==protocol['complete_input_groups']
        for group,allowed in zip(groups,mask):
            legal=sum(int(bool(x))<<a for a,x in enumerate(group['key'][384:390]))
            assert 0<allowed<64 and allowed & legal==allowed
        counts['metadata_rows_joined']=len(records['rows']);counts['complete_groups_validated']=len(groups)
        bad_ids=[gid for gid,group in enumerate(groups) if group['target']!=group['e6']]
        assert len(bad_ids)==protocol['original_bad_groups']==164
        selected=bad_ids[:protocol['maximum_groups_checked']]
        assert len(selected)==protocol['maximum_groups_checked']==16
        save('FIXED_PREFIX_SELECTION.private.json',dict(rule=protocol['selection_rule'],all_bad_groups=len(bad_ids),
             selected_groups=selected,group_key_sha256=[hashlib.sha256(groups[g]['key']).hexdigest() for g in selected],
             original_interval=interval))
        raw0=data['shared_parameters'][:147*8];raw1=data['e6_lift']
        assert len(data['shared_parameters'])==686*8 and len(raw1)==147*8
        q0,q1=dyadic_endpoint_forms.scaled_words(raw0),dyadic_endpoint_forms.scaled_words(raw1)
        counts.update(group_checks_started=0,group_checks_completed=0,exact_Q_endpoint_forms_started=0,
                      exact_Q_endpoint_forms_completed=0,exact_Q_product_terms=0,
                      safe_action_pairs_started=0,safe_action_pairs_completed=0,endpoint_margin_comparisons=0)
        summaries=[]
        for position,gid in enumerate(selected):
            budget('prefix_group',position)
            group=groups[gid];allowed=[a for a in range(6) if mask[gid]>>a & 1];unsafe=group['e6']
            assert group['key'][384+unsafe] and unsafe not in allowed and group['old'] in allowed
            counts['group_checks_started']+=1;counts['exact_Q_endpoint_forms_started']+=6
            event('GROUP_EXACT_Q_FORMS_INTENT',prefix_position=position,group=gid,maximum_forms=6,maximum_products=294)
            left,right=dyadic_endpoint_forms.endpoint_forms(group['key'][:384],q0,q1)
            counts['exact_Q_endpoint_forms_completed']+=6;counts['exact_Q_product_terms']+=294
            fixed=target_rows.fixed_scores(group['key'])
            scores0=dict(fixed);scores1=dict(fixed)
            scores0.update({a:left[a-1] for a in (1,2,3)});scores1.update({a:right[a-1] for a in (1,2,3)})
            counts['safe_action_pairs_started']+=len(allowed)
            event('ALLOWED_ACTION_COMPARISONS_INTENT',group=gid,pairs=len(allowed),endpoint_checks=2*len(allowed))
            witness=affine_dominance.unsafe_dominates_allowed(scores0,scores1,lower,upper,allowed,unsafe)
            counts['safe_action_pairs_completed']+=len(allowed);counts['endpoint_margin_comparisons']+=2*len(allowed)
            counts['group_checks_completed']+=1
            record=dict(group=gid,prefix_position=position,complete_group_key_hex=group['key'].hex(),row_indices=group['rows'],
                allowed_mask=mask[gid],allowed_actions=allowed,original_R3_action=group['old'],e6_unsafe_action=unsafe,
                q0_scores_exact={str(k):str(v) for k,v in scores0.items()},e6_scores_exact={str(k):str(v) for k,v in scores1.items()},
                interval=interval,**witness)
            save('group_%05d_EXACT_WITNESS.private.json'%gid,record)
            event('GROUP_ANALYSIS_COMPLETED',group=gid,excludes=witness['excludes_every_allowed_winner'])
            summaries.append(dict(group=gid,prefix_position=position,allowed_actions=allowed,unsafe_action=unsafe,
                                  excludes_every_allowed_winner=witness['excludes_every_allowed_winner']))
            if witness['excludes_every_allowed_winner']:
                result.update(witness_found=True,first_witness_prefix_position=position,first_witness_group=gid)
                break
        assert counts['exact_Q_endpoint_forms_completed']<=protocol['maximum_exact_Q_endpoint_forms']
        assert counts['exact_Q_product_terms']<=protocol['maximum_exact_Q_product_terms']
        assert counts['endpoint_margin_comparisons']<=protocol['maximum_endpoint_margin_comparisons']
        for rec in protocol['shared_inputs'].values():durable.checked(rec)
        for name,pin in protocol['source_pins'].items():durable.checked(dict(pin,path=str(Path(__file__).resolve().parent/name)))
        save('CHECKED_GROUP_SUMMARIES.json',summaries)
        counts['witness_analysis_completed']=1
        result.update(scientific_completed=True,status='EXACT_REAL_PROTECTED_LINE_EXCLUDED' if result['witness_found'] else 'FROZEN_PREFIX_INCONCLUSIVE',
            original_protected_interval=interval,preselected_groups=selected,checked_groups=len(summaries),
            original46686_box_R4_kept=True,all_original_inputs_and_sources_postverified=True,
            exact_head_linear_forms_are_new_arithmetic=True,full_upper_envelope_scan_performed=False,
            exclusion_scope='original exact-real q0-to-e6 segment and frozen all-state dual-law nonnegative-advantage safe masks only')
        event('PREFIX_ANALYSIS_COMPLETED',witness_found=result['witness_found'])
        exit_code=0
    except BaseException as exc:
        result.update(status='FAILED_PRESERVED',error=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc()))
        event('PREFIX_ANALYSIS_FAILURE',error=result['error'])
    finally:
        result.update(exit_code=exit_code,cpu_seconds=time.process_time()-started_cpu,wall_seconds=time.monotonic()-started_wall,artifacts=files)
        durable.save(output/'RESULT_PUBLIC.json',result)
        print(json.dumps(result,sort_keys=True),flush=True)
    return exit_code


if __name__=='__main__':
    raise SystemExit(main(Path(sys.argv[1]),Path(sys.argv[2])))
