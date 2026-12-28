"""Saved exact one-step envelopes; no new policy, model call or value recurrence."""
from fractions import Fraction as F
from pathlib import Path
import gzip,hashlib,json,os,resource,sys,time,traceback
COUNTS={k:0 for k in ('worlds_read','states_read','saved_argmax_checks','saved_root_value_checks',
 'law_graphs_parsed','raw_edges_parsed','reference_Bellman_substitutions','reference_max_comparisons',
 'reference_witness_checks','one_step_envelope_backups','BP4_support_passes','BP4_support_edges',
 'fixed_terminal_word_checks','new_Actor','new_head_forward','new_hidden_extraction','new_native',
 'new_integer_dot_oracle','new_value_DP','new_optimizer','new_backward','new_worlds','new_entropy',
 'new_checkpoint_write','new_candidate_policy_selection')}
LEDGER=[]
def need(ok,label):
    if not ok:raise ValueError(label)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pin_read(root,pin):
    rel=Path(pin['path']);need(not rel.is_absolute() and '..' not in rel.parts,'contained source')
    raw=(root/rel).read_bytes();need((len(raw),sha(raw))==(pin['bytes'],pin['sha256']),'source SHA '+str(rel))
    LEDGER.append(dict(pin,absolute_path=str(root/rel)));return raw
def support(graph,policy,root):
    seen={root};stack=[root]
    while stack:
        state=stack.pop()
        for child,probability in graph[state][policy[state]][1]:
            COUNTS['BP4_support_edges']+=1
            if probability>0 and child not in seen:seen.add(child);stack.append(child)
    COUNTS['BP4_support_passes']+=1;return seen
