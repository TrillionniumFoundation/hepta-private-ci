"""Prescribed SQ17 + saved BP4_111 root supports; no value or model evaluation."""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,io,json,math,os,resource,struct,sys,tarfile,time,traceback,zipfile

LAWS=('independent','learned')
ARMS=('parent','robust_f32','matched_bp4_f32','new_direct_f32','new_autograd_f32')
COUNTS={k:0 for k in ('input_files_read','input_final_rechecks','outer_archives_read',
 'inner_archives_verified','world_archives_read','world_inner_files_verified','worlds_decoded',
 'states_decoded','saved_action_legality_checks','saved_root_value_checks','SQ_closure_reuses',
 'BP4_support_passes','BP4_support_state_visits','BP4_support_edge_visits',
 'BP4_positive_edge_visits','prescribed_policy_vectors_materialized','policy_words_materialized',
 'selected_SQ_rows','selected_BP4_rows','selected_total_rows','new_Actor','new_head','new_H',
 'new_value_DP','new_Boolean_DP','new_optimizer','new_backward','new_native','new_entropy',
 'new_worlds','new_weight_edit','new_per_state_policy_choices')}
LEDGER=[];OUTPUTS=[]

def need(ok,label):
    if not ok:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def stable_pin(pin):
    p=Path(pin['path']);need(p.is_absolute() and p.is_file() and not p.is_symlink(),'regular absolute source')
    a=p.stat();b=p.read_bytes();z=p.stat()
    stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    need(stamp(a)==stamp(z) and (len(b),sha(b))==(pin['bytes'],pin['sha256']),'immutable complete pin '+str(p))
    LEDGER.append(dict(pin,version=list(stamp(z))));COUNTS['input_files_read']+=1;return b
def original_member(z,pin):
    b=z.read(pin['path']);need((len(b),sha(b))==(pin['bytes'],pin['sha256']),'original inner member '+pin['path']);return b
