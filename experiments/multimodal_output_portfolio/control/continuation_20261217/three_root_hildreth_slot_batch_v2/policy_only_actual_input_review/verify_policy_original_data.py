import os, stat, json, hashlib, struct, math
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
ROOT=Path('/tmp/hepta_ndu_20261217/hildreth_slot_batch_490_originals/three_root_hildreth_slot_batch_v2')
RECEPTION=Path('/tmp/hepta_ndu_20261217/HILDRETH_SLOT_BATCH_490_ROOT_RECEPTION.json')
checks=Counter(); identities={}; cache={}; check_total=0
def ck(v,label):
 global check_total
 check_total+=1; checks[label]+=1
 if not v: raise ValueError(label)
def identity(b):
 return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def stamp(s):
 return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def read_file(p,key):
 if key in cache: return cache[key]
 ck(p.is_absolute() and p.resolve()==p,'canonical local path')
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd); ck(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=4194304,'bounded regular single-link')
  chunks=[]; count=0
  while True:
   piece=os.read(fd,65536)
   if not piece: break
   chunks.append(piece); count+=len(piece); ck(count<=a.st_size,'read bound')
  raw=b''.join(chunks)
  ck(stamp(a)==stamp(os.fstat(fd))==stamp(p.lstat()) and len(raw)==a.st_size,'local version before after')
 finally: os.close(fd)
 ident=identity(raw); ident['local_stat']=stamp(a)
 identities[key]=ident; cache[key]=raw; return raw
def unique(rows):
 out={}
 for k,v in rows:
  if k in out: raise ValueError('duplicate JSON key')
  out[k]=v
 return out
def parse(raw):
 return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def pair(x): return [str(x.numerator),str(x.denominator)]
def rat(x):
 ck(type(x)==list and len(x)==2 and all(type(v)==str for v in x),'rational pair shape')
 q=F(int(x[0]),int(x[1])); ck(pair(q)==x,'canonical rational pair'); return q
def words(h,n):
 ck(type(h)==str and len(h)==8*n and bytes.fromhex(h).hex()==h,'canonical F32 hex')
 values=struct.unpack('<'+'f'*n,bytes.fromhex(h)); ck(all(math.isfinite(v) for v in values),'finite saved F32')
 return [F.from_float(v) for v in values]
rec=parse(read_file(RECEPTION,'ROOT_RECEPTION.json'))
ck(rec['all_originals_restored'] is True and rec['archive_sha256']=='3f854292dcb6c2b314d4da32880cf185ba6e96169fe51ab7caa76cf0c9b10e55','ROOT archive binding')
mr=read_file(ROOT/'ARTIFACT_MANIFEST.json','ARTIFACT_MANIFEST.json'); manifest=parse(mr)
ck(identity(mr)=={'bytes':73208,'sha256':'fb029e9b003a660138bc741ebeeb595e55731753a7d7f1b988356f664af5f213','git_blob':'27b09acbe7b081dee23363a7f89d95c3af121646'},'manifest exact immutable pin')
ck(manifest['schema']=='hepta.neural-media.three-root-hildreth-slot-batch.parent-artifacts.v2' and len(manifest['files'])==489,'manifest schema count')
def original(path):
 raw=read_file(ROOT/path,path); pin=manifest['files'][path]; ident=identity(raw)
 ck(set(pin)=={'bytes','sha256'} and pin['bytes']==ident['bytes'] and pin['sha256']==ident['sha256'],'original complete SHA and size')
 ck(rec['files']['three_root_hildreth_slot_batch_v2/'+path]==pin,'ROOT per-file identity')
 return raw
