"""Saved-data schema/count preparation. No optimizer, network, graph or value evaluator."""
from pathlib import Path
import hashlib, io, json, os, resource, signal, sys, time

START=time.monotonic(); CPU=time.process_time()
def need(ok,why):
    if not ok: raise ValueError(why)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def canonical(x): return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(path,raw):
    with path.open('xb') as f: f.write(raw);f.flush();os.fsync(f.fileno())
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}
def pinread(item):
    p=Path(item['path']);need(p.is_file() and not p.is_symlink(),'regular source/input')
    b=p.read_bytes();need((len(b),sha(b))==(item['bytes'],item['sha256']),'frozen source/input');return b
def expire(*_): raise TimeoutError('preparation wall20')

need(len(sys.argv)==3,'frozen preparation protocol and SHA')
raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],'preparation protocol')
P=json.loads(raw); OUT=Path(P['output_root']);need(not OUT.exists(),'create-only preparation result')
resource.setrlimit(resource.RLIMIT_CPU,(10,10));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608));os.sched_setaffinity(0,{0})
signal.signal(signal.SIGALRM,expire);signal.alarm(20)
sys.path.insert(0,str(Path(__file__).parent/'source'))
import numpy as np
from f32_codec import decode_f32
for x in P['source_pins'].values():pinread(x)
inputs={k:pinread(v) for k,v in P['inputs'].items()}
with np.load(io.BytesIO(inputs['combined2272']),allow_pickle=False) as z:
    need(set(z.files)=={'hidden49','BP4_q','masks','desired_actions','world_indices','local_states','global_ids','domain','reference_head','old1387_target_position'},'ten exact roles')
    data={k:z[k].copy() for k in z.files}
H=data['hidden49'];scores=data['BP4_q'];mask=data['masks'];labels=data['desired_actions'];B=data['reference_head']
need(H.shape==(2272,49) and scores.shape==(2272,6) and B.shape==(4,49),'complete dimensions')
need(H.dtype==scores.dtype==B.dtype==np.float64 and mask.dtype==bool and labels.dtype==np.uint8,'exact saved dtypes')
need(mask.shape==(2272,6) and labels.shape==(2272,),'mask/labels')
need(all(np.isfinite(a).all() for a in (H,scores,B)) and np.all(np.abs(H)<=1),'finite hidden domain')
need(np.all(H[:,-1].view(np.uint64)==0x3ff0000000000000),'bias exactly one')
need(np.array_equal(data['domain'],np.r_[np.zeros(1387,np.uint8),np.ones(885,np.uint8)]),'fixed old/new partition')
for k in ('world_indices','local_states'):need(data[k].shape==(2272,) and data[k].dtype==np.int32,k)
need(data['global_ids'].shape==(2272,) and data['global_ids'].dtype==np.int64,'global IDs')
need(data['old1387_target_position'].shape==() and data['old1387_target_position'].dtype==np.int64 and int(data['old1387_target_position'])==703,'old target position')
bp4={k:np.asarray(v,np.float64) for k,v in decode_f32(inputs['BP4']).items()}
R={k:np.asarray(v,np.float64) for k,v in decode_f32(inputs['R']).items()}
eq=lambda a,b:a.shape==b.shape and a.dtype==b.dtype and np.array_equal(a.view(np.uint64),b.view(np.uint64))
need(all(eq(bp4[k],R[k]) for k in ('w1','b1')),'immutable original body')
need(eq(np.column_stack((bp4['w2'],bp4['b2'])),B),'actual BP4 complete head')
result=json.loads(inputs['capture_result']);freeze=json.loads(inputs['merge_freeze']);ids=json.loads(inputs['row_identities'])
need(result['status']=='COMPLETE_ORIGINAL_PROFILE31_CAPTURE_AND_VERSIONED2272_MERGE' and result['exact_original_numeric_profile_pass'] and result['all_five_original_BP4_output_fields_bit_equal'],'qualified actual31 capture')
need(freeze['combined']['sha256']==P['inputs']['combined2272']['sha256'] and freeze['row_identities']['sha256']==P['inputs']['row_identities']['sha256'],'frozen merged input identity')
need(result['counts']['new_Actor_calls_completed']==31 and result['counts']['saved_output_field_bitchecks']==155 and result['counts']['all_required_actions_different_from_BP4']==21,'original capture counts')
need(len(ids['rows'])==2272 and set(ids)=={'domain_codes','rows'},'identity schema')
for i,row in enumerate(ids['rows']):
    fresh=i>=1387;need(set(row)==({'domain','world_index','state','global_state','source_policy','world'} if fresh else {'domain','world_index','state','global_state'}),'full identity fields')
    need(row['domain']==('fresh128' if fresh else 'design161') and row['world_index']==int(data['world_indices'][i]) and row['state']==int(data['local_states'][i]) and row['global_state']==int(data['global_ids'][i]),'exact row identity')
    if fresh:need(row['source_policy'] in ('SQ','BP4','FORCED_WAIT_V3'),'declared source policy')
