"""Saved-word/Fraction inspection, never head/codec/score/DP/LP/native replay."""
from collections import Counter
from fractions import Fraction as F
import hashlib,io,json,struct,zipfile
import numpy as np
from actor72_io import read,save,record,identity
from actor72_support import digest
from mta_contract import SCIENCE_OUTPUT,LIMITS,PATHS,MODELS,ENDPOINTS,NAMES
from mta_words import same,human,words,equal_json,seal,arrays,owner_identity,inert_digest

def only(rows):
    if len(rows)!=1:raise ValueError('Exactly one saved return')
    return rows[0]

def descriptor(a):
    return {'dtype':a.dtype.str,'shape':list(a.shape),'words':a.size,'raw_bytes':a.nbytes,
            'raw_sha256':hashlib.sha256(a.tobytes()).hexdigest()}

def memory_visible(mem):
    # Original Memory.visible_count is a property, not a retained field.
    # Derive its exact integer formula from the five preserved fields only.
    wanted={'__retained_class__','mode','raw','values','missing','sha256'}
    if (type(mem) is not dict or set(mem)!=wanted or mem['__retained_class__']!='memory_codec.Memory'
            or type(mem['values']) is not tuple or type(mem['missing']) is not tuple
            or type(mem['raw']) is not bytes or type(mem['mode']) is not int
            or not 0<=mem['mode']<4 or hashlib.sha256(mem['raw']).hexdigest()!=mem['sha256']
            or len(set(mem['missing']))!=len(mem['missing'])
            or any(type(j) is not int or not 0<=j<len(mem['values']) for j in mem['missing'])):
        raise ValueError('Exact original five Memory fields; no synthesized property field')
    return len(mem['values'])-len(mem['missing'])

def fixed_identity(o):
    pref='ndu.text-only.fixed.v1:'+':'.join((o['input_weights']['identity'],o['initial_weights']['identity'],o['initial_weights']['mode'],o['readout_weights']['identity']))
    seq=[(k,o[k]) for k in ('body','adapter','driver_raw','actor_w','actor_b','actor_mass')]
    for m in (1,2,3):seq.extend((('w'+str(m),o['head_owner']['weights'][m]),('b'+str(m),o['head_owner']['biases'][m])))
    return seal(pref,seq)

