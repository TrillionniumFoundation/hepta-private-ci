"""Fixed A/B/C saved-PCM arithmetic; no archived imports, model, codec or solver."""
import errno, hashlib, json, os, resource, signal, stat, struct, sys, time
from pathlib import Path
from fractions import Fraction as F

SCHEMA = 'hepta.fixed55.abc-saved-pcm.v1'
A_SHA = '677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8'
C_SHA = '583913b24b215bbd8e1ddf2d618f58926f23b46d60dfb6ff3b0f85ff276496d5'
POLICY_SHA = 'dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d'
KAPPA_SHA = '95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2'
MODES = ['text', 'image', 'audio', 'video']
K = 16000 * 65535 ** 2
CAPS = {f'contexts/{s}_{i:02d}.json':262144 for s in ('train','dev') for i in range(8)}
CAPS.update({'SOURCE.original.py':65536, 'INPUT.original.json':131072,
             'INPUT_ADMISSION.json':262144, 'RESULT.json':262144,
             'RECEIPT.json':131072, 'ARTIFACT_MANIFEST.json':131072})
START, CPU_START, CHECKS, PUBLISHING = time.monotonic(), time.process_time(), 0, False


class Unknown(Exception):
    pass


def tick():
    if time.monotonic()-START >= (108 if PUBLISHING else 100):
        raise Unknown('publication_deadline' if PUBLISHING else 'work_deadline')


def need(ok, label):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'))+'\n').encode('ascii')


def fraction(value):
    need(isinstance(value,list) and len(value)==2, 'fraction pair')
    n,d = int(value[0]),int(value[1])
    need(d>0 and max(abs(n).bit_length(),d.bit_length())<=4096, 'bounded positive denominator')
    return F(n,d)


def pair(value):
    return [str(value.numerator),str(value.denominator)]


def stamp(s):
    return [str(s.st_dev),str(s.st_ino),s.st_size,str(s.st_mtime_ns),str(s.st_ctime_ns)]


def read_exact(path,pin):
    tick()
    need(type(pin['bytes']) is int and 0<=pin['bytes']<=4194304, 'input file bound')
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size==pin['bytes'], 'regular pinned input')
        chunks,remaining = [],pin['bytes']+1
        while remaining:
            block = os.read(fd,min(65536,remaining))
            if not block:
                break
            chunks.append(block); remaining-=len(block)
        raw = b''.join(chunks)
        need(stamp(before)==stamp(os.fstat(fd))==stamp(os.stat(path,follow_symlinks=False)), 'same fd/path observed identity')
        need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'], 'whole input bytes and SHA')
        return raw,stamp(before)
    finally:
        os.close(fd)


