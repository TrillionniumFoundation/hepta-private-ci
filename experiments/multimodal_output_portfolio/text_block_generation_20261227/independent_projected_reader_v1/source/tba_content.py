"""Saved complete physical/endpoint/codec graph and target boundary checks."""
import hashlib,json
from collections import Counter
from fractions import Fraction as F
import numpy as np
from actor72_io import read,save,identity
from actor72_support import digest
from n4_return_pack import admit_group_checkpoint
from tba_contract import *
from tba_words import same,seal,inert_digest,human,words

def state_id(s):return seal('natural400.core.state.v1',((k,s[k]) for k in ('boundary','active','age','escape')))

def early_summary(final,pin,out,actual):
    # Exact saved words only. This explicitly precedes complete audit acceptance.
    summary={'schema':'ndu.T.saved-summary.before-full-audit.v3r2','original_job':actual['original_job'],'original_status':actual['original_status'],'full_independent_audit_passed':False,'source_capture':pin,
      'objectives':{m:{'recursive_ndu':v['recursive_ndu'],'recursive_ndu_word':v['recursive_ndu'].hex(),'external_ce':v['external_ce'],'external_ce_word':v['external_ce'].hex()} for m,v in final['actual_objectives'].items()},
      'finite_menu':final['finite_menu'],'proposals':{k:{'solver_status':p['complete_solver_return'].get('status'),'solver_message':p['complete_solver_return'].get('message'),'supported':p['proposal_check']['supported'],'minimum_exact_margin':p['proposal_check'].get('minimum_exact_margin'),'fallback_to_zero':p['fallback_to_zero']} for k,p in final['new_T_proposals'].items()},
      'actual_text_and_quality':[{'family':k[0],'row':k[1],'path':k[2],'payload_hex':v['actual_payloads'][0].hex(),'qualities':v['quality']['per_modality'],'joint':v['quality']['joint']} for k,v in final['hard_scores']['rows'].items()],
      'new_scientific_calls':0,'new_target_source_reads':0,'development_only':True}
    save(out/'SAVED_SIX_MODE_SUMMARY_BEFORE_FULL_AUDIT.json',summary)