def audit_owners(admitted,ret,out,check,gate,profiles):
    sel=ret['selected'];ref=only(sel['reference_admission'])['value']
    dynamic,static=ref['dynamic_tree'],ref['static_tree']
    # core.visit inserts nodes in DFS preorder; PATHS is the different
    # breadth/depth-sorted head evaluation order. Keep both original orders.
    dfs=[]
    def visit_path(p):
        dfs.append(p)
        if len(p)<2:
            for a in (1,2):
                for s in (-1,1):visit_path(p+((a,s),))
    visit_path(())
    flags={
        'original_G_status':ref['original_G_status']=='FAILED',
        'rows_exact_tuple':type(ref['already_exposed_training_rows']) is tuple and ref['already_exposed_training_rows']==(8,9),
        'zero_new_bank_reads':type(ref['new_bank_target_reads']) is int and ref['new_bank_target_reads']==0,
        'dynamic_flag_exact_bool':type(dynamic['static']) is bool and dynamic['static'] is False,
        'static_flag_exact_bool':type(static['static']) is bool and static['static'] is True,
        'dynamic_node_map_exact_dict':type(dynamic['nodes']) is dict,
        'static_node_map_exact_dict':type(static['nodes']) is dict,
        'complete21_path_set':len(dynamic['nodes'])==21 and set(dynamic['nodes'])==set(PATHS),
        'original_DFS_node_order':tuple(dynamic['nodes'])==tuple(dfs),
        'one_static_root_in_order':tuple(static['nodes'])==((),),
    }
    save(out/'REFERENCE_DOMAIN_ORIGINAL_TYPES.json',{
        'derived_inert_inspection':True,'new_scientific_calls':0,
        'capture':{k:only(sel['reference_admission'])[k] for k in ('id','name','frame')},
        'reference_type':type(ref).__name__,
        'rows_type':type(ref['already_exposed_training_rows']).__name__,
        'rows_typed':words(ref['already_exposed_training_rows']),
        'original_G_status':ref['original_G_status'],
        'new_bank_reads_type':type(ref['new_bank_target_reads']).__name__,
        'new_bank_reads':ref['new_bank_target_reads'],
        'dynamic_retained_class':dynamic['__retained_class__'],
        'static_retained_class':static['__retained_class__'],
        'dynamic_flag_type':type(dynamic['static']).__name__,'dynamic_flag':dynamic['static'],
        'static_flag_type':type(static['static']).__name__,'static_flag':static['static'],
        'dynamic_nodes_type':type(dynamic['nodes']).__name__,
        'static_nodes_type':type(static['nodes']).__name__,
        'original_dynamic_key_order':words(tuple(dynamic['nodes'])),
        'original_static_key_order':words(tuple(static['nodes'])),
        'original_path_types':[{'path':words(k),'type':type(k).__name__,'item_types':[type(x).__name__ for x in k]} for k in dynamic['nodes']],
        'expected_source_DFS_order':words(tuple(dfs)),'head_evaluation_PATHS':words(PATHS),
        'old_V2_components':{**flags,'incorrect_BFS_required':tuple(dynamic['nodes'])==PATHS},
        'root_features':{k:descriptor(t['nodes'][()]['head_tape']['features']) for k,t in (('dynamic',dynamic),('static',static))},
        'original_core_source':admitted['source_files']['legacy/vendor/natural400_adaptive_actor_core.py'],
        'original_reference_source':admitted['source_files']['research/mth_reference.py']})
    for name,condition in flags.items():check('original reference domain:'+name,condition)
    save(out/'MEMORY_PROPERTY_REVIEW.json',{'formula':'len(values)-len(missing)',
        'source':admitted['source_files']['legacy/vendor/memory_codec.py'],
        'no_field_synthesized':True,'rows':[{'row':i,'mode':m,'retained_class':v['__retained_class__'],
            'field_names':list(v),'values_type':type(v['values']).__name__,
            'missing_type':type(v['missing']).__name__,'values_length':len(v['values']),
            'missing_length':len(v['missing']),'derived_visible_count':memory_visible(v)}
            for i,p in enumerate(dynamic['packets']) for m,v in enumerate(p['memories'])]})
    old=dynamic['owner'];old_arrays=owner_identity(old,profiles,check,'baseline')
    check('same physical original owner/input/law',same(old,static['owner']) and same(dynamic['kernel'],static['kernel']) and same(dynamic['input_tape'],static['input_tape']) and same(dynamic['packets'],static['packets']) and same(dynamic['qualification_initial_fee'],static['qualification_initial_fee']) and same(dynamic['nodes'][()]['head_tape']['features'],static['nodes'][()]['head_tape']['features']))
    summaries={};owners={};npzpins=admitted['rows']['OWNER_ARCHIVE_IDENTITIES.json'];final=ret['final']
    for idx,label in enumerate(MODELS):
        gate();built=sel['build_text_owner'][idx];value=built['value'];owner=value['owner'];a=owner_identity(owner,profiles,check,label)
        check(label+':builder old owner and no opaque input',same(built['request']['args'][0],old) and not built['request']['kwargs'])
        patch=built['request']['args'][1];indices=tuple(x['flat_text_output_index'] for x in patch['rows'])
        check(label+':declared ASCII rows',indices==value['edited_output_rows'] and len(set(indices))==len(indices) and all(0<=j<64*257 and 33<=j%257<=126 for j in indices) and patch['changed_slots_upper_bound']==17*len(indices))
        for row in patch['rows']:
            j=row['flat_text_output_index']
            check(label+':actual edited row:'+str(j),same(a['head_w0'][j],np.asarray(row['weights'],dtype='<f8')) and same(float(a['head_b0'][j]),row['bias']))
        outside=np.ones(64*257,dtype=bool);outside[list(indices)]=False
        check(label+':all unedited text words',same(a['head_w0'][outside],old_arrays['head_w0'][outside]) and same(a['head_b0'][outside],old_arrays['head_b0'][outside]))
        changes={};count=0
        for k in NAMES:
            if k not in ('head_w0','head_b0'):check(label+':unchanged full block:'+k,same(a[k],old_arrays[k]))
            oldwords=old_arrays[k].view('<u8').reshape(-1);newwords=a[k].view('<u8').reshape(-1)
            changed=np.flatnonzero(oldwords!=newwords);count+=len(changed)
            if len(changed):changes[k]=[[int(j),struct.pack('<Q',int(oldwords[j])).hex(),struct.pack('<Q',int(newwords[j])).hex()] for j in changed]
        check(label+':exact 9714 changed stored words',count==value['changed_F64_words']==final['changed_words'][label]==9714 and value['parameters_total']==829287 and value['deployed'] is False and fixed_identity(owner)==value['fixed_nontext_identity']==fixed_identity(old) and final['owner_identities'][label]==owner['identity'])
        check(label+':original head parameter box',all(bool(np.all(np.abs(a['head_'+q+str(m)])<=4)) for m in range(4) for q in ('w','b')))
        pin=npzpins[label];p=SCIENCE_OUTPUT/'science'/pin['file'];raw=read(p,16<<20,{k:pin[k] for k in ('bytes','sha256')})
        check(label+':owner archive identity',pin['words']==829287 and tuple(pin['block_names'])==NAMES and pin['owner_identity']==owner['identity'] and pin['initial_mode']==owner['initial_weights']['mode'] and pin['all_words_read_back'] is True and pin['automatic_adoption'] is False)
        npys={}
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check(label+':exact23 NPZ members',len(z.infolist())==23 and set(z.namelist())=={k+'.npy' for k in NAMES} and z.testzip() is None)
            for k in NAMES:
                b=z.read(k+'.npy');x=np.load(io.BytesIO(b),allow_pickle=False,max_header_size=65536)
                check(label+':all archived NPY words:'+k,same(x,a[k]));npys[k]={'npy':identity(b),**descriptor(x)}
        proposal=next(v for n,v in ret['snapshots'].items() if n.endswith('_proposal_'+label))
        check(label+':complete proposal owner preserved',same(proposal['owner'],owner) and same(proposal['construction'],value))
        solver=sel['lp_solve'][idx]['value'];cert=sel['separator_certificate'][idx];features,contexts,v=cert['request']['args'];actual=cert['value']
        check(label+':bounded LP full return and feature count',same(proposal['solver_return'],solver) and same(proposal['certificate'],actual) and len(features)==(44 if idx==0 else 2) and len(contexts)==len(features) and contexts==tuple(i%2 for i in range(len(features))) and solver['all_mapping_fields']['status']==0 and solver['all_mapping_fields']['success'] is True and solver['all_mapping_fields']['x'].shape==(18,) and solver['method']=='highs-ds' and same(np.asarray(v,dtype='<f8'),solver['all_mapping_fields']['x'][:17]))
        wanted=tuple(tuple(float(x) for x in t['nodes'][p]['head_tape']['features'][i]) for t in ((dynamic,static) if idx==0 else (static,)) for p in (PATHS if not t['static'] else ((),)) for i in (0,1))
        check(label+':actual admitted features',same(features,wanted) and all(abs(x)<=4 for x in v))
        margins=tuple((1 if c==0 else -1)*sum((F.from_float(x)*F.from_float(w) for x,w in zip((*feat,1.0),v)),F()) for feat,c in zip(features,contexts))
        check(label+':exact stored-word separator margins',same(margins,actual['stored_word_real_margins']) and min(margins)==actual['minimum_margin']>0 and actual['strictly_separates_stored_features'] is True and actual['actual_BLAS_or_F32_margin_certified'] is False and proposal['proposal_supported'] is True)
        save(out/('OWNER_'+label+'_CHANGED_WORDS.json'),{'scope':'derived exact raw F64 words from two original complete owners','owner_identity':owner['identity'],'baseline_identity':old['identity'],'changed_words':count,'changes':changes})
        save(out/('LP_'+label+'_COMPLETE.words.json'),{'derived_exact_word_projection':True,'request_and_return':words(sel['lp_solve'][idx]),'certificate':words(cert),'independent_margins':human(margins)})
        summaries[label]={'owner_identity':owner['identity'],'baseline_identity':old['identity'],'fixed_nontext_identity':fixed_identity(owner),'changed_words':count,'parameter_words':829287,'original_npz':{'path':str(p),**pin},'blocks':npys,'minimum_exact_margin':human(min(margins)),'edited_rows':len(indices)};owners[label]=owner
    save(out/'COMPLETE_OWNER_WORD_REVIEW.json',{'baseline_owner_identity':old['identity'],'baseline_blocks':{k:descriptor(v) for k,v in old_arrays.items()},'candidates':summaries,'no_initializer_or_owner_factory_called':True})
    return ref,owners,summaries