class Output:
    def __init__(self,root):
        self.root=Path(root); self.root.mkdir(mode=0o700,exist_ok=False)
        (self.root/'contexts').mkdir(mode=0o700); self.used=0

    def write(self,name,value,raw=False):
        tick(); data=value if raw else encoded(value)
        need(name in CAPS and len(data)<=CAPS[name], 'named output cap')
        need(self.used+len(data)<=sum(CAPS.values()), 'aggregate output cap')
        fd=os.open(self.root/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as stream:
            stream.write(data); stream.flush()
        self.used+=len(data)

    def inventory(self):
        rows,invalid=[],[]
        for p in sorted(self.root.rglob('*')):
            if p.is_dir() and not p.is_symlink():
                need(p==self.root/'contexts','only fixed output directory'); continue
            name=p.relative_to(self.root).as_posix()
            need(name in CAPS and not p.is_symlink(),'only named regular outputs')
            size=p.stat().st_size; need(size<=CAPS[name],'actual output cap')
            raw,_=read_exact(p,{'bytes':size,'sha256':sha(p.read_bytes())})
            if name.endswith('.json'):
                try:
                    json.loads(raw); need(raw.endswith(b'\n'),'JSON record boundary')
                except (ValueError,UnicodeError):
                    invalid.append(name)
            rows.append({'name':name,'bytes':len(raw),'sha256':sha(raw)})
        self.used=sum(r['bytes'] for r in rows)
        need(self.used<=sum(CAPS.values()),'actual total output cap')
        return rows,invalid


def configure():
    def stopped(signum,frame):
        raise Unknown('signal_'+str(signum))
    for sig in (signal.SIGALRM,signal.SIGXCPU,signal.SIGXFSZ,signal.SIGTERM,signal.SIGINT):
        signal.signal(sig,stopped)
    for limit,bounds in ((resource.RLIMIT_AS,(268435456,268435456)),(resource.RLIMIT_CPU,(100,101)),(resource.RLIMIT_FSIZE,(4194304,4194304)),(resource.RLIMIT_NOFILE,(32,32)),(resource.RLIMIT_CORE,(0,0))):
        resource.setrlimit(limit,bounds)
    cpus=sorted(os.sched_getaffinity(0)); need(bool(cpus),'available CPU')
    os.sched_setaffinity(0,{cpus[0]})
    nice=os.getpriority(os.PRIO_PROCESS,0)
    if nice<15: os.nice(15-nice)
    signal.alarm(110)
    return {'python':sys.version,'executable':sys.executable,'affinity':sorted(os.sched_getaffinity(0)),'nice':os.getpriority(os.PRIO_PROCESS,0),'AS':list(resource.getrlimit(resource.RLIMIT_AS)),'CPU':list(resource.getrlimit(resource.RLIMIT_CPU)),'FSIZE':list(resource.getrlimit(resource.RLIMIT_FSIZE)),'NOFILE':list(resource.getrlimit(resource.RLIMIT_NOFILE)),'cgroup_limit_claimed':False,'processes_created':0}


def pcm(raw,generated):
    header=b'RIFF'+struct.pack('<I',32036)+b'WAVEfmt '+struct.pack('<IHHIIHH',16,1,1,16000,32000,2,16)+b'data'+struct.pack('<I',32000)
    need(len(raw)==32044 and raw[:44]==header,'exact saved PCM16 mono WAV')
    v=struct.unpack('<16000h',raw[44:])
    if generated: need(all(-32767<=x<=32767 for x in v),'generated PCM domain')
    return v


def feedback(v):
    return struct.pack('<16d',*(sum(v[16000*k//15:16000*(k+1)//15])/32768.0/(16000*(k+1)//15-16000*k//15) for k in range(15)),1.0).hex()


def units(word):
    e,m=(word>>23)&255,word&((1<<23)-1)
    need(word>>31==0 and e!=255,'positive finite probability F32')
    v=m if e==0 else ((1<<23)+m)<<(e-1)
    need(v>0,'nonzero probability F32')
    return v


def load_tree(tree,raw):
    need(tree['schema']=='neural-media-complete-tree-payload-v1','saved complete tree schema')
    need(len(tree['payloads'])==76 and len(tree['policy_nodes'])==9 and len(tree['first_branches'])==8 and len(tree['leaves'])==73,'76/9/8/73 shape')
    need(tree['integer_total']==1024 and tree['failure_probability_count']==0 and tree['requested_modalities']==[True]*4,'fixed complete law support')
    st=tree['payload_storage']
    need(st['count']==76 and len(st['offsets'])==76 and st['bundle']['bytes']==len(raw) and st['bundle']['sha256']==sha(raw),'whole payload bundle')
    parts,cursor=[],0
    for p,offset in zip(tree['payloads'],st['offsets']):
        need(offset==cursor and type(p['bytes']) is int and 0<=p['bytes']<=32768,'contiguous bounded payload')
        part=raw[cursor:cursor+p['bytes']]
        need(len(part)==p['bytes'] and sha(part)==p['sha256'],'full payload SHA')
        need(p['decoded_valid'] and p['structural_complete'] and p['decode_status']=='ok','saved complete payload status')
        need(0<=fraction(p['quality'])<=1,'saved quality range')
        parts.append(part); cursor+=p['bytes']
    need(cursor==len(raw),'no bundle tail')
    for node in tree['policy_nodes']:
        need(node['legal_actions']==list(range(5)) and len(bytes.fromhex(node['state_f32_hex']))==64,'complete five actions and state words')
        rawp=bytes.fromhex(node['policy_f32_hex']); need(len(rawp)==20,'five probability words')
        u=[units(w) for w, in struct.iter_unpack('<I',rawp)]; q=[F(w,sum(u)) for w in u]
        need([pair(v) for v in q]==node['normalized_represented_probabilities'],'exact represented probabilities')
        scaled=[11*v for v in q]; integers=[v.numerator//v.denominator for v in scaled]
        order=sorted(range(5),key=lambda j:(-(scaled[j]-integers[j]),j))
        for j in order[:11-sum(integers)]: integers[j]+=1
        need([1+v for v in integers]==node['integer_counts'],'independent saved count arithmetic')
    root=tree['leaves'][0]
    need(root['path']==['STOP'] and root['payload_ids']==[0,1,2,3],'canonical initial four outputs')
    addresses={m:['initial',m] for m in range(4)}
    counts=[64*tree['policy_nodes'][0]['integer_counts'][4]]
    def emission(previous,leaf,mode,address):
        ids=leaf['payload_ids']
        need(len(ids)==4 and all(ids[m]==previous[m] for m in range(4) if m!=mode),'one emitted modality per branch')
        j=ids[mode]
        need(type(j) is int and 0<=j<76 and j not in addresses,'new payload occurrence')
        addresses[j]=address
    for bi,branch in enumerate(tree['first_branches']):
        a,sigma=bi//2,(-1,1)[bi%2]
        k=tree['policy_nodes'][0]['integer_counts']; ell=tree['policy_nodes'][bi+1]['integer_counts']
        need(branch['first_action']==a and branch['stop_leaf']==len(counts) and len(branch['refine_leaves'])==4,'first branch identity')
        first=tree['leaves'][len(counts)]
        need(first['path']==[a,sigma,'STOP'],'first STOP path')
        emission(root['payload_ids'],first,a,['first',a,sigma]); counts.append(2*k[a]*ell[4])
        for b,ids in enumerate(branch['refine_leaves']):
            need(ids==[len(counts),len(counts)+1],'two second chance branches')
            for sigma2 in (-1,1):
                leaf=tree['leaves'][len(counts)]
                need(leaf['path']==[a,sigma,b,sigma2],'second action/innovation path')
                emission(first['payload_ids'],leaf,b,['second',a,sigma,b,sigma2]); counts.append(k[a]*ell[b])
    need(set(addresses)==set(range(76)) and counts==[l['count'] for l in tree['leaves']] and sum(counts)==1024,'full law and all occurrences')
    weights,mu=[F(0) for _ in range(76)],[F(0) for _ in range(76)]
    own,uniform=[F(0) for _ in range(4)],[F(0) for _ in range(4)]
    for leaf in tree['leaves']:
        need(leaf['structural_complete'] and leaf['terminal_status']=='complete','complete leaf status')
        need(fraction(leaf['fee'])==F(8+5*leaf['depth']+1+(leaf['depth']<2),64),'saved full fee')
        for m,j in enumerate(leaf['payload_ids']):
            need(type(j) is int and 0<=j<76 and tree['payloads'][j]['mode']==MODES[m],'leaf modality map')
            w=F(leaf['count'],1024); weights[j]+=w; mu[j]+=F(1,73)
            own[m]+=w*fraction(tree['payloads'][j]['quality']); uniform[m]+=fraction(tree['payloads'][j]['quality'])/73
    for m in MODES:
        ids=[j for j,p in enumerate(tree['payloads']) if p['mode']==m]
        need(len(ids)==19 and sum(weights[j] for j in ids)==sum(mu[j] for j in ids)==1,'nineteen complete occurrence masses')
    return parts,addresses,weights,mu,own,uniform


def fixed_z(words,coefficients,a_checkpoint,c_checkpoint):
    pairs,signed=coefficients['normalized_pairs'],words['signed_coefficients55']
    need(len(pairs)==len(signed)==64 and sum(v!=0 for v in signed)==55,'frozen64 and selected55')
    need([i for i,v in enumerate(signed) if v==0]==[1,2,16,20,25,34,36,50,52],'unchanged excluded nine')
    z,used=[0]*16000,set()
    for p,amplitude in zip(pairs,signed):
        i,j=p['i'],p['j']
        need(type(i) is int and type(j) is int and 0<=i<j<16000 and i not in used and j not in used,'64 disjoint coordinates')
        used.update((i,j)); need(amplitude==0 or amplitude==p['sign']*p['d'],'original selected full amplitude')
        z[i],z[j]=amplitude,-amplitude
    need(sha(struct.pack('<16000h',*z))==words['residual_i16le_sha256'] and sum(v*v for v in z)==4137146,'full fixed residual identity')
    need(all(sum(z[16000*k//15:16000*(k+1)//15])==0 for k in range(15)),'15 zero-sum bins')
    need(sha(a_checkpoint)==A_SHA and sha(c_checkpoint)==C_SHA and len(a_checkpoint)==len(c_checkpoint)==3308492,'whole A/C checkpoint identity')
    expected=bytearray(a_checkpoint)
    need(len(words['changes'])==110 and len({r['checkpoint_byte_offset'] for r in words['changes']})==110,'110 distinct frozen words')
    for row in words['changes']:
        off=row['checkpoint_byte_offset']; new=bytes.fromhex(row['candidate_f32_le_hex'])
        need(off==2408908+4*row['coordinate'] and len(new)==4 and z[row['coordinate']]!=0,'bias coordinate binding')
        expected[off:off+4]=new
    need(bytes(expected)==c_checkpoint and a_checkpoint[57088:57548]==c_checkpoint[57088:57548] and sha(a_checkpoint[57088:57548])==POLICY_SHA,'whole fixed overlay and unchanged policy')
    return z


def compare_context(split,index,a,c,raw_a,raw_c,target,z):
    pa,aa,wa,mua,qa,uma=load_tree(a,raw_a); pc,ac,wc,muc,qc,umc=load_tree(c,raw_c)
    need(aa==ac and a['video_id']==c['video_id'] and a['targets_sha256']==c['targets_sha256'],'same emission addresses and targets')
    need(sha(target)==a['targets_sha256'][2],'actual target raw bytes'); t=pcm(target,False)
    inv={'same_saved_route_metadata':all(a[k]==c[k] for k in ('source_record_schema','decoder_route','head_argument_is_before_innovation','markov_state','requested_modalities')),
         'initial_encoder_memory_equal':a['encoder_memory']==c['encoder_memory'],'initial_public_hash_equal':a['initial_public_sha256']==c['initial_public_sha256'],
         'policy_node_state_differences':[],'policy_probability_differences':[],'policy_count_differences':[],'policy_other_field_differences':[],
         'raw_history_hash_differences':[],'non_audio_payload_differences':[],'payload_head_input_differences':[],'payload_feedback_differences':[]}
    for j,(x,y) in enumerate(zip(a['policy_nodes'],c['policy_nodes'])):
        for field,out in [('state_f32_hex','policy_node_state_differences'),('policy_f32_hex','policy_probability_differences'),('integer_counts','policy_count_differences'),('public_history_sha256','raw_history_hash_differences')]:
            if x[field]!=y[field]: inv[out].append(j)
        excluded={'state_f32_hex','policy_f32_hex','integer_counts','public_history_sha256','normalized_represented_probabilities'}
        if {k:v for k,v in x.items() if k not in excluded}!={k:v for k,v in y.items() if k not in excluded}: inv['policy_other_field_differences'].append(j)
    leaf_fields=('path','depth','count','payload_ids','fee','structural_complete','terminal_status')
    inv['same_complete_path_counts_and_fees']=all(all(x[k]==y[k] for k in leaf_fields) for x,y in zip(a['leaves'],c['leaves']))
    rows,domain_bad=[],[]
    sums={n:F(0) for n in ('ideal_A_law','actual_A_law','correction_A_law','ideal_canonical_mu','actual_canonical_mu','correction_canonical_mu','law_shift_quality','formal_B_quality_A_law')}
    for j,(x,y) in enumerate(zip(a['payloads'],c['payloads'])):
        need(x['mode']==y['mode'],'same occurrence modality')
        same=all(x[k]==y[k] for k in ('emission_public_state_f32_hex','model_head_argument_state_f32_hex'))
        if not same: inv['payload_head_input_differences'].append(j)
        if x['feedback_f64_hex']!=y['feedback_f64_hex']: inv['payload_feedback_differences'].append(j)
        if x['mode']!='audio':
            if x!=y or pa[j]!=pc[j]: inv['non_audio_payload_differences'].append(j)
            continue
        tick(); ya,yc=pcm(pa[j],True),pcm(pc[j],True)
        b=[v+d for v,d in zip(ya,z)]; eps=[v-u for v,u in zip(yc,b)]
        outside=[k for k,v in enumerate(b) if not -32767<=v<=32767]
        if outside: domain_bad.append({'payload_id':j,'count':len(outside),'first32_indices':outside[:32]})
        sa=sum((v-u)**2 for v,u in zip(ya,t)); sb=sum((v-u)**2 for v,u in zip(b,t)); sc=sum((v-u)**2 for v,u in zip(yc,t))
        ideal=2*sum((u-v)*d for u,v,d in zip(t,ya,z))-sum(d*d for d in z)
        correction=2*sum((u-v)*e for u,v,e in zip(t,b,eps))-sum(e*e for e in eps); actual=sa-sc
        need(ideal==sa-sb and actual-ideal==correction,'full exact SSE decomposition identity')
        need(fraction(x['quality'])==1-F(sa,K) and fraction(y['quality'])==1-F(sc,K),'raw PCM SSE and saved audio quality')
        need(feedback(ya)==x['feedback_f64_hex'] and feedback(yc)==y['feedback_f64_hex'],'saved feedback arithmetic')
        if not outside: need(feedback(ya)==feedback(b),'counterfactual zero-sum feedback identity')
        nz=[k for k,e in enumerate(eps) if e]
        rows.append({'payload_id':j,'address':aa[j],'A_sha256':x['sha256'],'C_sha256':y['sha256'],'B_is_counterfactual_not_generated':True,'B_domain_valid':not outside,
                     'B_pcm_i32le_sha256':sha(struct.pack('<16000i',*b)),'epsilon_i32le_sha256':sha(struct.pack('<16000i',*eps)),
                     'epsilon_nonzero_count':len(nz),'epsilon_l2_squared':sum(e*e for e in eps),'epsilon_max_abs':max(abs(e) for e in eps),'epsilon_first32':[[k,eps[k]] for k in nz[:32]],
                     'all_PCM_words_checked':16000,'SSE_A':sa,'SSE_B_formal_integer':sb,'SSE_C':sc,'D_ideal':ideal,'D_actual':actual,'D_actual_minus_ideal':correction,
                     'A_law_weight':pair(wa[j]),'C_law_weight':pair(wc[j]),'canonical_leaf_mu_weight':pair(mua[j]),'same_saved_head_input':same,'same_saved_feedback':x['feedback_f64_hex']==y['feedback_f64_hex']})
        need(mua[j]==muc[j],'same canonical73-leaf multiplicity')
        for label,value in [('ideal',ideal),('actual',actual),('correction',correction)]:
            sums[label+'_A_law']+=wa[j]*value; sums[label+'_canonical_mu']+=mua[j]*value
        sums['law_shift_quality']+=(wc[j]-wa[j])*(1-F(sc,K)); sums['formal_B_quality_A_law']+=wa[j]*(1-F(sb,K))
    need(len(rows)==19,'19 audio comparisons')
    need(sums['actual_A_law']==sums['ideal_A_law']+sums['correction_A_law'],'own-law weighted SSE identity')
    need(qc[2]-qa[2]==sums['actual_A_law']/K+sums['law_shift_quality'],'own-law quality change with law-shift term')
    need(umc[2]-uma[2]==sums['actual_canonical_mu']/K,'canonical reference quality change')
    keys=['policy_node_state_differences','policy_probability_differences','policy_count_differences','policy_other_field_differences','non_audio_payload_differences','payload_head_input_differences','payload_feedback_differences']
    direct=inv['same_saved_route_metadata'] and inv['initial_encoder_memory_equal'] and inv['same_complete_path_counts_and_fees'] and all(not inv[k] for k in keys)
    return {'schema':SCHEMA+'.context','split':split,'context_index':index,'video_id':a['video_id'],'target_sha256':sha(target),'occurrences':rows,'invariants':inv,
            'direct_coordinate_realization_attribution_supported':direct,'attribution_is_conditional_saved_data_not_new_forward_confirmation':True,'raw_history_hash_identity_required':False,'B_domain_violations':domain_bad,
            'A_own_quality':[pair(v) for v in qa],'C_own_quality':[pair(v) for v in qc],'A_canonical_mu_quality':[pair(v) for v in uma],'C_canonical_mu_quality':[pair(v) for v in umc],
            'weighted_SSE_decomposition':{k:pair(v) for k,v in sums.items()},'B_audio_quality_A_law_if_domain_valid':None if domain_bad else pair(sums['formal_B_quality_A_law']),'acceptance_or_deployment':False}


def main():
    global PUBLISHING
    need(len(sys.argv)==5,'SOURCE sourceSHA INPUT inputSHA OUT argv')
    source_path,source_sha,input_path,input_sha,out_path=sys.argv
    source_raw,source_stamp=read_exact(source_path,{'bytes':os.stat(source_path).st_size,'sha256':source_sha})
    input_raw,input_stamp=read_exact(input_path,{'bytes':os.stat(input_path).st_size,'sha256':input_sha})
    cfg=json.loads(input_raw)
    need(cfg['schema']==SCHEMA+'.input' and cfg['source_sha256']==source_sha and cfg['output_dir']==out_path,'fixed source/INPUT/output')
    need(len(source_raw)<=CAPS['SOURCE.original.py'] and len(input_raw)<=CAPS['INPUT.original.json'],'preparation byte caps')
    runtime=configure(); output=Output(out_path)
    output.write('SOURCE.original.py',source_raw,True); output.write('INPUT.original.json',input_raw,True)
    roles,before,contexts=cfg['files'],{},[]
    status,error,post_verified='UNKNOWN',None,False
    def raw_role(name):
        raw,observed=read_exact(roles[name]['path'],roles[name])
        if name in before: need(observed==before[name],'role metadata unchanged since admission')
        return raw
    def json_role(name):
        return json.loads(raw_role(name))
    try:
        need(len(cfg['contexts'])==16 and len(roles)==cfg['input_file_count'],'frozen context/input count')
        expected=set(cfg['global_roles'])
        for context in cfg['contexts']: expected.update(context[k] for k in ('A_tree','A_bundle','C_tree','C_bundle','target'))
        need(set(roles)==expected and len({v['path'] for v in roles.values()})==len(roles),'unique complete input namespace')
        for name,pin in sorted(roles.items()):
            _,observed=read_exact(pin['path'],pin); before[name]=observed
        need(sum(r['bytes'] for r in roles.values())==cfg['input_total_bytes'],'input byte total')
        bank=json_role('bank_manifest')
        manifests={key:json_role(key) for key in ('manifest_A_train','manifest_A_dev','manifest_C')}
        for key,value in manifests.items():
            need(len(value['files'])==len({r['name'] for r in value['files']}),'unique original manifest names')
        manifests={key:{r['name']:r for r in value['files']} for key,value in manifests.items()}
        for pin in roles.values():
            if 'manifest_role' in pin:
                actual=manifests[pin['manifest_role']][pin['manifest_name']]
                need(all(actual[k]==pin[k] for k in ('bytes','sha256')),'original manifest role binding')
        decision,quality,dev=json_role('decision_C'),json_role('quality_C'),json_role('dev_C')
        method,installation,science_input=json_role('method_C'),json_role('installation_C'),json_role('science_input_C')
        need(decision['decision']=='COMMIT' and decision['committed'] and not decision['deployment_accepted'],'recorded COMMIT scope')
        need(decision['incumbent']['checkpoint_sha256']==A_SHA and decision['candidate']['checkpoint_sha256']==C_SHA and decision['candidate']==decision['retained'],'full functional tuple identities')
        need(quality['fixed_floors']['checkpoint_sha256']==KAPPA_SHA,'original floor center retained')
        original_quality=json_role('quality_A_recovery')
        need(quality['fixed_floors']==original_quality['fixed_floors'] and all(roles['quality_A_recovery'][k]==science_input['roles']['recovery_quality'][k] for k in ('bytes','sha256')),'full original thirty-two floor fields and input identity')
        need(not dev['used_to_change_candidate_or_thresholds'] and dev['selection_complete_before_any_development_payload_read'],'saved decision-before-dev declaration')
        for role,scientific_role in [('fixed_words','fixed55_words'),('coefficients','shared_coefficients')]:
            need(all(roles[role][k]==science_input['roles'][scientific_role][k] for k in ('bytes','sha256')),'actual science frozen input')
        words,coefficients=json_role('fixed_words'),json_role('coefficients')
        z=fixed_z(words,coefficients,raw_role('checkpoint_A'),raw_role('checkpoint_C'))
        need(installation['installed'] and installation['words_installed']==110 and installation['new_inverse_queries']==0 and installation['actual_candidate_checkpoint_sha256']==C_SHA,'saved installation and zero inverse')
        output.write('INPUT_ADMISSION.json',{'schema':SCHEMA+'.admission','files':[{'role':n,'bytes':roles[n]['bytes'],'sha256':roles[n]['sha256'],'observed_stat':s} for n,s in sorted(before.items())],'input_total_bytes':cfg['input_total_bytes'],'runtime':runtime,'B_generated':False})
        for ordinal,context in enumerate(cfg['contexts']):
            split,i=context['split'],context['index']
            need((split,i)==(('train',ordinal) if ordinal<8 else ('dev',ordinal-8)),'fixed train then dev report order')
            packet=[p for p in bank['packets'] if p['split']==('train' if split=='train' else 'eval')][i]
            need(packet['video_id']==context['video_id'] and all(packet['targets'][2][k]==roles[context['target']][k] for k in ('bytes','sha256')),'BANK context and target')
            a,c=json_role(context['A_tree']),json_role(context['C_tree'])
            need(a['video_id']==context['video_id'],'context identity')
            result=compare_context(split,i,a,c,raw_role(context['A_bundle']),raw_role(context['C_bundle']),raw_role(context['target']),z)
            saved_a=quality['baseline']['contexts'][i] if split=='train' else dev['original_accepted']['contexts'][i]
            saved_c=quality['candidate']['contexts'][i] if split=='train' else dev['retained']['contexts'][i]
            for key,recorded in [('A',saved_a),('C',saved_c)]:
                need(result[key+'_own_quality']==recorded['policy_weighted_quality'] and result[key+'_canonical_mu_quality']==recorded['fixed_mu_quality'],'complete law means equal saved metrics')
            if split=='train':
                for m in range(4):
                    row=decision['conditional32_floor']['rows'][4*i+m]
                    value=fraction(result['C_own_quality'][m]); floor=fraction(quality['fixed_floors']['rows'][i]['policy_law_quality_floor'][m])
                    need(fraction(row['candidate'])==value and fraction(row['floor'])==floor and fraction(row['difference'])==value-floor and row['passed']==(value>=floor),'separate original context floor')
                for j,row in enumerate(result['occurrences']):
                    saved=method['SSE_rows'][19*i+j]
                    need(saved['payload_index']==row['payload_id'] and saved['old_sse']==row['SSE_A'] and saved['new_sse']==row['SSE_C'] and saved['old_minus_new_sse']==row['D_actual'],'saved train SSE equals full arithmetic')
            output.write(f'contexts/{split}_{i:02d}.json',result); contexts.append(result)
        status='INVALID_COUNTERFACTUAL_DOMAIN' if any(r['B_domain_violations'] for r in contexts) else 'COMPLETE_SAVED_DATA_DECOMPOSITION'
    except (Unknown,MemoryError) as exc:
        status,error='UNKNOWN_RESOURCE_PREFIX',{'type':type(exc).__name__,'message':str(exc)[:512]}
    except OSError as exc:
        status='UNKNOWN_RESOURCE_PREFIX' if exc.errno in (errno.ENOMEM,errno.EMFILE,errno.ENFILE,errno.EFBIG,errno.ENOSPC,errno.EDQUOT) else 'INVALID_INPUT_OR_SAVED_DATA'
        error={'type':type(exc).__name__,'errno':exc.errno,'message':str(exc)[:512]}
    except Exception as exc:
        status,error='INVALID_INPUT_OR_SAVED_DATA',{'type':type(exc).__name__,'message':str(exc)[:512]}
    PUBLISHING=True
    try:
        if len(before)==len(roles):
            for name in sorted(roles): raw_role(name)
            need(read_exact(source_path,{'bytes':len(source_raw),'sha256':source_sha})[1]==source_stamp and read_exact(input_path,{'bytes':len(input_raw),'sha256':input_sha})[1]==input_stamp,'source/INPUT observed after identity')
            post_verified=True
        else: status='UNKNOWN_INCOMPLETE_INPUT_ADMISSION'
        rows,invalid=output.inventory()
        if invalid: status='UNKNOWN_PUBLICATION_PREFIX'
        aggregate={}
        for split in ('train','dev'):
            selected=[r for r in contexts if r['split']==split]
            aggregate[split]={'completed_contexts':len(selected),'context_prior':'1/8 only when all eight complete','occurrences':19*len(selected)}
            if len(selected)==8:
                aggregate[split]['weighted_SSE_decomposition_prior1_over8']={k:pair(sum(fraction(r['weighted_SSE_decomposition'][k]) for r in selected)/8) for k in selected[0]['weighted_SSE_decomposition']}
                aggregate[split]['direct_coordinate_attribution_all_contexts']=all(r['direct_coordinate_realization_attribution_supported'] for r in selected)
                aggregate[split]['epsilon_nonzero_occurrences']=sum(o['epsilon_nonzero_count']>0 for r in selected for o in r['occurrences'])
                aggregate[split]['negative_actual_occurrences']=sum(o['D_actual']<0 for r in selected for o in r['occurrences'])
        complete=status=='COMPLETE_SAVED_DATA_DECOMPOSITION' and len(contexts)==16 and post_verified and not invalid
        output.write('RESULT.json',{'schema':SCHEMA+'.result','status':status,'complete':complete,'all_contexts_processed':len(contexts)==16,'error':error,'contexts_completed':len(contexts),'audio_occurrences_completed':19*len(contexts),'PCM_comparisons_completed':19*16000*len(contexts),'aggregate':aggregate,'A_checkpoint_sha256':A_SHA,'C_checkpoint_sha256':C_SHA,'B_is_generated':False,'new_selection_or_acceptance':False,'new_model_calls':0,'new_exp_log_solver_calls':0,'new_codec_imports_or_calls':0,'checks':CHECKS,'input_roles_whole_after_verified':post_verified,'same_fd_metadata_observations_are_not_atomic_snapshot':True,'CE_is_saved_evidence_only':True})
        exit_code=0 if complete else 2
        output.write('RECEIPT.json',{'schema':SCHEMA+'.receipt','program_exit_code':exit_code,'complete':complete,'wall_seconds':time.monotonic()-START,'cpu_seconds':time.process_time()-CPU_START,'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'runtime':runtime,'input_whole_after_verified':post_verified,'no_input_write_operations_requested':True,'acceptance_or_deployment':False,'outer_hard_termination_has_unknown_publication':True})
        rows,invalid=output.inventory(); complete=complete and not invalid and len(rows)==21
        output.write('ARTIFACT_MANIFEST.json',{'schema':SCHEMA+'.manifest','complete':complete,'invalid_json_prefix_files':invalid,'files':rows,'manifest_excludes_itself':True,'actual_bytes_before_manifest':sum(r['bytes'] for r in rows),'expected_success_file_count':22,'output_caps':CAPS})
        signal.alarm(0)
        print(json.dumps({'status':status,'complete':complete,'program_exit_code':exit_code,'checks':CHECKS},sort_keys=True))
        return exit_code if complete else 2
    except BaseException as exc:
        print(json.dumps({'status':'UNKNOWN_PUBLICATION_PREFIX','complete':False,'exception_type':type(exc).__name__,'original_status':status},sort_keys=True))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
