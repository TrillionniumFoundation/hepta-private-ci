"""Fixed-archive exact regret postprocessing. No model, fitting, policy DP, or new samples."""
from pathlib import Path
from fractions import Fraction as F
import collections,gzip,hashlib,io,json,math,os,resource,signal,stat,sys,time,traceback,zipfile

ARCHIVE=Path('/home/qian-qi/wsp0b80-ownc-head196-completed-archive-20261221/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip')
ARCHIVE_SHA='0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641'
INDEX_SHA='05eda96ab841a8122705347b10f42952ea0f4cb1562a835b0747fd1a56e1d553'
OUT=Path('/home/qian-qi/ownc196-regret-audit-d01ae8c518bc-v1')
ARMS=('direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000')
TERM=(0,4,5)
SCOPE='Previously exposed 305 worlds; fixed normalized learned/own-C legacy graph; algebraic saved-policy regret attribution, not an intervention, independent-law, CVaR, NDU or new learning claim.'
CPU_SOFT,CPU_HARD,WALL,AS_BYTES=240,270,360,512*1024**2
OUTPUT_CAP,FILE_CAP,ASSET_CAP,DECOMPRESSED_CAP=64*1024**2,16*1024**2,8*1024**2,16*1024**2

def need(c,m):
    if not c: raise ValueError(m)
def jb(x):
    return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def scalar(x):
    return {'exact':str(x),'display':float(x)}
def bound(x,bits=1000000):
    need(max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=bits,'fraction size bound')
    return x