def save_blob(name,raw):
    rel=Path(name);need(not rel.is_absolute() and '..' not in rel.parts,'contained output')
    need(len(raw)<=16<<20 and sum(p['bytes'] for p in OUTPUTS)+len(raw)<=64<<20,'output budget')
    path=OUT/rel;path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_name(path.name+'.partial')
    with temp.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.link(temp,path);temp.unlink()
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    pin={'path':name,'bytes':len(raw),'sha256':sha(raw)};OUTPUTS.append(pin);return pin
def save(name,value):return save_blob(name,(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode())
def decimal_pair(v):
    need(type(v)is dict and set(v)=={'numerator','denominator'},'saved exact decimal pair')
    n,d=int(v['numerator']),int(v['denominator']);need(d>0,'positive denominator');return F(n,d)
def hex_pair(v):
    need(type(v)is list and len(v)==2 and all(type(x)is str for x in v),'saved exact hex pair')
    n,d=(int(x,16) for x in v);need(d>0,'positive denominator');return F(n,d)
def actions(mask):return sum((1<<i) for i,v in enumerate(mask) if v)

def positive_closure(world,policy,law):
    """A support walk only; normalization preserves p>0 for finite nonnegative rows."""
    n=len(world['states']);raw=world['raw_laws'][law]
    need(set(raw)=={'posterior','terminal_rewards','edges','probability_sum_error_max'},'original raw-law schema')
    need(len(raw['posterior'])==len(raw['terminal_rewards'])==len(raw['edges'])==n,'complete law extent')
    seen=set();stack=[world['root']]
    while stack:
        i=stack.pop()
        if i in seen:continue
        seen.add(i);COUNTS['BP4_support_state_visits']+=1
        need(COUNTS['BP4_support_state_visits']<=97894,'support state budget')
        a=policy[i];need(world['masks'][i][a],'legal saved continuation policy')
        need(len(raw['edges'][i])==3,'original continuation axis')
        if a in (0,4,5):continue
        row=raw['edges'][i][a-1];need(type(row)is list and 0<len(row)<=64,'nonempty bounded continuation')
        positive=False
        for edge in row:
            need(type(edge)is list and len(edge)==3,'mass/child/fee edge')
            p,ch,fee=edge
            need(type(p)in (int,float) and math.isfinite(p) and p>=0,'finite nonnegative stored mass')
            need(type(fee)in (int,float) and math.isfinite(fee) and fee>=0,'finite nonnegative stored fee')
            need(type(ch)is int and i<ch<n and world['states'][ch]['tick']==world['states'][i]['tick']+1,'same strict forward DAG')
            COUNTS['BP4_support_edge_visits']+=1;need(COUNTS['BP4_support_edge_visits']<=122262,'support edge budget')
            if p>0:
                positive=True;COUNTS['BP4_positive_edge_visits']+=1
                if ch not in seen:stack.append(ch)
        need(positive,'positive row total; positive support unchanged by original normalization')
    COUNTS['BP4_support_passes']+=1;need(COUNTS['BP4_support_passes']<=222,'fixed111 x two-law supports')
    return sorted(seen)

def decode_world(raw,item,npy,zip_members):
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
        members=t.getmembers();names=[m.name for m in members]
        need(len(names)==len(set(names))==6 and all(m.isfile() and m.size<=16<<20 for m in members),'six regular bounded original members')
        manifest=json.loads(t.extractfile('WORLD_CONTENT_MANIFEST.json').read())['files']
        pins={p['path']:p for p in manifest};need(len(pins)==len(manifest)==5 and set(names)==set(pins)|{'WORLD_CONTENT_MANIFEST.json'},'complete inner content manifest')
        selected={}
        for name,pin in pins.items():
            b=t.extractfile(name).read();need((len(b),sha(b))==(pin['bytes'],pin['sha256']),'unchanged original world content')
            COUNTS['world_inner_files_verified']+=1
            if name in ('INPUTS.private.json.gz','FULL_FORWARD.private.npz','WORLD_RESULT.private.json'):selected[name]=b
    world=json.loads(gzip.decompress(selected['INPUTS.private.json.gz']));report=json.loads(selected['WORLD_RESULT.private.json'])
    need(set(world)=={'public','states','masks','root','raw_laws'},'original public-state graph schema')
    n=item['states'];need(0<n<=1035 and len(world['states'])==len(world['masks'])==n,'same full state extent')
    need(world['root']==report['root']==item['root'] and 0<=item['root']<n,'same indexed root')
    need(report['signature_sha256']==item['signature_sha256'] and report['split']==item['split'] and report['index']==item['index'],'same original world identity')
    need(set(world['raw_laws'])==set(LAWS),'same original two laws')
    masks=[]
    for s,mask in zip(world['states'],world['masks']):
        need(type(s['tick'])is int and 0<=s['tick']<=6,'original clock')
        need(type(mask)is list and len(mask)==6 and all(type(v)is bool for v in mask) and any(mask),'legal Boolean masks')
        masks.append(actions(mask))
    expected={'legal_masks.npy','common_mass.npy','common_bank.npy'}|{a+'__'+k+'.npy' for a in ARMS for k in ('q','belief','logit','actions')}
    requested=('legal_masks.npy','matched_bp4_f32__actions.npy')
    arrays=zip_members(selected['FULL_FORWARD.private.npz'],expected,requested)
    mask_bytes=npy(arrays[requested[0]],(n,6),'|b1',1)
    need(mask_bytes==bytes(v for row in world['masks'] for v in row),'raw original saved mask words')
    bp4=npy(arrays[requested[1]],(n,),'|u1',1)
    need(all(a<6 and masks[i]&(1<<a) for i,a in enumerate(bp4)),'complete saved legal BP4 actions')
    COUNTS['saved_action_legality_checks']+=n;COUNTS['worlds_decoded']+=1;COUNTS['states_decoded']+=n
    # Source actions and the qualified original Actor first-argmax are reused by SHA.
    # No head, integer-dot oracle, or saved-score argmax is executed here.
    return world,report,masks,bp4,pins

def execute(protocol,source_root):
    for pin in protocol['source_files']:
        stable_pin(dict(pin,path=str(source_root/'source'/pin['path'])))
    profile=json.loads(stable_pin(protocol['decoder_profile']))
    executable=Path(sys.executable).resolve();eb=executable.read_bytes()
    need(list(sys.version_info[:3])==profile['python_version'] and str(executable)==profile['python_executable']
         and (len(eb),sha(eb))==(profile['python_bytes'],profile['python_sha256'])
         and sys.byteorder==profile['byteorder']=='little' and sys.float_info.mant_dig==profile['mant_dig']==53,'declared local stdlib decoder identity')
    ir=stable_pin(protocol['input_manifest']);inputs=json.loads(ir)
    need(inputs['schema']=='hepta.fresh128-target-selector-inputs.v1','input schema')
    worlds=inputs['worlds'];need(len(worlds)==128 and sum(x['states'] for x in worlds)==56392,'whole original128 domain')
    need(len({x['world'] for x in worlds})==128 and [x['world'] for x in worlds]==protocol['world_order'],'unchanged original world order')
    sq=[x['world'] for x in worlds if x['source_policy']=='SQ'];need(sq==protocol['SQ_worlds'] and len(sq)==17,'predeclared SQ17 only')
    need(all(x['source_policy'] in ('SQ','BP4') for x in worlds),'prescribed policy sources')
    fr=stable_pin(inputs['viability_freeze']);freeze=json.loads(fr)
    vr=stable_pin(inputs['viability_result']);vresult=json.loads(vr)
    vi=stable_pin(inputs['viability_inputs']);vinputs=json.loads(vi)
    need(freeze['input_manifest_sha256']==sha(vi) and freeze['new_value_DP_before_freeze']==0 and freeze['selection_after_values_forbidden'] is True,'prior policies were frozen before values')
    need(vresult['status']=='COMPLETE_EXPOSED_GRAPH_POLICY_WITNESSES' and vresult['policy_freeze']['sha256']==sha(fr)
         and vresult['mode_records']==freeze['records'],'complete original viability gate/freeze')
    records={x['world']:x for x in freeze['records'] if x['mode']=='SQ'}
    evaluations={x['evaluation_id']:x for x in vresult['evaluations']};vby={x['world']:x for x in vinputs['worlds']}
    need(set(records)==set(vby)==set(sq),'same17 target worlds')
    sys.path.insert(0,str(source_root/'source'));from phase2_codec import npy,zip_members
    outer=stable_pin(inputs['fresh_outer']);COUNTS['outer_archives_read']+=1
    with zipfile.ZipFile(io.BytesIO(outer)) as z:
        names=z.namelist();name=inputs['fresh_inner']['member'];need(names.count(name)==1,'one exact original archive member')
        inner=z.read(name)
    need((len(inner),sha(inner))==(inputs['fresh_inner']['bytes'],inputs['fresh_inner']['sha256']),'complete original fresh128 archive');COUNTS['inner_archives_verified']+=1
    del outer
    selectors=[];policy_stream=bytearray();complete_policies=[]
    with zipfile.ZipFile(io.BytesIO(inner)) as z:
        names=z.namelist();need(len(names)==len(set(names))==354,'complete original353 plus manifest')
        mr=original_member(z,inputs['fresh_master']);master=json.loads(mr);mp={x['path']:x for x in master['files']}
        need(len(mp)==len(master['files'])==353 and set(names)==set(mp)|{'ALL_EVIDENCE_MANIFEST.json'},'complete immutable source manifest')
        need(master['protocol_sha256']==inputs['fresh_protocol']['sha256'] and master['original_science_returncode']==0,'original science provenance')
        for key in ('fresh_protocol','fresh_aggregates'):need(mp[inputs[key]['path']]==inputs[key],'same metadata in manifest')
        original_member(z,inputs['fresh_protocol'])
        aggregates=json.loads(original_member(z,inputs['fresh_aggregates']));by={x['split']+'_'+format(x['index'],'02d'):x for x in aggregates}
        need(len(by)==len(aggregates)==128,'complete original summaries')
        for item in worlds:
            need(time.monotonic()-START<60,'whole selector wall60')
            tag=item['world'];pin=item['archive'];need(mp[pin['path']]==pin,'immutable original world pin')
            raw=original_member(z,pin);COUNTS['world_archives_read']+=1
            world,report,masks,bp4,inner_pins=decode_world(raw,item,npy,zip_members)
            need(report==by[tag],'original world report equals source aggregate')
            rid=item['root'];n=item['states'];roots={}
            for law in LAWS:
                arms=report['arms'];L=max(hex_pair(arms['parent']['laws'][law]['root_value_exact']),hex_pair(arms['robust_f32']['laws'][law]['root_value_exact']))
                b=hex_pair(arms['matched_bp4_f32']['laws'][law]['root_value_exact']);roots[law]=(L,b)
                old=report['fixed_endpoint_root_floors']['matched_bp4_f32'][law]
                need(hex_pair(old['margin_exact'])==b-L and old['below_floor']==(b<L),'original exact floor flag')
                COUNTS['saved_root_value_checks']+=1
            if item['source_policy']=='SQ':
                rec=records[tag];old=vby[tag]
                need(old['states']==n and old['root']==rid and old['signature_sha256']==item['signature_sha256'],'same viability physical/state identity')
                need((old['world_archive']['bytes'],old['world_archive']['sha256'])==(pin['bytes'],pin['sha256']),'same original physical graph bytes')
                need(rec['root_viable'] is True,'prior viable target')
                # The closure key in the prior freeze is fixed_law_closure_file.
                need(all(item['policy'][x]==rec['policy_file'][x] for x in ('bytes','sha256'))
                     and all(item['closure'][x]==rec['fixed_law_closure_file'][x] for x in ('bytes','sha256')),'policy/closure complete pins')
                policy=stable_pin(item['policy']);cr=stable_pin(item['closure']);closure=json.loads(cr)
                need(len(policy)==n and sha(policy)==closure['policy_sha256']==rec['policy_file']['sha256'],'same complete SQ policy')
                per_law=closure['separate_fixed_law_closures'];need(set(per_law)==set(LAWS),'two separately qualified fixed-law closures')
                union=sorted(set(per_law[LAWS[0]])|set(per_law[LAWS[1]]))
                need(union==closure['union_closure']==rec['union_closure'] and closure['world']==tag,'same full prior SQ union closure')
                for law in LAWS:
                    vals=evaluations[rec['evaluation_id']]['laws'][law]
                    need(vals['root_and_union_closure_envelope_pass'] is True and decimal_pair(vals['root_L'])==roots[law][0]
                         and decimal_pair(vals['root_value'])>=roots[law][0],'prior exact SQ root guarantee reused')
                COUNTS['SQ_closure_reuses']+=1;COUNTS['selected_SQ_rows']+=len(union)
            else:
                need(all(b>=L for L,b in roots.values()),'all remaining111 BP4 roots already pass both original floors')
                policy=bp4;per_law={law:positive_closure(world,policy,law) for law in LAWS}
                union=sorted(set(per_law[LAWS[0]])|set(per_law[LAWS[1]]));COUNTS['selected_BP4_rows']+=len(union)
            need(all(type(i)is int and 0<=i<n for i in union) and rid in union,'complete selected root extent')
            need(all(v==sorted(set(v)) and rid in v and all(type(i)is int and 0<=i<n for i in v) for v in per_law.values()),'unique sorted separate-law selectors')
            need(all(a<6 and masks[i]&(1<<a) for i,a in enumerate(policy)),'all prescribed full-policy actions legal')
            pp=save_blob('policies/'+tag+'.TARGET.uint8',policy);policy_stream.extend(policy);complete_policies.append({'world':tag,'source_policy':item['source_policy'],'file':pp})
            rows=[{'state':i,'action':policy[i],'legal_mask':masks[i],'tick':world['states'][i]['tick']} for i in union]
            selectors.append({'world':tag,'split':item['split'],'index':item['index'],'signature_sha256':item['signature_sha256'],
              'states':n,'root':rid,'source_policy':item['source_policy'],'policy_file':pp,'original_BP4_policy_sha256':sha(bp4),
              'world_archive':pin,'original_INPUTS':inner_pins['INPUTS.private.json.gz'],'original_FULL_FORWARD':inner_pins['FULL_FORWARD.private.npz'],
              'separate_fixed_law_closures':per_law,'union_closure':union,'required_rows':rows,
              'root_support_sets_equal':per_law[LAWS[0]]==per_law[LAWS[1]],'all_action_law_support_equality_not_claimed':True})
            COUNTS['prescribed_policy_vectors_materialized']+=1;COUNTS['policy_words_materialized']+=n;COUNTS['selected_total_rows']+=len(union)
            save('progress/'+tag+'.json',{'world':tag,'counts':COUNTS.copy()})
    need(COUNTS['worlds_decoded']==128 and COUNTS['states_decoded']==56392 and COUNTS['saved_root_value_checks']==256,'complete128 domain processed')
    need(COUNTS['BP4_support_passes']==222 and COUNTS['SQ_closure_reuses']==17 and COUNTS['selected_SQ_rows']==136,'only111 new supports; exact prior136 reuse')
    need(COUNTS['selected_total_rows']==136+COUNTS['selected_BP4_rows']<=56392,'complete deduplicated world/state selector')
    # Re-read each distinct filesystem input at exactly the prior identity; do not reuse mutation-prone paths silently.
    original_ledger=LEDGER.copy();unique={x['path']:{k:x[k] for k in ('path','bytes','sha256')} for x in original_ledger}
    for pin in unique.values():stable_pin(pin);COUNTS['input_final_rechecks']+=1
    frozen=save('SELECTOR_FROZEN.json',{'schema':'hepta.fresh128-sq17-bp4-111-closed-selector.v1',
        'protocol_sha256':PROTOCOL_SHA,'input_manifest_sha256':sha(ir),'worlds':selectors,'complete_policies':complete_policies,
        'concatenated_world_order_uint8_policy_sha256':sha(bytes(policy_stream)),'world_order':protocol['world_order'],
        'counts_at_freeze':COUNTS.copy(),'SQ_mode_predeclared':True,'original_Actor_H_captured':False,
        'old161_reference_to_reuse_without_new_Actor':inputs['old161_reference_not_read_in_selector'],
        'fixed_law_value_guarantee_conditional_on_neural_policy_matching':True,'no_new_value_DP':True})
    return {'schema':'hepta.fresh128-target-selector-result.v1','status':'COMPLETE_SAVED_SUPPORT_SELECTOR_FROZEN',
        'selector':frozen,'counts':COUNTS.copy(),'source_policies_fixed_before_support_walks':True,
        'new_policy_optimization':False,'neural_weight_feasibility_proved':False,'new_generalization_evidence':False,
        'two_laws_are_paired':True,'old161_H_rows_reused_later':1387,
        'future_new_H_Actor_rows':COUNTS['selected_total_rows'],
        'future_total_protected_state_rows_before_alias_check':COUNTS['selected_total_rows']+1387}

def entry(protocol,path,protocol_sha):
    global OUT,START,PROTOCOL_SHA
    START=time.monotonic();cpu=time.process_time();PROTOCOL_SHA=protocol_sha
    root=Path(protocol['execution_root']);root.mkdir(parents=True,exist_ok=False,mode=0o700);OUT=root/'output';OUT.mkdir()
    save('CLAIM.json',{'protocol_sha256':protocol_sha,'automatic_retry':False,'counts':COUNTS.copy()});code=1
    try:
        need(resource.getrlimit(resource.RLIMIT_CPU)==(30,30) and resource.getrlimit(resource.RLIMIT_AS)==(536870912,536870912)
             and os.sched_getaffinity(0)=={0},'single-process hard budget')
        need(sys.flags.isolated==sys.flags.no_site==1 and sys.dont_write_bytecode,'isolated stdlib launch')
        result=execute(protocol,path.parent);code=0
    except BaseException as e:
        result={'schema':'hepta.fresh128-target-selector-result.v1','status':'FAILED_PRESERVED','error':repr(e),
          'traceback':traceback.format_exc(),'counts':COUNTS.copy(),'partial_counts_are_completed_lower_bounds':True,'automatic_retry':False}
    result.update(protocol_sha256=protocol_sha,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-START,
                  maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    pin=save('RESULT.json',result);save('READ_LEDGER.json',{'files':LEDGER});save('OUTPUT_MANIFEST.json',{'files':OUTPUTS.copy()})
    print(json.dumps({'status':result['status'],'result_sha256':pin['sha256'],'counts':COUNTS,'wall_seconds':result['wall_seconds']},sort_keys=True),flush=True)
    return code

if __name__=='__main__':raise RuntimeError('Only reviewed single-process launcher may call entry.')
