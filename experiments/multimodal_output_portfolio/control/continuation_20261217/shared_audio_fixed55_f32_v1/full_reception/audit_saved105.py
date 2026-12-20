"""Independent saved-byte audit; no archived imports, model, codec, exp/log or solver."""
import hashlib, json, pathlib, struct
from fractions import Fraction as F
BASE=pathlib.Path('/workspace/scratch/722d298732ac/.audit_tmp/shared_audio_fixed55_f32_v1')
ROOT=BASE/'actual_reception_complete'
OLD59=pathlib.Path('/workspace/scratch/722d298732ac/.audit_tmp/recovered_archives/old59')
TARGETS=pathlib.Path('/workspace/scratch/722d298732ac/.audit_tmp/fixed55_restoration_v1/targets')
checks=0
def need(ok,label):
    global checks
    if not ok: raise ValueError(label)
    checks+=1
def sha(raw): return hashlib.sha256(raw).hexdigest()
def data(name): return json.loads((ROOT/name).read_bytes())
def frac(x): return F(int(x[0]),int(x[1]))
def pair(x): return [str(x.numerator),str(x.denominator)]
def units(word):
    e,m=(word>>23)&255,word&((1<<23)-1)
    need(e!=255,'finite F32 word')
    v=m if e==0 else ((1<<23)+m)<<(e-1)
    return -v if word>>31 else v
def q32_rne(q):
    q*=1<<32
    w,r=divmod(q.numerator,q.denominator)
    return w+int(2*r>q.denominator or (2*r==q.denominator and w%2))
def split_payloads(tree,raw):
    st=tree['payload_storage']
    need(st['count']==len(st['offsets'])==len(tree['payloads'])==76,'76 payload offsets')
    need(st['bundle']['bytes']==len(raw) and st['bundle']['sha256']==sha(raw),'whole bundle identity')
    parts=[];cursor=0
    for p,offset in zip(tree['payloads'],st['offsets']):
        need(offset==cursor,'contiguous bundle')
        part=raw[offset:offset+p['bytes']]
        need(len(part)==p['bytes'] and sha(part)==p['sha256'],'complete payload SHA')
        parts.append(part);cursor+=len(part)
    need(cursor==len(raw),'no bundle tail')
    return parts
def pcm(raw):
    head=b'RIFF'+struct.pack('<I',32036)+b'WAVEfmt '+struct.pack('<IHHIIHH',16,1,1,16000,32000,2,16)+b'data'+struct.pack('<I',32000)
    need(len(raw)==32044 and raw[:44]==head,'saved PCM16 WAV structure')
    return struct.unpack('<16000h',raw[44:])