def identity(st):
    return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def main():
    start=time.monotonic();cpu=time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(CPU_SOFT,CPU_HARD))
    resource.setrlimit(resource.RLIMIT_AS,(AS_BYTES,AS_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_CAP,FILE_CAP))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.nice(15)
    allowed_cpu=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{allowed_cpu[0]})
    signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(TimeoutError('wall budget')))
    signal.alarm(WALL)
    sys.set_int_max_str_digits(500000)
    need(not OUT.exists(),'exclusive new output directory');OUT.mkdir(mode=0o700)
    total_output=0;output_manifest={};verified={};counts=collections.Counter()
    def save(name,b):
        nonlocal total_output
        need('/' not in name and name not in ('.','..'),'output basename')
        need(len(b)<=FILE_CAP and total_output+len(b)<=OUTPUT_CAP,'output reserved byte cap')
        total_output+=len(b)
        with (OUT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
        output_manifest[name]=pin(b)
    def jsave(name,x):
        b=jb(x);save(name,gzip.compress(b,mtime=0) if name.endswith('.gz') else b)
    result={'schema':'hepta.saved-ownc-regret-postprocess.v1','completed':False,'scope':SCOPE,
            'new_Actor':0,'new_fit':0,'new_DP':0,'new_worlds':0,'new_policy_or_candidate':0,
            'exact_fraction_postprocessing':True,'archive':str(ARCHIVE),'archive_sha256':ARCHIVE_SHA}
    try:
        fd=os.open(ARCHIVE,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,'rb') as stream:
            before=os.fstat(stream.fileno());need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,'ordinary immutable-input file')
            need(before.st_size==152472944,'archive size')
            digest=hashlib.sha256()
            for b in iter(lambda:stream.read(1024*1024),b''):digest.update(b)
            need(digest.hexdigest()==ARCHIVE_SHA,'full original archive SHA256');stream.seek(0)
            with zipfile.ZipFile(stream) as z:
                raw=z.read('ARCHIVE_INDEX.json');need(len(raw)==15339331 and hashlib.sha256(raw).hexdigest()==INDEX_SHA,'fixed archive index')
                index=json.loads(raw);need(index['schema']=='hepta.immutable-logical-file-cas-archive.v1','CAS schema')
                logical,sources=index['logical_files'],index['source_paths']
                members=z.namelist();need(len(members)==len(set(members)),'unique ZIP members')
                need(len(logical)==41050 and len(index['assets'])==20219,'original complete archive counts')
                allowed_metadata={'v3/INPUT_MANIFEST.json','v3/EVALUATION_DECLARED_INPUTS.json',
                    'v3/evaluation/OUTPUT_MANIFEST.json','v3/applied/OUTPUT_MANIFEST.json','v3/evaluation/RESULT.json'}
                selected=set(allowed_metadata)
                def rd(key):
                    need(key in selected,'input logical path not explicitly selected')
                    e=logical[key];need(e['bytes']<=ASSET_CAP,'per-asset byte cap')
                    b=z.read('assets/'+e['sha256']);need(pin(b)==e,'original asset bytes and hash '+key)
                    verified[key]={'logical_path':key,'source_path':sources[key],**e}
                    counts['asset_reads']+=1;counts['asset_bytes_read']+=len(b)
                    return b
                def rj(key):
                    b=rd(key)
                    if b[:2]==b'\x1f\x8b':
                        with gzip.GzipFile(fileobj=io.BytesIO(b)) as f:raw=f.read(DECOMPRESSED_CAP+1)
                        need(len(raw)<=DECOMPRESSED_CAP,'decompressed byte cap')
                    else:raw=b
                    return json.loads(raw)
                manifest=rj('v3/INPUT_MANIFEST.json');declaration=rj('v3/EVALUATION_DECLARED_INPUTS.json')
                eval_manifest={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in rj('v3/evaluation/OUTPUT_MANIFEST.json')}
                app_manifest={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in rj('v3/applied/OUTPUT_MANIFEST.json')}
                original_result=rj('v3/evaluation/RESULT.json')
                need(original_result['completed'] and original_result['worlds']==305,'original evaluation completed')
                cases=manifest['cases'];ecases={x['output_name']:x for x in declaration['cases']}
                need(len(cases)==len(ecases)==305 and sum(c['states'] for c in cases)==134211,'all exposed worlds')
                need(len({c['output_name'] for c in cases})==305,'distinct world axes')
                inverse={s:k for k,s in sources.items() if k.startswith('evaluation_inputs/')}
                baseline_missing=[];baseline_keys={}
                for c in cases:
                    name=c['output_name'];need(name.replace('_','').isalnum(),'case basename')
                    ecase=ecases[name];base=ecase['baselines']['e6'];keys={}
                    for label,path in [('actions',base['actions']),('pmf',base['pmf']['learned']),('values',base['legacy']['learned'])]:
                        key=inverse.get(path)
                        if not key:baseline_missing.append({'case':name,'role':label,'source_path':path});continue
                        need(logical[key]==declaration['declared_inputs'][path],'declared baseline identity')
                        selected.add(key);keys[label]=key
                    baseline_keys[name]=keys
                    for k in ('world','teacher_optimal','teacher_graph'):
                        key='v3/'+c[k];need(logical[key]==manifest['inputs'][c[k]],'input manifest binding');selected.add(key)
                    selected.add('v3/evaluation/'+name+'/SUMMARY.json')
                    selected.add('v3/applied/'+name+'/E6_BASELINE_ACTIONS.u8')
                    for arm in ARMS:
                        for suffix in ('_C_REGRET.json.gz','_learned_COMPLETE_PMF.json.gz','_learned_LEGACY_VALUES.json.gz'):
                            selected.add('v3/evaluation/'+name+'/'+arm+suffix)
                        selected.add('v3/applied/'+name+'/'+arm+'_ACTIONS.u8')
                required_regrets={k for k in selected if k.endswith('_C_REGRET.json.gz')}
                saved_regrets={k for k in logical if k.startswith('v3/evaluation/') and k.endswith('_C_REGRET.json.gz')}
                need(required_regrets==saved_regrets and len(saved_regrets)==2135,'complete 305 by seven regret roster')
                for key in selected:
                    need(key in logical,'selected asset exists')
                    if key.startswith('v3/evaluation/') and key.removeprefix('v3/evaluation/') in eval_manifest:
                        need(logical[key]==eval_manifest[key.removeprefix('v3/evaluation/')],'evaluation output manifest binding')
                    if key.startswith('v3/applied/') and key.removeprefix('v3/applied/') in app_manifest:
                        need(logical[key]==app_manifest[key.removeprefix('v3/applied/')],'applied output manifest binding')
                baseline_available=not baseline_missing
                jsave('FROZEN_SELECTED_INPUTS.json.gz',{'archive':str(ARCHIVE),'sha256':ARCHIVE_SHA,'index_sha256':INDEX_SHA,
                    'logical_paths':sorted(selected),'baseline_available':baseline_available,'baseline_missing':baseline_missing,
                    'scope':SCOPE,'no_dp_or_model_execution':True})
                rows=[];baseline_rows=[]
                for c in cases:
                    name,n=c['output_name'],c['states'];prefix='v3/evaluation/'+name+'/'
                    world=rj('v3/'+c['world']);optimal=rj('v3/'+c['teacher_optimal']);graph=rj('v3/'+c['teacher_graph'])
                    need(hashlib.sha256(jb(graph)).hexdigest()==optimal['raw_graph_sha256'],'teacher graph identity')
                    need(world['root']==0 and len(world['states'])==len(world['masks'])==len(optimal['values'])==len(optimal['q'])==len(optimal['gaps'])==n,'state and teacher axes')
                    cv=list(map(F,optimal['values']));gcache={}
                    def gap(i,a):
                        need(isinstance(a,int) and 0<=a<6 and world['masks'][i][a],'legal selected action')
                        key=(i,a)
                        if key not in gcache:
                            q=optimal['q'][i][a];g=optimal['gaps'][i][a]
                            need(q is not None and g is not None,'legal teacher Q')
                            value=F(g);need(value>=0 and value==cv[i]-F(q),'saved C gap identity')
                            gcache[key]=value
                        return gcache[key]
                    cached=rj(prefix+'SUMMARY.json');need(cached['output_name']==name and cached['states']==n,'saved case identity')
                    base=None
                    if baseline_available:
                        keys=baseline_keys[name];ba=rd(keys['actions']);bp=rj(keys['pmf']);bv=rj(keys['values'])
                        need(ba==rd('v3/applied/'+name+'/E6_BASELINE_ACTIONS.u8'),'original/qualified E6 action identity')
                        need(len(ba)==len(bp['occupancy_exact'])==len(bv['values_exact'])==n,'E6 axes')
                        sums=[F(0),F(0)]
                        for i,(a,o) in enumerate(zip(ba,bp['occupancy_exact'])):
                            occ=F(o);need(occ>=0,'E6 nonnegative occupancy')
                            value=occ*gap(i,a);sums[0 if a in TERM else 1]+=value;counts['baseline_state_terms']+=1
                        total=bound(sums[0]+sums[1]);broot=F(bv['values_exact'][0])
                        need(total==cv[0]-broot,'E6 C-regret identity without DP')
                        base={'total':total,'terminal':bound(sums[0]),'continuation':bound(sums[1]),'root_value':broot}
                        baseline_rows.append({'case':name,'group':c['group'],'split':c['split'],'states':n,
                            'C_root':scalar(cv[0]),'E6_root':scalar(broot),'channels':{k:scalar(v) for k,v in base.items() if k!='root_value'},
                            'input_logical_paths':keys})
                        counts['baseline_world_identities']+=1
                    for arm in ARMS:
                        regret=rj(prefix+arm+'_C_REGRET.json.gz');pmf=rj(prefix+arm+'_learned_COMPLETE_PMF.json.gz')
                        vals=rj(prefix+arm+'_learned_LEGACY_VALUES.json.gz');actions=rd('v3/applied/'+name+'/'+arm+'_ACTIONS.u8')
                        need(len(regret['terms'])==len(pmf['occupancy_exact'])==len(vals['values_exact'])==len(actions)==n,'candidate axes')
                        sums=[F(0),F(0)];positive_terms=0;visited=0
                        for i,t in enumerate(regret['terms']):
                            need(t['state']==i and t['action']==actions[i],'state/action original word identity')
                            occ=F(t['occupancy']);g=gap(i,actions[i]);product=F(t['contribution'])
                            need(occ>=0 and occ==F(pmf['occupancy_exact'][i]),'occupancy saved PMF identity')
                            need(F(t['gap'])==g and product==occ*g,'exact original contribution')
                            sums[0 if actions[i] in TERM else 1]+=product
                            positive_terms+=int(product>0);visited+=int(occ>0);counts['candidate_state_terms']+=1
                        total=bound(sums[0]+sums[1]);vroot=F(vals['values_exact'][0])
                        need(total==cv[0]-vroot,'candidate C-regret root identity without DP')
                        for label,value in [('total',total),('terminal',sums[0]),('continuation',sums[1])]:
                            need(value==F(regret['summary'][label]['exact']),'original stored summary identity')
                        need(regret['summary']['scope']=='same normalized legacy own-C/learned graph only','original semantic scope')
                        row={'case':name,'case_id':c['case_id'],'group':c['group'],'split':c['split'],'states':n,'arm':arm,
                            'C_root':scalar(cv[0]),'candidate_root':scalar(vroot),'channels':{'total':scalar(total),'terminal':scalar(sums[0]),'continuation':scalar(sums[1])},
                            'visited_states':visited,'positive_regret_states':positive_terms,
                            'regret_logical_path':prefix+arm+'_C_REGRET.json.gz',
                            'regret_source_path':sources[prefix+arm+'_C_REGRET.json.gz']}
                        if base is not None:
                            diff={'terminal':bound(base['terminal']-sums[0]),'continuation':bound(base['continuation']-sums[1])}
                            diff['total']=bound(diff['terminal']+diff['continuation'])
                            need(diff['total']==vroot-base['root_value'],'channel difference equals actual candidate minus E6 return')
                            original_gain=F(cached['laws']['learned'][arm]['legacy']['comparisons']['e6']['root']['exact'])
                            need(diff['total']==original_gain,'original per-world return gain identity')
                            row['candidate_minus_E6_channels']={k:scalar(v) for k,v in diff.items()}
                            counts['relative_E6_identities']+=1
                        rows.append(row);counts['candidate_world_identities']+=1
                    counts['worlds']+=1
                    if counts['worlds']%50==0:print(json.dumps({'phase':'saved-regret-exact-check','worlds':counts['worlds'],'candidate_terms':counts['candidate_state_terms']}),flush=True)
                need(counts['worlds']==305 and counts['candidate_world_identities']==2135 and counts['candidate_state_terms']==939477,'complete fixed candidate work')
                if baseline_available:need(counts['baseline_world_identities']==305 and counts['baseline_state_terms']==134211 and counts['relative_E6_identities']==2135,'complete fixed E6 work')
                aggregate={}
                for group in ('all','development177','previous_validation64','new_confirmation64','old','iid','ood'):
                    chosen=[r for r in rows if group=='all' or r['group']==group or r['split']==group]
                    if not chosen:continue
                    report={}
                    for arm in ARMS:
                        ar=[r for r in chosen if r['arm']==arm];nr=len(ar)
                        channels={k:scalar(bound(sum((F(r['channels'][k]['exact']) for r in ar),F(0))/nr)) for k in ('total','terminal','continuation')}
                        entry={'worlds':nr,'mean_C_regret':channels}
                        if baseline_available:
                            dr=[{k:F(r['candidate_minus_E6_channels'][k]['exact']) for k in ('total','terminal','continuation')} for r in ar]
                            means={k:bound(sum((d[k] for d in dr),F(0))/nr) for k in ('total','terminal','continuation')}
                            old=original_result['aggregate'][group]['arms'][arm]['laws']['learned']['legacy']['e6']
                            need(means['total']==F(old['mean_root_gain']['exact']),'original aggregate gain identity')
                            need(sum(d['total']<0 for d in dr)==old['negative_roots'],'original aggregate negative-root identity')
                            entry.update(mean_candidate_minus_E6_channels={k:scalar(v) for k,v in means.items()},
                                negative_roots=sum(d['total']<0 for d in dr),positive_roots=sum(d['total']>0 for d in dr),
                                zero_roots=sum(d['total']==0 for d in dr),
                                negative_terminal_channels=sum(d['terminal']<0 for d in dr),
                                negative_continuation_channels=sum(d['continuation']<0 for d in dr),
                                negative_return_with_terminal_gain_continuation_loss=sum(d['total']<0 and d['terminal']>0 and d['continuation']<0 for d in dr),
                                negative_return_with_continuation_gain_terminal_loss=sum(d['total']<0 and d['continuation']>0 and d['terminal']<0 for d in dr))
                        report[arm]=entry
                    aggregate[group]=report
                need(identity(os.fstat(stream.fileno()))==identity(before),'archive descriptor unchanged')
                jsave('PER_WORLD_ARM_EXACT.json.gz',rows);jsave('E6_BASELINE_CHANNELS_EXACT.json.gz',baseline_rows)
                jsave('AGGREGATE_EXACT.json.gz',aggregate)
                jsave('INPUT_ASSETS_VERIFIED.json.gz',{'archive_sha256':ARCHIVE_SHA,'index_sha256':INDEX_SHA,'entries':[verified[k] for k in sorted(verified)]})
                result.update(completed=True,baseline_available=baseline_available,baseline_missing=baseline_missing,
                    exact_candidate_identities=2135,exact_E6_identities=305 if baseline_available else 0,
                    exact_relative_E6_identities=2135 if baseline_available else 0,group_world_counts={g:next(iter(a.values()))['worlds'] for g,a in aggregate.items()},
                    unique_input_logical_paths=len(verified),selected_input_paths=len(selected),all_selected_read=set(verified)==selected,
                    original_evaluation_result_sha256=logical['v3/evaluation/RESULT.json']['sha256'],
                    original_archive_stat={'device':before.st_dev,'inode':before.st_ino,'size':before.st_size,'mtime_ns':before.st_mtime_ns},
                    aggregate_display={a:{k:v['display'] for k,v in x.get('mean_candidate_minus_E6_channels',{}).items()} for a,x in aggregate['all'].items()})
        need(not any(x in sys.modules for x in ('numpy','torch','value_core','exact_graph','head_common')),'no scientific/model module import')
    except BaseException as e:
        result['completed']=False
        result['error']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    result.update(counts=dict(counts),CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
        max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,output_bytes_before_final_metadata=total_output,
        limits={'CPU_soft':CPU_SOFT,'CPU_hard':CPU_HARD,'wall_seconds':WALL,'AS_bytes':AS_BYTES,'file_bytes':FILE_CAP,'output_reserved_bytes':OUTPUT_CAP,'affinity':sorted(os.sched_getaffinity(0))})
    jsave('RESULT.json',result);jsave('OUTPUT_MANIFEST.json',output_manifest)
    dfd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(dfd);os.close(dfd)
    signal.alarm(0)
    print(json.dumps({'completed':result['completed'],'output':str(OUT),'result':pin((OUT/'RESULT.json').read_bytes()),
        'CPU_seconds_post_fsync':time.process_time()-cpu,'wall_seconds_post_fsync':time.monotonic()-start,
        'counts':dict(counts),'aggregate_display':result.get('aggregate_display'),'error':result.get('error')},ensure_ascii=False),flush=True)
    return 0 if result['completed'] else 1
if __name__=='__main__':raise SystemExit(main())
