"""One original-profile BP4 Actor capture at each frozen854 row; no optimizer."""
from pathlib import Path
import gzip,hashlib,io,json,os,resource,sys,tarfile,time,traceback

COUNTS={k:0 for k in ('source_reads','original_file_reads','input_final_rechecks','world_archives_read',
 'world_content_pins_verified','worlds_completed','new_Actor_calls_started','new_Actor_calls_completed',
 'head_tanh_calls_observed','hidden_rows_captured','saved_output_field_bitchecks','saved_BP4_action_checks',
 'new_required_action_changes_from_BP4','old_H_rows_reused','combined_alias_rows','exact_alias_groups',
 'exact_alias_duplicate_groups','exact_alias_conflict_groups','new_head_forward_completed',
 'new_value_DP','new_Boolean_DP','new_support_traversal','new_optimizer','new_backward','new_HIA_native',
 'new_entropy','new_worlds','new_weight_edit','new_checkpoint','new_per_state_policy_choices')}
LEDGER=[];OUTPUTS=[]

def need(ok,label):
    if not ok:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def stable_read(path,pin,role):
    p=Path(path);need(p.is_absolute() and p.is_file() and not p.is_symlink(),'regular absolute '+role)
    a=p.stat();raw=p.read_bytes();b=p.stat();stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(a)==stamp(b) and (len(raw),sha(raw))==(pin['bytes'],pin['sha256']),'immutable complete '+role)
    LEDGER.append({'path':str(p),'bytes':len(raw),'sha256':sha(raw),'role':role,'version':list(stamp(b))});return raw
def save_blob(name,raw):
    rel=Path(name);need(not rel.is_absolute() and '..' not in rel.parts,'contained evidence path')
    need(len(raw)<=16<<20 and sum(p['bytes'] for p in OUTPUTS)+len(raw)<=64<<20,'bounded evidence')
    p=OUT/rel;p.parent.mkdir(parents=True,exist_ok=True);temp=p.with_name(p.name+'.partial')
    with temp.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.link(temp,p);temp.unlink();fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    pin={'path':name,'bytes':len(raw),'sha256':sha(raw)};OUTPUTS.append(pin);return pin
def save(name,value):return save_blob(name,canonical(value)+b'\n')
def save_npz(name,**arrays):
    stream=io.BytesIO();np.savez_compressed(stream,**arrays);return save_blob(name,stream.getvalue())
def eq(a,b):
    a=np.asarray(a);b=np.asarray(b)
    return a.shape==b.shape and a.dtype==b.dtype==np.dtype('float64') and a.tobytes(order='C')==b.tobytes(order='C')

class Reader:
    def __init__(self,root,pins):self.root=Path(root);self.pins=pins
    def raw(self,rel):
        p=Path(rel);need(not p.is_absolute() and '..' not in p.parts and rel in self.pins,'declared original role')
        COUNTS['original_file_reads']+=1;return stable_read(self.root/p,self.pins[rel],'original '+rel)
    def obj(self,rel):
        b=self.raw(rel);return json.loads(gzip.decompress(b) if rel.endswith('.gz') else b)