def audit_payloads(admitted,ret,ref,owners,out,check,gate):
    sel=ret['selected'];final=ret['final'];originals=[];payload_rows=[];tapes=[];endpoints={};actual_head=[]
    check('three complete actual endpoint returns',len(ret['head_returns'])==3 and len(ret['head_inputs'])==23)
    for idx,name in enumerate(ENDPOINTS):
        tree=ref['dynamic_tree' if name=='shared_dynamic' else 'static_tree'];owner=owners['independent_strong_static' if name=='strong_static' else 'shared_all_paths'];paths=PATHS if not tree['static'] else ((),)
        ep=ret['head_returns'][idx];sealed=next(v for n,v in ret['snapshots'].items() if n.endswith('_seal_endpoint_'+name));endpoints[name]=sealed
        check(name+':complete endpoint identity',ep['control_tree']==sealed['original_control_tree']==tree['identity'] and ep['owner']==sealed['candidate_owner']==owner['identity'] and ep['generation_identity']==digest(sealed) and sealed['original_owner']==tree['owner']['identity'] and sealed['fixed_nontext_identity']==fixed_identity(owner) and sealed['static']==tree['static'] and tuple(ep['tapes'])==tuple(ep['emitted'])==paths and same(ep['tapes'],sealed['tapes']) and same(ep['emitted'],sealed['emitted']) and sealed['new_QVI_encoder_kernel_actor_calls']==sealed['new_target_accesses']==0)
        for p in paths:
            gate();t=ep['tapes'][p];old=tree['nodes'][p]['head_tape']
            check(name+':unchanged full16 features:'+str(p),same(t['features'],old['features']) and t['owner_identity']==owner['head_owner']['identity'])
            item=(('features',t['features']),)+tuple(('raw'+str(m),t['raws'][m]) for m in range(4))+tuple(('output'+str(m),t['outputs'][m]) for m in range(4))
            check(name+':actual full head tape seal:'+str(p),seal('natural400.head.tape.v1.'+t['owner_identity'],item)==t['identity'])
            check(name+':nontext head words fixed:'+str(p),all(same(t[k][m],old[k][m]) for k in ('raws','outputs') for m in (1,2,3)))
            actual_head.append((t['identity'],t['owner_identity'],inert_digest(t['features'])))
            tapes.append({'endpoint':name,'path':human(p),'identity':t['identity'],'owner_identity':t['owner_identity'],'arrays':{k:descriptor(a) for k,a in item}})
            for i,output in enumerate(ep['emitted'][p]):
                oldout=ref[('static' if tree['static'] else 'dynamic')+'_emissions'][p][i];packet=tree['packets'][i]
                check(name+':four actual payloads:'+str((p,i)),len(output['payloads'])==len(output['decoded'])==len(output['visible'])==4 and all(type(x) is bytes for x in output['payloads']) and output['target_accesses']==0 and output['complete_heads_consumed']==4 and output['observation_identity']==packet['identity'] and output['payloads'][1:]==oldout['payloads'][1:] and output['decoded'][1:]==oldout['decoded'][1:])
                proposed=final['proposals']['independent_strong_static' if name=='strong_static' else 'shared_all_paths']['texts'][i]
                check(name+':actual selected text realized:'+str((p,i)),output['payloads'][0]==proposed and output['decoded'][0]==(True,tuple(proposed),'ok'))
                for m,raw in enumerate(output['payloads']):
                    pin=identity(raw);dec=output['decoded'][m];visible=output['visible'][m];mem=packet['memories'][m]
                    check(name+':saved codec original:'+str((p,i,m)),dec[0] is True and dec[2]=='ok' and visible['mode']==m and visible['output_bytes']==len(raw) and visible['sha256']==pin['sha256'] and visible['visible_sample_count']==memory_visible(mem) and visible['missing_sample_count']==len(mem['missing']))
                    seen=ret['decoded_payloads'].get(pin['sha256'],[])
                    check(name+':actual decode return bytes binding:'+str((p,i,m)),bool(seen) and all(x['mode']==m and x['returned_inert_digest']==digest(dec) for x in seen))
                    originals.append((m,pin['sha256'],digest(dec[1])))
                    payload_rows.append({'endpoint':name,'path':human(p),'row':i,'modality':m,**pin,'raw_hex':raw.hex(),'saved_decode_digest':digest(dec),'new_decode_called':False})
    expected_heads=Counter((v['return']['identity'],v['return']['owner_identity'],inert_digest(v['return']['features'])) for v in ret['head_inputs'])
    check('all23 full actual head returns consumed',Counter(actual_head)==expected_heads)
    check('complete184 actual serialized payloads',len(payload_rows)==len(ret['serialized'])==184 and Counter(originals)==Counter((v['request']['mode'],hashlib.sha256(v['bytes']).hexdigest(),v['request']['values_digest']) for v in ret['serialized']))
    check('all368 preserved codec calls',sum(len(v) for v in ret['decoded_payloads'].values())==368 and Counter((m,h) for m,h,_ in originals)==Counter((v['request']['mode'],hashlib.sha256(v['bytes']).hexdigest()) for v in ret['serialized']))
    check('all46 original compose return graphs',Counter(inert_digest(o) for e in endpoints.values() for rows in e['emitted'].values() for o in rows)==Counter(inert_digest(x['value']) for x in sel['compose']))
    for i in (0,1):check('same shared owner root/static actual bytes:'+str(i),endpoints['shared_dynamic']['emitted'][()][i]['payloads']==endpoints['shared_static']['emitted'][()][i]['payloads'])
    sealrow=only(sel['generation_seal']);s=sealrow['value'];release=only(sel['scoring_target_release'])
    check('46/184 full seal precedes scoring-target release',s['bundles']==46 and s['payloads']==184 and s['complete_payload_readback'] is True and same(s,final['generation_seal']) and sealrow['frame']<release['frame']<min(x['frame'] for x in sel['score_endpoint']) and s['new_target_source_reads']==0 and s['training_targets_previously_exposed'] is True)
    plist=[(name,p,i,o['payloads']) for name,e in endpoints.items() for p,rows in e['emitted'].items() for i,o in enumerate(rows)]
    check('actual complete payload seal hash',digest(plist)==s['payloads_digest'] and s['generation_identities']=={name:ret['head_returns'][i]['generation_identity'] for i,name in enumerate(ENDPOINTS)})
    for name,pin in zip(ENDPOINTS,s['capture_pins']):
        check('sealed complete typed capture:'+name,pin['manifest_sha256']==ret['pins'][pin['name']]['manifest_sha256'] and same(ret['snapshots'][pin['name']],endpoints[name]))
    checkpoint=s['checkpoint'];prefix=checkpoint['file'];h=hashlib.sha256();left=prefix['bytes']
    with open(SCIENCE_OUTPUT/'science/records/RETURNS.frames','rb') as f:
        while left:
            b=f.read(min(left,1<<20))
            if not b:raise ValueError('Saved prefix truncated')
            h.update(b);left-=len(b)
    check('exact original pre-target durable prefix',h.hexdigest()==prefix['sha256'] and checkpoint['status']=='ACKNOWLEDGED_COMPLETE' and checkpoint['frontier']['durable_frames']==checkpoint['frontier']['completed_frames']==966 and checkpoint['captures_recorded']==checkpoint['captures_durable']==966 and checkpoint['events_recorded']==checkpoint['events_durable']==0 and checkpoint['groups']==ret['close']['groups'][:len(checkpoint['groups'])] and checkpoint['frontier']['pending_complete_frames']==[] and checkpoint['frontier']['open_frame'] is None and checkpoint['storage_failed'] is False)
    check('one exposed train release, one post-generation score release',only(sel['training_text_release'])['frame']<min(x['frame'] for x in sel['text_alignment']) and len(release['value'])==2 and all(len(t)==4 for t in release['value']) and all(only(sel['training_text_release'])['value'][i]==bytes(release['value'][i][0][1]) for i in (0,1)))
    save(out/'ALL_184_PAYLOAD_ORIGINALS.json',{'scope':'exact preserved payload bytes; no codec invoked','payloads':payload_rows})
    save(out/'COMPLETE_HEAD_RETURN_IDENTITIES.json',{'actual_N2_head_returns':23,'arrays_hashed_after_full_typed_decode':tapes})
    save(out/'TARGET_RELEASE_REVIEW.json',{'initial_train_text_frame':only(sel['training_text_release'])['frame'],'generation_seal_frame':sealrow['frame'],'scoring_target_frame':release['frame'],'original_checkpoint':checkpoint,'bundles':46,'payloads':184,'new_target_file_reads':0,'preexisting_training_targets_only':True,'original_G_status':'FAILED'})
    return endpoints