vr=original('calculation/verification.json'); ver=parse(vr)
ck(identity(vr)['git_blob']=='fb518f4d2fcc2502bbc59d9ec3f544f4f7c54b1b','verification immutable pin')
rd=next(x for x in ver['rounds'] if x['arm']=='joint_gated' and x['round']==1)
cp_sha='dfa478a6641996d7025a09b2ca87d97b695b013670e8e43ecbc9d66a1d6d604e'
ck(rd['committed'] is True and rd['proposed_checkpoint_sha256']==rd['retained_checkpoint_sha256']==cp_sha,'first joint committed checkpoint')
ck(ver['final_checkpoints']['joint_gated']['sha256']==cp_sha,'final joint same frozen generator')
cp=original('calculation/checkpoints/joint_gated_proposal_01.f32le')
layout=parse(original('calculation/checkpoints/joint_gated_proposal_01.layout.json'))
ck(len(cp)==3308492 and hashlib.sha256(cp).hexdigest()==cp_sha,'whole checkpoint bytes')
ck(layout['sha256']==cp_sha and layout['parameters']==827123 and layout['static_output_feedback'] is False,'checkpoint layout binding')
expected=[('adapter_w',[4,4,768]),('adapter_b',[4,4]),('flow1_w',[32,44]),('flow1_b',[32]),('flow2_w',[16,32]),('flow2_b',[16]),('policy_w',[5,22]),('policy_b',[5])]
for i,d in enumerate([16448,3072,16000,12288]): expected.extend([(f'head{i}_w',[d,16]),(f'head{i}_b',[d])])
offset=0
for row,(name,shape) in zip(layout['layout'],expected):
 n=4*math.prod(shape); ck(row=={'name':name,'shape':shape,'offset':offset,'bytes':n},'exact full layout row'); offset+=n