def world_arrays(raw,item):
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
        entries=t.getmembers();names=[x.name for x in entries]
        need(len(names)==len(set(names))==6 and all(x.isfile() and x.size<=16<<20 for x in entries),'complete bounded six-member world')
        pins=json.loads(t.extractfile('WORLD_CONTENT_MANIFEST.json').read())['files'];by={x['path']:x for x in pins}
        need(len(by)==len(pins)==5 and set(names)==set(by)|{'WORLD_CONTENT_MANIFEST.json'},'complete content manifest')
        data={}
        for name,pin in by.items():
            b=t.extractfile(name).read();need((len(b),sha(b))==(pin['bytes'],pin['sha256']),'original content pin')
            COUNTS['world_content_pins_verified']+=1
            if name in ('INPUTS.private.json.gz','FULL_FORWARD.private.npz','WORLD_RESULT.private.json'):data[name]=b
    need(by['INPUTS.private.json.gz']==item['original_INPUTS'] and by['FULL_FORWARD.private.npz']==item['original_FULL_FORWARD'],'selector binds original input and forward bytes')
    world=json.loads(gzip.decompress(data['INPUTS.private.json.gz']));report=json.loads(data['WORLD_RESULT.private.json'])
    need(set(world)=={'public','states','masks','root','raw_laws'},'same complete original input schema')
    n=item['states'];need(0<n<=1035 and len(world['states'])==len(world['masks'])==n and world['root']==item['root']==report['root'],'same indexed state domain')
    need(report['signature_sha256']==item['signature_sha256'] and report['split']==item['split'] and report['index']==item['index'],'same physical world')
    expected={'legal_masks','common_mass','common_bank'}|{a+'__'+k for a in ('parent','robust_f32','matched_bp4_f32','new_direct_f32','new_autograd_f32') for k in ('q','belief','logit','actions')}
    requested=('legal_masks','common_mass','common_bank','matched_bp4_f32__q','matched_bp4_f32__belief','matched_bp4_f32__logit','matched_bp4_f32__actions')
    with np.load(io.BytesIO(data['FULL_FORWARD.private.npz']),allow_pickle=False) as z:
        need(set(z.files)==expected and len(z.files)==len(expected),'exact old forward roles')
        arrays={k:z[k] for k in requested}
    specs={'legal_masks':((n,6),np.dtype('bool')),'common_mass':((n,33),np.dtype('float64')),'common_bank':((n,9),np.dtype('float64')),
      'matched_bp4_f32__q':((n,6),np.dtype('float64')),'matched_bp4_f32__belief':((n,),np.dtype('float64')),
      'matched_bp4_f32__logit':((n,),np.dtype('float64')),'matched_bp4_f32__actions':((n,),np.dtype('uint8'))}
    need(all(arrays[k].shape==shape and arrays[k].dtype==dtype for k,(shape,dtype) in specs.items()),'original complete array formats')
    need(arrays['legal_masks'].tobytes()==np.asarray(world['masks'],bool).tobytes(),'same complete legal masks')
    need(sha(arrays['matched_bp4_f32__actions'].tobytes())==item['original_BP4_policy_sha256'],'same original saved BP4 policy')
    COUNTS['world_archives_read']+=1;return world,arrays

def load_old(p,net,payload):
    pin=p['old1387'];raw=stable_read(pin['path'],pin,'reused old1387 H/q/mask/target')
    prepin=p['old_preflight_result'];pre=json.loads(stable_read(payload/prepin['path'],prepin,'old1387 prior preflight result'))
    need(pre['status']=='COMPLETE_SAVED_CLOSURE_PREFLIGHT' and pre['protected_states']==1387
         and pre['policy_star_sha256']==p['old_pi_star_sha256'],'qualified old closure proof reference')
    artifact=next(x for x in pre['artifacts'] if x['path']=='PROTECTED_INPUTS.private.npz')
    need((artifact['bytes'],artifact['sha256'])==(pin['bytes'],pin['sha256']),'original preflight binds same NPZ')
    specs={'hidden49':((1387,49),'<f8'),'BP4_q':((1387,6),'<f8'),'masks':((1387,6),'|b1'),
      'desired_actions':((1387,),'|u1'),'global_ids':((1387,),'<i8'),'world_indices':((1387,),'<i4'),
      'local_states':((1387,),'<i4'),'comparison_rows':((3423,5),'<i4'),'reference_head':((4,49),'<f8'),'target_position':((),'<i8')}
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        need(set(z.files)==set(specs) and len(z.files)==len(specs),'complete old NPZ roles');old={k:z[k] for k in specs}
    need(all(old[k].shape==shape and old[k].dtype==np.dtype(dtype) for k,(shape,dtype) in specs.items()),'same original typed old rows')
    head=np.c_[np.asarray(net['w2'],np.float64),np.asarray(net['b2'],np.float64)]
    need(eq(head,old['reference_head']),'old1387 reference head equals this full BP4 checkpoint')
    need(np.isfinite(old['hidden49']).all() and np.isfinite(old['BP4_q']).all() and np.all(np.abs(old['hidden49'])<=1)
         and np.all(old['hidden49'][:,48].view(np.uint64)==0x3ff0000000000000),'qualified finite old H/bias')
    need(len(set(zip(old['world_indices'].tolist(),old['local_states'].tolist())))==1387
         and np.all((old['world_indices']>=0)&(old['world_indices']<161)) and np.all(old['local_states']>=0),'unique old indexed rows')
    need(np.all(old['desired_actions']<6) and all(old['masks'][i,int(a)] for i,a in enumerate(old['desired_actions'])),'old targets legal')
    COUNTS['old_H_rows_reused']=1387;return old

