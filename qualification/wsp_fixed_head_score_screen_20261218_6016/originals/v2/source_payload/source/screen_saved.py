"""Read-only exact score-envelope screen; no model/kernel/DP execution."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,os,resource,signal,struct,sys,time,traceback
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT));sys.dont_write_bytecode=True
from io_support import need,sha,parse,canonical,stable_read,write_new,pin_read
from phase2_codec import checkpoint,replay,first_legal,finite64,ONE64,ABS64

GAMMA=F(100,9007199254740892)
COUNTS={k:0 for k in ('worlds','states','hidden_components_checked','saved_argmax_checks',
 'exact_margin_comparisons','comparison_controls','new_Actor','new_head_forward',
 'new_value_DP','new_optimizer','new_backward','new_worlds','new_entropy','new_native_calls',
 'new_integer_dot_oracle','model_weight_writes')}
LEDGER=[]

def ratio64(word):
    need(finite64(word),'finite score ratio')
    e=(word>>52)&2047;m=word&((1<<52)-1)
    if e:m|=1<<52;e-=1075
    else:e=-1074
    if word>>63:m=-m
    return (m<<e,1) if e>=0 else (m,1<<(-e))

def fraction32(word):
    e=(word>>23)&255;m=word&((1<<23)-1)
    need(e!=255,'finite parameter word')
    if e:m|=1<<23;e-=150
    else:e=-149
    if word>>31:m=-m
    return F(m<<e,1) if e>=0 else F(m,1<<(-e))

def ratio_json(value):
    return {'numerator':str(value.numerator),'denominator':str(value.denominator),'display_float':float(value)}

def sufficient(rj,ra,threshold,earlier):
    # Exact difference of original binary64 words, never a float subtraction.
    nj,dj=rj;na,da=ra
    left=(nj*da-na*dj)*threshold.denominator
    right=threshold.numerator*dj*da
    return left>right if earlier else left>=right

def controls():
    zero=ratio64(0);negzero=ratio64(1<<63);one=ratio64(0x3ff0000000000000)
    below=ratio64(0x3fefffffffffffff);third=ratio64(0x3fd5555555555555)
    cases=[(zero,negzero,F(0),True,False),(zero,negzero,F(0),False,True),
      (one,zero,F(1),True,False),(one,zero,F(1),False,True),
      (one,below,F(1,2**53),True,False),(one,below,F(1,2**53),False,True),
      (third,zero,F(1,3),False,False),(one,zero,F(1,3),True,True)]
    for x,y,b,strict,want in cases:
        need(sufficient(x,y,b,strict) is want,'exact tie/cancellation comparison control')
        COUNTS['comparison_controls']+=1
    need(fraction32(0x3f800000)==1 and fraction32(0x80000000)==0 and
         fraction32(1)==F(1,2**149),'exact F32 decoding control')

def read_absolute(pin,limit=16<<20):
    raw=stable_read(pin['path'],min(limit,pin['bytes']))
    need((len(raw),sha(raw))==(pin['bytes'],pin['sha256']),'frozen absolute '+pin['path'])
    LEDGER.append(pin);return raw

def read_relative(root,pin,limit=16<<20):
    raw=pin_read(root,pin,limit)
    LEDGER.append({'path':str(root/pin['path']),'bytes':len(raw),'sha256':sha(raw)})
    return raw

def manifest(raw):
    records=parse(raw)['files'];need(type(records) is list,'list file manifest')
    out={}
    for row in records:
        p=Path(row['path']);need(not p.is_absolute() and '..' not in p.parts and str(p) not in out,'unique relative manifest pin')
        out[str(p)]=row
    return out

def save(name,value):
    raw=canonical(value)+b'\n';write_new(OUT/name,raw)
    return {'path':name,'bytes':len(raw),'sha256':sha(raw)}

def budget():
    need(time.monotonic()-START<60,'original60-second screen wall cap')

def main(protocol_raw):
    p=parse(protocol_raw)
    need(p['schema']=='hepta.fixed-head-saved-score-screen.v1','screen schema')
    need(sys.flags.isolated==sys.flags.no_site==1,'isolated stdlib process')
    need(os.sched_getaffinity(0)=={0} and resource.getrlimit(resource.RLIMIT_CPU)==(30,30),'oneCPU/hardCPU30')
    need(resource.getrlimit(resource.RLIMIT_AS)==(536870912,536870912),'hardAS512MiB')
    for pin in p['source_files']:read_relative(ROOT,pin)
    need(sha(stable_read(Path(sys.executable).resolve(),16<<20))==p['python_sha256'],'frozen executable')
    controls()
    old_proto_raw=read_absolute(p['native_protocol']);old_p=parse(old_proto_raw)
    old_result_raw=read_absolute(p['native_result']);old_r=parse(old_result_raw)
    frozen_raw=read_absolute(p['native_inputs']);frozen=parse(frozen_raw)
    wr_raw=read_absolute(p['native_world_results']);world_qualified=parse(wr_raw)
    need(old_r['protocol_sha256']==sha(old_proto_raw)==frozen['protocol_sha256'],'native qualifier protocol chain')
    need(old_r['passed'] is True and old_r['states_completed']==71433 and old_r['worlds_completed']==161,'complete prior qualification')
    need(old_r['input_freeze']['sha256']==sha(frozen_raw) and old_r['world_results']['sha256']==sha(wr_raw),'old qualification exact inputs/world reports')
    need(old_r['counts']['old_gamma100_violations']==0 and old_r['counts']['new_gamma100_violations']==0,
         'old BLAS error and sequential native contract already qualified')
    need(old_r['error_bound_exact']['gamma100_numerator']=='100' and
         old_r['error_bound_exact']['gamma100_denominator']=='9007199254740892','same exact gamma100')
    need(old_p['kernels']==frozen['kernels'] and old_p['kernels']==old_r['kernel_pins'],'same qualified native implementation')
    need(old_p['BP4_sha256']==frozen['BP4_sha256']==p['BP4_sha256'],'same complete BP4 bytes')
    master_raw=read_absolute(p['original_master']);pins=manifest(master_raw)
    need(sha(master_raw)==frozen['input_manifest_sha256']==old_p['input_manifest_sha256'],'original master chain')
    for pin in frozen['source_read_ledger']:need(pins[pin['path']]==pin,'qualified source ledger in exact original master')
    data_root=Path(p['original_data_root']);private=Path(p['native_private_root'])
    bp4_raw=read_relative(data_root,pins['output/candidate_04/CANDIDATE_FROZEN.safetensors'])
    need(sha(bp4_raw)==p['BP4_sha256'],'exact complete BP4 checkpoint');bp4=checkpoint(bp4_raw)
    index_raw=read_relative(data_root,pins['SANITIZED_WORLD_INDEX.json']);index=parse(index_raw)
    need(sha(index_raw)==frozen['index_sha256']==old_p['index_sha256'],'all-state order')
    need(index['world_count']==len(index['worlds'])==frozen['worlds']==161 and index['states']==frozen['states']==71433,'full design domain')
    need(frozen['body_words_equal'] is True and frozen['BP4_policy_sha256']==p['BP4_policy_sha256'],'H body source and old actions qualified')
    need(len(frozen['cases'])==len(world_qualified)==161,'complete per-world qualification')
    old_weights=[[fraction32(w) for w in bp4['Q147'][49*a:49*(a+1)]] for a in range(3)]
    old_l=[sum(map(abs,w),F(0)) for w in old_weights]
    arms={};bounds={}
    for name,ap in p['arms'].items():
        raw=read_absolute(ap['checkpoint']);need(sha(raw)==ap['candidate_sha256'],'exact frozen candidate')
        c=checkpoint(raw)
        need(c['w1']==bp4['w1'] and c['b1']==bp4['b1'] and c['w2'][144:]==bp4['w2'][144:] and c['b2'][3]==bp4['b2'][3],
             'only Q147 changes; body and B F32 words identical')
        am_raw=read_absolute(ap['output_manifest']);am=manifest(am_raw)
        ar=Path(ap['audit_root']);full=parse(read_relative(ar,am['output/FULL_ACTOR_FINITE_GRAPH_RESULT.json']))
        terminal=parse(read_relative(ar,am['output/RESULT.json']))
        need(full['candidate_sha256']==terminal['candidate_sha256']==ap['candidate_sha256'],'saved Actor result binds endpoint')
        need(full['complete_states']==71433 and full['complete_worlds']==161 and
             full['all_body_hidden_B_terminal_bits_equal'] is True,'prior all-state fixed-H/terminal audit')
        need(terminal['planning_gate'] is ap['original_planning_gate'],'original gate preserved')
        weights=[[fraction32(w) for w in c['Q147'][49*a:49*(a+1)]] for a in range(3)]
        delta=[sum((abs(x-y) for x,y in zip(new,old)),F(0)) for new,old in zip(weights,old_weights)]
        new_l=[sum(map(abs,w),F(0)) for w in weights]
        error=[F(0)]+[delta[a]+GAMMA*(old_l[a]+new_l[a]) for a in range(3)]+[F(0),F(0)]
        thresholds=[[error[j]+error[a] for a in range(6)] for j in range(6)]
        bounds[name]={'D_L1':[ratio_json(v) for v in delta],'old_L1':[ratio_json(v) for v in old_l],
          'new_L1':[ratio_json(v) for v in new_l],'E_by_action':[ratio_json(v) for v in error],
          'candidate_sha256':ap['candidate_sha256'],'original_planning_gate':ap['original_planning_gate']}
        arms[name]={'root':ar,'pins':am,'thresholds':thresholds,'stable':bytearray(),'saved_actions':bytearray(),
          'stable_states':0,'unresolved_states':0,'saved_action_changes':0,'stable_saved_BLAS_action_disagreements':0,
          'unresolved_saved_BLAS_action_changes':0,'all_states_stable_worlds':0,'changes':[],'worlds':[]}
    save('BOUND_CONSTANTS.json',{'gamma100':ratio_json(GAMMA),'arms':bounds,'Q0_Q4_Q5':'copied original words, E=0',
         'unchanged_Q_row':'still has old/new arithmetic error reserve; no assumed BLAS/native equality'})
    all_old=bytearray();all_masks=bytearray();global_states=0
    for item,case,qual in zip(index['worlds'],frozen['cases'],world_qualified):
        budget();key=item['key'];n=item['states'];offset=item['offset']
        need(key==case['world']==qual['world'] and offset==case['offset']==qual['offset']==global_states and
             n==case['states'],'whole original world binding')
        need(qual['passed'] is True and qual['old_gamma100_violations']==0 and qual['new_gamma100_violations']==0,
             'individual world old/new error qualification')
        for kind,rel in [('replay_npz_sha256','output/candidate_04/replay/'+key+'.npz'),
                         ('migration_npz_sha256','output/migration/'+key+'.npz'),
                         ('world_gzip_sha256','inputs/worlds/'+key+'/WORLD.private.json.gz')]:
            need(case[kind]==pins[rel]['sha256'],'original source SHA '+kind)
        head=read_relative(private,case['head_input'],1<<20)
        old_wire=read_relative(private,case['old_argmax_wire'],1<<20)
        old_actions=read_relative(private,case['expected_actions'],2048)
        need(len(head)==1240+424*n and len(old_wire)==48+56*n and len(old_actions)==n,'qualified wire extents')
        need(struct.unpack_from('<8Q',head)==(int.from_bytes(b'HFHEAD01','little'),1,n,49,3,424,147,0),'head wire header')
        need(struct.unpack_from('<6Q',old_wire)==(int.from_bytes(b'HFARGM01','little'),1,n,6,56,0),'argmax wire header')
        need(struct.unpack_from('<147Q',head,64)==bp4['Q147'],'every head cache contains same full Q147')
        h_digest=hashlib.sha256();q_digest=hashlib.sha256()
        candidate_rows={}
        for name,a in arms.items():
            q,actions,meta=replay(read_relative(a['root'],a['pins']['output/replay/'+key+'.npz']),n)
            candidate_rows[name]=(q,actions);a['saved_actions'].extend(actions)
        local_counts={name:{'world':key,'states':n,'offset':offset,'stable':0,'unresolved':0,'saved_action_changes':0,
                      'stable_saved_BLAS_action_disagreements':0,'unresolved_saved_BLAS_action_changes':0} for name in arms}
        for i in range(n):
            hstart=1240+424*i;hraw=head[hstart:hstart+392];h=struct.unpack('<49Q',hraw)
            need(h[48]==ONE64,'positive-one H bias')
            for word in h:
                need(finite64(word) and word&ABS64<=ONE64,'full H finite and |H|<=1')
                if word&ABS64:
                    e=(word>>52)&2047;power=-1074 if e==0 else e-1075
                    need(power>=-873,'shared H/F32 grid precludes underflow')
            COUNTS['hidden_components_checked']+=49;h_digest.update(hraw)
            old_offset=48+56*i;mask=struct.unpack_from('<Q',old_wire,old_offset)[0]
            words=struct.unpack_from('<6Q',old_wire,old_offset+8)
            terminal_words=struct.unpack_from('<4Q',head,hstart+392)
            need(terminal_words==(words[0],words[4],words[5],mask),'fixed terminals and mask tied to original saved q')
            need(words[0]==0 and all((words[a]&ABS64)<=ONE64 for a in (4,5)),'fixed terminal domain')
            j=first_legal(words,mask);need(j==old_actions[i],'saved BP4 first legal argmax')
            q_digest.update(old_wire[old_offset+8:old_offset+56]);all_masks.append(mask)
            ratios=[ratio64(w) for w in words];competitors=[a for a in range(6) if a!=j and mask&(1<<a)]
            COUNTS['saved_argmax_checks']+=1
            for name,a in arms.items():
                q,actions=candidate_rows[name];cw=struct.unpack_from('<6Q',q,48*i)
                need((cw[0],cw[4],cw[5])==(words[0],words[4],words[5]),'actual saved candidate fixed terminal words')
                need(first_legal(cw,mask)==actions[i],'saved candidate first legal argmax')
                COUNTS['saved_argmax_checks']+=1
                stable=True
                for other in competitors:
                    COUNTS['exact_margin_comparisons']+=1
                    if not sufficient(ratios[j],ratios[other],a['thresholds'][j][other],other<j):stable=False
                a['stable'].append(int(stable));local_counts[name]['stable' if stable else 'unresolved']+=1
                changed=actions[i]!=j
                if changed:
                    local_counts[name]['saved_action_changes']+=1
                    local_counts[name]['stable_saved_BLAS_action_disagreements' if stable else 'unresolved_saved_BLAS_action_changes']+=1
                    a['changes'].append({'world':key,'state':i,'global_id':offset+i,'BP4_action':j,
                                         'saved_original_BLAS_candidate_action':actions[i],'screen_proves_native_stable':stable})
            COUNTS['states']+=1
        need(h_digest.hexdigest()==case['target_hidden49_raw_sha256'] and
             q_digest.hexdigest()==case['q_raw_sha256'] and sha(old_actions)==case['actions_raw_sha256'],
             'cache H, q, action words match original decoded byte identities')
        all_old.extend(old_actions);global_states+=n;COUNTS['worlds']+=1
        for name,a in arms.items():
            lc=local_counts[name];lc['all_states_stable']=lc['stable']==n
            a['worlds'].append(lc);a['all_states_stable_worlds']+=int(lc['all_states_stable'])
            for src,dst in [('stable','stable_states'),('unresolved','unresolved_states'),
                            ('saved_action_changes','saved_action_changes'),
                            ('stable_saved_BLAS_action_disagreements','stable_saved_BLAS_action_disagreements'),
                            ('unresolved_saved_BLAS_action_changes','unresolved_saved_BLAS_action_changes')]:a[dst]+=lc[src]
        with (OUT/'PROGRESS.jsonl').open('ab') as f:
            f.write(canonical({'world':key,'states_complete':global_states,'CPU_seconds':time.process_time()-CPU_START,
                               'wall_seconds':time.monotonic()-START,'local_counts':local_counts})+b'\n');f.flush();os.fsync(f.fileno())
    need(global_states==71433 and COUNTS['worlds']==161 and sha(all_old)==p['BP4_policy_sha256'],'complete original policy identity')
    results={}
    for name,a in arms.items():
        need(len(a['stable'])==len(a['saved_actions'])==71433,'full mask and saved action extents')
        bits=bytes(a['stable']);write_new(OUT/(name+'.STABLE_MASK.uint8.bin'),bits)
        results[name]={k:a[k] for k in ('stable_states','unresolved_states','saved_action_changes',
          'stable_saved_BLAS_action_disagreements','unresolved_saved_BLAS_action_changes','all_states_stable_worlds')}
        results[name].update(stable_mask={'path':name+'.STABLE_MASK.uint8.bin','bytes':len(bits),'sha256':sha(bits)},
           saved_original_BLAS_policy_sha256=sha(a['saved_actions']),worlds=a['worlds'],saved_action_changes_detail=a['changes'],
           candidate_sha256=p['arms'][name]['candidate_sha256'],original_planning_gate=p['arms'][name]['original_planning_gate'])
    save('INPUT_BINDINGS.json',{'original_master_sha256':sha(master_raw),'index_sha256':sha(index_raw),
         'native_qualification_result_sha256':sha(old_result_raw),'native_inputs_sha256':sha(frozen_raw),
         'native_world_results_sha256':sha(wr_raw),'BP4_sha256':sha(bp4_raw),'BP4_policy_sha256':sha(all_old),
         'mask_bytes_sha256':sha(all_masks),'qualified_kernel_pins':old_p['kernels'],
         'full_H_raw_hashes_checked':161,'candidate_actual_original_Actor_fixed_H_terminal_qualifications':True,
         'candidate_native_execution':False,'source_reads':LEDGER})
    return {'schema':'hepta.fixed-head-saved-score-screen-result.v1','status':'COMPLETE_SAVED_ONLY_SCREEN',
         'protocol_sha256':sha(protocol_raw),'arms':results,'counts':COUNTS,
         'scope':'Conservative certificate for a future fixed-H sequential native head. Saved original BLAS candidate actions are diagnostic comparisons only. No candidate native or Actor evaluation, no new quality or adoption.',
         'candidate_native_has_run':False,'original_direct_planning_gate_rewritten':False}

def entry():
    global OUT,START,CPU_START
    START=time.monotonic();CPU_START=time.process_time()
    raw=stable_read(Path(sys.argv[1]).resolve(),1<<20)
    need(sha(raw)==sys.argv[2],'requested protocol SHA');p=parse(raw)
    OUT=Path(p['execution_root'])/'output';OUT.mkdir(parents=True,exist_ok=False,mode=0o700)
    save('CLAIM.json',{'protocol_sha256':sha(raw),'pid':os.getpid(),'counts':COUNTS,'retry':False})
    result=None;code=1
    try:
        result=main(raw);code=0
    except BaseException as error:
        result={'schema':'hepta.fixed-head-saved-score-screen-result.v1','status':'FAILED_PRESERVED',
                'error':repr(error),'traceback':traceback.format_exc(),'counts':COUNTS,'protocol_sha256':sha(raw)}
    result.update(wall_seconds=time.monotonic()-START,CPU_seconds=time.process_time()-CPU_START,
                  maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  rlimit_cpu=list(resource.getrlimit(resource.RLIMIT_CPU)),rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)))
    save('RESULT.json',result);save('READ_LEDGER.json',{'files':LEDGER})
    records=[]
    for f in sorted(OUT.iterdir()):
        if f.is_file():b=f.read_bytes();records.append({'path':f.name,'bytes':len(b),'sha256':sha(b)})
    save('OUTPUT_MANIFEST.json',{'files':records})
    print(json.dumps({k:result[k] for k in ('status','counts','wall_seconds','CPU_seconds','maxrss_KiB')},sort_keys=True),flush=True)
    return code

if __name__=='__main__':
    def expired(signum,frame):raise TimeoutError('frozen wall60 reached')
    signal.signal(signal.SIGALRM,expired);signal.alarm(60)
    os.sched_setaffinity(0,{0});resource.setrlimit(resource.RLIMIT_CPU,(30,30))
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
    sys.exit(entry())
