"""Read every original typed graph; no candidate classes or scientific calls."""
from collections import Counter
import hashlib,json
from actor72_io import read,save,record
from actor72_support import digest
from mta_typed import decode_capture,count_capture_nodes
from n4_return_reader import read_captures,read_events
from n4_return_pack import scan_log,admit_group_checkpoint
from mta_contract import SCIENCE_OUTPUT,LIMITS
from mta_words import words,inert_digest

KEEP_REQUEST={'lp_solve','separator_certificate','build_text_owner','fresh_c0_forward','text_alignment',
              'action_ce','context_ce','path_ce','moment_log','path_mass','conditional_actual'}
KEEP_RETURN={'reference_admission','training_text_release','text_alignment','lp_solve','separator_certificate',
             'build_text_owner','generation_seal','scoring_target_release','score_endpoint','score_leaf','conditional_actual','actual_objective','fresh_c0_forward','acceptance_summary',
             'action_ce','context_ce','path_ce','moment_log','path_mass','compose','exact_reward'}

def audit_frames(admitted,out,check,gate,expected):
    rows=admitted['rows'];root=SCIENCE_OUTPUT/'science/records';close=rows['CLOSE_RETURN.original.json']
    loc=rows['CAPTURE_LOCATORS.json'];oldpins=rows['ALL_CAPTURE_IDENTITIES.json'];old=rows['COMPLETE_RETURN_READBACK.json']
    before=record(root/'RETURNS.frames',LIMITS['file_cap'])
    check('original complete frame/close binding',before=={k:close['file'][k] for k in ('bytes','sha256')} and json.loads(read(root/'GROUP_CLOSE.json',1<<20))==close==rows['CLOSE_PREFIX.original.json'])
    idx=scan_log(root/'RETURNS.frames',acknowledged_groups=admit_group_checkpoint(close))
    names=tuple(idx['captures'])
    check('complete original capture names',len(names)==2353 and set(names)==set(loc['names'])==set(oldpins) and idx['frame_count']==2355 and len(idx['events'])==2 and idx['bytes']==before['bytes'] and idx['sha256']==before['sha256'])
    check('full ACK and no pending tail',close['status']=='ACKNOWLEDGED_COMPLETE' and close['error'] is None and close['storage_failed'] is False and close['captures_recorded']==close['captures_durable']==2353 and close['events_recorded']==close['events_durable']==2 and close['frontier']['completed_frames']==close['frontier']['durable_frames']==2355 and close['frontier']['pending_complete_frames']==[] and close['frontier']['open_frame'] is None and close['frontier']['poisoned'] is False and close['pending_capture_names']==[] and close['pending_content_records']==close['pending_array_cache_entries']==0 and close['failed_frames_recorded']==close['failed_frames_durable']==0)
    events=list(read_events(root));check('fixed final events',[x['tag'] for x in events]==['final_actual_counts','complete_return_index'] and events==rows['COMPLETE_ORIGINAL_EVENTS.json'])
    finalindex=rows['FINAL_RETURN_INDEX.original.json'];counts=rows['ACTUAL_COUNTS.json']['counts']
    wanted={'missing_text:'+k:{'requested':v,'attempted':v,'returned':v,'failed':0,'refused_before_call':0} for k,v in expected.items()}
    check('1063 actual recorded durable',counts['calls']==wanted and all(counts[k]==1063 for k in ('actual_returned_calls','recorded_return_calls','durable_return_calls')) and not any(counts[k] for k in ('logging_errors','pending_return_ids','open_call_ids','actual_returned_without_complete_capture_ids')))
    callbacks=loc['callbacks'];cbnames={n:k for k,ns in callbacks.items() for n in ns}
    check('complete fixed callback matrix',set(callbacks)=={'pure_DP_stage','reference_original','alignment_stage','native_original'} and {k:len(v) for k,v in callbacks.items()}=={'pure_DP_stage':10,'reference_original':1,'alignment_stage':30,'native_original':167} and len(loc['major'])==19 and len(cbnames)==208)
    requests={};returned={};selected={};snapshots={};pins={};native=[];dp=[];ledger=[];decoded_payloads={};serialized=[];head_returns=[];head_inputs=[];graph_counts={}
    for seq,(name,cap) in enumerate(read_captures(root,names),1):
        gate();m=cap['manifest']
        try:
            counted=count_capture_nodes(cap);graph_counts[name]=counted
            v=decode_capture(cap,actual_actor24_classes=False);fingerprint=inert_digest(v)
        except BaseException as error:
            save(out/'TYPED_FAILURE_FRONTIER.json',{'attempted_capture':name,'capture_sequence':seq,
                'manifest_sha256':m['frame']['manifest_sha256'],'completed_original_graphs':seq-1,
                'counted_graphs':graph_counts,'error':{'type':type(error).__name__,'message':str(error)}})
            raise
        pin={'manifest_sha256':m['frame']['manifest_sha256'],'frame_sequence':m['frame_sequence'],'capture_sequence':m['capture_sequence']}
        check('full typed original identity:'+name,oldpins[name]==pin and m['name']==name and m['frame_sequence']==m['capture_sequence']==seq)
        pins[name]={**pin,'frame_sha256':m['frame']['sha256'],'inert_value_digest':fingerprint,'array_records':len(cap['array_bytes']),'byte_records':len(cap['byte_values'])}
        c=m['computation_returned']
        if c is not None:
            op=c['operation'];cid=c['id'];role=c['role'];check('actual original operation:'+name,c['phase']=='missing_text' and op in expected)
            if role=='before_actual_call':
                check('unique complete request:'+name,cid not in requests and name=='call_%06d_request'%cid and type(v) is dict and set(v)=={'args','kwargs'})
                request=v if op in KEEP_REQUEST else None
                if op=='retained_head_forward':request={'owner_identity':v['args'][0]['identity'],'tape_identity':v['args'][1]['identity'],'features':v['args'][1]['output']}
                if op=='decode':
                    check('complete codec request:'+name,len(v['args'])==2 and type(v['args'][0]) is int and 0<=v['args'][0]<4 and type(v['args'][1]) is bytes)
                    request={'mode':v['args'][0],'payload_sha256':hashlib.sha256(v['args'][1]).hexdigest()}
                if op=='serialize':request={'mode':v['args'][0],'values_digest':digest(v['args'][1])}
                requests[cid]={'operation':op,'parent':c['parent'],'name':name,'frame':seq,'request':request}
            elif role=='actual_return_before_any_assert':
                check('unique complete return:'+name,cid in requests and cid not in returned and requests[cid]['operation']==op and requests[cid]['parent']==c['parent'] and name=='call_%06d_return'%cid)
                returned[cid]={'operation':op,'name':name,'frame':seq}
                if op in KEEP_RETURN:selected.setdefault(op,[]).append({'id':cid,'name':name,'frame':seq,'request':requests[cid]['request'],'value':v})
                if op=='head_endpoint_generate':
                    head_returns.append({'name':name,'frame':seq,'control_tree':v['control_tree']['identity'],'owner':v['owner']['identity'],'generation_identity':v['generation_identity'],'tapes':{p:{k:t[k] for k in ('owner_identity','features','raws','outputs','identity')} for p,t in v['head_tapes'].items()},'emitted':v['emitted']})
                if op=='retained_head_forward':head_inputs.append({'request':requests[cid]['request'],'return':v})
                if op=='serialize':serialized.append({'name':name,'frame':seq,'bytes':v,'request':requests[cid]['request']})
                if op=='decode' and requests[cid]['request'] is not None:
                    h=requests[cid]['request']['payload_sha256'];decoded_payloads.setdefault(h,[]).append({'frame':seq,'name':name,'mode':requests[cid]['request']['mode'],'returned_inert_digest':digest(v)})
                r=finalindex['calls'][str(cid)]
                check('returned and durable indexed:'+name,r['capture']==name and r['operation']==op and r['frame_sequence']==seq and r['recorded'] is True and r['durable'] is True)
            else:check('no other call role:'+name,False)
            ledger.append({'name':name,'frame':seq,'id':cid,'parent':c['parent'],'operation':op,'role':role})
        else:
            check('declared callback or major:'+name,name in cbnames or name in loc['major'])
            if name in cbnames:
                if cbnames[name]=='native_original':native.append({'name':name,'frame':seq,'value':v})
                elif cbnames[name] in ('alignment_stage','pure_DP_stage'):dp.append({'name':name,'frame':seq,'label':cbnames[name],'value':v})
            if name in loc['major']:snapshots[name]=v
    check('all distinct calls accounted',set(requests)==set(returned)==set(finalindex['actual_returned_ids'])==set(finalindex['recorded_ids'])==set(finalindex['durable_ids']) and len(returned)==1063 and dict(Counter(v['operation'] for v in returned.values()))==expected)
    native_requests={};native_returns={};scalar_requests=[];scalar_returns=[];term=[]
    for row in native:
        v=row['value'];op=v['operation'];phase=v['phase']
        if op=='native_numeric':
            q=v['sequence'];raw=bytes.fromhex(v['raw_hex']);check('native complete line:'+row['name'],raw.endswith(b'\n') and b'\r' not in raw)
            if phase=='request':
                check('native request original hash:'+row['name'],q not in native_requests and hashlib.sha256(raw[:-1]).hexdigest()==v['request_sha256']);native_requests[q]=v
            elif phase=='returned':
                a=raw[:-1].decode('ascii').split('\t')
                check('native exact pair:'+row['name'],q in native_requests and q not in native_returns and hashlib.sha256(raw).hexdigest()==v['return_sha256'] and a[:4]==['OK',str(q),v['command'],native_requests[q]['request_sha256']] and a[-1]=='DENY_ALL');native_returns[q]=v
            else:check('no native exception',False)
        if op=='native_c0_scalar':
            check('only completed scalar phases:'+row['name'],phase in ('request','returned'))
            (scalar_requests if phase=='request' else scalar_returns).append(v)
        if op=='native_worker_terminal':term.append(v)
    check('40 fresh native primal pairs',set(native_requests)==set(native_returns)==set(range(1,43)) and [native_requests[i]['command'] for i in range(1,43)]==['HELLO']+['LINEARIZE']*40+['QUIT'])
    check('all80 scalar callbacks and terminal',len(scalar_requests)==len(scalar_returns)==40 and len(term)==1 and term[0]==old['native_terminal'] and term[0]['exit_code']==0 and term[0]['failed'] is False and term[0]['contexts']==40 and term[0]['commands']==42 and term[0]['stdout_tail_hex']==term[0]['stderr_hex']=='')
    handles=[dict(x['step']['native_primal'])['handle'] for x in scalar_returns]
    check('40 distinct actual handles',len(set(handles))==40 and all(native_requests[h]['command']=='LINEARIZE' for h in handles))
    final=snapshots[loc['complete_result']]
    check('complete final result locator',old['complete_result_capture']==dict(name=loc['complete_result'],**oldpins[loc['complete_result']]) and final['status']=='PASSED' and final['original_G_status']=='FAILED' and final['new_target_source_reads']==final['new_encoder_rollout_VJP_FD']==0)
    check('original raw frames unchanged',record(root/'RETURNS.frames',LIMITS['file_cap'])==before)
    save(out/'COMPLETE_GRAPH_VISITS.json',{'all2353_complete_graphs_decoded':True,'fixed_visit_cap':4_000_000,'fixed_depth_cap':256,'max_actual_visits':max(v['descriptor_visits'] for v in graph_counts.values()),'graphs':graph_counts})
    save(out/'CAPTURE_IDENTITIES.json',pins);save(out/'ACTUAL_CALL_LEDGER.json',{'calls':ledger,'events':events,'actual_count':1063,'frame_identity':before})
    save(out/'NATIVE_CALLBACK_ORIGINALS.words.json',{'original_authority':{'path':str(root/'RETURNS.frames'),**before},'derived_exact_word_projection':True,'rows':words(native)})
    save(out/'ALIGNMENT_AND_PURE_ORIGINALS.words.json',{'derived_exact_word_projection':True,'rows':words(dp)})
    return {'selected':selected,'snapshots':snapshots,'head_returns':head_returns,'head_inputs':head_inputs,'serialized':serialized,'decoded_payloads':decoded_payloads,'final':final,'pins':pins,'frame_identity':before,'close':close,'scalar_returns':scalar_returns,'capture_count':2353,'frames':2355,'events':2,'groups':len(close['groups'])}