def combine_and_alias(old,new,refs):
    n=2241
    joined={k:np.concatenate((old[k],new[k]),axis=0) for k in
        ('hidden49','BP4_q','masks','desired_actions','world_indices','local_states','global_ids')}
    joined['domain']=np.r_[np.zeros(1387,np.uint8),np.ones(854,np.uint8)]
    joined['reference_head']=old['reference_head'];joined['old1387_target_position']=old['target_position']
    need(joined['hidden49'].shape==(n,49) and joined['BP4_q'].shape==(n,6),'exact combined2241 rows')
    allrefs=[{'domain':'design161','world_index':int(old['world_indices'][i]),'state':int(old['local_states'][i]),
              'global_state':int(old['global_ids'][i])} for i in range(1387)]+refs
    groups={};minimum_power=0
    for i in range(n):
        mask=joined['masks'][i];q=joined['BP4_q'][i];h=joined['hidden49'][i]
        need(np.isfinite(h).all() and np.all(np.abs(h)<=1) and h[48].view(np.uint64)==0x3ff0000000000000,'finite real H49/bias')
        need(np.isfinite(q).all() and np.all(np.abs(q[[0,4,5]])<=1) and q[0]==0,'finite fixed terminal score domain')
        key=h.tobytes()+mask.tobytes()+q[[0,4,5]].tobytes()
        groups.setdefault(key,[]).append(i)
        for word in h.view(np.uint64).tolist():
            if word&0x7fffffffffffffff:
                exponent=(word>>52)&2047;minimum_power=min(minimum_power,-1074 if exponent==0 else exponent-1075)
    duplicates=[];conflicts=[]
    for key,ids in groups.items():
        if len(ids)==1:continue
        required=sorted({int(joined['desired_actions'][i]) for i in ids})
        row={'exact_key_sha256':sha(key),'required_actions':required,'members':[
          dict(allrefs[i],combined_row=i,desired_action=int(joined['desired_actions'][i])) for i in ids]}
        duplicates.append(row)
        if len(required)>1:conflicts.append(row)
    COUNTS['combined_alias_rows']=n;COUNTS['exact_alias_groups']=len(groups)
    COUNTS['exact_alias_duplicate_groups']=len(duplicates);COUNTS['exact_alias_conflict_groups']=len(conflicts)
    arrays_pin=save_npz('COMBINED2241_PROTECTED_INPUTS.private.npz',**joined)
    refs_pin=save('COMBINED2241_ROW_IDENTITIES.json',{'domain_codes':{'0':'design161','1':'fresh128'},'rows':allrefs})
    alias_pin=save('EXACT_ALIAS_DIAGNOSIS.json',{'schema':'hepta.closed2241-exact-head-input-alias.v1',
       'key':'H49 binary64 words + six Boolean mask bytes + fixed q[0,4,5] binary64 words',
       'rows':n,'unique_keys':len(groups),'duplicate_groups':duplicates,'conflict_groups':conflicts,
       'no_exact_alias_conflict':not conflicts,'minimum_nonzero_H_raw_dyadic_power':minimum_power,
       'all_finite_F32_products_and_sums_on_normal_F64_grid_sufficient_condition':minimum_power>=-873,
       'claim_scope':'Exact fixed-input/shared-score semantics necessary obstruction only. No linear, box, rounding-margin or root-objective infeasibility proof.',
       'original_Actor_or_any_optimizer_called_by_alias_analysis':False})
    return arrays_pin,refs_pin,alias_pin,not conflicts,minimum_power

