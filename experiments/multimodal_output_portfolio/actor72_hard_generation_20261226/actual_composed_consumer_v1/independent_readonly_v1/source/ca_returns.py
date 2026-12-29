"""Full inert expansion and word comparisons of the 72 saved C captures.

No actor, exponential, logarithm, score, optimizer or C0 function is called.
The three NPY exports are copied from original record bodies, not serialized
again from reconstructed gradients.
"""
import json
from fractions import Fraction
import numpy as np
from actor72_io import read, write, save, record, identity
from actor72_support import digest
from a72g_typed import decode_capture
from n4_return_reader import read_captures, read_events
from n4_return_pack import scan_log, admit_group_checkpoint
from ca_contract import C_OUTPUT, OPERATIONS, PATHS, ACTIVE


def original_npy(capture, field_path):
    seen = {}
    def collect(x):
        if type(x) is dict:
            if 'object_id' in x: seen[x['object_id']] = x
            for v in x.values(): collect(v)
        elif type(x) in (tuple,list):
            for v in x: collect(v)
    collect(capture['value'])
    def deref(x):
        while type(x) is dict and set(x) == {'object_ref'}: x = seen[x['object_ref']]
        return x
    x = capture['value']
    for key in field_path:
        x = deref(x)
        if 'dict_items' not in x: raise TypeError('Expected original mapping descriptor')
        hits = [v for k,v in x['dict_items'] if k == key]
        if len(hits) != 1: raise ValueError('Unique original field '+key)
        x = hits[0]
    row = deref(x)['array']
    return capture['array_bytes'][row['content']], row