def audit_scores(admitted,ret,ref,endpoints,out,check,gate):
    final=ret['final'];sel=ret['selected'];report=[];targets=only(sel['scoring_target_release'])['value'];target_ids=tuple(hashlib.sha256(repr(x).encode()).hexdigest() for x in targets)
    all_scores={**{k:ref[k+'_scores'] for k in ('dynamic','static')},**final['hard_scores']}
    for label,scored in all_scores.items():
        mode='static' if label in ('static','shared_static','strong_static') else 'dynamic';tree=ref[mode+'_tree'];paths=((),) if mode=='static' else PATHS
        emitted=ref[mode+'_emissions'] if label in ('dynamic','static') else endpoints[label]['emitted']
        check(label+':complete score domain',tuple(scored['exact_hard_scores'])==tuple(scored['gross_quality_f64'])==tuple(scored['singleton_target_external_moments'])==paths and scored['c0_backup_performed'] is False and scored['physical_path_probabilities_applied'] is False)
        for p in paths:
            for i,row in enumerate(scored['exact_hard_scores'][p]):
                gate();packet=tree['packets'][i];e=emitted[p][i];q=row['quality']['per_modality'];joint=sum(q,F())/8+min(q)/2;fee=row['fees'];units=15 if mode=='static' else 16+18*len(p);samples=sum(memory_visible(m) for m in packet['memories']);observed=sum(len(m['raw']) for m in packet['memories']);cost=F(units,2000)+F(1,1024)+F(samples,1<<24)
                h=hashlib.sha256(('natural400.emission.v1:'+packet['identity']).encode())
                for raw in e['payloads']:h.update(len(raw).to_bytes(8,'big'));h.update(raw)
                check(label+':exact joint/fee/net:'+str((p,i)),type(q) is tuple and len(q)==4 and all(type(x) is F and 0<=x<=1 for x in q) and row['quality']['joint']==row['gross_quality']==joint and row['external_net_reward']==joint-cost and fee['external_total_fee']==cost and fee['operation_fee']==F(units,2000) and fee['setup_fee']==F(1,1024) and fee['copy_fee']==F(samples,1<<24) and fee['abstract_path_units']==units and fee['visible_sample_count']==samples and fee['observed_payload_bytes']==observed and fee['mode']==mode and fee['depth']==len(p) and row['target_identity']==target_ids[i] and row['observation_identity']==packet['identity'] and row['emission_identity']==h.hexdigest() and row['hard_codec_gradient_claimed'] is False and row['proposal_identity'] is None and same(float(joint),float(scored['gross_quality_f64'][p][i])))
                m=scored['singleton_target_external_moments'][p][i]
                check(label+':saved singleton target-law return:'+str((p,i)),m['gross_quality_mean_exact']==joint and m['probabilities_exact']==(F(1),) and m['eta_exact']==F(4) and m['moment_is_outward_interval'] is False and same(m['exponential_terms_f64'],(m['external_moment_f64'],)) and same(m['weighted_terms_f64'],(m['external_moment_f64'],)) and m['external_moment_f64']>0)
                if label in ENDPOINTS:
                    old=ref[mode+'_scores']['exact_hard_scores'][p][i]
                    check(label+':preserved nontext score and improved text:'+str((p,i)),q[1:]==old['quality']['per_modality'][1:] and q[0]==1 and joint>=old['gross_quality'] and row['fees']==old['fees'] and row['target_identity']==old['target_identity'])
                report.append({'endpoint':label,'path':human(p),'row':i,'exact_modal':human(q),'exact_gross':human(joint),'exact_total_fee':human(cost),'exact_net':human(joint-cost),'target_identity':target_ids[i],'emission_identity':row['emission_identity'],'saved_moment_word':float(m['external_moment_f64']).hex()})
    for k,row in zip(ENDPOINTS,sel['score_endpoint']):check(k+':actual complete scored return',same(row['value'],final['hard_scores'][k]))
    scored_new=[v for k in ENDPOINTS for rows in final['hard_scores'][k]['exact_hard_scores'].values() for v in rows]
    moments_new=[v for k in ENDPOINTS for rows in final['hard_scores'][k]['singleton_target_external_moments'].values() for v in rows]
    check('all46 score and moment returns preserved',Counter(inert_digest(v) for v in scored_new)==Counter(inert_digest(x['value']) for x in sel['score_leaf']) and Counter(inert_digest(v) for v in moments_new)==Counter(inert_digest(x['value']) for x in sel['conditional_actual']))
    dominance=[]
    for i in (0,1):
        static=final['hard_scores']['shared_static']['exact_hard_scores'][()][i]
        for p,rows in final['hard_scores']['shared_dynamic']['exact_hard_scores'].items():
            r=rows[i];gap=r['external_net_reward']-static['external_net_reward']
            check('same-owner static exact path dominance:'+str((p,i)),r['gross_quality']<=static['gross_quality'] and r['fees']['external_total_fee']-static['fees']['external_total_fee']==F(1+18*len(p),2000) and gap<=-F(1+18*len(p),2000))
            dominance.append({'row':i,'path':human(p),'exact_net_gap':human(gap),'max_bound':human(-F(1+18*len(p),2000))})
    save(out/'EXACT_SAVED_PAYOFF_REVIEW.json',{'rows':report,'new_hard_rows':46,'baseline_rows':44,'new_score_calls':0,'new_codec_calls':0,'same_owner_static_dominance':dominance,'normalized_real_law_conditional_gap_upper':human(-F(1,2000)),'global_IEEE_or_population_bound':False})
    return report,dominance