def bits(actions):return sum(1<<a for a in actions)
def encoded(value):
    if isinstance(value,F):return {'numerator':str(value.numerator),'denominator':str(value.denominator)}
    if isinstance(value,dict):return {str(k):encoded(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [encoded(v) for v in value]
    return value
def save(name,value,compressed=False):
    raw=(json.dumps(encoded(value),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    data=gzip.compress(raw,mtime=0) if compressed else raw;need(len(data)<=16<<20,'single output cap')
    with (OUT/name).open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    pin={'path':name,'bytes':len(data),'sha256':sha(data)};OUTPUTS.append(pin)
    need(sum(x['bytes'] for x in OUTPUTS)<=64<<20,'total output cap');return pin

def diagnose(p):
    source=Path(__file__).resolve().parent
    for pin in p['source_files']:pin_read(source,pin)
    import numpy as np
    import importlib
    decoder=p['saved_data_decoder_profile']
    need(list(sys.version_info[:3])==decoder['python'] and sys.byteorder==decoder['byteorder'],'original saved-data interpreter contract')
    need(np.__version__==decoder['numpy'],'original NumPy decoder version')
    image=Path(importlib.import_module('numpy._core._multiarray_umath').__file__).read_bytes()
    need((len(image),sha(image))==(decoder['numpy_core']['bytes'],decoder['numpy_core']['sha256']),'original NumPy core image')
    from run_saved_four import read_world,pair,ARMS,LAWS
    from fit53_saved_importer import import_law
    from saved_policy_defect_decomposition import validate_saved
    from one_step_attribution import backup
    root=Path(p['input_root']);items=p['input_selection']['worlds']
    need(len(items)==17 and sum(x['states'] for x in items)==7445,'fixed17/7445')
    need(sum(x['archive']['bytes'] for x in items)==2201787,'same input size')
    master_raw=pin_read(source,p['original_master_source_pin']);master=json.loads(master_raw)
    need(sha(master_raw)==p['original_master_sha256'] and master['protocol_sha256']==p['original_protocol']['sha256'],'original archive master provenance')
    master_pins={x['path']:x for x in master['files']};need(len(master_pins)==len(master['files'])==353,'complete original353 file pins')
    for item in items:need(master_pins[item['archive']['path']]==item['archive'],'selected archive pin belongs to original master')
    for role in ('original_result','original_protocol','original_world_aggregates'):need(master_pins[p[role]['path']]==p[role],'original metadata pin belongs to master')
    original=json.loads(pin_read(root,p['original_result']));pin_read(root,p['original_protocol'])
    aggregates=json.loads(pin_read(root,p['original_world_aggregates']))
    need(original['protocol_sha256']==p['original_protocol']['sha256'] and original['all_input_pins_unchanged'] is True,'original complete input binding')
    need(p['laws']==list(LAWS),'same two laws');selected=[];bykey={}
    for row in aggregates:
        key=row['split']+'_'+format(row['index'],'02d');need(key not in bykey,'unique old domain index');bykey[key]=row
        floor=row['fixed_endpoint_root_floors'];flags=[any(floor[a][law]['below_floor'] for law in LAWS) for a in ('matched_bp4_f32','new_direct_f32','new_autograd_f32')]
        need(len(set(flags))==1,'old three-endpoint floor sets equal')
        if flags[0]:selected.append(key)
    need(selected==[x['world'] for x in items],'all and only frozen17 gaps')
    classes=('two_law_safe_empty','fixed_terminal_blocks_envelope','pointwise_Q_permitted')
    totals={k:0 for k in classes};reports=[]
    for original_item in items:
        need(time.monotonic()-START<60,'wall60')
        item=dict(original_item,**original_item['archive']);tag=original_item['world']
        world,saved,arrays,policies,values=read_world(root,item,LEDGER)
        need(saved==bykey[tag],'archived report equals exact original aggregate member')
        n=item['states'];rid=item['root'];base='matched_bp4_f32';q=arrays[base+'__q']
        need(n<=752 and q.shape==(n,6),'fixed state extent')
        for arm in ('new_direct_f32','new_autograd_f32'):
            need(arrays[arm+'__q'][:,[0,4,5]].tobytes()==q[:,[0,4,5]].tobytes(),'D/T fixed terminal words')
            need(arrays[arm+'__belief'].tobytes()==arrays[base+'__belief'].tobytes() and arrays[arm+'__logit'].tobytes()==arrays[base+'__logit'].tobytes(),'fixed saved Belief words')
            COUNTS['fixed_terminal_word_checks']+=3*n
        need(np.all(q[:,0]==0) and np.all(np.abs(q[:,[4,5]])<=1),'fixed terminal range')
        COUNTS['saved_argmax_checks']+=5*n
        for arm in ARMS:
            for law in LAWS:
                need(values[arm+'__'+law][rid]==pair(saved['arms'][arm]['laws'][law]['root_value_exact']),'same saved exact root')
                COUNTS['saved_root_value_checks']+=1
        margins={a:{} for a in ('matched_bp4_f32','new_direct_f32','new_autograd_f32')}
        envelope={};advantages={};safe={};reachable={};witness={}
        for law in LAWS:
            graph,meta=import_law(world,law);COUNTS['law_graphs_parsed']+=1;COUNTS['raw_edges_parsed']+=meta['raw_edge_records']
            need(COUNTS['raw_edges_parsed']<=557056,'raw edge cap')
            vp=values['parent__'+law];vr=values['robust_f32__'+law]
            for a,v in [('parent',vp),('robust_f32',vr)]:COUNTS['reference_Bellman_substitutions']+=validate_saved(graph,policies[a],v)
            L=[max(a,b) for a,b in zip(vp,vr)];envelope[law]=L;COUNTS['reference_max_comparisons']+=n
            rows=[];masks=[];proof=[]
            for i,actions in enumerate(graph):
                row={a:backup(graph,L,i,a)-L[i] for a in actions};COUNTS['one_step_envelope_backups']+=len(row)
                need(COUNTS['one_step_envelope_backups']<=89340,'one-step backup cap')
                mask=bits([a for a,v in row.items() if v>=0]);ref='parent' if vp[i]>=vr[i] else 'robust_f32';action=policies[ref][i]
                need(action in row and row[action]>=0 and mask!=0,'single-law envelope reference witness')
                COUNTS['reference_witness_checks']+=1;rows.append(row);masks.append(mask);proof.append({'saved_reference':ref,'action':action})
            advantages[law]=rows;safe[law]=masks;witness[law]=proof;reachable[law]=support(graph,policies[base],rid)
            for a in margins:
                margin=values[a+'__'+law][rid]-L[rid];margins[a][law]=margin;old=saved['fixed_endpoint_root_floors'][a][law]
                need(margin==pair(old['margin_exact']) and bool(margin<0)==old['below_floor'],'same root-floor membership')
        classification={k:0 for k in classes};records=[]
        for i,mask in enumerate(world['masks']):
            legal=[a for a,v in enumerate(mask) if v];fixed=[a for a in (0,4,5) if mask[a]]
            terminal=max(fixed,key=lambda a:float(q[i,a])) if fixed else None
            allowed=[a for a in (1,2,3) if mask[a]]+([] if terminal is None else [terminal])
            qmask=bits(allowed);joint=safe['independent'][i]&safe['learned'][i];both=joint&qmask
            category=classes[0] if not joint else classes[1] if not both else classes[2];classification[category]+=1
            records.append({'state':i,'tick':world['states'][i]['tick'],'legal_mask':bits(legal),'fixed_first_legal_winner':terminal,
                'Q_only_pointwise_mask':qmask,'fixed_scores_binary64_hex':{a:float(q[i,a]).hex() for a in fixed},
                'safe_masks':{law:safe[law][i] for law in LAWS},'joint_safe_mask':joint,'joint_Q_safe_mask':both,
                'classification':category,'BP4_action':policies[base][i],'BP4_root_reachable':{law:i in reachable[law] for law in LAWS},
                'envelope':{law:envelope[law][i] for law in LAWS},'one_step_advantages':{law:advantages[law][i] for law in LAWS},
                'single_law_reference_witness':{law:witness[law][i] for law in LAWS}})
        need(sum(classification.values())==n,'complete state partition')
        for k,v in classification.items():totals[k]+=v
        summary={'world':tag,'signature_sha256':item['signature_sha256'],'states':n,'root':rid,'root_floor_margins':margins,
            'all_state_class_counts':classification,'BP4_support_sizes':{law:len(reachable[law]) for law in LAWS},
            'BP4_support_union_size':len(reachable['independent']|reachable['learned']),'root_classification':records[rid]}
        file=save(tag+'.ENVELOPE.private.json.gz',dict(summary,states_complete=records),True);reports.append(dict(summary,complete_states_file=file))
        COUNTS['worlds_read']+=1;COUNTS['states_read']+=n;save('progress/'+tag+'.json',{'world':tag,'counts':COUNTS,'wall_seconds':time.monotonic()-START})
    need(COUNTS['worlds_read']==17 and COUNTS['states_read']==7445 and COUNTS['law_graphs_parsed']==34,'complete domain')
    need(COUNTS['saved_argmax_checks']==37225 and COUNTS['reference_Bellman_substitutions']==29780,'complete old policy/value checks')
    need(COUNTS['reference_max_comparisons']==COUNTS['reference_witness_checks']==14890 and COUNTS['BP4_support_passes']==34,'complete reference/support counts')
    return {'schema':'hepta.exposed17-envelope-diagnostic-result.v1','status':'COMPLETE_EXPOSED_SAVED_DIAGNOSTIC',
        'all_state_class_counts':totals,'worlds':reports,'counts':COUNTS,'no_new_candidate_or_policy':True,
        'root_impossibility_claim':False,'fresh_generalization_claim':False,'two_laws_are_paired':True,
        'saved_data_decoder_profile_verified':True,'numpy_version':np.__version__}

def entry():
    global OUT,OUTPUTS,START
    START=time.monotonic();cpu=time.process_time();OUTPUTS=[];need(len(sys.argv)==3,'explicit protocol path and SHA')
    raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],'execution protocol SHA');p=json.loads(raw)
    OUT=Path(p['execution_root'])/'output';OUT.mkdir(parents=True,exist_ok=False,mode=0o700);(OUT/'progress').mkdir()
    sys.path.insert(0,str(Path(__file__).resolve().parent));save('CLAIM.json',{'protocol_sha256':sha(raw),'counts':COUNTS,'automatic_retry':False});code=1
    try:
        need(resource.getrlimit(resource.RLIMIT_CPU)==(30,30) and resource.getrlimit(resource.RLIMIT_AS)==(536870912,536870912),'preinstalled shared budget')
        need(os.sched_getaffinity(0)=={0},'one original CPU');result=diagnose(p);code=0
    except BaseException as e:
        result={'schema':'hepta.exposed17-envelope-diagnostic-result.v1','status':'FAILED_PRESERVED','error':repr(e),'traceback':traceback.format_exc(),'counts':COUNTS,'partial_counts_are_completed_lower_bounds':True}
    result.update(protocol_sha256=sha(raw),wall_seconds=time.monotonic()-START,CPU_seconds=time.process_time()-cpu,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save('RESULT.json',result);save('READ_LEDGER.json',{'files':LEDGER});save('OUTPUT_MANIFEST.json',{'files':OUTPUTS.copy()})
    print(json.dumps({'status':result['status'],'counts':COUNTS,'wall_seconds':result['wall_seconds']},sort_keys=True),flush=True);return code

if __name__=='__main__':raise RuntimeError('Use the separately reviewed bounded launcher. This prepared source has not been authorized for direct execution.')
