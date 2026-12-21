"""One extension of saved R3/e6 safety to other legal actions; no value DP."""
import gzip
import hashlib
import json
import sys
import time
import traceback
import zipfile
from io import BytesIO
from pathlib import Path
import durable
import exact_saved_rows as exact
import target_rows


def action_advantage(law,state,action,values,ops,counts):
    assert law['masks'][state][action]
    counts['new_law_action_rows_started']+=1
    if action in exact.TERMINAL:
        value=law['rewards'][state][action];counts['new_terminal_lookup_rows']+=1
    else:
        value=ops.value(0);counts['new_continuation_rows']+=1
        for probability,child,fee in law['edges'][state][action]:
            value=ops.add(value,ops.mul(probability,ops.sub(values[child],fee)))
            counts['new_continuation_edge_products']+=1
    advantage=ops.sub(value,values[state])
    counts['new_law_action_rows_completed']+=1
    return advantage


def main(path,output):
    durable.checks_enabled()
    protocol=json.loads(path.read_bytes())
    assert protocol['review_complete'] and protocol['maximum_candidates']==protocol['maximum_solver_calls']==0
    assert sys.version.split()[0]==protocol['python_version']
    started_cpu,started_wall=time.process_time(),time.monotonic()
    counts=dict(full_safe_extension_started=1,law_graphs_parsed=0,all_action_edges_validated=0,
        cases_started=0,cases_completed=0,new_law_action_rows_started=0,new_law_action_rows_completed=0,
        new_terminal_lookup_rows=0,new_continuation_rows=0,new_continuation_edge_products=0,
        original_saved_value_fraction_parses=0,original_action_word_checks=0,
        all_groups_started=0,all_groups_completed=0)
    result=dict(scientific_key=protocol['scientific_key'],scientific_completed=False,status='ADMISSION_STARTED',
        counts=counts,Actor_calls=0,value_DP_calls=0,head_calls=0,argmax_calls=0,solver_calls=0,
        model_parameter_decodes=0,training_steps=0,new_weight_candidates=0,new_policy_selections=0,
        Fresh6_read=False,blind_data_read=False,heldout_or_deployment_qualification=False)
    journal=output/'WORK_EVENTS.jsonl';files=[];ops=exact.ObservedRationals()
    def event(kind,**fields):durable.event(journal,kind,counts=counts.copy(),**fields)
    def write(name,raw):
        event('ARTIFACT_WRITE_INTENT',name=name,**durable.pin(raw))
        durable.write_bytes(output/name,raw);files.append(dict(name=name,**durable.pin(raw)))
        event('ARTIFACT_WRITE_COMPLETED',name=name,**durable.pin(raw))
    def save(name,value):
        raw=durable.json_bytes(value)
        write(name,gzip.compress(raw,mtime=0) if name.endswith('.gz') else raw)
    def checked(name):return durable.checked(protocol['shared_inputs'][name])
    def budget(stage,index):
        result['last_stage'],result['last_index']=stage,index
        if time.process_time()-started_cpu>protocol['resource']['cpu_seconds']-5:
            raise TimeoutError('frozen full-safe-extension CPU budget')
        if time.monotonic()-started_wall>protocol['resource']['wall_seconds']-5:
            raise TimeoutError('frozen full-safe-extension wall budget')
    exit_code=1
    try:
        event('FULL_SAFE_EXTENSION_INTENT',maximum_new_rows=422406)
        records=target_rows.load_group_records(Path(protocol['shared_inputs']['groups']['path']),protocol['shared_inputs']['groups'])
        rows=records['rows'];unknown=checked('unclassified_masks');binary=checked('binary_group_masks')
        assert len(rows)==len(unknown)==76984 and len(binary)==48139
        prior=json.loads(checked('occupancy_result'))
        assert prior['scientific_completed'] and prior['status']=='COMPLETE_EXACT_SAVED_OCCUPANCY_ATTRIBUTION'
        assert prior['scientific_key']=='wsp4f65-e6-saved-occupancy-20261221-v2'
        assert prior['exact_Bellman_local_flow_and_root_identities_passed'] is True
        assert prior['input_postverification']['all_original_inputs_unchanged'] is True
        assert prior['cost']['saved_Bellman_residual_rows']==307936 and prior['cost']['changed_action_advantage_rows']==1958
        with zipfile.ZipFile(BytesIO(checked('saved_R3_values'))) as archive:
            manifest=json.loads(archive.read('MANIFEST.json'))
            assert len(manifest)==532 and set(archive.namelist())==set(manifest)|{'MANIFEST.json'}
            saved={}
            for name,pin in manifest.items():
                raw=archive.read(name);assert durable.pin(raw)==pin;saved[name]=raw
        original=json.loads(saved['ORIGINAL_RESULT.json'])
        assert durable.pin(saved['ORIGINAL_RESULT.json'])['sha256']=='c82f15dcb4d065002d2a0dc8584abbe0915e745b9354c567737336c92511151d'
        assert original['scientific_completed'] and original['support_cases']==177 and original['support_states']==76984
        assert original['models']['reference_r3']['sha256']=='90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff'
        original_pins={p['path']:{k:p[k] for k in ('bytes','sha256')} for p in original['fully_completed_artifacts']}
        assert all(name=='ORIGINAL_RESULT.json' or pin==original_pins[name] for name,pin in manifest.items())
        expanded=list(unknown);known=[]
        for row in rows:
            assert not row['unsafe'] or row['old_action']!=row['e6_action']
            known.append((1<<row['old_action']) | (0 if row['unsafe'] else 1<<row['e6_action']))
        sign_counts={law:{sign:0 for sign in ('negative','zero','positive')} for law in ('independent','learned')}
        offset=0;case_summaries=[]
        with zipfile.ZipFile(BytesIO(checked('worlds'))) as archive:
            axis_raw=archive.read('CASES_FROZEN.json');assert durable.pin(axis_raw)==protocol['case_axis_pin']
            axis=json.loads(axis_raw);assert len(axis['cases'])==177 and axis['Fresh6_read'] is False
            for ordinal,case in enumerate(axis['cases']):
                budget('case_admission',ordinal);counts['cases_started']+=1
                event('CASE_INTENT',ordinal=ordinal,case_id=case['case_id'])
                pin=case['world'];raw=archive.read(pin['name'])
                assert durable.pin(raw)=={k:pin[k] for k in ('bytes','sha256')}
                world=json.loads(gzip.decompress(raw));n=len(world['states'])
                assert n==case['states'] and world['root']==case['root'] and set(world['raw_laws'])=={'independent','learned'}
                prefix='cases/%03d_%s/'%(ordinal,case['case_id'])
                old=saved[prefix+'reference_r3_ACTIONS.u8'];assert len(old)==n
                needed=[]
                for state in range(n):
                    r=rows[offset+state];mask=world['masks'][state]
                    assert (r['case_id'],r['ordinal'],r['state'])==(case['case_id'],ordinal,state)
                    assert r['legal_mask']==mask and old[state]==r['old_action'] and mask[old[state]]
                    aa=[a for a in range(6) if unknown[offset+state] & (1<<a)]
                    assert aa==[a for a in range(6) if mask[a] and a not in {r['old_action'],r['e6_action']}]
                    needed.append(aa);counts['original_action_word_checks']+=1
                for lawname in ('independent','learned'):
                    budget('law_admission',ordinal)
                    value_raw=saved[prefix+'reference_r3_'+lawname+'_VALUES.json.gz']
                    parsed=json.loads(gzip.decompress(value_raw))
                    assert set(parsed)=={'arm','case_id','law','root','values_exact'}
                    assert parsed['arm']=='reference_r3' and parsed['case_id']==case['case_id']
                    assert parsed['law']==lawname and parsed['root']==case['root'] and len(parsed['values_exact'])==n
                    ops.where=[case['case_id'],lawname,'saved_V_R3_parse']
                    values=[ops.value(x) for x in parsed['values_exact']]
                    counts['original_saved_value_fraction_parses']+=n
                    law=exact.prepare_law_observed(world['raw_laws'][lawname],world['states'],world['masks'],counts,ops,case['case_id'],lawname)
                    actual=[]
                    event('LAW_NEW_ACTION_ROWS_INTENT',ordinal=ordinal,law=lawname,rows=sum(map(len,needed)))
                    for state,actions in enumerate(needed):
                        if state%64==0:budget('new_action_rows',offset+state)
                        for action in actions:
                            ops.where=[case['case_id'],lawname,state,action,'new_saved_value_substitution']
                            advantage=action_advantage(law,state,action,values,ops,counts)
                            sign='negative' if advantage<0 else 'positive' if advantage>0 else 'zero'
                            sign_counts[lawname][sign]+=1
                            if advantage<0:expanded[offset+state] &= ~(1<<action)
                            actual.append([state,action,str(advantage)])
                    save('case_%03d_%s_OTHER_ACTION_ADVANTAGES.private.json.gz'%(ordinal,lawname),
                         dict(case_id=case['case_id'],law=lawname,rows=actual))
                    event('LAW_NEW_ACTION_ROWS_COMPLETED',ordinal=ordinal,law=lawname,rows=len(actual))
                offset+=n;counts['cases_completed']+=1
                case_summaries.append(dict(ordinal=ordinal,case_id=case['case_id'],states=n,new_law_action_rows=2*sum(map(len,needed))))
                event('CASE_COMPLETED',ordinal=ordinal)
        assert offset==76984
        full_before_old=[];full_after_old=[]
        for index,row in enumerate(rows):
            legal=sum((1<<a) for a,on in enumerate(row['legal_mask']) if on)
            full=(known[index]|expanded[index]) & legal
            allowed=full & sum((1<<a) for a in row['required_allowed'])
            assert allowed & (1<<row['target'])
            full_before_old.append(full);full_after_old.append(allowed)
        group_masks=[];histogram={str(i):0 for i in range(1,7)};expanded_groups=[]
        for gid,group in enumerate(records['groups']):
            counts['all_groups_started']+=1;mask=63
            for row in group['rows']:mask &= full_after_old[row]
            assert mask and binary[gid] & ~mask == 0
            assert mask & (1<<group['target'])
            if mask!=binary[gid]:expanded_groups.append(dict(group=gid,binary_mask=binary[gid],full_mask=mask,rows=group['rows']))
            group_masks.append(mask);histogram[str(mask.bit_count())]+=1;counts['all_groups_completed']+=1
        expected={'cases_started':177,'cases_completed':177,'law_graphs_parsed':354,'all_action_edges_validated':166956,
            'new_law_action_rows_started':422406,'new_law_action_rows_completed':422406,
            'new_terminal_lookup_rows':341296,'new_continuation_rows':81110,'new_continuation_edge_products':113914,
            'original_saved_value_fraction_parses':153968,'original_action_word_checks':76984,
            'all_groups_started':48139,'all_groups_completed':48139}
        assert all(counts[k]==v for k,v in expected.items())
        write('FULL_ROW_SAFE_MASK_BEFORE_OLD.u8',bytes(full_before_old))
        write('FULL_ROW_ALLOWED_MASK_AFTER_OLD.u8',bytes(full_after_old))
        write('FULL_GROUP_ALLOWED_MASK.u8',bytes(group_masks))
        save('EXPANDED_GROUPS.private.json.gz',expanded_groups)
        save('CASE_COVERAGE.json',case_summaries)
        for pin in protocol['shared_inputs'].values():durable.checked(pin)
        for name,pin in protocol['source_pins'].items():durable.checked(dict(pin,path=str(Path(__file__).parent/name)))
        counts['full_safe_extension_completed']=1
        result.update(status='COMPLETE_FULL_SIX_ACTION_SAFE_SET_EXTENSION',scientific_completed=True,
            new_advantage_sign_counts=sign_counts,complete_groups=48139,complete_states=76984,
            group_allowed_cardinality_histogram=histogram,groups_with_added_legal_safe_actions=len(expanded_groups),
            rows_with_added_legal_safe_actions=sum((known[i]|expanded[i])!=known[i] for i in range(76984)),
            total_added_safe_state_action_occurrences=sum(x.bit_count() for x in expanded),
            original_required_allowed_retained=True,old46686_numeric_gates_remain_separate_unchanged=True,
            all_binary_allowed_sets_are_subsets=True,new_policy_or_parameter_feasibility_claimed=False,
            all_input_and_source_bytes_postverified=True,
            exact_evaluator_semantics='terminal reward or sum normalized original p*(saved V_R3(child)-fee); subtract same-law saved V_R3(state); no extra discount',
            normalized_rational_operations=ops.snapshot())
        event('FULL_SAFE_EXTENSION_COMPLETED');exit_code=0
    except BaseException as exc:
        result.update(status='FAILED_PRESERVED',error=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc()))
        event('FULL_SAFE_EXTENSION_FAILURE',error=result['error'])
    finally:
        result.update(exit_code=exit_code,cpu_seconds=time.process_time()-started_cpu,
                      wall_seconds=time.monotonic()-started_wall,artifacts=files)
        durable.save(output/'RESULT_PUBLIC.json',result)
        print(json.dumps(result,sort_keys=True),flush=True)
    return exit_code


if __name__=='__main__':raise SystemExit(main(Path(sys.argv[1]),Path(sys.argv[2])))