def audit_objectives(admitted,ret,ref,out,check,gate):
    sel=ret['selected'];final=ret['final'];objs=final['actual_objectives'];names=('base_dynamic','base_static')+ENDPOINTS;fresh=sel['fresh_c0_forward'];used=[];summary={}
    scalarwords=Counter(inert_digest(v['step']) for v in ret['scalar_returns'])
    for name,row in zip(names,sel['actual_objective']):
        gate();o=objs[name];tree=ref['static_tree' if o['static'] else 'dynamic_tree'];paths=((),) if o['static'] else PATHS
        check(name+':complete actually returned objective',same(o,row['value']) and any(same(o,v) for n,v in ret['snapshots'].items() if n.endswith('_complete_hard_objective')) and o['old_factors_reused']==0 and o['new_native_forward_scalars']==(0 if o['static'] else 20) and o['hard_decoder_derivative'] is False and o['Gaussian_or_continuous_leaf_fixture'] is False and o['outward_interval_or_real_gain_certificate'] is False and tuple(o['values'])==tuple(reversed(paths)))
        check(name+':exact fixed physical source and extra root fee',o['original_control_tree']==tree['identity'] and same(o['extra_root_fee'],tree['qualification_initial_fee']) and same(o['row_fixed_fee'],o['base_setup_copy_fee']+o['extra_root_fee']) and same(o['context_values'],o['values'][()]-o['row_fixed_fee']))
        for i,packet in enumerate(tree['packets']):
            base=F(6 if o['static'] else 7,2000)+F(1,1024)+F(sum(memory_visible(m) for m in packet['memories']),1<<24)
            check(name+':once-only nominal root fee:'+str(i),same(float(o['base_setup_copy_fee'][i]),float(base)))
        check(name+':emit/refine F64 words',same(o['emit_fee_f64'],9*.0005) and same(o['refine_fee_f64'],18*.0005))
        for p in paths:
            check(name+':saved hard Emit boundary:'+str(p),same(o['action_values'][p][:,0],o['gross_f64'][p]-o['emit_fee_f64']))
        for (p,a),step in o['fresh_native_steps'].items():
            matching=[x for x in fresh if x['request']['args'][0]['objective_binding']==o['objective_binding'] and x['request']['args'][0]['conditioning']['path']==p and x['request']['args'][0]['conditioning']['action']==a]
            x=only(matching);req=x['request']['args'][0];used.append(x['id'])
            check(name+':fresh request binding:'+str((p,a)),same(x['value'],step) and req['old_handle_reused'] is False and req['original_control_tree']==tree['identity'] and req['conditioning']['owner_identity']==o['owner_identity'] and req['conditioning']['tree_identity']==o['objective_binding'] and req['conditioning']['input_identity']==tree['input_tape']['identity'] and req['conditioning']['node_identity']==tree['nodes'][p]['identity'] and req['conditioning']['kernel_source_id']==tree['kernel']['source_id'])
            child=np.stack((o['values'][p+((a,-1),)],o['values'][p+((a,1),)]),axis=1)
            check(name+':complete saved child/prob/state input:'+str((p,a)),same(req['state'],tree['nodes'][p]['state']) and same(req['children'],child) and same(req['probabilities'],tree['nodes'][p]['signals'][a]['probability_plus']) and same(req['current_fees'],(o['refine_fee_f64'],)*2) and same(np.asarray(step['values'],dtype='<f8'),o['action_values'][p][:,a]))
            for i,s in enumerate(step['scalar_steps']):
                check(name+':complete fresh scalar callback:'+str((p,a,i)),scalarwords[inert_digest(s)]==1 and same(step['values'][i],s['value']-step['current_fees'][i]))
                q,pplus=F.from_float(s['complement']),F.from_float(s['probability_plus']);dx=F.from_float(s['increments'][1])-F.from_float(s['increments'][0]);left=min(q,pplus)/(q+pplus)*dx*dx;right=2*F.from_float(s['coefficients'][2])*F(27,20);g=o['whole_box_diagnostics'][p,a][i]
                check(name+':exact saved monotonic condition:'+str((p,a,i)),q>0 and pplus>0 and dx!=0 and left>right and g['left']==left and g['right']==right and g['strictly_positive_margin']==left-right and g['whole_box_child_monotonic_sufficient'] is True and all(F.from_float(float(c))>=0 for c in s['coefficients']))
        public=admitted['result']['actual_objectives'][name]
        check(name+':all public objective words',all(equal_json(human(o[k]),v) for k,v in public.items()))
        summary[name]={'owner_identity':o['owner_identity'],'recursive_ndu_word':o['recursive_ndu'].hex(),'external_ce_word':o['external_ce'].hex(),'recursive_ndu':o['recursive_ndu'],'external_ce':o['external_ce'],'new_native_forward_scalars':o['new_native_forward_scalars']}
    check('all20 fresh batches consumed exactly once',len(used)==len(set(used))==20 and set(used)=={x['id'] for x in fresh})
    for k,old in objs['base_dynamic']['fresh_native_steps'].items():
        new=objs['shared_dynamic']['fresh_native_steps'][k]
        check('same prescribed risk-state features:'+str(k),same(old['full_state_words'],new['full_state_words']) and same(old['features'],new['features']) and same(tuple(s['coefficients'] for s in old['scalar_steps']),tuple(s['coefficients'] for s in new['scalar_steps'])))
    comp=final['comparison'];check('original full comparison and no adoption',same(comp,only(sel['acceptance_summary'])['value']) and equal_json(human(comp),admitted['result']['comparison']) and comp['automatic_adoption'] is False and comp['useful_continuation_machine_evidence'] is False and comp['conditional_same_owner_static_dominance']['saved_premises_verified'] is True and same(comp['same_owner_dynamic_minus_static'],objs['shared_dynamic']['recursive_ndu']-objs['shared_static']['recursive_ndu']))
    check('static hard improvement and dynamic limitation',objs['base_static']['recursive_ndu']==objs['base_static']['external_ce'] and objs['shared_static']['recursive_ndu']==objs['shared_static']['external_ce']>objs['base_static']['external_ce'] and objs['shared_dynamic']['recursive_ndu']<objs['shared_static']['recursive_ndu'] and comp['selected_research_report']['name']=='shared_static')
    save(out/'COMPLETE_SAVED_OBJECTIVES.words.json',{'derived_exact_word_projection':True,'actual_objectives':words(objs),'comparison':words(comp),'no_C0_exp_log_rerun':True})
    save(out/'OBJECTIVE_REVIEW.json',{'objectives':summary,'same_owner_dynamic_minus_static':comp['same_owner_dynamic_minus_static'],'scope':'stored machine values; no new transcendental evaluation or whole-graph outward proof','original_G_status':'FAILED','training_rows_only':[8,9],'new_science_calls':0})
    return summary

