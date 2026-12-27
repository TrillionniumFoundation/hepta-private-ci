"""Every graph, then bounded projections. No opaque scientific object import."""
import hashlib,json
from collections import Counter
from actor72_io import read,save,record
from actor72_support import digest
from n4_return_reader import read_captures,read_events
from n4_return_pack import scan_log,admit_group_checkpoint
from tba_typed import count_capture_nodes,decode_capture
from tba_words import inert_digest,arrays,words,same
from tba_contract import SCIENCE,COMPLETE,NAMES

KEEP={'original_owner_restore','original_kernel_restore','original_owner_file','original_owner_array',
 'new_zero_T_owner','new_T_candidate_owner','bounded_T_LP_matrix','bounded_T_LP','exact_T_margin_check',
 'finite_text_alignment','text_distance_reference','fresh_T_native_C0','T_action_CE','T_moment_log',
 'T_path_CE','T_path_exp','T_context_CE','fresh_hard_moment_exp','finite_full_objective_menu',
 'target_descriptor_read','target_payload_read','target_decode_entry','training_text_release',
 'complete_scoring_release','actual_joint_hard_score','codec_serialize','codec_quality','codec_joint_quality',
 'input_packet_admit'}
REQUEST_KEEP={'bounded_T_LP_matrix','bounded_T_LP','exact_T_margin_check','finite_text_alignment',
 'text_distance_reference','fresh_T_native_C0','T_action_CE','T_moment_log','T_path_CE','T_path_exp',
 'T_context_CE','fresh_hard_moment_exp','target_descriptor_read','target_payload_read','target_decode_entry',
 'training_text_release','complete_scoring_release'}