def audit(admitted, out, check, gate):
    science = C_OUTPUT/'science'; root = science/'records'
    expected_names = tuple('consumer_%06d' % i for i in range(1,73))
    rows = admitted['rows']; kernel = admitted['kernel']; close = rows['CLOSE_RETURN.original.json']
    frame_before = record(root/'RETURNS.frames',128<<20)
    check('full original frame identity', frame_before == {k:close['file'][k] for k in ('bytes','sha256')})
    check('same actual and saved close', json.loads(read(root/'GROUP_CLOSE.json',1<<20)) == close)
    groups = admit_group_checkpoint(close)
    index = scan_log(root/'RETURNS.frames',acknowledged_groups=groups)
    check('all captured and event membership', tuple(index['captures']) == expected_names
          and len(index['events']) == 2 and index['frame_count'] == 74)
    check('four complete acknowledged groups', len(close['groups']) == 4
          and close['frontier']['groups_acknowledged'] == 4 and close['frontier']['pending_complete_frames'] == []
          and close['frontier']['completed_frames'] == close['frontier']['durable_frames'] == 74
          and close['captures_recorded'] == close['captures_durable'] == 72
          and close['events_recorded'] == close['events_durable'] == 2
          and close['storage_failed'] is False and close['error'] is None
          and close['failed_frames_recorded'] == close['failed_frames_durable'] == 0
          and close['pending_capture_names'] == [] and close['pending_content_records'] == 0
          and close['pending_array_cache_entries'] == 0)
    check('saved actual capture names', rows['ACTUAL_COUNTS.json']['counts']['capture_names'] == list(expected_names)
          and rows['CAPTURE_LOCATORS.json']['names'] == list(expected_names))
    values, caps, ids, ledger, requests, pairs, finals = {}, {}, {}, [], {}, {}, {}
    previous_frame = 0
    for number,(name,cap) in enumerate(read_captures(root,expected_names),1):
        gate()
        m = cap['manifest']; row = decode_capture(cap)
        check('capture ordinal:'+name, m['name'] == name and m['capture_sequence'] == number
              and m['frame_sequence'] > previous_frame)
        previous_frame = m['frame_sequence']
        pin = {'manifest_sha256':m['frame']['manifest_sha256'],'frame_sequence':m['frame_sequence']}
        check('saved readback identity:'+name, rows['CONSUMER_COMPLETE_READBACK.json']['captures'][name] == pin)
        ids[name] = dict(pin, frame_sha256=m['frame']['sha256'], capture_sequence=number,
                         graph_value_digest=digest(row), array_record_count=len(cap['array_bytes']),
                         byte_record_count=len(cap['byte_values']))
        values[name] = row; caps[name] = cap
        operation, phase = row['operation'], row['phase']
        item = {'capture':name,'operation':operation,'phase':phase,'id':row.get('id')}
        ledger.append(item)
        if 'id' in row:
            key = (operation,row['id'])
            check('known actual operation:'+name, operation in OPERATIONS)
            if phase == 'request':
                check('unique request:'+name, key not in requests and key not in pairs)
                requests[key] = (name,row)
            elif phase == 'returned':
                check('return has prior request:'+name, key in requests and key not in pairs)
                request_name, request = requests.pop(key)
                pairs[key] = (request,row,request_name,name)
            else: check('no exception:'+name,False)
        else:
            check('whole actual result:'+name, phase == 'returned'
                  and operation in ('prepare_hard_cache','evaluate_actor72') and operation not in finals)
            finals[operation] = (name,row['value'])
    check('no unresolved actual request', not requests and len(pairs) == 35 and len(finals) == 2)
    counted = {op:sum(key[0] == op for key in pairs) for op in OPERATIONS}
    check('35 saved named returns by role', counted == OPERATIONS)
    counts = {op:{'requested':n,'returned':n,'exceptions':0} for op,n in OPERATIONS.items()}
    check('all actual count sources equal', rows['ACTUAL_COUNTS.json']['counts']['trace'] == counts
          and kernel['actual_trace_counts'] == counts and rows['PROCESS.json']['actual_counts']['trace'] == counts
          and rows['ACTUAL_COUNTS.json']['counts']['pending'] == []
          and rows['ACTUAL_COUNTS.json']['counts']['failed'] is False)
    events = list(read_events(root))
    check('two actual events', [e['tag'] for e in events] == ['consumer_actual_counts','consumer_complete_return_index'])
    check('actual count event exact', events[0]['data'] == {'counts':counts,'pending':[],
          'names':list(expected_names),'failed':False,'planned_is_not_actual':True})
    check('complete ordered index event', events[1]['data'] == ledger)
    cache_name, cache = finals['prepare_hard_cache']
    evaluation_name, ev = finals['evaluate_actor72']
    check('cache complete content digest', digest({k:v for k,v in cache.items() if k not in ('schema','identity')})
          == cache['identity'] == kernel['cache_identity'])
    check('evaluation complete content digest', digest({k:v for k,v in ev.items() if k != 'identity'})
          == ev['identity'] == kernel['evaluation_identity'])
    check('fixed cache source identities', cache['source_tree_identity'] == kernel['producer_tree_identity']
          and cache['source_owner_identity'] == kernel['producer_owner_identity']
          and cache['nonactor_identity'] == kernel['nonactor_identity']
          and cache['admission_sha256'] == kernel['admission_sha256']
          and cache['admission'] == admitted['admission'] and cache['initial_mode'] == kernel['initial_mode'])
    check('evaluation same physical and routing owner', ev['same_as_producer_actor'] is True
          and ev['source_owner_identity'] == ev['actor_owner_identity'] == cache['source_owner_identity']
          and ev['cache_identity'] == cache['identity'])
    check('all path keys and active nodes', cache['paths'] == PATHS and cache['active_paths'] == ACTIVE
          and tuple(cache['nodes']) == PATHS and tuple(ev['actors']) == PATHS)
    def same(label,a,b): check(label,digest(a) == digest(b))
    for op,n in OPERATIONS.items():
        actual = [p for k,p in pairs.items() if k[0] == op]
        check('operation count:'+op,len(actual) == n)
    fixed = [p for k,p in pairs.items() if k[0] == 'fixed_event_log']
    for i,key in enumerate(cache['branch_logs']):
        request,returned,_,_ = fixed[i]
        same('event log input:'+str(key),request['args'],(cache['branch_weights'][key],))
        same('event log saved return:'+str(key),returned['value'],cache['branch_logs'][key])
    actor_calls = [p for k,p in pairs.items() if k[0] == 'actor72_actor']
    owner_digest = None
    for path,pair in zip(ACTIVE,actor_calls):
        request,returned,_,_ = pair; args = request['args']; node=cache['nodes'][path]
        check('actor full signature:'+str(path),len(args) == 6 and args[4] == len(path) and args[5] is False)
        check('actor original owner:'+str(path),args[0]['identity'] == cache['source_owner_identity'])
        current_digest=digest(args[0])
        if owner_digest is None: owner_digest=current_digest
        check('same whole retained owner:'+str(path),current_digest == owner_digest)
        same('actor visible fixed operands:'+str(path),args[1:4],(node['boundary'],node['mass'],cache['encoded']))
        actor=ev['actors'][path]
        same('all five actor returns:'+str(path),returned['value'],tuple(actor[k] for k in ('features','logits','soft','policy','logs')))
        for key,old in (('features','actor_features'),('logits','saved_logits'),('soft','saved_soft'),('policy','saved_policy'),('logs','saved_logs')):
            same('same original actor '+key+':'+str(path),actor[key],node[old])
    single={op:next(p for k,p in pairs.items() if k[0] == op) for op in
            ('actor72_moment_log','actor72_path_ce','actor72_context_ce','actor72_path_mass','actor72_merge_parameter_bars')}
    same('moment log input',single['actor72_moment_log'][0]['args'],(ev['moment_matrix'],))
    same('moment log full original return',single['actor72_moment_log'][1]['value'],ev['moment_log'])
    same('path CE supplied log law',single['actor72_path_ce'][0]['args'][0],ev['path_log_mass'])
    same('path CE full original return',single['actor72_path_ce'][1]['value'],(ev['physical_context_ce_before_extra'],ev['path_posterior']))
    same('context CE supplied rows',single['actor72_context_ce'][0]['args'],(ev['context_values'],))
    same('context CE full original return',single['actor72_context_ce'][1]['value'],(ev['external_ce'],ev['context_posterior']))
    same('physical mass supplied log law',single['actor72_path_mass'][0]['args'],(ev['path_log_mass'],))
    same('physical mass original return',single['actor72_path_mass'][1]['value'],ev['physical_path_mass'])
    pulls=[p for k,p in pairs.items() if k[0]=='actor72_floor_pullback']
    for path,pair in zip(ACTIVE,pulls):
        same('floor pullback original request:'+str(path),pair[0]['args'],
             (ev['actors'][path]['soft'],ev['actors'][path]['policy'],ev['log_policy_bars'][path]))
        same('floor pullback complete return:'+str(path),pair[1]['value'],ev['raw_logit_bars'][path])
    merged=single['actor72_merge_parameter_bars']
    same('merge saved operands',merged[0]['args'],(cache['nodes'],ev['raw_logit_bars']))
    same('merge saved whole return',merged[1]['value'],{'blocks':ev['parameter_bars'],'per_active_node':ev['per_active_node_parameter_bars']})
    for path in PATHS:
        same('saved reach unchanged:'+str(path),ev['log_reach'][path],cache['nodes'][path]['saved_reach'])
        if path not in ACTIVE:
            check('forced terminal bars zero:'+str(path), bool(np.all(ev['log_policy_bars'][path] == 0))
                  and bool(np.all(ev['raw_logit_bars'][path] == 0)))
    for key in ('context_values','context_posterior','physical_path_mass_residual'):
        other={'physical_path_mass_residual':'path_mass_residual'}.get(key,key)
        same('full original scalar summary:'+key,ev[key].tolist(),kernel[other])
    same('full scalar CE summary',ev['external_ce'],kernel['external_ce'])
    same('source actor unchanged',ev['actor_words'],cache['source_actor'])
    same('extra fee unchanged',ev['extra_root_fee'],cache['extra_fee'])
    source_payoffs=json.loads(read(science/'prior_generation/READONLY_SAVED_PAYOFF_WORDS.json',1<<20))
    fq=lambda x: Fraction(int(x['numerator']),int(x['denominator']))
    for i,row in enumerate(source_payoffs['rows']):
        check('saved context:'+str(i),cache['context_ids'][i] == row['context_id'])
        check('saved extra fee exact:'+str(i),Fraction.from_float(float(cache['extra_fee'][i])) == fq(row['extra_root_fee_exact']))
        for t in row['terminals']:
            path=tuple(tuple(x) for x in t['path'])
            check('saved exact net source:'+str((i,path)),cache['gross_exact'][path][i]-cache['path_fees'][path][i]['external_total_fee'] == fq(t['external_net_reward']))
        for t in row['innovations']:
            path=tuple(tuple(x) for x in t['path'])
            check('saved fixed innovation word:'+str((i,path,t['action'])),
                  Fraction.from_float(float(cache['branch_weights'][path,t['action'],1][i])) == fq(t['p_plus_exact']))
    exported={}
    for name,shape in (('actor_w',(15,3)),('actor_b',(3,)),('actor_mass',(8,3))):
        value=ev['parameter_bars'][name]
        check('complete original gradient layout:'+name,type(value) is np.ndarray and value.dtype.str == '<f8'
              and value.shape == shape and bool(np.isfinite(value).all()))
        check('kernel original gradient digest:'+name,kernel['parameter_bars'][name] == {'shape':list(shape),'words_digest':digest(value)})
        raw,descriptor=original_npy(caps[evaluation_name],('value','parameter_bars',name))
        write(out/'gradient_originals'/(name+'.npy'),raw)
        exported[name]={'dtype':value.dtype.str,'shape':list(shape),'words':int(value.size),
            'npy_original':identity(raw),'npy_descriptor':descriptor,'raw_f64':identity(value.tobytes(order='C')),
            'word_hex':[float(x).hex() for x in value.flat],'typed_digest':digest(value),
            'source_capture':evaluation_name,'source_capture_manifest_sha256':ids[evaluation_name]['manifest_sha256']}
    check('all 72 gradient words exported',sum(r['words'] for r in exported.values()) == 72)
    check('C has no update/FD/native claim',ev['parameter_words'] == 72 and ev['parameter_updates'] == 0
          and ev['new_model_VJP_or_FD'] == 0 and ev['recursive_NDU_computed'] is False
          and ev['new_physical_encoder_C0_native_head_codec_target_calls'] == 0)
    check('all original frames unchanged after read',record(root/'RETURNS.frames',128<<20) == frame_before)
    save(out/'CAPTURE_IDENTITIES.json',ids)
    save(out/'COMPLETE_RETURN_LEDGER.json',{'pairs':len(pairs),'by_role':counted,'rows':ledger,'events':events})
    save(out/'C_GRADIENT_WORDS.json',{'schema':'ndu.actor72.saved-C-gradient-words.v1','blocks':exported,
        'all_original_NPY_bytes_copied':True,'new_gradient_computations':0,'new_FD_calls':0,
        'cache_identity':cache['identity'],'evaluation_identity':ev['identity'],
        'external_ce_f64_hex':ev['external_ce'].hex(),'external_ce':ev['external_ce'],
        'context_values_hex':[float(x).hex() for x in ev['context_values']],
        'posterior_hex':[float(x).hex() for x in ev['context_posterior']],
        'source_owner_identity':cache['source_owner_identity'],'nonactor_identity':cache['nonactor_identity'],
        'all_complete_raw_returns_in':'ORIGINAL_C_OUTER.original.zip'})
    save(out/'FULL_CACHE_GRAPH.original.json',caps[cache_name]['value'])
    save(out/'FULL_EVALUATION_GRAPH.original.json',caps[evaluation_name]['value'])
    return {'passed':True,'actual_named_calls':35,'captures_read':72,'events_read':2,'frames_read':74,
        'groups_acknowledged':4,'parameter_bar_words':72,'by_role':counted,'original_frame_identity':frame_before,
        'cache_capture':cache_name,'evaluation_capture':evaluation_name,'cache_identity':cache['identity'],
        'evaluation_identity':ev['identity'],'external_ce':ev['external_ce'],
        'new_gradient_computations':0,'new_exp_log_model_codec_target_native_calls':0,
        'gradient_originals':exported}