old=np.where(mask,scores,-np.inf).argmax(1).astype(np.uint8)
changed=np.flatnonzero(old!=labels).astype(int).tolist();need(len(changed)==21 and changed[0]==703 and sum(i<1387 for i in changed)==1,'fixed21 prescribed changes')
rows=[];fixed=[];row_changes=[]
for i in range(2272):
    w=int(labels[i]);legal=np.flatnonzero(mask[i]).astype(int).tolist();need(w in legal,'legal target')
    for u in legal:
        if u==w:continue
        m=int(w in (1,2,3))+int(u in (1,2,3));strict=u<w
        if m:rows.append([i,w,u,int(strict),int(i in changed)])
        else:
            # A direct comparison of two stored F64 words is exact in order.
            passed=bool(scores[i,w]>scores[i,u] if strict else scores[i,w]>=scores[i,u])
            need(passed,'fixed terminal first-argmax comparator');fixed.append([i,w,u,int(strict),int(passed)])
    if i in changed:row_changes.append({'position':i,'old_BP4_action':int(old[i]),'desired_action':w,'identity':ids['rows'][i]})
min_power=0
for word in H.view(np.uint64).reshape(-1).tolist():
    if word&0x7fffffffffffffff:
        e=(word>>52)&2047;min_power=min(min_power,-1074 if e==0 else e-1075)
need(min_power==-69,'original exact dyadic grid')
nonzero=np.abs(H[H!=0]);minimum_nonzero=float(nonzero.min())
OUT.mkdir(mode=0o700)
b=io.BytesIO();np.savez_compressed(b,comparison_rows=np.asarray(rows,np.int32),fixed_rows=np.asarray(fixed,np.int32),changed_state_rows=np.asarray(changed,np.int32))
row_pin=write(OUT/'ROW_IDENTITIES.npz',b.getvalue())
answer={'schema':'hepta.closed2272-constraint-preparation.v1','status':'COMPLETE_SAVED_INPUT_SCHEMA_AND_ROW_COUNTS',
    'protocol_sha256':sha(raw),'combined2272_sha256':P['inputs']['combined2272']['sha256'],
    'rows':2272,'variables':147,'old_design161_rows':1387,'fresh128_rows':885,
    'editable_comparisons':len(rows),'fixed_terminal_comparisons':len(fixed),
    'editable_strict_comparisons':sum(x[3] for x in rows),'changed_state_comparisons':sum(x[4] for x in rows),
    'editable_nonzeros_upper':sum((int(x[1] in (1,2,3))+int(x[2] in (1,2,3)))*49 for x in rows),
    'changed_rows':changed,'changed_row_details':row_changes,'row_identities':row_pin,
    'minimum_H_raw_dyadic_power':min_power,'minimum_absolute_nonzero_H':minimum_nonzero,
    'all_fixed_terminal_comparisons_pass':True,'shared_Q_feasibility_proved':False,
    'counts':{'saved_score_argmax_rows':2272,'legal_comparisons_classified':len(rows)+len(fixed),
       'new_Actor':0,'new_head_forward':0,'new_Boolean_DP':0,'new_value_DP':0,'new_native':0,
       'new_optimizer':0,'Highs_instances':0,'Highs_passModel':0,'new_checkpoint':0,'new_entropy':0,'new_worlds':0},
    'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START,
    'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
write(OUT/'RESULT.json',canonical(answer));signal.alarm(0)
print(json.dumps(answer,sort_keys=True),flush=True)