def audit(admitted,out,check,gate,protocol):
    root=SCIENCE/'records';rows=admitted['rows'];close=rows['CLOSE_RETURN.original.json']
    before=record(root/'RETURNS.frames',768<<20)
    check('original full closed journal',before=={k:close['file'][k] for k in ('bytes','sha256')} and json.loads(read(root/'GROUP_CLOSE.json',1<<20))==close==rows['CLOSE_PREFIX.original.json'])
    idx=scan_log(root/'RETURNS.frames',acknowledged_groups=admit_group_checkpoint(close))
    names=tuple(idx['captures']);loc=rows['CAPTURE_LOCATORS.json'];expected=protocol['named_calls']
    check('3063 captures 2 events 3065 frames',len(names)==3063 and len(idx['events'])==2 and idx['frame_count']==3065 and idx['bytes']==before['bytes'] and idx['sha256']==before['sha256'] and set(names)==set(loc['names']) and loc['complete_result']==COMPLETE)
    check('all ACK no pending tail',close['status']=='ACKNOWLEDGED_COMPLETE' and close['error'] is None and close['storage_failed'] is False and close['captures_recorded']==close['captures_durable']==3063 and close['events_recorded']==close['events_durable']==2 and close['frontier']['completed_frames']==close['frontier']['durable_frames']==3065 and close['frontier']['pending_complete_frames']==[] and close['frontier']['open_frame'] is None and close['frontier']['poisoned'] is False and close['pending_capture_names']==[] and close['pending_content_records']==close['pending_array_cache_entries']==close['failed_frames_recorded']==close['failed_frames_durable']==0)
    counts=rows['ACTUAL_COUNTS.json']['counts'];wanted={'T_v2:'+k:{'requested':v,'attempted':v,'returned':v,'failed':0,'refused_before_call':0} for k,v in expected.items()}
    check('1208 actual recorded durable',counts['calls']==wanted and all(counts[k]==1208 for k in ('actual_returned_calls','recorded_return_calls','durable_return_calls')) and not any(counts[k] for k in ('logging_errors','pending_return_ids','open_call_ids','actual_returned_without_complete_capture_ids')))
    finalindex=rows['FINAL_RETURN_INDEX.original.json'];events=list(read_events(root))
    check('complete final events',[v['tag'] for v in events]==['final_actual_counts','complete_return_index'])
    save(out/'COMPLETE_ORIGINAL_EVENTS.json',events)
    requests={};returns={};selected={};snapshots={};pins={};native=[];ledger=[];owners={};visits={};array_pins={};all_returns={};snap_labels=Counter()
    def apin(a):
        token=id(a)
        if token not in array_pins:array_pins[token]=(a,{'dtype':a.dtype.str,'shape':list(a.shape),'bytes':a.nbytes,'sha256':hashlib.sha256(a.tobytes()).hexdigest()})
        return array_pins[token][1]
    def owner_walk(v):
        stack=[v];seen=set()
        while stack:
            x=stack.pop()
            if type(x) not in (dict,tuple,list):continue
            if id(x) in seen:continue
            seen.add(id(x))
            if type(x) is dict:
                if '__retained_class__' in x and all(k in x for k in ('input_weights','head_owner','initial_weights','readout_weights','actor_mass')):
                    a=arrays(x);desc={k:apin(a[k]) for k in NAMES};key=json.dumps(desc,sort_keys=True)
                    owners.setdefault(x['identity'],{})[key]=desc
                stack.extend(x.values())
            else:stack.extend(x)
    for sequence,(name,cap) in enumerate(read_captures(root,names),1):
        gate();m=cap['manifest']
        try:
            visits[name]=count_capture_nodes(cap);value=decode_capture(cap,actual_actor24_classes=False);fp=inert_digest(value)
            owner_walk(value)
        except BaseException as e:
            save(out/'TYPED_FAILURE_FRONTIER.json',{'capture':name,'capture_sequence':m['capture_sequence'],'complete_before':sequence-1,'error':{'type':type(e).__name__,'message':str(e)},'graph_counts':visits});raise
        pin={'manifest_sha256':m['frame']['manifest_sha256'],'frame_sha256':m['frame']['sha256'],'frame_sequence':m['frame_sequence'],'capture_sequence':m['capture_sequence'],'inert_value_digest':fp}
        check('actual complete capture '+name,m['name']==name and m['capture_sequence']==sequence and m['frame_sequence']==sequence)
        pins[name]=pin;c=m['computation_returned']
        if c is not None:
            op=c['operation'];cid=c['id'];role=c['role']
            check('frozen call phase '+name,c['phase']=='T_v2' and op in expected)
            if role=='before_actual_call':
                check('unique original request '+name,cid not in requests and name=='call_%06d_request'%cid and type(value) is dict and set(value)=={'args','kwargs'})
                args=value['args'];projection={'args_digests':tuple(inert_digest(v) for v in args),'kwargs_digest':inert_digest(value['kwargs'])}
                if op in REQUEST_KEEP:projection['value']=value
                if op=='codec_serialize':projection.update(mode=args[0],values_digest=digest(args[1]))
                if op=='codec_decode':projection.update(mode=args[0],payload_sha256=hashlib.sha256(args[1]).hexdigest())
                if op=='codec_quality':projection.update(mode=args[0],actual_digest=digest(args[1]),target_digest=digest(args[2]))
                if op=='codec_joint_quality':projection['qualities']=tuple(args[0])
                if op=='actual_joint_hard_score':projection.update(packet=args[0]['identity'],emission=digest(args[1]),targets=digest(args[2]))
                requests[cid]={'name':name,'frame':sequence,'operation':op,'parent':c['parent'],'projection':projection}
            elif role=='actual_return_before_any_assert':
                check('unique original return '+name,cid in requests and cid not in returns and requests[cid]['operation']==op and requests[cid]['parent']==c['parent'] and name=='call_%06d_return'%cid)
                entry={'id':cid,'name':name,'frame':sequence,'parent':c['parent'],'operation':op,'digest':fp,'request':requests[cid]['projection']}
                if op in KEEP:entry['value']=value
                if op=='codec_decode':entry['decoded_digest']=digest(value)
                returns[cid]=entry;selected.setdefault(op,[]).append(entry);all_returns.setdefault(fp,[]).append(name)
                r=finalindex['calls'][str(cid)]
                check('returned durable indexed '+name,r['capture']==name and r['operation']==op and r['frame_sequence']==sequence and r['recorded'] is True and r['durable'] is True)
            else:check('only two actual call roles '+name,False)
            ledger.append({'name':name,'frame':sequence,'id':cid,'operation':op,'role':role,'parent':c['parent']})
        else:
            label=name.split('_',2)[2];snap_labels[label]+=1
            if label=='native_original':native.append({'name':name,'frame':sequence,'value':value})
            if name==COMPLETE or label in ('actual_experiment_bindings','actual_solver_CSR','INITIAL_GENERATION_certificate','FINAL_GENERATION_certificate') or label.startswith(('complete_T_objective_','complete_shared_T_training','complete_strong_direct_T_training')):snapshots[name]=value
    check('all original call ids',set(requests)==set(returns)==set(finalindex['actual_returned_ids'])==set(finalindex['recorded_ids'])==set(finalindex['durable_ids']) and len(returns)==1208 and dict(Counter(v['operation'] for v in returns.values()))==expected)
    check('647 original snapshots',sum(snap_labels.values())==647 and len(native)==39 and len(pins)==3063)
    nreq={};nret={};sreq=[];sret=[];terminal=[]
    for row in native:
        v=row['value'];op=v['operation'];phase=v.get('phase')
        if op=='native_numeric':
            q=v['sequence'];raw=bytes.fromhex(v['raw_hex']);check('native complete LF '+row['name'],raw.endswith(b'\n') and b'\r' not in raw)
            if phase=='request':check('native request original '+row['name'],q not in nreq and hashlib.sha256(raw[:-1]).hexdigest()==v['request_sha256']);nreq[q]=v
            elif phase=='returned':
                cols=raw[:-1].decode('ascii').split('\t');check('native exact response '+row['name'],q in nreq and q not in nret and hashlib.sha256(raw).hexdigest()==v['return_sha256'] and cols[:4]==['OK',str(q),v['command'],nreq[q]['request_sha256']] and cols[-1]=='DENY_ALL');nret[q]=v
            else:check('no native request failure',False)
        elif op=='native_c0_scalar':
            check('native scalar completed phase '+row['name'],phase in ('request','returned'))
            (sreq if phase=='request' else sret).append(v)
        elif op=='native_worker_terminal':terminal.append(v)
    check('only HELLO eight LINEARIZE QUIT',set(nreq)==set(nret)==set(range(1,11)) and [nreq[i]['command'] for i in range(1,11)]==['HELLO']+['LINEARIZE']*8+['QUIT'])
    check('eight completed scalar pairs and terminal',len(sreq)==len(sret)==8 and len(terminal)==1 and terminal[0]['exit_code']==0 and terminal[0]['failed'] is False and terminal[0]['contexts']==8 and terminal[0]['commands']==10 and terminal[0]['stdout_tail_hex']==terminal[0]['stderr_hex']=='')
    handles=[dict(v['step']['native_primal'])['handle'] for v in sret]
    check('eight unique actual handles',len(set(handles))==8 and all(nreq[h]['command']=='LINEARIZE' for h in handles))
    final=snapshots[COMPLETE]
    check('complete final inert study',final['schema']=='ndu.text-block.actual-study.v2' and final['base_original_words_unchanged'] is True and final['new_target_body_reads']==8 and final['native_scalar_forward_count']==8 and final['new_encoder_VJP_FD_oldtest_compile']==0 and final['automatic_adoption'] is False)
    check('exact original journal unchanged',record(root/'RETURNS.frames',768<<20)==before)
    save(out/'COMPLETE_GRAPH_VISITS.json',{'all3063_complete_graphs_decoded':True,'graphs':visits,'max_actual_visits':max(v['descriptor_visits'] for v in visits.values()),'bound':{'visits':4_000_000,'depth':256}})
    save(out/'CAPTURE_IDENTITIES.json',pins);save(out/'ACTUAL_CALL_LEDGER.json',{'calls':ledger,'snapshot_labels':dict(snap_labels),'frame_identity':before})
    save(out/'ORIGINAL_OWNER_OCCURRENCES.json',{'all_original_graphs_inspected':True,'variants':{k:list(v.values()) for k,v in owners.items()}})
    save(out/'NATIVE_CALLBACK_ORIGINALS.words.json',{'original_authority':{'path':str(root/'RETURNS.frames'),**before},'rows':words(native)})
    return {'selected':selected,'requests':requests,'returns':returns,'snapshots':snapshots,'pins':pins,'final':final,'close':close,'frame_identity':before,'scalar_returns':sret,'owners':owners,'all_return_digests':all_returns,'events':events,'original_graphs':3063}
