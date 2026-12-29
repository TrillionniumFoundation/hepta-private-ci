"""Original typed return linkage and local saved-word derivative bookkeeping."""
import hashlib,itertools
from fractions import Fraction as F
from collections import defaultdict
import numpy as np
from rva_common import check,eq,f,fw,le,close,words,jsonout,projection
NAMES=('boundary','active','age','escape')
def pathset():
    edges=tuple(itertools.product((1,2),(-1,1)))
    return ((),)+tuple((x,) for x in edges)+tuple((x,y) for x in edges for y in edges)
def audit(calls,snaps,events,numerical,root_review,native_audit,binding):
    by=defaultdict(list)
    for cid,row in calls.items():by[row['meta']['operation']].append((cid,row))
    for rows in by.values():rows.sort()
    def one(op):
        check('one actual '+op,len(by[op])==1);return by[op][0][1]
    tr=one('tree_forward')['return'];obj=one('native_objective_independent')['return'];bars=one('native_objective_cotangents')['return'];attached=one('worker_attach_leaf_bars')['return'];gradient,upstream,reverse=one('tree_pullback')['return'];flat=one('worker_flatten_gradient')['return'];owner=one('worker_owner')['return']
    paths=pathset();check('full21 actual tree domain',set(tr['nodes'])==set(paths) and tuple(obj['paths'])==paths and tr['static'] is False and len(tr['packets'])==2)
    check('original owner tree objective linkage',eq(tr['owner'],owner) and eq(obj['tree'],tr) and numerical['tree_identity']==tr['identity'] and numerical['owner_identity']==owner['identity']==binding['owner_identity'] and numerical['objective_identity']==obj['identity'])
    check('retained objective scalar words',le(numerical['recursive_ndu'])==le(obj['recursive_ndu'])==root_review['recursive_ndu_f64_le'] and le(numerical['external_ce'])==le(obj['external_ce'])==root_review['external_ce_f64_le'])
    check('scope remains local retained-G NDU',bars['objective']=='recursive_ndu' and bars['hard_codec_total_gradient_claimed'] is False and attached['hard_codec_total_gradient_claimed'] is False and attached['head_bar_scope']=='frozen_continuous_extension_of_saved_leaf_words_for_qualification_only' and numerical['external_ce_gradient_returned'] is False and all(numerical[x]==0 for x in ('new_encoder_calls','new_fd_calls','new_hard_score_calls','private_target_reads')))
    check('no original hard score/target routes',not any(x in by for x in ('forbidden_route','score_tree','score_leaf','encode','emit','emit_all','reward_targets')) and len(by['decode'])==8 and len(by['memory_admit'])==8)
    tree_input=one('tree_forward')['request'];check('tree exact input words',eq(tree_input['args'][0],owner) and eq(tree_input['args'][1],tr['input_tape']['embedding']) and eq(tree_input['args'][2],tr['packets']) and eq(tree_input['args'][3],tr['kernel']))
    values=one('worker_owner')['request']['args'][0]
    decomposed={k:owner['input_weights'][k] for k in ('stem_w','stem_b','fusion_w','fusion_b')}
    for m in range(4):decomposed['head_w'+str(m)]=owner['head_owner']['weights'][m];decomposed['head_b'+str(m)]=owner['head_owner']['biases'][m]
    decomposed.update({k:owner[k] for k in ('body','adapter','driver_raw','actor_w','actor_b')})
    for k in ('gain','bias','mix'):decomposed['initial_'+k]=owner['initial_weights'][k]
    for k in ('potentials','mix'):decomposed['readout_'+k]=owner['readout_weights'][k]
    check('22 original input blocks exact constructors',len(values)==22 and sum(v.size for v in values.values())==829263 and eq(values,decomposed))
    for name,ref in binding['input_bindings'].items():
        if name not in ('embedding','missing','kernel_weight','kernel_bias','qualification_initial_fee'):continue
        a={'embedding':tr['input_tape']['embedding'],'missing':tr['input_tape']['missing'],'kernel_weight':tr['kernel']['weight'],'kernel_bias':tr['kernel']['bias'],'qualification_initial_fee':tr['qualification_initial_fee']}[name]
        check('fixed input '+name,list(a.shape)==ref['shape'] and {'bytes':a.nbytes,'sha256':hashlib.sha256(a.tobytes()).hexdigest()}==ref['artifact'])
    # Calls retain the original mutable function outputs at their return point.
    # Compare complete graph fields, not Python class constructors or identities.
    check('complete pullback seed request',eq(one('tree_pullback')['request']['args'],(tr,attached['head_bars'],attached['actor_logit_bars'],attached['signal_probability_bars'],attached['state_bars'])))
    mapped={k:gradient['input_weights'][k] for k in ('stem_w','stem_b','fusion_w','fusion_b')}
    for m in range(4):mapped['head_w'+str(m)]=gradient['head_weights'][m];mapped['head_b'+str(m)]=gradient['head_biases'][m]
    mapped.update({k:gradient[k] for k in ('body','adapter','driver_raw','actor_w','actor_b')})
    for k in ('gain','bias','mix'):mapped['initial_'+k]=gradient['initial_weights'][k]
    for k in ('potentials','mix'):mapped['readout_'+k]=gradient['readout_weights'][k]
    check('flatten maps exact22 original gradient blocks',eq(flat,mapped) and eq(one('worker_flatten_gradient')['request']['args'][0],gradient))
    check('once aggregate root/input reverse declarations',reverse==numerical['reverse'] and reverse['complete_edge_reverse_sweeps']==20 and reverse['initial_reverse_sweeps']==reverse['input_bridge_reverse_sweeps']==1 and reverse['foundation_encoder_updated'] is False)
    # Independently bind every original numerical-pack array to the full typed
    # return. Root already streamed the 55 MB pack and its containing archives.
    arrays={}
    arrays.update(('gradient/'+k,a) for k,a in flat.items());arrays.update(('upstream/'+k,a) for k,a in upstream.items())
    arrays['input/encoded']=tr['input_tape']['output'];arrays['fees/qualification_initial']=tr['qualification_initial_fee']
    for j,path in enumerate(paths):
        node=tr['nodes'][path];prefix='node_%02d/'%j
        for name in NAMES:arrays[prefix+'state/'+name]=node['state'][name]
        arrays[prefix+'readout']=node['readout_tape']['output']
        for m in range(4):
            arrays[prefix+'head_%d_raw'%m]=node['head_tape']['raws'][m];arrays[prefix+'head_%d_output'%m]=node['head_tape']['outputs'][m];arrays[prefix+'head_%d_bar'%m]=attached['head_bars'][path][m]
        for name in ('actor_logits','policy','log_reach','log_policy'):arrays[prefix+name]=node[name]
        for name in ('gross','moments','values','action_values','action_posteriors'):arrays[prefix+name]=obj[name][path]
        for name,a in attached['state_bars'][path].items():arrays[prefix+'local_state_bar/'+name]=a
        arrays[prefix+'actor_logit_bar']=attached['actor_logit_bars'][path]
    for name in ('row_fixed_fees','context_values','context_posterior','external_path_posterior','physical_path_mass'):arrays['objective/'+name]=obj[name]
    check('exact682 typed numerical arrays',len(arrays)==682 and arrays.keys()==numerical['arrays'].keys())
    array_rows=[]
    for name,a in arrays.items():
        ref=numerical['arrays'][name];row=words(a)
        check('array typed->original pack '+name,a.dtype.str=='<f8' and list(a.shape)==ref['shape'] and a.nbytes==ref['bytes'] and row['c_order_sha256']==ref['sha256'])
        array_rows.append({'name':name,**row,'original_offset':ref['offset'],'bytes':ref['bytes']})
    check('22gradient actual payload pin inheritance',all(words(flat[k])['c_order_sha256']==v['sha256'] and list(flat[k].shape)==v['shape'] for k,v in root_review['gradient_blocks'].items()))
    # Full 320 tick request event hashes bind the 20 actual rollout objects.
    intents={e['data']['id']:e['data'] for e in events if e['tag']=='call_intent'}
    tick_calls={cid:row for cid,row in by['q_step']};check('exact320 tick intents',set(intents)==set(tick_calls) and len(intents)==320)
    for parent,row in by['q_rollout']:
        trace=row['return'];sub=[(cid,x) for cid,x in by['q_step'] if x['meta']['parent']==parent]
        check('rollout16 original steps '+str(parent),len(sub)==16 and len(trace['steps'])==16)
        for k,(cid,tick) in enumerate(sub):
            state=trace['initial'] if k==0 else trace['steps'][k-1]['state'];given=intents[cid]['tick_request_words']
            check('tick full return '+str(cid),eq(tick['return'],trace['steps'][k]))
            expected={'parameters':words(trace['parameters']),'state':[words(state[n]) for n in NAMES],'inputs':words(trace['inputs'][k]),'parent_rollout_call':parent}
            check('tick original input hashes '+str(cid),given==expected and intents[cid]['request'] is None and intents[cid]['durable_before_call_required'] is False)
    implicit=obj['implicit_steps'];check('10 actual C0 batch keys',set(implicit)=={(p,a) for p in paths if len(p)<2 for a in (1,2)})
    callbacks={}
    for name,frame,v in snaps:
        if not name.endswith('_c0_callback'):continue
        key=(v['operation'],v['phase'],v['path'],v['action'])
        check('unique retained batch C0 callback '+name,key not in callbacks);callbacks[key]=(frame,v)
    check('all40 objective C0 callbacks',len(callbacks)==40)
    c0keys={};scalar_steps=[]
    for cid,row in by['c0_forward']:
        req=row['request'];step=row['return'];condition=req['kwargs']['conditioning'];path=condition['path'];action=condition['action'];key=(path,action);c0keys[cid]=key
        check('actual C0 original batch '+str(cid),key in implicit and eq(step,implicit[key]) and eq(req['args'][0],tr['nodes'][path]['state']))
        child_paths=(path+((action,-1),),path+((action,1),));expected=tuple(tuple(float(obj['values'][p][i]) for p in child_paths) for i in range(2))
        check('actual children from same tree '+str(cid),eq(tuple(tuple(x) for x in req['args'][1]),expected) and eq(tuple(req['args'][2]),tuple(float(x) for x in tr['nodes'][path]['signals'][action]['probability_plus'])))
        cf0,cb0=callbacks['c0_forward','request',path,action];cf1,cb1=callbacks['c0_forward','returned',path,action]
        record={k:step[k] for k in ('full_state_words','features','current_fees','values','profile','layout')};record['scalar_steps']=tuple({k:x for k,x in s.items() if k!='__retained_class__'} for s in step['steps'])
        check('C0 callback exact full batch '+str(cid),cf0<row['request_frame']<row['return_frame']<cf1 and eq(cb1['returned'],record) and eq(cb0['children'].tolist(),req['args'][1]) and eq(cb0['probability_plus'].tolist(),req['args'][2]) and cb0['tree_identity']==tr['identity'] and cb0['node_identity']==tr['nodes'][path]['identity'])
        for i,s in enumerate(step['steps']):
            scalar_steps.append(s);primal=dict(s['native_primal']);original=[float(x) for name in NAMES for x in tr['nodes'][path]['state'][name][i].reshape(-1)]
            check('C0 full400 original state '+str(primal['handle']),tuple(fw(x) for x in step['full_state_words'][i])==tuple(fw(x) for x in original) and tuple(fw(x) for x in expected[i])==primal['input_words'][4:])
    reverse_rows,native_summary=native_audit(scalar_steps)
    for cid,row in by['c0_reverse']:
        step,bars0=row['request']['args'];out=row['return'];check('native batch reverse N2 '+str(cid),len(step['steps'])==len(bars0)==2)
        matches=[key for key,s in implicit.items() if eq(s,step)];check('reverse actual issued step uniquely bound '+str(cid),len(matches)==1);path,action=matches[0]
        cf0,cb0=callbacks['c0_reverse','request',path,action];cf1,cb1=callbacks['c0_reverse','returned',path,action]
        expected={k:out[k] for k in ('children','probability_plus','full_state','current_fee','features','profile','layout')}
        check('reverse original objective callback '+str(cid),cf0<row['request_frame']<row['return_frame']<cf1 and cb0['objective_identity']==obj['identity'] and eq(cb0['value_bars'].tolist(),bars0) and eq(cb1['returned'],expected))
        for i,s in enumerate(step['steps']):
            h=dict(s['native_primal'])['handle'];n=reverse_rows[h];r=n['returned']
            check('scalar->batch reverse exact '+str(h),fw(bars0[i])==fw(n['value_bar']) and all(eq(out[k][i],r[k]) for k in ('children','probability_plus','features','full_state','current_fee')))
    # The entropic posterior is a saved original here; no exp/log is rerun.
    errors=[];credit={():tuple(map(f,obj['context_posterior']))};cbars=bars['c0_reverse_records']
    for path in paths:
        node=tr['nodes'][path];forced=len(path)==2
        action_credit=[[credit[path][i]*f(obj['action_posteriors'][path][i,a]) for a in range(3)] for i in range(2)]
        for i in range(2):
            close('terminal quality credit '+str((path,i)),bars['terminal_quality_bars'][path][i],action_credit[i][0],errors)
            close('emit fee credit '+str((path,i)),bars['fee_bars']['emit'][path][i],-action_credit[i][0],errors)
            for a in range(3):
                if forced:expected=F(0)
                else:
                    s=[f(x) for x in node['soft_policy'][i]];pi=[f(x) for x in node['policy'][i]];beta=[-x/4 for x in action_credit[i]];expected=F(13,16)*s[a]*(beta[a]/pi[a]-sum(s[j]*beta[j]/pi[j] for j in range(3)))
                close('actor logit credit '+str((path,i,a)),bars['actor_logit_bars'][path][i,a],expected,errors)
        if not forced:
            for action in (1,2):
                rr=cbars[path,action];step=implicit[path,action]
                for i,s in enumerate(step['steps']):
                    h=dict(s['native_primal'])['handle'];nr=reverse_rows[h]
                    close('C0 posterior credit '+str(h),nr['value_bar'],action_credit[i][action],errors)
                    check('objective C0 return exact '+str(h),all(eq(rr[k][i],nr['returned'][k]) for k in ('children','probability_plus','full_state','current_fee','features')))
                for j,sign in enumerate((-1,1)):credit[path+((action,sign),)]=tuple(f(x[j]) for x in rr['children'])
        for i in range(2):
            for j in range(8):
                expected=F(0) if forced else sum(f(cbars[path,a]['full_state'][i][j]) for a in (1,2))
                close('boundary implicit local bar '+str((path,i,j)),bars['state_bars'][path]['boundary'][i,j],expected,errors)
            for name in NAMES[1:]:check('nonboundary implicit local bars zero '+str((path,i,name)),all(x==0 for x in bars['state_bars'][path][name][i].reshape(-1)))
    for j in range(3):
        ref=sum(f(bars['actor_logit_bars'][p][i,j]) for p in paths for i in range(2));close('aggregate actor_b '+str(j),flat['actor_b'][j],ref,errors)
        for k in range(15):
            ref=sum(f(tr['nodes'][p]['actor_features'][i,k])*f(bars['actor_logit_bars'][p][i,j]) for p in paths for i in range(2));close('aggregate actor_w '+str((k,j)),flat['actor_w'][k,j],ref,errors)
    first=one('walsh_initial_pullback')['return'];bridge=one('input_pullback')['return']
    for name in ('embedding','missing'):
        # This is an equality audit of the two already-returned branches only.
        expected=bridge[name]+first[name]
        check('exact two saved root branches '+name,eq(expected,upstream[name]))
    jsonout('TYPED_CHAIN_AND_NUMERIC_ARRAYS.json',{'passed':True,'array_rows':array_rows,'all682_arrays_bound_to_already_verified_pack':True,'all22_gradient_blocks_bound':True,'full21_tree_and320_tick_inputs_bound':True,'local_actor_and_C0_bookkeeping':errors,'native':native_summary,'actual_primitive_scope':{'dynamic_tree':1,'whole_graph_vjp':1,'qvi_ticks_batch':320,'scalar_LINEARIZE':20,'scalar_VJP':20,'input_decodes':8,'hard_score':0,'private_target':0,'encoder':0,'FD':0},'not_claimed':['Entire physical adjoint independently reexecuted','Hard codec derivative','Calibrated product costs','Cross-request finite difference oracle','New performance or generalization result']})
    return {'arrays':682,'gradient_blocks':22,'gradient_words':829263,'actor_words_independently_checked':48,'tick_request_return_pairs':320,'local_bookkeeping_comparisons':len(errors),'native':native_summary,'recursive_ndu_f64_le':le(obj['recursive_ndu']),'external_ce_f64_le':le(obj['external_ce'])}