def execute(p,payload):
    global np
    for pin in p['source_files']:
        stable_read(payload/'source'/pin['path'],pin,'frozen execution source');COUNTS['source_reads']+=1
    imported={}
    for role,pin in p['declarations'].items():imported[role]=stable_read(payload/pin['path'],pin,'frozen declaration '+role)
    selector=json.loads(imported['selector']);sr=json.loads(imported['selector_result']);sp=json.loads(imported['selector_protocol']);si=json.loads(imported['selector_inputs']);receipt=json.loads(imported['selector_execution_receipt'])
    need(sha(imported['selector'])==sr['selector']['sha256'] and sr['status']=='COMPLETE_SAVED_SUPPORT_SELECTOR_FROZEN'
         and sr['future_new_H_Actor_rows']==854 and sr['future_total_protected_state_rows_before_alias_check']==2241,'complete prior854 selector result')
    need(selector['protocol_sha256']==sr['protocol_sha256']==receipt['protocol_sha256']==sha(imported['selector_protocol'])
         and receipt['exit_code']==0 and selector['input_manifest_sha256']==sha(imported['selector_inputs']),'complete selector source and execution binding')
    need(selector['concatenated_world_order_uint8_policy_sha256']==p['target_policy_sha256']
         and selector['counts_at_freeze']['selected_total_rows']==854 and selector['counts_at_freeze']['selected_SQ_rows']==136
         and selector['counts_at_freeze']['selected_BP4_rows']==718,'same frozen target policy and scope')
    need(selector['old161_reference_to_reuse_without_new_Actor']['sha256']==p['old1387']['sha256'],'same old1387 reuse')
    master=json.loads(imported['original_master']);pins={x['path']:x for x in master['files']}
    need(len(pins)==len(master['files'])==353 and master['protocol_sha256']==p['original_fresh_protocol_sha256'],'original complete353 master')
    reader=Reader(p['original_fresh_root'],pins)
    for role,pin in p['original_files'].items():need(pins[pin['path']]==pin,'original declared role belongs to master '+role)
    need(imported['original_numeric_profile']==reader.raw('NUMERIC_PROFILE_FROZEN.json'),'same original profile bytes')
    import numpy as imported_np
    import scipy
    from scipy.linalg import expm  # Load the original SciPy BLAS image; expm is never called.
    np=imported_np
    from numeric_profile import RoundingGuard,observe
    from actor_capture import actor_factory
    from f32_codec import decode_f32
    for name in ('numeric_profile','actor_capture','f32_codec','original','common','limits'):
        need(Path(sys.modules[name].__file__).resolve()==(payload/'source'/(name+'.py')).resolve(),'actual imported helper origin '+name)
    guard=RoundingGuard();profile=observe(np,scipy,guard)
    need(canonical(profile)==canonical(json.loads(imported['original_numeric_profile'])),'exact original NumPy/Python/BLAS/fenv/affinity identity')
    save('NUMERIC_PROFILE_BEFORE_CAPTURE.json',profile)
    bp4=reader.raw(p['original_files']['BP4']['path']);need(sha(bp4)==p['BP4_sha256'],'original full BP4 checkpoint')
    net=decode_f32(bp4);model=reader.obj(p['original_files']['parent_template']['path'])
    need(model['schema']=='joint-policy-v1' and model['family']=='renewal' and model['head_dimensions']==[85,48,4]
         and model['public_dimensions']==43 and model['n_grid']==31,'exact analytic renewal Actor family')
    physical_identity=sha(canonical({k:v for k,v in model.items() if k!='network'}));model['network']=net
    Actor,observer,ast_sha=actor_factory(reader,need,sha);actor=Actor(model)
    expected_network={k:np.asarray(v,np.float64) for k,v in net.items()}
    need(all(eq(actor.network[k],v) for k,v in expected_network.items()),'exact original lifted F32 network')
    old=load_old(p,net,payload)
    worlds=selector['worlds'];need(len(worlds)==128 and [w['world'] for w in worlds]==selector['world_order']==sp['world_order'],'same128 world order')
    fixed_items={w['world']:w for w in si['worlds']};need(len(fixed_items)==128,'same frozen input selection')
    hrows=[];qrows=[];maskrows=[];labels=[];worlds_idx=[];locals_=[];global_ids=[];refs=[];reports=[];offset=0
    for wi,item in enumerate(worlds):
        need(time.monotonic()-START<60,'whole capture wall60');guard.check()
        tag=item['world'];prior=fixed_items[tag];pin=item['world_archive']
        need(pin==prior['archive']==pins[pin['path']] and item['source_policy']==prior['source_policy'],'same frozen world/policy source')
        world,arrays=world_arrays(reader.raw(pin['path']),item)
        rows=item['required_rows'];ids=item['union_closure'];per=item['separate_fixed_law_closures']
        need(ids==sorted(set(ids)) and [x['state'] for x in rows]==ids and ids==sorted(set(per['independent'])|set(per['learned'])),'exact prior per-law union selector')
        need(item['root'] in ids and all(0<=i<item['states'] for i in ids),'complete bounded selector')
        local_h=[];local_q=[];local_mass=[];local_bank=[];local_belief=[];local_logit=[];local_labels=[];local_masks=[];local_old_actions=[]
        for row in rows:
            i=row['state'];mask=arrays['legal_masks'][i];state=world['states'][i];target=row['action']
            need(state['tick']==row['tick'] and sum(1<<a for a,v in enumerate(mask) if v)==row['legal_mask']
                 and 0<=target<6 and mask[target],'same frozen state/mask/legal target')
            need(COUNTS['new_Actor_calls_started']<854,'one Actor per frozen854 row budget')
            observer.last_tanh=None;before=observer.tanh_calls;guard.check();COUNTS['new_Actor_calls_started']+=1
            pred=actor.predict(world['public'],state);COUNTS['new_Actor_calls_completed']+=1;guard.check()
            hidden=observer.last_tanh;delta=observer.tanh_calls-before;COUNTS['head_tanh_calls_observed']+=delta
            need(delta==1 and isinstance(hidden,np.ndarray) and hidden.shape==(48,) and hidden.dtype==np.float64,'one passively retained original head tanh')
            COUNTS['new_head_forward_completed']+=1
            need(np.isfinite(hidden).all() and np.all(np.abs(hidden)<=1),'finite original hidden words')
            expected={'q':arrays['matched_bp4_f32__q'][i],'belief':arrays['matched_bp4_f32__belief'][i],
              'logit':arrays['matched_bp4_f32__logit'][i],'mass':arrays['common_mass'][i],'bank':arrays['common_bank'][i]}
            actual={k:np.asarray(pred[k],np.float64) for k in expected}
            for key,saved in expected.items():
                if not eq(actual[key],saved):
                    save('MISMATCH.json',{'world':tag,'state':i,'field':key,'actual_hex':[float(x).hex() for x in actual[key].reshape(-1)],
                        'saved_hex':[float(x).hex() for x in np.asarray(saved).reshape(-1)],'counts':COUNTS.copy()})
                    raise ValueError('original BP4 output word mismatch; no tolerance or substitute capture')
                COUNTS['saved_output_field_bitchecks']+=1
            need(all(np.isfinite(v).all() for v in actual.values()),'finite original saved-output domain')
            old_action=int(np.where(mask,actual['q'],-np.inf).argmax())
            need(old_action==int(arrays['matched_bp4_f32__actions'][i]),'same original BP4 first-legal action');COUNTS['saved_BP4_action_checks']+=1
            COUNTS['new_required_action_changes_from_BP4']+=old_action!=target
            h=np.concatenate((hidden,np.array([1.],np.float64)));need(h.shape==(49,),'H48 plus exact bias')
            local_h.append(h);local_q.append(actual['q']);local_mass.append(actual['mass']);local_bank.append(actual['bank'])
            local_belief.append(float(actual['belief']));local_logit.append(float(actual['logit']));local_labels.append(target);local_masks.append(mask.copy());local_old_actions.append(old_action)
            hrows.append(h);qrows.append(actual['q']);maskrows.append(mask.copy());labels.append(target);worlds_idx.append(wi);locals_.append(i);global_ids.append(offset+i)
            refs.append({'domain':'fresh128','world':tag,'world_index':wi,'state':i,'global_state':offset+i,'source_policy':item['source_policy']})
            COUNTS['hidden_rows_captured']+=1
        cap=save_npz('worlds/'+tag+'.CAPTURE.private.npz',hidden49=np.asarray(local_h,np.float64),BP4_q=np.asarray(local_q,np.float64),
             mass=np.asarray(local_mass,np.float64),bank=np.asarray(local_bank,np.float64),belief=np.asarray(local_belief,np.float64),logit=np.asarray(local_logit,np.float64),
             local_states=np.asarray(ids,np.int32),desired_actions=np.asarray(local_labels,np.uint8),masks=np.asarray(local_masks,bool),BP4_actions=np.asarray(local_old_actions,np.uint8))
        guard.check();reports.append({'world':tag,'rows':len(ids),'source_policy':item['source_policy'],'capture':cap,'all_original_BP4_output_words_equal':True})
        COUNTS['worlds_completed']+=1;offset+=item['states'];save('progress/'+tag+'.json',{'world':tag,'counts':COUNTS.copy()})
    need(offset==56392 and COUNTS['worlds_completed']==128 and COUNTS['hidden_rows_captured']==854
         and COUNTS['new_Actor_calls_started']==COUNTS['new_Actor_calls_completed']==COUNTS['head_tanh_calls_observed']==COUNTS['new_head_forward_completed']==854,'complete exactly854 real captures')
    need(COUNTS['saved_output_field_bitchecks']==4270 and COUNTS['saved_BP4_action_checks']==854,'all five output fields and original actions verified')
    need(all(eq(actor.network[k],v) for k,v in expected_network.items())
         and sha(canonical({k:v for k,v in model.items() if k!='network'}))==physical_identity,'unchanged network and physical model during capture')
    guard.check();after=observe(np,scipy,guard);need(canonical(after)==canonical(profile),'exact original numerical profile unchanged')
    save('NUMERIC_PROFILE_AFTER_CAPTURE.json',after)
    unique={x['path']:{k:x[k] for k in ('bytes','sha256')} for x in LEDGER}
    for path,pin in unique.items():stable_read(path,pin,'final unchanged input');COUNTS['input_final_rechecks']+=1
    new={'hidden49':np.asarray(hrows,np.float64),'BP4_q':np.asarray(qrows,np.float64),'masks':np.asarray(maskrows,bool),
        'desired_actions':np.asarray(labels,np.uint8),'world_indices':np.asarray(worlds_idx,np.int32),
        'local_states':np.asarray(locals_,np.int32),'global_ids':np.asarray(global_ids,np.int64)}
    need(new['hidden49'].shape==(854,49) and len(set(zip(worlds_idx,locals_)))==854,'new distinct frozen H rows')
    fresh_pin=save_npz('FRESH854_CAPTURE_INPUTS.private.npz',**new)
    capture_freeze=save('H_CAPTURE_FROZEN.json',{'schema':'hepta.frozen854-real-BP4-capture.v1',
       'protocol_sha256':PROTOCOL_SHA,'selector_sha256':sha(imported['selector']),'BP4_sha256':sha(bp4),
       'original_Actor_AST_sha256':ast_sha,'physical_template_identity':physical_identity,
       'fresh854_inputs':fresh_pin,'worlds':reports,'counts_before_alias_analysis':COUNTS.copy(),
       'all_original_BP4_output_words_equal':True,'all_original_BP4_actions_equal':True,
       'exact_original_numeric_profile_pass':True,'new_hidden_rows_have_no_old_H49_to_compare_against':True})
    combined,row_ids,aliases,no_conflict,min_power=combine_and_alias(old,new,refs)
    return {'schema':'hepta.closed854-real-H-capture-result.v1','status':'COMPLETE_ORIGINAL_PROFILE_CAPTURE_AND_ALIAS_DIAGNOSTIC',
        'counts':COUNTS.copy(),'capture_freeze':capture_freeze,'fresh_inputs':fresh_pin,'combined2241_inputs':combined,
        'row_identities':row_ids,'exact_alias_diagnosis':aliases,'no_exact_alias_conflict':no_conflict,
        'all_original_BP4_output_words_equal':True,'exact_original_numeric_profile_pass':True,
        'original_Actor_AST_sha256':ast_sha,'minimum_nonzero_H_raw_dyadic_power':min_power,
        'shared_Q147_feasibility_or_optimality_proved':False,'target_policy_already_implemented_claim':False,
        'new_checkpoint_or_generalization_evidence':False,'live_model_mutated':False,
        'scope':'854 new real BP4 Actor forwards, original numerical identity; old1387 H reused. Exact alias test is a necessary-condition diagnostic, not weight synthesis.'}

