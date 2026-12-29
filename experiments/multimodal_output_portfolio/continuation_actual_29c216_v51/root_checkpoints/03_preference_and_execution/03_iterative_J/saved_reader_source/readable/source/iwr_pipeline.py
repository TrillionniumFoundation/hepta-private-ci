"""Independent complete iterative owner chain on immutable saved originals."""
from hashlib import sha256
from pathlib import PurePosixPath
import struct
from reader_io import require,same,pin,canonical,ScopeArchive
from retained import Retained
import iwr_contract as R
import iwr_origin,iwr_projection,iwr_proposal,iwr_generation,iwr_native,iwr_objective,iwr_counts


def words(values): return tuple(struct.pack('<d',x).hex() for x in values)


def file_ref(a,desc,name):
    require(type(desc) is dict and set(desc)=={'path','bytes','sha256'}
        and desc['path']==R.PRODUCER_ROOT+'/first_iterative_v1/run/'+name
        and a.hashes.get(name)=={k:desc[k] for k in ('bytes','sha256')}, 'Exact saved create-only side-file descriptor')
    return a.raw(name)


def close_ref(a,ref,name,ret):
    close='scopes/'+name+'/RETENTION_CLOSE.json'
    file_ref(a,ref['close_file'],close)
    prefix='origin/' if name=='origin' else 'scopes/'+name+'/'
    require(ref['index']=={'path':R.PRODUCER_ROOT+'/first_iterative_v1/run/'+prefix+'evidence/INDEX.json',**ret.index_pin}
        and ref['full_readback_passed'] is True and ref['captures']==len(ret.entries)
        and ref['disk_bytes']==ret.index['disk_bytes_before_index']+ret.index_pin['bytes']
        and ref['raw_unique_bytes']==ret.index['raw_unique_bytes'], 'Complete scope close before owner selection')


def ordinary_pairs(ret):
    pairs=0
    for label,seqs in ret.labels.items():
        if label=='Direct.export.request': continue
        suffix=':request' if label.endswith(':request') else '.request' if label.endswith('.request') else None
        if suffix is None: continue
        returns=ret.series(label[:-len(suffix)]+suffix.replace('request','return'))
        require(len(returns)==len(seqs),'Every successful ordinary call has its full saved return: '+label)
        for q,r in zip(seqs,returns):
            require(q<r,'Original request precedes its returned bytes'); pairs+=1
    require(not any('failed_prefix' in label or label.endswith(('.failure',':failure')) for label in ret.labels),
            'No hidden failed numerical/retention attempt in success-only reader')
    return pairs


def endpoint(a,name,owner,origin,binding,iteration,live,previous,check,progress,provider_sha):
    identity=sha256(canonical({'root_input':sha256(canonical({k:v for k,v in binding.items() if k!='root_review'})).hexdigest(),
                              'scope':name,'owner':pin(owner)})).hexdigest()
    ret=Retained(ScopeArchive(a,'scopes/'+name),identity,check,endpoint=True)
    close=a.json('scopes/'+name+'/RETENTION_CLOSE.json')
    full=ret.verify_all(close,lambda path,v:progress(name+'/'+path,v)); pairs=ordinary_pairs(ret)
    result=ret.one('iw.complete_endpoint_return')
    context,tickets,units=iwr_projection.verify(ret,origin,owner,iteration,'current' if live else 'trial',previous)
    require(same(result['context'],context),'Complete original endpoint belongs to this actual owner/iteration')
    baseline=origin['baseline']; point=origin['point']
    arm={'source':R.PRODUCER_SOURCE,'profile':'ndu.shared-W.iterative-J.two-proposals.v1'}
    rows,nodes,hard,gen=iwr_generation.verify(ret,binding,point,baseline,tickets,result,arm,live)
    scalars,native=iwr_native.verify(ret,binding,rows,nodes,live)
    scalar=iwr_objective.verify(ret,binding,point,baseline,rows,nodes,hard,scalars,result,arm,provider_sha,live)
    count=iwr_counts.verify(ret,result,live)
    summary={k:v for k,v in result.items() if k!='actual_columns'}
    seq=ret.series('iw.complete_endpoint_return',1)[0]; e=ret.entries[seq]
    summary['complete_return_receipt']={'durable':True,'sequence':seq,'sha256':e['sha256'],
        'run_identity':identity,'representation':ret.index['schema'],'phase_id':e['phase']}
    reverse=None; bar=None
    if live: bar,reverse=iwr_projection.reverse(ret,context,rows,units,result)
    report={'scope':name,'owner':pin(owner),'retention':full,'ordinary_request_return_pairs':pairs,
        'generation':gen,'native':native,'scalar_joins':scalar,'counts':count,'reverse':reverse}
    # Values below are inert saved bytes only; no live tape can be constructed.
    return ret,summary,tickets,bar,report