ck(len(layout['layout'])==16 and offset==len(cp),'whole contiguous layout')
allwords=struct.unpack('<827123f',cp)
ck(all(math.isfinite(x) and abs(x)<=4 for x in allwords),'all checkpoint finite box')
policy_bytes=cp[57088:57548]; policy=struct.unpack('<115f',policy_bytes)
W=[policy[22*i:22*i+22] for i in range(5)]; B=policy[110:]
policy_meta={'start':57088,'end':57548,'words':115,'raw_hex':policy_bytes.hex(),'sha256':hashlib.sha256(policy_bytes).hexdigest(),'weight_nonzero':sum(v!=0 for v in policy[:110]),'bias_nonzero':sum(v!=0 for v in B),'distinct_weight_rows':len(set(tuple(r) for r in W)),'minimum_exact':pair(min(F.from_float(v) for v in policy)),'maximum_exact':pair(max(F.from_float(v) for v in policy)),'before_policy_sha256':hashlib.sha256(cp[:57088]).hexdigest(),'after_policy_sha256':hashlib.sha256(cp[57548:]).hexdigest()}
mods=['text','image','audio','video']; parsed_trees={}
node_ratios=[]; observed_count_patterns=Counter(); five_legal_ratios=[]
def tree(path):
 if path in parsed_trees: return parsed_trees[path]
 t=parse(original(path))
 ck(t['schema']=='neural-media-actual-tree-completion-v1' and t['requested_modalities']==[True]*4,'tree schema mask')
 ck(len(t['policy_nodes'])==9 and len(t['leaves'])==73 and len(t['payloads'])==76 and len(t['first_branches'])==8,'tree dimensions')
 ck(t['payloads_fully_saved'] is False and t['all_canonical_paths_constructed'] is True,'canonical versus saved scope')
 for j,n in enumerate(t['policy_nodes']):
  h=words(n['state_f32_hex'],16); p=words(n['policy_f32_hex'],5)
  ck(all(abs(v)<=1 for v in h) and all(v>0 for v in p),'actor saved word domains')
  ck(n['remaining_refines']==(2 if j==0 else 1),'remaining stage')
  legal=n['legal_actions']; complete=n['completed_modalities']
  ck(type(complete)==list and len(complete)==4 and all(type(v)==bool for v in complete),'bool completion')
  ck(legal==[0,1,2,3]+([4] if all(complete) else []),'complete legal menu')
  norm=[p[k]/sum(p[z] for z in legal) if k in legal else F(0) for k in range(5)]
  ck([pair(x) for x in norm]==n['normalized_represented_probabilities'],'normalization exact F32 ratios')
  quotas=[(16-len(legal))*x for x in norm]; f=[x.numerator//x.denominator for x in quotas]
  left=16-len(legal)-sum(f); order=sorted(legal,key=lambda z:(-(quotas[z]-f[z]),z))
  ck(0<=left<len(legal),'remainder integer bound')
  for z in order[:left]: f[z]+=1
  counts=[f[z]+int(z in legal) for z in range(5)]
  ck(counts==n['integer_counts'] and sum(counts)==16,'counts exactly reconstructed from original words')
  ck(all(counts[z]>=1 for z in legal) and all(counts[z]==0 for z in range(5) if z not in legal),'complete count support')
  observed_count_patterns[tuple(counts)]+=1
  ratio=max(p[z] for z in legal)/min(p[z] for z in legal)
  if len(legal)==5:
   ck(ratio<F(47,2),'five legal exact max min below 47 over 2')
   ck(max(counts)<=10,'five legal actual max count at most 10')
   five_legal_ratios.append((ratio,path,j,max(counts)))
  node_ratios.append({'path':path,'node':j,'legal_count':len(legal),'ratio':pair(ratio),'counts':counts})
 parsed_trees[path]=t; return t
train_trees=[]; contexts=[]; atoms=[]; mean_totals=[F(0)]*4; seen_input={}; seen_digest={}
for i in range(8):
 path=f'calculation/joint_gated/round_01/actual/tree_{i:02d}.json'; t=tree(path); train_trees.append(t); contexts.append(t['video_id'])
 ck(t['actual_head_outputs']==76 and t['actual_byte_decodes']==76 and t['policy_calls']==9 and t['leaf_scores']==73 and t['rng_calls']==0,'saved call metadata')
 ck(t['integer_total']==1024 and t['failure_net_reward']==['-1','1'],'recorded total failure law')
 p=t['payloads']; qualities=[]
 for item in p:
  ck(item['mode'] in mods and type(item['structural_complete']) is bool and type(item['decoded_valid']) is bool,'payload record types')
  fb=bytes.fromhex(item['feedback_f64_hex'])
  ck(len(fb)==128 and all(math.isfinite(v) for v in struct.unpack('<16d',fb)),'complete finite feedback words')
  ck(len(item['sha256'])==len(item['head_f32_sha256'])==64 and type(item['bytes']) is int and item['bytes']>=0,'payload pin form')
  q=rat(item['quality']); ck(0<=q<=1,'recorded modality quality range'); qualities.append(q)
 nodes=t['policy_nodes']; root=nodes[0]; k=root['integer_counts']
 ck(root['public_history_sha256']==t['initial_public_sha256'] and root['legal_actions']==t['root_legal_actions'],'initial history binding')
 for n in nodes:
  key=(n['state_f32_hex'],n['remaining_refines'],tuple(t['requested_modalities']))
  value=(n['policy_f32_hex'],tuple(n['integer_counts']),tuple(n['legal_actions']),tuple(n['completed_modalities']))
  if key in seen_input: ck(seen_input[key]==value,'same NN input same actor data')
  else: seen_input[key]=value
  d=n['public_history_sha256']
  if d in seen_digest: ck(seen_digest[d]==(key,value),'same reported public digest consistent')
  else: seen_digest[d]=(key,value)
 expected_leaves=[(['STOP'],0,64*k[4],list(range(4)))]
 for bi,b in enumerate(t['first_branches']):
  a=bi//2; sign=(-1,1)[bi%2]; n=nodes[bi+1]; ell=n['integer_counts']
  first_payload=4+9*bi; current=list(range(4)); current[a]=first_payload
  ck(b['first_action']==a and b['public_key']==n['public_history_sha256'] and b['legal_actions']==n['legal_actions'],'branch identity node')
  ck(n['completed_modalities']==[p[z]['structural_complete'] for z in current],'node completion from original payload references')
  stop=1+9*bi; ck(b['stop_leaf']==stop,'canonical STOP location')
  expected_leaves.append(([a,sign,'STOP'],1,2*k[a]*ell[4],current))
  for bmode in range(4):
   ck(b['refine_leaves'][bmode]==[stop+1+2*bmode,stop+2+2*bmode],'canonical two chance leaves')
   for ti,tsign in enumerate((-1,1)):
    final=current.copy(); final[bmode]=first_payload+1+2*bmode+ti
    expected_leaves.append(([a,sign,bmode,tsign],2,k[a]*ell[bmode],final))
 for leaf,(pth,dep,cnt,pids) in zip(t['leaves'],expected_leaves):
  ck(leaf['path']==pth and leaf['depth']==dep and leaf['count']==cnt and leaf['payload_ids']==pids,'all canonical path counts and payload mapping')
  ck([p[z]['mode'] for z in pids]==mods,'ordered modality references')
  complete=all(p[z]['structural_complete'] for z in pids)
  status0='complete' if complete else ('horizon_failure' if dep==2 else 'illegal_stop')
  ck(leaf['structural_complete']==complete and leaf['terminal_status']==status0,'terminal completeness status')
  ck(dep==2 or cnt==0 or complete,'positive STOP completion')
  fee=F(8+5*dep+1+(dep<2),64); q=sum((qualities[z] for z in pids),F(0))/8+min(qualities[z] for z in pids)/2
  ck(rat(leaf['fee'])==fee and rat(leaf['quality'])==q,'saved quality fee rational consistency')
  reward=q-fee if complete else F(-1)
  ck(rat(leaf['reward'])==reward and leaf['reward_q32_raw']==round(reward*(1<<32)),'recorded reward and exact Q32 rounding')
  ck(abs(reward-F(leaf['reward_q32_raw'],1<<32))<=F(1,1<<33),'recorded quantization half ulp')
  for mode,z in enumerate(pids): mean_totals[mode]+=qualities[z]
  if cnt>0: atoms.append({'count':cnt,'reward_q32_raw':leaf['reward_q32_raw'],'continuation_f64_bits':'0000000000000000'})
 ck(sum(l['count'] for l in t['leaves'])==1024,'complete tree count sum')
 ck(t['failure_probability_count']==sum(l['count'] for l in t['leaves'] if not l['structural_complete']),'recorded failure count')
ck(contexts==rd['content_gate']['context_ids'],'ordered train participant binding')
expected_raw=json.dumps({'eta_f64_bits':'3ff0000000000000','atoms':atoms},sort_keys=True,separators=(',',':')).encode('ascii')
original_raw=original('calculation/joint_gated/round_01/actual/interval_input.json')
ck(original_raw in (expected_raw,expected_raw+b'\n'),'full strict input original bytes reconstructed')
ck(hashlib.sha256(original_raw).hexdigest()==rd['strict_reference_input_sha256'],'actual decision strict input hash')
interval=parse(original('calculation/joint_gated/round_01/actual/interval.json'))
ck(interval['input_sha256']==hashlib.sha256(expected_raw).hexdigest() and interval['atom_count']==len(atoms) and interval['total_count']==8192,'original interval record binding only')
ck(sum(x['count'] for x in atoms)==8192 and len(atoms)<=584,'complete train count law')
means=[pair(x/F(584)) for x in mean_totals]
ck(means==rd['content_gate']['quality_after'],'fixed uniform canonical means data consistency')
comparisons=[]
arms=['factorized_gated','joint_gated','joint_ungated','static_gated']
for arm in arms:
 for category,before,after in [('train','train_initial','round_01/actual'),('eval','eval_initial','eval_final')]:
  changed=menu_changed=same_menu_changed=state_changed=prob_changed=0; all_changed=[]; old_patterns=Counter(); new_patterns=Counter(); menu_transitions=Counter(); context=[]
  for i in range(8):
   bpath=f'calculation/{arm}/{before}/tree_{i:02d}.json'; apath=f'calculation/{arm}/{after}/tree_{i:02d}.json'
   bt=tree(bpath); at=tree(apath)
   ck(bt['video_id']==at['video_id'] and bt['requested_modalities']==at['requested_modalities'],'canonical comparison same context request')
   context.append(bt['video_id'])
   for j,(bn,an) in enumerate(zip(bt['policy_nodes'],at['policy_nodes'])):
    diff=bn['integer_counts']!=an['integer_counts']; menu=bn['legal_actions']!=an['legal_actions']
    changed+=diff; menu_changed+=menu; same_menu_changed+=diff and not menu
    state_changed+=bn['state_f32_hex']!=an['state_f32_hex']; prob_changed+=bn['policy_f32_hex']!=an['policy_f32_hex']
    old_patterns[tuple(bn['integer_counts'])]+=1; new_patterns[tuple(an['integer_counts'])]+=1
    menu_transitions[(tuple(bn['legal_actions']),tuple(an['legal_actions']))]+=1
    if diff: all_changed.append([i,j])
  comparisons.append({'arm':arm,'comparison':category,'before':before,'after':after,'contexts':context,'canonical_positions':72,'counts_changed':changed,'counts_unchanged':72-changed,'legal_menu_changed':menu_changed,'counts_changed_same_legal_menu':same_menu_changed,'state_words_changed':state_changed,'probability_words_changed':prob_changed,'before_patterns':[{'counts':list(k),'nodes':v} for k,v in old_patterns.items()],'after_patterns':[{'counts':list(k),'nodes':v} for k,v in new_patterns.items()],'legal_menu_transitions':[{'before':list(k[0]),'after':list(k[1]),'nodes':v} for k,v in menu_transitions.items()],'changed_positions':all_changed})
max5=max(five_legal_ratios)
report={'schema':'policy-only-original-data-and-counts-review.v1','passed':True,'model_or_candidate_execution':False,'AST_or_archive_import':False,'new_exp_log_tanh_softmax_calls':0,'rescore_media':False,'root':str(ROOT),'root_receipt_git_blob':identities['ROOT_RECEPTION.json']['git_blob'],'archive_git_blob':rec['archive_git_blob'],'input_file_count':len(identities),'input_file_bytes':sum(x['bytes'] for x in identities.values()),'input_identities':identities,'check_count':check_total,'checks_by_group':dict(checks),'frozen_checkpoint_sha256':cp_sha,'policy_parameters':policy_meta,'training_contexts':contexts,'training_nodes':72,'training_leaves':584,'training_positive_atoms':len(atoms),'training_count_total':8192,'training_distinct_actual_actor_inputs':len(seen_input),'training_distinct_reported_history_digests':len(seen_digest),'training_fixed_mu_quality_means':means,'strict_training_input_sha256':hashlib.sha256(original_raw).hexdigest(),'comparison_scope':'same canonical node positions, not same h or same generator, not isolated policy causal attribution','comparisons':comparisons,'all_observed_counts':[{'counts':list(k),'node_occurrences':v} for k,v in observed_count_patterns.items()],'unique_tree_files':len(parsed_trees),'unique_node_occurrences':sum(len(t['policy_nodes']) for t in parsed_trees.values()),'five_legal_nodes':len(five_legal_ratios),'five_legal_exact_ratio_bound':['47','2'],'five_legal_all_strictly_below_bound':True,'five_legal_maximum_ratio':pair(max5[0]),'five_legal_maximum_ratio_location':{'path':max5[1],'node':max5[2]},'five_legal_observed_max_count':max(x[3] for x in five_legal_ratios),'class_cap_scope':'observed F32 probabilities and exact largest-remainder counts; no future candidate evaluated','future_candidate_source_pass':False,'full_public_history_recovered':False,'archive_full490_reverification_repeated_here':False}
print(json.dumps(report,ensure_ascii=False,separators=(',',':')))