def audit(frames,admitted,out,check,gate):
    final=frames['final'];sel=frames['selected'];initial=final['initial_generation'];candidate=final['candidate_generation'];bundles=[];physics=[]
    check('fixed complete initial/final matrix',len(initial['rows'])==len(candidate['shared'])==len(candidate['strong'])==2 and initial['new_states_and_heads']==10 and initial['new_q_steps']==128 and initial['new_T_calls']==10 and initial['new_bundles']==candidate['new_bundles']==candidate['new_T_calls']==12)
    for i in (0,1):
        row=initial['rows'][i];packet=row[()]['packet'];check('original POINTS order '+str(i),tuple(row)==tuple(candidate['shared'][i])==POINTS)
        h=hashlib.sha256(b'natural400.visible-packet.v1\0')
        for mode,mem in enumerate(packet['memories']):
            check('original inert Memory fields '+str((i,mode)),mem['mode']==mode and type(mem['values']) is tuple and type(mem['missing']) is tuple and type(mem['raw']) is bytes and hashlib.sha256(mem['raw']).hexdigest()==mem['sha256'])
            h.update(str(mode).encode()+b'\0'+str(len(mem['raw'])).encode()+b'\0'+mem['raw']);h.update(repr(mem['values']).encode()+b'\0'+repr(mem['missing']).encode()+b'\0')
        check('actual observation seal '+str(i),h.hexdigest()==packet['identity'])
        for path in POINTS:
            g=row[path];gate();label=str((i,path));mode='direct_T' if not path else 'paid_state_T'
            check('actual generation source '+label,g['mode']==mode and g['source_manifest_sha256']==SOURCE_SHA and g['base_owner_identity']==BASE and g['packet']['identity']==packet['identity'] and g['input_tape']['identity']==row[()]['input_tape']['identity'] and same(g['initial_state'],row[()]['initial_state']) and len(g['physical_steps'])==(16 if path else 0))
            saved=dict(g);saved.pop('tb2_complete_capture');check('complete original generation capture '+label,frames['pins'][g['tb2_complete_capture']]['inert_value_digest']==inert_digest(saved))
            b=g['budget'];used={k:sum(e['actual'][k] for e in b['events']) for k in b['caps']}
            check('actual ordered resource ledger '+label,b['failed'] is False and b['pending'] is None and tuple(e['label'] for e in b['events'])==g['ordered_delivered_operations']==g['expected_plan']['order'] and all(e['status']=='RETURNED' and all(0<=e['actual'][k]<=e['upper'][k] for k in b['caps']) for e in b['events']) and used==b['reserved_or_actual_consumed'] and all(0<=used[k]<=g['expected_plan']['resource_upper_bound'][k]<=b['caps'][k] and b['remaining'][k]==b['caps'][k]-used[k] for k in b['caps']))
            if path:
                r=g['routing'];check('actual fixed branch and16steps '+label,(r['action'],r['sign'])==path[0] and r['actor_policy_used_to_select_action'] is False and same(g['physical_steps'][-1]['state'],g['terminal_state']) and all(inert_digest(t) in frames['all_return_digests'] for t in g['physical_steps']))
            else:check('direct has no physical calls '+label,g['routing'] is None and same(g['initial_state'],g['terminal_state']))
            for kind,endpoint in [('zero_T',g),('shared_T',candidate['shared'][i][path])]+([('strong_direct_T',candidate['strong'][i])] if not path else []):
                tape=endpoint['block_tape'];origin=g['terminal_composed'];selected=packet['memories'][0]['missing'][:4]
                domain=':'.join(('natural400.actual-state.shared-text-block.v1','tape',tape['owner']['identity'],packet['identity'],origin['identity'],tape['state_identity'],repr(selected),repr(tape['predicted_ascii'])))
                tape_keys=('features','original_text','products','partial_sums','affine','scaled','text_output')
                check('actual T tape source and seal '+kind+label,tape['packet_identity']==packet['identity'] and tape['composed_identity']==origin['identity'] and tape['selected_positions']==selected and same(tape['features'],origin['head_tape']['features'][0]) and same(tape['original_text'],origin['head_tape']['outputs'][0][0]) and seal(domain,((k,tape[k]) for k in tape_keys))==tape['identity'])
                editable=np.zeros((64,257),dtype=bool)
                for j in selected:editable[j,33:127]=True
                check('only allowed original missing windows '+kind+label,tape['text_output'][~editable].tobytes()==tape['original_text'][~editable].tobytes() and tuple(33+int(np.argmax(tape['text_output'][j,33:127])) for j in selected)==tape['predicted_ascii'])
                check('actual all nontext unchanged '+kind+label,all(same(endpoint['outputs'][m],origin['head_tape']['outputs'][m][0]) for m in (1,2,3)) and same(endpoint['outputs'][0],tape['text_output']) and endpoint['emitted']['payloads'][1:]==g['emitted']['payloads'][1:])
                if kind!='zero_T':check('candidate same this-run physical source '+kind+label,endpoint['source_generation_capture']==g['tb2_complete_capture'] and endpoint['source_state_identity']==state_id(g['terminal_state']) and endpoint['source_composed_identity']==origin['identity'] and endpoint['new_QVI_head_encoder_calls']==0 and endpoint['cached_moments_or_scores_reused'] is False)
                bundles.append((kind,i,path,packet,endpoint['emitted']))
            physics.append({'row':i,'path':path,'initial_state':state_id(g['initial_state']),'terminal_state':state_id(g['terminal_state']),'actual_q_steps':len(g['physical_steps']),'composed_identity':g['terminal_composed']['identity'],'budget':b})
        plain=initial['plain_static'][i];check('actual zero T preserves base all4bytes '+str(i),plain['emitted']['payloads']==row[()]['emitted']['payloads'])
        bundles.append(('base_static',i,(),packet,plain['emitted']))
    check('24 distinct actual bundles',len(bundles)==24 and len({(k,i,p) for k,i,p,_,_ in bundles})==24)
    compose_ops=('T_direct_T_compose','T_paid_state_T_compose','candidate_T_compose','original_static_compose')
    compose={x['digest']:x for op in compose_ops for x in sel[op]}
    check('all24 composition returns represented with multiplicity',Counter(inert_digest(e) for _,_,_,_,e in bundles)==Counter(x['digest'] for op in compose_ops for x in sel[op]))
    payload_rows=[]
    for kind,i,path,packet,e in bundles:
        label=str((kind,i,path));ed=inert_digest(e);check('actual compose return '+label,ed in compose and e['observation_identity']==packet['identity'] and e['complete_heads_consumed']==4 and e['target_accesses']==0 and len(e['payloads'])==len(e['decoded'])==4)
        parent=compose[ed]['id'];srows=[r for r in sel['codec_serialize'] if r['parent']==parent];drows=[r for r in sel['codec_decode'] if r['parent']==parent]
        # Equal complete outputs can occur in distinct calls. Choose exact
        # returned parent by payload/source when several fingerprints coincide.
        check('four actual serialization/decodes '+label,len(srows)==len(drows)==4)
        for m,(raw,decoded,vis) in enumerate(zip(e['payloads'],e['decoded'],e['visible'])):
            mem=packet['memories'][m];check('exact serialize and decode '+label+str(m),srows[m]['value']==raw and srows[m]['request']['mode']==m and drows[m]['request']['mode']==m and drows[m]['request']['payload_sha256']==hashlib.sha256(raw).hexdigest() and drows[m]['decoded_digest']==digest(decoded) and decoded[0] is True)
            check('all visible original values '+label+str(m),all(decoded[1][j]==v for j,v in enumerate(mem['values']) if j not in set(mem['missing'])) and vis=={'mode':m,'visible_sample_count':len(mem['values'])-len(mem['missing']),'missing_sample_count':len(mem['missing']),'output_bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
            payload_rows.append({'family':kind,'row':i,'path':path,'mode':m,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'payload_hex':raw.hex(),'decoded_digest':digest(decoded)})
    check('96 preserved actual payloads',len(payload_rows)==96)
    boundaries(frames,admitted,check,out)
    scores=final['hard_scores']['rows'];score_rows=[];targets=sel['complete_scoring_release'][0]['value']
    check('text training originals preserved into all-target release',sel['training_text_release'][0]['value']==tuple(t[0] for t in targets))
    for kind,i,path,packet,e in bundles:
        key=(kind,i,path);s=scores[key];q=s['quality'];calls=[v for v in sel['actual_joint_hard_score'] if v['name']==s['actual_score_capture']]
        check('actual full hard score '+str(key),len(calls)==1 and same(calls[0]['value'],q) and calls[0]['request']['packet']==packet['identity'] and calls[0]['request']['emission']==s['emission_identity']==digest(e) and calls[0]['request']['targets']==s['target_identity']==digest(targets[i]) and s['actual_payloads']==e['payloads'])
        call=calls[0];qs=[v for v in sel['codec_quality'] if v['parent']==call['id']];js=[v for v in sel['codec_joint_quality'] if v['parent']==call['id']]
        check('four actual modal quality calls '+str(key),len(qs)==4 and tuple(v['value'] for v in qs)==q['per_modality'] and all(v['request']['mode']==m and v['request']['actual_digest']==digest(e['decoded'][m]) and v['request']['target_digest']==digest(targets[i][m]) for m,v in enumerate(qs)))
        joint=sum(q['per_modality'],F())/8+min(q['per_modality'])/2
        check('independent exact joint quality '+str(key),all(type(v) is F and 0<=v<=1 for v in q['per_modality']) and q['joint']==joint and q['quality_is_exact_rational'] is True and q['soft_gradient_claimed'] is False and len(js)==1 and js[0]['value']==joint and js[0]['request']['qualities']==q['per_modality'])
        score_rows.append({'family':kind,'row':i,'path':path,'quality':q['per_modality'],'joint':joint,'score_capture':s['actual_score_capture'],'target_identity':s['target_identity']})
    save(out/'ALL96_HARD_PAYLOADS.json',payload_rows);save(out/'ALL24_ACTUAL_SCORES.json',score_rows);save(out/'ACTUAL_PHYSICAL_AND_LOCAL_BUDGETS.json',human(physics))
    return {'bundles':bundles,'scores':score_rows,'payloads':96,'physical_ticks':sum(r['actual_q_steps'] for r in physics)}

def boundaries(frames,admitted,check,out):
    final=frames['final'];sel=frames['selected'];pins=frames['pins'];prefixes=[];certificate_frames=[]
    for phase,cert in [('INITIAL_GENERATION',final['initial_generation']['seal']),('FINAL_GENERATION',final['candidate_generation']['seal'])]:
        matches=[(n,v) for n,v in frames['snapshots'].items() if n.endswith('_'+phase+'_certificate')];check('unique original phase certificate '+phase,len(matches)==1 and same(matches[0][1],cert));certificate_frames.append(pins[matches[0][0]]['frame_sequence'])
        raw=read(SCIENCE/'records'/(phase+'_ACK.json'),1<<20,cert['ack_file']);marker=json.loads(raw);groups=admit_group_checkpoint(marker)
        check('actual group chain prefix '+phase,marker['groups']==frames['close']['groups'][:len(marker['groups'])] and marker['file']==dict(marker['file'],**cert['writer_prefix']) and cert['all_expected_values']==12 and cert['complete_typed_return_readback'] is True)
        h=hashlib.sha256();left=marker['file']['bytes']
        with (SCIENCE/'records/RETURNS.frames').open('rb') as f:
            while left:
                b=f.read(min(left,1<<20))
                if not b:raise ValueError('Original ACK prefix truncated')
                h.update(b);left-=len(b)
        check('complete original prefix SHA '+phase,h.hexdigest()==marker['file']['sha256']==cert['writer_prefix']['sha256'])
        expected=[]
        for i in (0,1):
            if phase=='INITIAL_GENERATION':
                for path in POINTS:
                    g=final['initial_generation']['rows'][i][path]
                    expected.append({'row':i,'path':path,'base_owner':BASE,'block_owner':final['zero_T_owner']['identity'],'complete_graph_capture':g['tb2_complete_capture'],'composed_identity':g['terminal_composed']['identity'],'state_identity':state_id(g['terminal_state']),'emitted':g['emitted']})
                expected.append(final['initial_generation']['plain_static'][i])
            else:expected.extend(final['candidate_generation']['shared'][i][path] for path in POINTS);expected.append(final['candidate_generation']['strong'][i])
        check('all12 phase values present '+phase,len(cert['captures'])==len(expected)==12)
        for p,value in zip(cert['captures'],expected):
            q=pins[p['capture']];check('all12 original sealed graph identities '+p['capture'],all(q[k]==p[k] for k in ('manifest_sha256','frame_sha256','capture_sequence')) and q['frame_sequence']<=marker['frontier']['durable_frames']<certificate_frames[-1])
            check('all12 full generation graphs before target '+p['capture'],q['inert_value_digest']==inert_digest(value))
        prefixes.append({'phase':phase,'ack':cert['ack_file'],'prefix':cert['writer_prefix'],'certificate':matches[0][0],'complete_saved_captures':cert['captures']})
    first,last=certificate_frames;requests=frames['requests'];desc=[r for r in requests.values() if r['operation']=='target_descriptor_read'];targets=[r for r in requests.values() if r['operation']=='target_payload_read'];scores=[r for r in requests.values() if r['operation']=='actual_joint_hard_score']
    check('all output and target ordering',first<last and len(desc)==2 and all(first<r['frame']<last for r in desc) and len(targets)==8 and all(first<r['frame']<last for r in targets[:2]) and all(r['frame']>last for r in targets[2:]) and all(r['frame']>last for r in scores))
    gate=final['target_gate'];check('exact scientific target counts no reread',gate['target_descriptor_reads']==2 and gate['target_payload_reads']==8 and len(gate['opens'])==16 and len(gate['released'])==8 and gate['failed'] is False and gate['target_postcheck_rereads']==0 and gate['initial_generation_seal']==digest(final['initial_generation']['seal']) and gate['final_generation_seal']==digest(final['candidate_generation']['seal']) and gate['not_a_new_unseen_cohort'] is True)
    targetpins=[];descriptors=[]
    for i,r in enumerate(sel['target_descriptor_read']):
        pin=r['request']['value']['args'][0];raw=r['value'];value=json.loads(raw);descriptors.append(value)
        check('complete committed target descriptor '+str(i),identity(raw)=={k:pin[k] for k in ('bytes','sha256')} and pin==admitted['rows']['outer/COHORT_BINDING.original.json']['target_rows'][i]['descriptor'] and set(value)=={'row','source','targets','trace','partial_source'} and value['row']['candidate_index']==i and value['row']['id']==('P25_05','P30_113')[i] and len(value['targets'])==4)
    for j,(request,ret,decoded) in enumerate(zip(targets,sel['target_payload_read'],sel['target_decode_entry'])):
        p=request['projection']['value']['args'][0];raw=ret['value'];check('original target return pin '+str(j),identity(raw)=={k:p[k] for k in ('bytes','sha256')} and decoded['request']['value']['args'][1]==raw and decoded['value'][0] is True and gate['opens'][2*j]['phase']=='attempt' and gate['opens'][2*j+1]['phase']=='returned' and gate['opens'][2*j]['pin']==gate['opens'][2*j+1]['pin']==p)
        original=descriptors[gate['opens'][2*j]['row']]['targets'][gate['opens'][2*j]['mode']]
        check('four original committed target identities '+str(j),{k:p[k] for k in ('bytes','sha256')}=={k:original[k] for k in ('bytes','sha256')})
        targetpins.append({'row':gate['opens'][2*j]['row'],'mode':gate['opens'][2*j]['mode'],'capture':ret['name'],'original_pin':p,'decoded_digest':digest(decoded['value'])})
    save(out/'TARGET_RELEASE_ORDER_AND_SAVED_WORDS.json',{'boundaries':prefixes,'target_returns':targetpins,'original_gate':gate,'new_target_source_reads':0,'operator_target_preparation_separate':True})