def verify(a,binding,receipt,source_raw,check,progress):
    result=a.json('RESULT.json'); process=a.json('PROCESS.json')
    require(receipt['schema']=='ndu.iterative-shared-W.receipt.v1' and receipt['passed'] is True
        and receipt['error'] is None and receipt['preservation_errors']==[]
        and receipt['automatic_retry'] is False and receipt['old_profiles_modified'] is False
        and receipt['external_adoption'] is False and receipt['archive']['passed'] is True
        and receipt['archive']['member_count']==len(a.infos), 'Actual completed producer; a failed prefix cannot pass')
    require(result['schema']=='ndu.shared-W.iterative-J.two-proposals.v1' and result['passed'] is True
        and result['source_manifest_sha256']==R.PRODUCER_SOURCE
        and binding['key']==R.PRODUCER_KEY and binding['source_manifest_sha256']==R.PRODUCER_SOURCE
        and binding['output_root']==R.PRODUCER_ROOT+'/first_iterative_v1'
        and result['input_identity']==sha256(canonical({k:v for k,v in binding.items() if k!='root_review'})).hexdigest(),
        'Exact new iterative source/binding/run identity')
    require(process['passed_before_archive'] is True and process['error'] is None
        and process['preservation_errors']==[] and process['work_expired'] is False
        and process['native_complete'] is True and process['new_foundation_calls']==0
        and process['external_adoption'] is False and 0<=process['work_wall_seconds']<=18000
        and process['absolute_closing_offset']<=19800 and 0<=receipt['elapsed_seconds']<=19800,
        'Successful work, complete close and bounded observed producer lifecycle')
    sources,source_report=iwr_origin.source_zip(source_raw,a.json('SOURCE_BEFORE.json'),a.json('SOURCE_AFTER.json'),check)
    origin=Retained(ScopeArchive(a,'origin'),result['input_identity'],check,endpoint=False)
    origin_full=origin.verify_all(a.json('scopes/origin/RETENTION_CLOSE.json'),lambda path,v:progress('origin/'+path,v))
    current_desc={'path':R.PRODUCER_ROOT+'/first_iterative_v1/run/owners/000.START_ACCEPTED_W.f32le',**R.START_W}
    current=file_ref(a,current_desc,'owners/000.START_ACCEPTED_W.f32le')
    original=iwr_origin.verify(origin,binding,sources,current)
    close_ref(a,result['origin_close'],'origin',origin)
    require(same(result['initial_values'],original['accepted_result']['after_values']) and result['initial_owner']==R.START_W
        and same(result['external_objective_contract'],original['external']), 'Initial actual accepted endpoint and unchanged utility contract')
    value=tuple(result['initial_values']); old_tickets=original['tickets']; previous_outputs=None
    attempts=result['attempts']; require(type(attempts) is list and 1<=len(attempts)<=2,'At most two actual new proposals')
    expected={'BINDING.original.json','REQUEST.json','SOURCE_BEFORE.json','DISK_BEFORE.json','SOURCE_AFTER.json',
        'PROCESS.json','RESULT.json','owners/000.START_ACCEPTED_W.f32le','scopes/origin/RETENTION_CLOSE.json'}
    expected.update(n for n in a.infos if n.startswith('origin/evidence/'))
    reports=[]; retentions=[origin_full]; scopes=['origin']; accepted=0; trials=0; stop='MAX_TWO_PROPOSALS_REACHED'
    provider_sha=pin(sources['dependencies/accepted_parent/dependencies/same_point/dependencies/hard_gc/source/gh_terminal.py'])['sha256']
    for i,attempt in enumerate(attempts):
        check(); name='%02d_current'%i
        require(attempt['iteration']==i and attempt['current_owner']==current_desc
            and same(a.json('decisions/%02d.json'%i),attempt), 'Ordered attempt and selected previous owner')
        expected.add('decisions/%02d.json'%i)
        ret,summary,tickets,bar,report=endpoint(a,name,current,original,binding,i,True,old_tickets,check,progress,provider_sha)
        require(same(summary,attempt['current_endpoint']) and tuple(summary['value_words'])==words(value)
            and summary['previous_new_trial_full_outputs_matched'] is (i==1)
            and (previous_outputs is None or same(summary['complete_output_bindings'],previous_outputs)),
            'Fresh current graph reproduces all last-accepted values and, after the first trial, all output bindings')
        current_record=a.json('scopes/'+name+'/RESULT.json')
        require(all(k in attempt and same(v,attempt[k]) for k,v in current_record.items()), 'Pre-close current record survives unchanged in final attempt')
        require(file_ref(a,attempt['J_gradient_F32'],'scopes/'+name+'/J_SHARED_W.f32le')==bar['gradient_F32']
            and file_ref(a,attempt['J_gradient_F64'],'scopes/'+name+'/J_SHARED_W.f64le')==bar['gradient_F64_exact_promotion']
            and ret.check_ack(attempt['J_gradient_receipt'],'iw.projection.complete_J_weight_bar')==ret.series('iw.projection.complete_J_weight_bar',1)[0],
            'Whole saved shared-W gradient files and same-point return ACK')
        proposed,proposal_report=iwr_proposal.verify(ret,current,bar,attempt)
        close_ref(a,attempt['current_close'],name,ret); report['proposal']=proposal_report; reports.append(report)
        retentions.append(report['retention']); scopes.append(name)
        expected.update(n for n in a.infos if n.startswith('scopes/'+name+'/evidence/'))
        expected.update('scopes/'+name+'/'+n for n in ('RESULT.json','RETENTION_CLOSE.json','J_SHARED_W.f32le','J_SHARED_W.f64le'))
        status=attempt['proposal']['status']
        if status!='CANDIDATE':
            require(attempt['trial_was_executed'] is False and attempt['selected_owner']==current_desc
                and attempt['outcome']==status and i==len(attempts)-1, 'Rejected word proposal stops; no invented trial')
            stop=status; break
        require(attempt['trial_was_executed'] is True,'Each candidate gets exactly one complete actual new endpoint')
        trial_name='%02d_trial'%i; owner_name='owners/%02d.PROPOSED_W.f32le'%(i+1)
        require(file_ref(a,attempt['trial_owner'],owner_name)==proposed,'Actual proposed W is the one supplied to the trial')
        trial_ret,trial,trial_tickets,unused,tr=endpoint(a,trial_name,proposed,original,binding,i,False,None,check,progress,provider_sha)
        require(same(trial,attempt['trial_endpoint']),'Complete real trial endpoint retained in final attempt')
        decision=iwr_proposal.decision(trial_ret,value,tuple(trial['values']),attempt['decision'])
        require(attempt['outcome']==decision['decision'],'Original acceptance result, no retrospective alternate rule')
        require(same(a.json('scopes/'+trial_name+'/RESULT.json'),{'endpoint':trial,'decision':attempt['decision'],
            'trial_owner':attempt['trial_owner'],'projection_tickets':trial_tickets}), 'Full trial result and projection words')
        close_ref(a,attempt['trial_close'],trial_name,trial_ret)
        if decision['accepted']:
            current=proposed; current_desc=attempt['trial_owner']; value=tuple(trial['values'])
            old_tickets=trial_tickets; previous_outputs=trial['complete_output_bindings']; accepted+=1
        else:
            stop=decision['decision']; require(i==len(attempts)-1,'First actual endpoint rejection terminates training')
        require(attempt['selected_owner']==current_desc,'Only an actually accepted endpoint replaces the selected owner')
        selection='owners/%02d.SELECTION.json'%(i+1)
        require(same(a.json(selection),{'iteration':i,'accepted':decision['accepted'],'selected_owner':current_desc,
            'decision':attempt['decision'],'current_close':attempt['current_close'],'trial_close':attempt['trial_close'],
            'actual_selected_value_words':words(value),'external_adoption':False}), 'Complete post-close owner selection original')
        expected.update((owner_name,selection)); expected.update('scopes/'+trial_name+'/'+n for n in ('RESULT.json','RETENTION_CLOSE.json'))
        expected.update(n for n in a.infos if n.startswith('scopes/'+trial_name+'/evidence/'))
        tr['decision']=decision; reports.append(tr); retentions.append(tr['retention']); scopes.append(trial_name); trials+=1
        ret.values.clear(); ret.cache.clear(); trial_ret.values.clear(); trial_ret.cache.clear()
    ncurrent=len(attempts); n=ncurrent+trials
    require(same(result['final_values'],value) and tuple(result['final_value_words'])==words(value)
        and result['final_selected_owner']==current_desc and result['accepted_updates']==accepted
        and result['proposal_count']==ncurrent and result['stop_reason']==stop
        and (stop!='MAX_TWO_PROPOSALS_REACHED' or ncurrent==2)
        and result['actual_counts']=={'linear':8*n,'pool':8*n,'shared_J_vjp':ncurrent,'N2':n,'proposals':ncurrent}
        and result['native_commands']==18*ncurrent+10*trials and result['native_contexts']==8*n,
        'Complete finite stopping matrix and monotone selected-owner chain')
    for key,want in {'new_foundation_calls':0,'four_H_floors_required':False,'fixed_external_eta':4.0,
        'state_dependent_fixed_psi_preserved':True,'risk_preference_calibration_success_claimed':False,
        'global_J_is_whole_two_context_recursive_objective_not_global_parameter_optimality':True,
        'conditional_hard_table_gradient_only':True,'true_hard_generator_gradient_claimed':False,
        'whole_real_utility_improvement_certified':False,'external_adoption':False,
        'old_frozen_checkpoints_or_packages_mutated':False,'normal_and_independent_saved_archive_admission_pending':True}.items():
        require(same(result[key],want),'Unchanged result interpretation: '+key)
    require(set(a.infos)==expected,'All and only actual archive members, including every metadata side file')
    storage=process['storage']; require(same(storage['scopes'],scopes)
        and storage['reserved_captures']==sum(r['logical_captures'] for r in retentions)<=R.MAX_CAPTURES
        and storage['reserved_files']==sum(r['evidence_files'] for r in retentions)<=200000
        and storage['reserved_raw_bytes']==sum(r['raw_unique_bytes'] for r in retentions)<=23<<30
        and storage['reserved_disk_bytes']==sum(a.hashes[k]['bytes'] for k in a.infos if '/evidence/' in k)<=24<<30
        and storage['reservations_include_failed_attempts'] is True,'Exact aggregate retention reservations in this successful run')
    require(same(process['native_sessions'],[{'commands':18 if s.endswith('current') else 10,'contexts':8,'closed':True,'failed':False}
        for s in scopes[1:]]),'All fresh worker sessions close exactly once without old handles')
    return {'passed':True,'producer_source':R.PRODUCER_SOURCE,'source':source_report,
        'scopes':reports,'origin_retention':origin_full,'environment':original['environment'],
        'all_saved_graphs_checked':True,
        'selected_owner':current_desc,'initial_values':result['initial_values'],'final_values':value,
        'proposal_count':ncurrent,'actual_trials':trials,'accepted_updates':accepted,'stop_reason':stop,
        'all_original_archive_members':len(a.infos),'all_original_archive_bytes':a.expanded_bytes,
        'producer_result':a.hashes['RESULT.json'],'new_model_native_codec_target_calls':0,
        'saved_integer_word_checks_only':True,'hard_or_model_gradient_recomputed':False,
        'whole_real_NDU_improvement_certified':False,'external_adoption':False}