def audit_content(admitted,ret,out,check,gate,profiles):
    ref,owners,owner_report=audit_owners(admitted,ret,out,check,gate,profiles)
    endpoints=audit_payloads(admitted,ret,ref,owners,out,check,gate)
    scores,dominance=audit_scores(admitted,ret,ref,endpoints,out,check,gate)
    objectives=audit_objectives(admitted,ret,ref,out,check,gate)
    final=ret['final'];result=admitted['result']
    check('complete public seal/hard-score/fee projection',equal_json(human(final['generation_seal']),result['complete_generation_seal']) and equal_json(human(final['fee_contract']),result['fee_contract']) and all(equal_json(human(final['hard_scores'][k]['exact_hard_scores']),result['hard_scores'][k]) for k in ENDPOINTS))
    # Public JSON has the producer's explicit tuple-to-list/sorted-key
    # projection; it never asserted preservation of those original types.
    save(out/'COUNT_REPORT_TYPED_TO_JSON_REVIEW.json',{
        'actual_original_typed':words(final['actual_named_counts']),
        'planned_original_typed':words(final['planned_semantic_counts']),
        'actual_public_JSON':result['actual_named_counts'],
        'planned_public_JSON':result['planned_semantic_counts'],
        'conversion_source':admitted['source_files']['legacy/runner/actor72_io.py']})
    check('actual counts and planned counts kept distinct',equal_json(human(final['actual_named_counts']),result['actual_named_counts']) and equal_json(human(final['planned_semantic_counts']),result['planned_semantic_counts']))
    save(out/'COMPLETE_STUDY_RETURN.words.json',{'original_capture':admitted['rows']['CAPTURE_LOCATORS.json']['complete_result'],'derived_exact_word_projection':True,'complete_value':words(final)})
    return {'original_capture':admitted['rows']['CAPTURE_LOCATORS.json']['complete_result'],'captures':2353,'events':2,'frames':2355,'groups':ret['groups'],'actual_named_calls':1063,'native_callbacks':167,'native_linearize':40,'native_VJP':0,'new_hard_bundles':46,'new_hard_payloads':184,'complete_owner_archives':2,'changed_words_each':9714,'source_target_reads':0,'objectives':objectives,'same_owner_static_exact_paths':len(dominance),'owner_reports':owner_report}
