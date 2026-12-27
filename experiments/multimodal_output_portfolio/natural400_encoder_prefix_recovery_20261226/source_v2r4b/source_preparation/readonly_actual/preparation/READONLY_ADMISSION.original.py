"""Exact source materialization plus one saved-prefix read-only integration; no models."""
import ast,hashlib,importlib.abc,json,os,resource,sys,time,traceback,zipfile
from pathlib import Path,PurePosixPath
R=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-natural400-encoder-prefix-recovery-29c21622-20261226-v2r4b')
P=Path(str(R)+'.SOURCE_PACKET.json')
PS='aafaced7b81adf330d3a9a41c0f1cb2ef4ddf9f2cf68098394d5da4a36b38c22'
MS='b4891e5ab4fb5e17437c80b4da0097908f69a894b4511614999b72b08fcbd3f1'
start=time.monotonic();job=os.environ.get('HEPTA_RUNTIME_JOB_ID')
errors=[];result=None;out=None;phases={};before={};after={};asts=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def identity(b):return {'bytes':len(b),'sha256':sha(b)}
def js(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def need(x,m):
    if not x:raise ValueError(m)
def put(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    need(p.read_bytes()==b,'Written metadata exact readback')
def usage():
    x=resource.getrusage(resource.RUSAGE_SELF)
    return {'wall':time.monotonic()-start,'cpu':time.process_time(),'user':x.ru_utime,'system':x.ru_stime,'rss_kib':x.ru_maxrss}
def phase(n,f,*a):
    need(n not in phases,'Phase entered once');v={'attempted':1,'returned':0,'start':usage()};phases[n]=v
    try:r=f(*a)
    except BaseException as e:v['error']={'type':type(e).__name__,'message':str(e)};raise
    else:v['returned']=1;return r
    finally:v['finish']=usage()
need(sys.flags.isolated and sys.dont_write_bytecode,'Isolated source/read-only process')
need(job and not [n for n in os.environ if n.startswith('HEPTA_') and n!='HEPTA_RUNTIME_JOB_ID'],'Original normal identity')
raw=P.read_bytes();need(len(raw)==514245 and sha(raw)==PS,'Fixed complete source packet')
p=json.loads(raw);files=p['source_files']
need(p['workspace']==str(R) and p['source_root']==str(R/'source') and p['source_only'] is True and p['execution_authorized'] is False,'Source-only owned root')
need(len(files)==52 and sha(files['SOURCE_MANIFEST.json'].encode())==MS,'52 exact sources')
mf=json.loads(files['SOURCE_MANIFEST.json']);need(type(mf['members']) is list and len(mf['members'])==51,'Manifest list ABI')
members={x['path']:{k:x[k] for k in ('bytes','sha256')} for x in mf['members']}
need(set(members)==set(files)-{'SOURCE_MANIFEST.json'},'Manifest set')
for n,t in files.items():
    q=PurePosixPath(n);need(not q.is_absolute() and all(c not in ('','.','..') for c in q.parts),'Safe source path')
    before[n]=identity(t.encode())
    if n in members:need(before[n]==members[n],'Source identity')
need(not R.exists(),'Create-only new source root');os.umask(0o077);R.mkdir(mode=0o700)
try:
    put(R/'SOURCE_PACKET.original.json',raw)
    put(R/'preparation/READONLY_ADMISSION.original.py',sys.orig_argv[sys.orig_argv.index('-c')+1].encode())
    for n,t in sorted(files.items()):
        put(R/'source'/n,t.encode())
        if n.endswith('.py'):
            a=ast.parse(t,filename=n);compile(a,n,'exec',dont_inherit=True);asts.append(n)
    need(len(asts)==31,'31 AST/compile-only source files')
    prior_tree=ast.parse(files['erp_prior.py'])
    expand=next(x for x in prior_tree.body if isinstance(x,ast.FunctionDef) and x.name=='expand_prefix')
    unique_names=('frame_path','frame_stat_token','frame_stat_before','frame_identity_before','frame_identity_after_scan','frame_identity_after_expansion')
    unique_writes={n:sum(isinstance(x,ast.Name) and isinstance(x.ctx,ast.Store) and x.id==n for x in ast.walk(expand)) for n in unique_names}
    need(all(v==1 for v in unique_writes.values()),'All frame identity locals are assigned once throughout expand_prefix')
    vm=json.loads(files['vendor_encoder_v3/SOURCE_MANIFEST.json'])
    need(type(vm['members']) is list and len(vm['members'])==29,'Original nested manifest ABI')
    for x in vm['members']:need(before['vendor_encoder_v3/'+x['path']]=={k:x[k] for k in ('bytes','sha256')},'Original vendor bytes')
    for n,t in p['metadata_files'].items():put(R/'preparation'/n,t.encode())
    resource.setrlimit(resource.RLIMIT_CPU,(240,270));resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(128*1024**2,)*2);resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    affinity=sorted(os.sched_getaffinity(0));need(affinity,'Actual CPU');os.sched_setaffinity(0,{affinity[0]})
    for n in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS','RAYON_NUM_THREADS'):os.environ[n]='1'
    denied=('torch','transformers','PIL','av','scipy','erp_encode','fresh_model_admission','fresh_encode_calls','prior_encode_epic64','neural_media_codecs','run_encoder_recovery')
    need(not any(n==x or n.startswith(x+'.') for n in sys.modules for x in denied),'No model module initially loaded')
    blocked=[]
    class NoModel(importlib.abc.MetaPathFinder):
        def find_spec(self,fullname,path=None,target=None):
            if any(fullname==x or fullname.startswith(x+'.') for x in denied):
                blocked.append(fullname);raise ImportError('Saved-word readback forbids '+fullname)
            return None
    sys.meta_path.insert(0,NoModel())
    def audit(event,args):
        if event in ('socket.connect','socket.getaddrinfo','subprocess.Popen'):raise PermissionError('No network/process')
        if event=='open' and args and isinstance(args[0],(str,bytes,os.PathLike)):
            name=os.fsdecode(args[0])
            if '/private/' in name or 'TARGET_RETURN' in name:raise PermissionError('No private target')
    sys.addaudithook(audit)
    src=R/'source';sys.path.insert(0,str(src/'vendor_encoder_v3'));sys.path.insert(0,str(src))
    from fresh_io import Output,parse
    from erp_support import source_originals
    from erp_prior import admit_fixed,expand_prefix,copy_public_inputs,stream_identity
    from erp_words import decode_capture
    from fresh_observed import observations
    originals=source_originals(src,MS);fixed=parse(originals['PRIOR_FIXED.json'])
    out=Output(R/'readonly_prefix_admission_v1',240,64*1024**2)
    admitted=phase('fixed_original_archive_and_readback',admit_fixed,fixed,originals,out)
    prior=phase('complete_original_prefix_expansion',expand_prefix,fixed,admitted,src/'vendor_encoder_v3',out)
    observed,desc,cohort=phase('original_public_input_copy',copy_public_inputs,admitted,out)
    rows,manifest=phase('actual_observations_consumer',observations,out.root,observed,desc['sha256'])
    for pair in prior['pairs']:
        i,mode=divmod(pair['index'],4)
        need(sha(rows[i][0][mode])==pair['input_sha256'],'Old pair and actual public payload identity')
        out.put('embeddings/%02d_%d.f32'%(i,mode),pair['raw'])
    out.put('pending/last_hidden_state.f32le',prior['hidden_raw'])
    out.put('pending/attention_mask.i64le',prior['mask_raw'])
    pack=sys.modules['_encoder_v3_legacy_n4_return_pack'];reader=sys.modules['_encoder_v3_legacy_n4_return_reader']
    index=pack.scan_log(admitted['root']/'returns'/pack.FILE);rr=pack.RecordReader(index['path']);typed=[]
    try:
        for name,c in index['captures'].items():
            out.check();got=reader._expand_capture(c,index,rr);value=decode_capture(got)
            typed.append({'name':name,'capture_sequence':c['capture_sequence'],'frame':c['frame'],
                'expanded_fields':sorted(got),'decoded_type':type(value).__name__,
                'decoded_fields':sorted(value) if type(value) is dict else None,
                'byte_values':{k:identity(v) for k,v in got['byte_values'].items()},'array_records':len(got['array_bytes'])})
    finally:rr.close()
    need(len(typed)==212 and len(prior['pairs'])==29 and len(prior['named_returns'])==118,'Complete actual old prefix')
    need(stream_identity(index['path'],96*1024**2,out.check)==fixed['frames'],'Whole original file after semantic walk')
    out.json('ALL_212_TYPED_CONSUMPTION.json',typed)
    fs=[]
    for n in ('vendor_encoder_v3/n4_return_reader.py','n4_return_reader.py'):
        tree=ast.parse(originals[n]);fs.append(next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='_expand_capture'))
    need([ast.dump(x,include_attributes=False) for x in fs[0].body[:-2]]==
         [ast.dump(x,include_attributes=False) for x in fs[1].body[:-2]] and
         ast.dump(fs[0].body[-1],include_attributes=False)==ast.dump(fs[1].body[-1],include_attributes=False),
         'Old/grouped complete typed value expansion identical')
    keys=[]
    for f in fs:
        a=f.body[-2];need(isinstance(a,ast.Assign) and isinstance(a.value,ast.Dict),'Explicit manifest dictionary')
        keys.append([None if k is None else ast.literal_eval(k) for k in a.value.keys])
    need(keys==[[None,'computation_returned'],[None,'computation_returned','durability_checkpoint',
       'not_a_producer_success_claim','consumer_requires_matching_actual_successful_process_and_archive']],
       'Only declared new durability manifest fields; no forged old ACK')
    need(not blocked and not any(n==x or n.startswith(x+'.') for n in sys.modules for x in denied),'No model imports')
    result={'schema':'natural400.encoder-prefix-recovery.saved-prefix-readonly-admission.v1','status':'PASSED',
       'source_manifest_sha256':MS,'candidate_revision':'v2r4b','normal_job':job,
       'original_encoder_status':'FAILED','previous_recovery_status':'FAILED','original_success_relabelled':False,
       'original_frame_identity':fixed['frames'],'actual_legacy_index_fields':sorted(index),
       'actual_frames':index['frame_count'],'actual_captures':len(index['captures']),'actual_events':len(index['events']),
       'actual_content_records':len(index['records']),'all_typed_captures_semantically_decoded':len(typed),
       'old_stage_counts':fixed['expected_counts'],'old_pairs_byte_exact':29,'old_named_returns':118,
       'public_inputs':cohort,'pending_hidden':identity(prior['hidden_raw']),'pending_mask':identity(prior['mask_raw']),
       'old_grouped_value_expansion_AST_identical':True,'declared_manifest_key_difference':keys,
       'frame_identity_single_assignments':unique_writes,'model_imports':0,'model_forward_calls':0,'pooling_calls':0,'new_targets':0,'network_calls':0,
       'scope':'Only actual saved-prefix integration. No successful recovery or scientific qualification is claimed.'}
    out.json('RESULT.json',result);out.finish('PASSED',None)