def feedback(v):
    return struct.pack('<16d',*(sum(v[16000*k//15:16000*(k+1)//15])/32768.0/(16000*(k+1)//15-16000*k//15) for k in range(15)),1.0).hex()
plan=json.loads((BASE/'reception_pack_preparation/RECEPTION_DIFF.json').read_bytes())
pins={r['name']:{'bytes':r['bytes'],'sha256':r['sha256']} for r in plan['received_primary']+plan['old_bytes_available_but_current_remote_identity_pending']+plan['missing']}
need(len(pins)==105 and sum(p['bytes'] for p in pins.values())==35181602,'exact105 pinned bytes')
need({p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file()}==set(pins),'full105 physical namespace')
inventory=[]
for name,pin in sorted(pins.items()):
    raw=(ROOT/name).read_bytes()
    need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'identity '+name)
    inventory.append({'name':name,**pin,'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()})
manifest=data('run_01/ARTIFACT_MANIFEST.json');collection=data('carrier/COLLECTION.json');carrier=data('carrier/RECEIPT.json')
science={x['name']:{'bytes':x['bytes'],'sha256':x['sha256']} for x in manifest['files']}
science['ARTIFACT_MANIFEST.json']=pins['run_01/ARTIFACT_MANIFEST.json']
need(len(science)==87 and manifest['complete'] is True and collection['files']==science,'87 science manifest')
need(sum(p['bytes'] for p in science.values())==35131084 and manifest['total_before_manifest']==35119509,'science byte sum')
carrier_pins=dict(carrier['carrier_files_before_receipt']);carrier_pins['RECEIPT.json']=pins['carrier/RECEIPT.json']
need(len(carrier_pins)==18 and all(pins['carrier/'+n]==p for n,p in carrier_pins.items()) and sum(p['bytes'] for p in carrier_pins.values())==50518,'18 carrier originals')
need(carrier['complete'] is True and carrier['process_exit_code']==0 and carrier['unit_stopped_observed'] is True and carrier['unknown_lifecycle'] is False and carrier['scientific_start_attempts']==1 and carrier['scientific_retries']==0,'single completed carrier')
need(collection['complete'] is True and collection['decision']=='COMMIT' and collection['service_client_exit']==0,'recorded collection COMMIT')
cp=[(ROOT/('run_01/checkpoints/'+n+'.f32le')).read_bytes() for n in ('incumbent','proposed','retained')]
need(cp[1]==cp[2] and len(cp[0])==len(cp[1])==3308492,'whole retained checkpoint')
need(sha(cp[0])=='677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8' and sha(cp[1])=='583913b24b215bbd8e1ddf2d618f58926f23b46d60dfb6ff3b0f85ff276496d5','whole checkpoint pins')
need(cp[0]==(OLD59/'checkpoints/proposed.f32le').read_bytes(),'incumbent old677d full bytes')
changes=[];norm2=0
for off in range(0,len(cp[0]),4):
    a,b=int.from_bytes(cp[0][off:off+4],'little'),int.from_bytes(cp[1][off:off+4],'little')
    need((a&0x7fffffff)<=0x40800000 and (b&0x7fffffff)<=0x40800000,'finite parameter box')
    if a!=b:
        need(2408908<=off<2472908,'only head2 bias changed')
        difference=units(b)-units(a);norm2+=difference*difference
        changes.append({'byte_offset':off,'coordinate':(off-2408908)//4,'old_f32_hex':cp[0][off:off+4].hex(),'new_f32_hex':cp[1][off:off+4].hex()})
need(len(changes)==110,'exact110 changed words')
bias=data('run_01/head2_bias_changes.json')
need(changes==bias['rows'] and norm2==int(bias['squared_norm_integer']) and bias['squared_norm_scale_exponent']==-298,'complete exact displacement')
need(bias['parameter_R8_enforced'] is False and bias['norm_center_checkpoint_sha256']==sha(cp[0]),'radius diagnostic scope')
for name,raw in zip(('incumbent','proposed','retained'),cp):
    need(sha(raw[57088:57548])=='dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d','115 frozen policy words')
    need(data('run_01/checkpoints/'+name+'.layout.json')['sha256']==sha(raw),'layout full checkpoint')
scientific_input=data('run_01/input.original.json')
words_raw=(BASE/'FIXED55_NEW_WORDS.json').read_bytes();words=json.loads(words_raw)
need(len(words_raw)==scientific_input['roles']['fixed55_words']['bytes'] and sha(words_raw)==scientific_input['roles']['fixed55_words']['sha256'],'fixed saved word input identity')
need(len(words['changes'])==110,'complete110 planned words without duplicates')
word_map={x['checkpoint_byte_offset']:x for x in words['changes']}
need(set(word_map)=={x['byte_offset'] for x in changes},'fixed110 positions')
for row in changes:
    planned=word_map[row['byte_offset']]
    need(planned['candidate_f32_le_hex']==row['new_f32_hex'] and planned['coordinate']==row['coordinate'],'installed exact saved words')
coeff_path=pathlib.Path('/workspace/scratch/722d298732ac/.audit_tmp/recovered_archives/shared_originals/COEFFICIENTS.json')
coeff_raw=coeff_path.read_bytes();coeff=json.loads(coeff_raw)
need(len(coeff_raw)==scientific_input['roles']['shared_coefficients']['bytes'] and sha(coeff_raw)==scientific_input['roles']['shared_coefficients']['sha256'],'original64 coefficient input identity')
all_pairs=coeff['normalized_pairs'];signed_coefficients=words['signed_coefficients55']
need(len(all_pairs)==len(signed_coefficients)==64 and sum(v!=0 for v in signed_coefficients)==55,'original64 fixed55 subset')
signed=[];z=[0]*16000
for p,amplitude in zip(all_pairs,signed_coefficients):
    if amplitude==0:continue
    need(amplitude==p['sign']*p['d'],'unchanged selected full amplitude')
    i,j,d=p['i'],p['j'],p['d'];need(z[i]==z[j]==0,'disjoint residual coordinates')
    z[i],z[j]=amplitude,-amplitude;signed.append(p)
need(sum(x*x for x in z)==4137146 and sha(struct.pack('<16000h',*z))==words['residual_i16le_sha256'],'fixed55 full residual')
need(all(sum(z[16000*k//15:16000*(k+1)//15])==0 for k in range(15)),'15 zero-sum bins')
trees={};bodies={};metrics={};strict_inputs={}
for cohort in ('train_baseline','train_candidate','retained_dev'):
    trees[cohort]=[];bodies[cohort]=[];metrics[cohort]=[];atoms=[]
    for i in range(8):
        stem=f'run_01/{cohort}/tree_{i:02d}'
        t=data(stem+'.json');raw=(ROOT/(stem+'.payloads.bin')).read_bytes()
        need(len(t['policy_nodes'])==9 and len(t['first_branches'])==8 and len(t['leaves'])==73,'complete canonical shape')
        pieces=split_payloads(t,raw);trees[cohort].append(t);bodies[cohort].append(pieces)
        need(t['actual_head_outputs']==t['actual_byte_decodes']==76 and t['policy_calls']==9 and t['rng_calls']==0,'recorded tree schedule')
        for node in t['policy_nodes']:
            need(node['legal_actions']==list(range(5)),'complete five legal actions')
            rawp=bytes.fromhex(node['policy_f32_hex']);need(len(rawp)==20,'five saved probability words')
            pw=[units(w) for (w,) in struct.iter_unpack('<I',rawp)]
            need(all(w>0 for w in pw),'positive saved probabilities')
            pp=[F(w,sum(pw)) for w in pw]
            need([pair(v) for v in pp]==node['normalized_represented_probabilities'],'exact represented probabilities')
            qq=[11*p for p in pp];integral=[q.numerator//q.denominator for q in qq]
            order=sorted(range(5),key=lambda j:(-(qq[j]-integral[j]),j))
            for j in order[:11-sum(integral)]:integral[j]+=1
            need([1+x for x in integral]==node['integer_counts'],'independent exact integer counts')
        k=t['policy_nodes'][0]['integer_counts'];counts=[64*k[4]]
        need(t['leaves'][0]['path']==['STOP'],'root STOP included')
        for bi,branch in enumerate(t['first_branches']):
            a=bi//2;sigma=(-1,1)[bi%2];ell=t['policy_nodes'][bi+1]['integer_counts']
            need(branch['first_action']==a and branch['stop_leaf']==len(counts) and len(branch['refine_leaves'])==4,'first branch identity')
            need(t['leaves'][len(counts)]['path']==[a,sigma,'STOP'],'first chance and STOP')
            counts.append(2*k[a]*ell[4])
            for b,ids in enumerate(branch['refine_leaves']):
                need(ids==[len(counts),len(counts)+1],'second chance leaf mapping')
                for sigma2 in (-1,1):
                    need(t['leaves'][len(counts)]['path']==[a,sigma,b,sigma2],'complete action/innovation path')
                    counts.append(k[a]*ell[b])
        need(counts==[l['count'] for l in t['leaves']] and len(counts)==73 and sum(counts)==t['integer_total']==1024,'complete independent chance law')
        need(t['failure_probability_count']==0 and all(l['structural_complete'] and l['terminal_status']=='complete' for l in t['leaves']),'complete status retained')
        mean=[F(0) for _ in range(4)];uniform=[F(0) for _ in range(4)]
        fees=reward=F(0);depth=[0,0,0]
        for leaf in t['leaves']:
            q=[frac(t['payloads'][j]['quality']) for j in leaf['payload_ids']]
            need(all(0<=v<=1 for v in q),'quality field range')
            joint=sum(q,F(0))/8+min(q)/2;fee=F(8+5*leaf['depth']+1+(leaf['depth']<2),64)
            need(frac(leaf['quality'])==joint and frac(leaf['fee'])==fee and frac(leaf['reward'])==joint-fee,'rational joint quality and full fee')
            need(leaf['reward_q32_raw']==q32_rne(joint-fee),'independent RNE Q32')
            w=F(leaf['count'],1024);fees+=w*fee;reward+=w*(joint-fee);depth[leaf['depth']]+=leaf['count']
            for m in range(4):mean[m]+=w*q[m];uniform[m]+=q[m]/73
            atoms.append({'count':leaf['count'],'reward_q32_raw':leaf['reward_q32_raw'],'continuation_f64_bits':'0000000000000000'})
        metrics[cohort].append({'video_id':t['video_id'],'policy_weighted_quality':[pair(v) for v in mean],'fixed_mu_quality':[pair(v) for v in uniform],'expected_fee':pair(fees),'expected_reward':pair(reward),'depth_mass':depth})
    original=(ROOT/f'run_01/{cohort}/interval_input.json').read_bytes()
    reconstructed=json.dumps({'eta_f64_bits':'3ff0000000000000','atoms':atoms},sort_keys=True,separators=(',',':')).encode('ascii')
    need(original==reconstructed,'strict interval complete input raw bytes')
    interval=data(f'run_01/{cohort}/interval.json')
    need(interval['input_sha256']==sha(original) and interval['atom_count']==584 and interval['total_count']==8192,'saved interval identity')
    strict_inputs[cohort]=interval
quality=data('run_01/quality_measures.json');decision=data('run_01/decision.json')
old_quality_raw=pathlib.Path('/workspace/scratch/722d298732ac/.audit_tmp/fixed55_restoration_v1/old44/quality_measures.json').read_bytes()
need(len(old_quality_raw)==scientific_input['roles']['recovery_quality']['bytes'] and sha(old_quality_raw)==scientific_input['roles']['recovery_quality']['sha256'],'original saved recovery quality identity')
old_quality=json.loads(old_quality_raw)
need(quality['fixed_floors']==old_quality['fixed_floors'] and quality['fixed_floors']['checkpoint_sha256']=='95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2','same original95899 floor independent of current677d')
floor_margins=[]
for key,cohort in (('baseline','train_baseline'),('candidate','train_candidate')):
    for i,row in enumerate(metrics[cohort]):
        recorded=quality[key]['contexts'][i]
        need(all(recorded[k]==v for k,v in row.items()),'full actual context metrics')
    for field in ('policy_weighted_quality','fixed_mu_quality'):
        average=[sum(frac(r[field][m]) for r in metrics[cohort])/8 for m in range(4)]
        need([pair(v) for v in average]==quality[key][field],'global1/8 context prior metrics')
for i in range(8):
    for m in range(4):
        q=frac(metrics['train_candidate'][i]['policy_weighted_quality'][m])
        threshold=frac(quality['fixed_floors']['rows'][i]['policy_law_quality_floor'][m])
        row=decision['conditional32_floor']['rows'][4*i+m]
        need(frac(row['candidate'])==q and frac(row['floor'])==threshold and frac(row['difference'])==q-threshold and row['passed'] is True and q>=threshold,'original32 conditional floor exact')
        floor_margins.append(q-threshold)
need(sum(x>0 for x in floor_margins)==8 and sum(x==0 for x in floor_margins)==24,'8 positive audio floors24ties')
SSE_rows=[];pair_minima=[None]*55;pcm_words=0;non_audio=0;history_changes=0
method=data('run_01/method_invariants.json')
for i in range(8):
    old,new=trees['train_baseline'][i],trees['train_candidate'][i]
    for key in ('video_id','targets_sha256','encoder_memory','requested_modalities','integer_total','failure_probability_count'):
        need(old[key]==new[key],'same public semantic context')
    for a,b in zip(old['policy_nodes'],new['policy_nodes']):
        need({k:v for k,v in a.items() if k!='public_history_sha256'}=={k:v for k,v in b.items() if k!='public_history_sha256'},'h/p/counts path correspondence')
        history_changes+=int(a['public_history_sha256']!=b['public_history_sha256'])
    for a,b in zip(old['first_branches'],new['first_branches']):
        need({k:v for k,v in a.items() if k!='public_key'}=={k:v for k,v in b.items() if k!='public_key'},'branch same except raw history')
    for a,b in zip(old['leaves'],new['leaves']):
        need(all(a[k]==b[k] for k in ('payload_ids','count','depth','path','fee','structural_complete','terminal_status')),'full path/law/fee preserved')
    target_raw=(TARGETS/f'target_{i:02d}.wav').read_bytes()
    need(sha(target_raw)==old['targets_sha256'][2],'fixed target bytes')
    target=pcm(target_raw)
    for j,(a,b) in enumerate(zip(old['payloads'],new['payloads'])):
        rawa,rawb=bodies['train_baseline'][i][j],bodies['train_candidate'][i][j]
        if a['mode']!='audio':
            need(a==b and rawa==rawb,'all non-audio exact bytes/fields')
            non_audio+=1
            continue
        ya,yb=pcm(rawa),pcm(rawb)
        mismatches=sum(x+dz!=y for x,dz,y in zip(ya,z,yb))
        need(mismatches==0,'all16000 actual PCM residual comparisons')
        pcm_words+=len(yb)
        need(all(-32767<=y<=32767 for y in yb),'actual PCM unclipped')
        need(a['feedback_f64_hex']==b['feedback_f64_hex']==feedback(ya)==feedback(yb),'all16 F64 feedback bytes identical')
        same_fields=('mode','bytes','decoded_valid','decode_status','structural_complete','emission_public_state_f32_hex','model_head_argument_state_f32_hex','text_uses_encoder_memory')
        need(all(a[k]==b[k] for k in same_fields),'same head input public state')
        before=sum((x-t)**2 for x,t in zip(ya,target));after=sum((y-t)**2 for y,t in zip(yb,target));gain=before-after
        need(frac(a['quality'])==1-F(before,16000*65535**2) and frac(b['quality'])==1-F(after,16000*65535**2),'full saved PCM SSE rational quality')
        gains=[]
        for pi,p in enumerate(signed):
            g=(target[p['i']]-ya[p['i']])-(target[p['j']]-ya[p['j']])
            v=2*p['d']*(p['sign']*g-p['d']);gains.append(v)
            pair_minima[pi]=v if pair_minima[pi] is None else min(pair_minima[pi],v)
        need(sum(gains)==gain,'55 pair arithmetic equals actual SSE')
        r=method['SSE_rows'][len(SSE_rows)]
        need(r['context_index']==i and r['payload_index']==j and r['old_sse']==before and r['new_sse']==after and r['old_minus_new_sse']==gain and r['PCM_mismatch_count']==0,'recorded occurrence arithmetic')
        SSE_rows.append({'context_index':i,'video_id':old['video_id'],'payload_id':j,'old_sse':before,'new_sse':after,'old_minus_new_sse':gain})
need(len(SSE_rows)==152 and pcm_words==2432000 and non_audio==456,'whole training payload domain')
need(min(r['old_minus_new_sse'] for r in SSE_rows)==method['D_min']==-1415790 and sum(r['old_minus_new_sse']<0 for r in SSE_rows)==19,'19 negative gains preserved')
need(pair_minima==method['requested_fixed55_pair_minima'] and sum(pair_minima)==method['sum_requested_fixed55_pair_minima'],'all pair minima')
need(method['passed'] is True and method['all_2432000_PCM_words_equal_requested'] is True and method['every_occurrence_or_pair_positive_gain_required'] is False,'actual method original scope')
oldi,newi=strict_inputs['train_baseline'],strict_inputs['train_candidate']
endpoint=lambda x:F(int(x['numerator']),int(x['denominator']))
gain_lower=endpoint(newi['ce_interval']['lower'])-endpoint(oldi['ce_interval']['upper'])
need(frac(decision['strict_CE']['new_minus_old_quantized_ce_lower'])==gain_lower and frac(decision['strict_CE']['unquantized_ce_gain_lower'])==gain_lower-F(1,1<<32) and gain_lower>F(1,1<<32),'saved CE endpoints and two-rounding margin')
verification=data('run_01/verification.json')
need(verification['complete'] is True and verification['program_exit_code']==0 and verification['decision']=='COMMIT' and decision['decision']=='COMMIT' and decision['committed'] is True,'actual scientific COMMIT')
need(verification['fixed_word_installations']==1 and verification['inverse_calls']==verification['inverse_head_entries']==verification['inverse_head_returns']==0,'one install zero inverse recorded')
need(verification['fresh_head_returns']==1824 and verification['fresh_policy_returns']==216 and verification['fresh_initial_returns']==24 and verification['fresh_advance_returns']==192,'saved actual fresh schedule')
need(decision['candidate']==decision['retained'] and decision['candidate']['checkpoint_sha256']==sha(cp[1]) and decision['incumbent']['checkpoint_sha256']==sha(cp[0]),'functional whole checkpoint binding')
for key in ('candidate','incumbent','retained'):
    body={k:v for k,v in decision[key].items() if k!='identity_sha256'}
    encoded=(json.dumps(body,sort_keys=True,separators=(',',':'))+'\n').encode()
    need(sha(encoded)==decision[key]['identity_sha256'],'functional canonical identity')
cg=data('run_01/runtime_resources.json')['cgroup_initial'];final=data('run_01/cgroup_final.json')
need(cg['memory_max_bytes']==1073741824 and cg['swap_max_bytes']==0 and cg['cpu_max']==['100000','100000'],'actual scientific cgroup')
need(all(final[k]==cg[k] for k in ('path','memory_max_bytes','swap_max_bytes','cpu_max')),'final cgroup binding')
need(verification['development_archive_decoded_after_decision'] is True and decision['development_used_for_selection'] is False and decision['deployment_accepted'] is False,'recorded decision-only dev and no deployment')
unit=dict(line.split('=',1) for line in (ROOT/'carrier/unit_final.stdout').read_text().splitlines() if '=' in line)
need(unit['Id']=='hepta-shared-audio-fixed55-f32-desktop-20261218-v1.service' and unit['LoadState']=='not-found' and unit['ActiveState']=='inactive' and unit['MainPID']=='0','actual final exact unit collected and inactive')
report={'schema':'hepta.fixed55.full105-saved-data-audit.v1','passed':True,'checks':checks,
    'files':105,'bytes':35181602,'science_files':87,'carrier_files':18,
    'checkpoint_incumbent_sha256':sha(cp[0]),'checkpoint_retained_sha256':sha(cp[1]),
    'changed_F32_words':110,'all_parameter_displacement_squared_exact':pair(F(norm2,1<<298)),
    'parameter_R8_enforced':False,'actual_COMMIT':True,'fresh_trees':24,
    'payloads_whole_SHA_checked':1824,'training_PCM_words_independently_compared':pcm_words,
    'training_non_audio_payloads_identical':non_audio,'SSE_rows':SSE_rows,
    'negative_training_occurrences':19,'D_min':-1415790,
    'own_law_floor_margins':[pair(v) for v in floor_margins],
    'saved_quantized_CE_gain_lower':pair(gain_lower),
    'saved_unquantized_CE_gain_lower':pair(gain_lower-F(1,1<<32)),
    'raw_history_hash_changes_not_rejected':history_changes,
    'new_model_codec_imports':0,'new_exp_log_solver_calls':0,
    'interval_scope':'saved interval SHA and complete input binding; exact endpoint subtraction, no exp/log recomputation',
    'non_audio_quality_scope':'saved quality fields plus unchanged complete payload bytes; no codec scoring rerun',
    'development_scope':'all8 actual trees/media/law originals hashed; no target-based dev rescoring in this reader',
    'dynamic_trace_scope':'counters and read-order are saved evidence, not reexecution',
    'normal_external_terminal_scope':'ROOT separately retains normal terminal; original carrier stopped receipt bound',
    'source_inventory':inventory}
raw=(json.dumps(report,sort_keys=True,indent=2)+'\n').encode()
with (BASE/'full_reception/FULL105_AUDIT.json').open('xb') as stream:stream.write(raw)
print(json.dumps({'passed':True,'checks':checks,'report_bytes':len(raw),'report_sha256':sha(raw)}))