def entry(p,payload,protocol_sha):
    global OUT,START,PROTOCOL_SHA
    START=time.monotonic();cpu=time.process_time();PROTOCOL_SHA=protocol_sha
    OUT=Path(p['execution_root'])/'output';OUT.mkdir(parents=False,exist_ok=False)
    save('CLAIM.json',{'protocol_sha256':protocol_sha,'automatic_retry':False,'counts':COUNTS.copy()});code=1
    try:
        need(resource.getrlimit(resource.RLIMIT_CPU)==(30,30) and resource.getrlimit(resource.RLIMIT_AS)==(536870912,536870912),'shared hard capture process budget')
        need(sorted(os.sched_getaffinity(0))==list(range(48)),'original Actor affinity0..47; not a one-physical-core claim')
        need(sys.flags.isolated==1 and sys.dont_write_bytecode,'isolated no-bytecode original venv execution')
        result=execute(p,payload);code=0
    except BaseException as e:
        result={'schema':'hepta.closed854-real-H-capture-result.v1','status':'FAILED_PRESERVED_NO_RETRY',
           'error':repr(e),'traceback':traceback.format_exc(),'counts':COUNTS.copy(),
           'partial_completed_counts_are_lower_bounds':True,'automatic_retry':False,'no_new_candidate_checkpoint':True}
    result.update(protocol_sha256=protocol_sha,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-START,
                  maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    pin=save('RESULT.json',result);save('READ_LEDGER.json',{'files':LEDGER});save('OUTPUT_MANIFEST.json',{'files':OUTPUTS.copy()})
    print(json.dumps({'status':result['status'],'result_sha256':pin['sha256'],'counts':COUNTS,
                     'wall_seconds':result['wall_seconds']},sort_keys=True),flush=True);return code

if __name__=='__main__':raise RuntimeError('Only the separately reviewed original-platform launcher may call entry.')