except BaseException as e:
    errors.append({'stage':'source_and_saved_prefix_readonly_admission','type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()})
    try:put(R/'preparation/FAILURE.original.json',js(errors[-1]))
    except BaseException as x:errors.append({'stage':'failure_preservation','type':type(x).__name__,'message':str(x)})
    if out is not None:
        try:out.finish('FAILED',errors[-1])
        except BaseException as x:errors.append({'stage':'expected_failed_output_finish','type':type(x).__name__,'message':str(x)})
finally:
    try:
        after={n:identity((R/'source'/n).read_bytes()) for n in files};need(after==before,'All 52 source bytes unchanged')
        put(R/'preparation/SOURCE_BEFORE_AFTER.json',js({'before':before,'after':after,'same':True}))
        need(os.environ.get('HEPTA_RUNTIME_JOB_ID')==job,'Original job identity unchanged')
    except BaseException as e:errors.append({'stage':'source_or_job_finalization','type':type(e).__name__,'message':str(e)})
    process={'status':'PASSED' if result is not None and not errors else 'FAILED','normal_job_before':job,
       'normal_job_after':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'source_manifest_sha256':MS,
       'source_members':len(after),'AST_compile_only_python':asts,'usage':usage(),'phases':phases,
       'model_imports':0,'model_calls':0,'pooling_calls':0,'target_reads':0,'network_calls':0,'errors':list(errors)}
    try:put(R/'preparation/PROCESS.original.json',js(process))
    except BaseException as e:errors.append({'stage':'process_preservation','type':type(e).__name__,'message':str(e)})
    try:
        members={p.relative_to(R).as_posix():identity(p.read_bytes()) for p in sorted(R.rglob('*')) if p.is_file()}
        put(R/'READONLY_PREPARATION_MANIFEST.json',js({'members':members,'errors':list(errors)}))
        members['READONLY_PREPARATION_MANIFEST.json']=identity((R/'READONLY_PREPARATION_MANIFEST.json').read_bytes())
        archive=R/'READONLY_PREPARATION.original.zip'
        with archive.open('xb') as f:
            with zipfile.ZipFile(f,'w',compression=zipfile.ZIP_STORED) as z:
                for n in members:z.write(R/n,n)
            f.flush();os.fsync(f.fileno())
        with zipfile.ZipFile(archive) as z:
            need(len(z.namelist())==len(members) and set(z.namelist())==set(members),'Complete retained archive membership')
            for n,v in members.items():need(identity(z.read(n))==v,'Actual full archive member SHA/CRC/EOF')
        archive_row={'path':str(archive),**identity(archive.read_bytes()),'members':len(members),'all_member_SHA_CRC_EOF':True}
        put(R/'READONLY_PREPARATION_RECEIPT.json',js({'status':'PASSED' if result is not None and not errors else 'FAILED',
           'normal_job':job,'archive':archive_row,'source_manifest_sha256':MS,'errors':list(errors),'model_calls':0,'target_reads':0}))
    except BaseException as e:errors.append({'stage':'archive_finalization','type':type(e).__name__,'message':str(e)})
passed=result is not None and not errors
print(json.dumps({'status':'PASSED' if passed else 'FAILED','normal_job':job,'source_manifest_sha256':MS,
 'actual_old_pairs':None if result is None else result['old_pairs_byte_exact'],
 'new_model_calls':0,'new_pooling_calls':0,'new_targets':0,'errors':errors},sort_keys=True),flush=True)
raise SystemExit(0 if passed else 1)
