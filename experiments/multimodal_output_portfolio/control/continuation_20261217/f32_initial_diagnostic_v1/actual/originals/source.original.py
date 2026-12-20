"""Eight roots, 32 affine and 32 tanh calls; diagnostic only."""
import argparse, hashlib, json, math, os, platform, resource, signal, stat, struct, sys, time, traceback, types
from pathlib import Path
START, CPU_START = time.monotonic(), time.process_time()
TRAIN=('P06_02','P09_01','P14_03','P08_25','P15_11','P16_02','P12_05','P22_105')
FIXED={'checkpoint.f32le':'677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8',
 'legacy_model.py':'4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8',
 'codec.py':'628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36',
 'runtime_lock.json':'d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623'}
REPORT={'schema':'hepta.f32-initial-diagnostic.result.v1','complete':False,'committed':False,
 'affine_entered':0,'affine_returned':0,'tanh_entered':0,'tanh_returned':0,'roots_completed':0,
 'head_calls':0,'policy_calls':0,'feedback_calls':0,'advance_calls':0,'CE_calls':0,'encoder_calls':0,
 'initializer_calls':0,'autograd_calls':0,'parameter_updates':0,'development_payload_reads':0}
TRACE,READS=[],{}

def need(ok,why):
    if not ok: raise ValueError(why)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def canonical(v): return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def parse(raw):
    def pairs(items):
        out={}
        for k,v in items:
            need(k not in out,'duplicate JSON key'); out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _: need(False,'nonfinite JSON'))

def budget():
    if time.monotonic()-START>=50 or time.process_time()-CPU_START>=40: raise TimeoutError('shared work budget')

def plain(path):
    p=Path(path); need(p.is_absolute() and str(p)==path and '..' not in p.parts,'absolute canonical path')
    cur=Path('/')
    for part in p.parts[1:]:
        cur/=part; need(not cur.is_symlink(),'no symlink path component')
    return p

def stamp(s): return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)

def read_fixed(path,item,label,cap=4<<20):
    budget(); need(type(item['bytes']) is int and 0<=item['bytes']<=cap,'input cap')
    p=plain(str(path)); fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        before=os.fstat(f.fileno()); need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==item['bytes'],'regular exact input')
        raw=f.read(item['bytes']+1); after=os.fstat(f.fileno())
    need(stamp(before)==stamp(after)==stamp(p.lstat()),'stable whole read')
    need(len(raw)==item['bytes'] and sha(raw)==item['sha256'],'input SHA')
    if item.get('git_blob'): need(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==item['git_blob'],'Git identity')
    row={'path':str(p),'bytes':len(raw),'sha256':sha(raw),'stat':list(stamp(after))}
    need(READS.setdefault(label,row)==row,'unchanged input'); return raw

def lower(kind,soft,hard):
    a,b=resource.getrlimit(kind); cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
    hard=cap(b,hard); resource.setrlimit(kind,(min(cap(a,soft),hard),hard)); return list(resource.getrlimit(kind))

def cgroup():
    text=Path('/proc/self/cgroup').read_text(); need(len(text)<=8192,'bounded group record')
    rows=[x[3:] for x in text.splitlines() if x.startswith('0::/')]
    need(len(rows)==1 and '..' not in Path(rows[0]).parts,'unambiguous cgroup v2')
    p=Path('/sys/fs/cgroup')/rows[0].lstrip('/')
    mem=(p/'memory.max').read_text().strip(); cpu=(p/'cpu.max').read_text().split()
    need(mem.isdecimal() and 0<int(mem)<=1<<30,'group memory <=1GiB')
    need(len(cpu)==2 and all(v.isdecimal() for v in cpu) and 0<int(cpu[0])<=int(cpu[1]),'group CPU <=1')
    out={'membership':text,'memory_max_bytes':int(mem),'cpu_max':cpu}
    for name in ('memory.swap.max','memory.current','memory.peak','memory.events','cpu.stat'):
        f=p/name
        if f.exists():
            value=f.read_text(); need(len(value)<=8192,'bounded group field'); out[name]=value
    return out

def resources():
    need(sys.platform=='linux' and sys.byteorder=='little' and platform.machine()=='x86_64','platform')
    cg=cgroup(); need(os.nice(0)<=15,'nice cannot be raised'); os.nice(15-os.nice(0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    limits={'cpu':lower(resource.RLIMIT_CPU,45,46),'file':lower(resource.RLIMIT_FSIZE,4<<20,4<<20),
     'nofile':lower(resource.RLIMIT_NOFILE,64,64),'core':lower(resource.RLIMIT_CORE,0,0),
     'address_space_unchanged':list(resource.getrlimit(resource.RLIMIT_AS))}
    def timed(signum,frame): raise TimeoutError('55-second publication alarm')
    signal.signal(signal.SIGALRM,timed); signal.setitimer(signal.ITIMER_REAL,max(.001,55-(time.monotonic()-START)))
    return {'python':sys.version,'platform':platform.platform(),'libc':platform.libc_ver(),'cgroup_initial':cg,
     'affinity':sorted(os.sched_getaffinity(0)),'nice':os.nice(0),'rlimits':limits}

CAPS={'source.original.py':65536,'input.original.json':65536,'checkpoint.original.f32le':3308492,
 'checkpoint.layout.json':16384,'legacy_model.original.py':65536,'codec.original.py':16384,
 'runtime_lock.original.json':4096,'reference_roots.original.json':16384,'embeddings.f32le':98304,
 'masks.f32le':128,'adapter_w.f32le':49152,'adapter_b.f32le':64,'affine.f32le':512,'tanh.f32le':512,
 'roots.f32le':512,'exact_dot_rne.f32le':512,'exact_dot_reference.json':131072,'tensor_metadata.json':65536,
 'comparisons.json':65536,'runtime_resources.json':262144,'input_admission.json':65536,'TRACE.json':65536,
 'RESULT.json':65536,'RECEIPT.json':65536,'ARTIFACT_MANIFEST.json':65536}

class Output:
    def __init__(self,root):
        self.root=plain(root); self.root.mkdir(mode=0o700,parents=True,exist_ok=False); self.files=[]
    def write(self,name,raw):
        need(name in CAPS and type(raw) is bytes and len(raw)<=CAPS[name],'output name/cap')
        need(name not in {r['name'] for r in self.files},'create-only output')
        need(sum(r['bytes'] for r in self.files)+len(raw)<=8<<20,'8MiB output cap')
        p=self.root/name
        with p.open('xb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
        need(p.read_bytes()==raw,'output readback'); self.files.append({'name':name,'bytes':len(raw),'sha256':sha(raw)})
    def json(self,name,value): self.write(name,canonical(value))

def module(name,raw,filename):
    need(name not in sys.modules,'fresh module namespace'); m=types.ModuleType(name); m.__file__=filename
    sys.modules[name]=m; exec(compile(raw,filename,'exec'),m.__dict__); return m

def finite_integer(word):
    sign,exponent,fraction=word>>31,(word>>23)&255,word&0x7fffff
    need(exponent!=255,'finite exact reference input')
    n=fraction if exponent==0 else ((1<<23)+fraction)<<(exponent-1)
    return -n if sign else n

def round_even(n,shift):
    need(n>=0 and shift>=1,'integer RNE shift'); q,r=divmod(n,1<<shift)
    return q+int(2*r>1<<shift or (2*r==1<<shift and q&1))

def exact_rne(n):
    # The exact affine is n*2^-298. Exact zero becomes +0; this is not BLAS zero-sign emulation.
    need(type(n) is int and abs(n).bit_length()<=564,'exact-dot bit cap')
    if n==0: return 0
    sign,a=(1<<31 if n<0 else 0),abs(n); k=a.bit_length()-1
    if k<172:
        q=round_even(a,149); need(q<=1<<23,'subnormal bound'); return sign|q
    q=round_even(a,k-23)
    if q==1<<24: q>>=1; k+=1
    exponent=k-298
    if exponent>127: return sign|0x7f800000
    need(-126<=exponent<=127 and 1<<23<=q<1<<24,'normal bound')
    return sign|((exponent+127)<<23)|(q-(1<<23))

def exact_reference(embeddings,wr,br):
    w=[finite_integer(u) for u in struct.unpack('<12288I',wr)]
    b=[finite_integer(u) for u in struct.unpack('<16I',br)]; words=[]; records=[]
    for c,raw in enumerate(embeddings):
        x=[finite_integer(u) for u in struct.unpack('<3072I',raw)]
        for m in range(4):
            for j in range(4):
                budget(); at=(4*m+j)*768
                n=sum(w[at+k]*x[768*m+k] for k in range(768))+(b[4*m+j]<<149)
                u=exact_rne(n); words.append(u)
                records.append({'context':c,'modality':m,'coordinate':j,'exact_numerator':str(n),
                  'denominator_power_of_two':298,'rne_word_u32':u})
    return struct.pack('<128I',*words),{'rows':records,'exact_products':98304,'scalar_affines':128,
      'exact_zero_sign':'positive','nonzero_underflow_preserves_sign':True,'DAZ':False,'FTZ':False,
      'not_an_emulator_of_TF_linear_or_old_BLAS':True}

def option(getter):
    try:
        v=getter(); v=v if type(v) in (str,int,float,bool,type(None)) else str(v)
        need(not isinstance(v,str) or len(v.encode())<=16384,'bounded runtime option')
        return {'available':True,'value':v}
    except Exception as exc: return {'available':False,'value':None,'error':type(exc).__name__}

def loaded_native_libraries():
    with open('/proc/self/maps','rb') as f: raw=f.read((1<<20)+1)
    need(len(raw)<=1<<20,'bounded actual process maps')
    keys=('libtorch_cpu','libmkl','libblas','libopenblas','libgomp','libiomp','libomp','libdnnl','libonednn','/libm.so','/libc.so')
    rows=[line for line in raw.decode('utf-8','replace').splitlines() if any(key in line for key in keys)]
    need(sum(len(line.encode()) for line in rows)<=65536,'bounded native-library mapping projection')
    return {'proc_maps_bytes':len(raw),'proc_maps_sha256':sha(raw),'selected_mapping_rows':rows,
      'mkl_or_blas_may_be_statically_linked':True,'paths_are_not_full_binary_hashes':True,
      'dispatched_gemv_or_tanh_kernel_identity':None}

def run(spec,incoming,out,env):
    module('neural_media_codecs',incoming['codec.py'],'codec.original.py')
    M=module('neural_media_model',incoming['legacy_model.py'],'legacy_model.original.py'); torch=M.torch
    need(torch.__version__=='2.14.1+cpu' and torch.get_default_dtype()==torch.float32,'CPU F32 Torch version')
    torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
    need(torch.is_grad_enabled(),'same default grad mode; all parameters/inputs frozen below')
    flags={'global_fp32_precision':lambda:torch.backends.fp32_precision,
     'float32_matmul_precision':torch.get_float32_matmul_precision,'mkldnn_enabled':lambda:torch.backends.mkldnn.enabled,
     'mkldnn_available':torch.backends.mkldnn.is_available,'mkl_available':torch.backends.mkl.is_available,
     'mkldnn_matmul_fp32_precision':lambda:torch.backends.mkldnn.matmul.fp32_precision,
     'cpu_capability':lambda:torch.backends.cpu.get_cpu_capability(),'cuda_matmul_allow_tf32':lambda:torch.backends.cuda.matmul.allow_tf32}
    cpuinfo=Path('/proc/cpuinfo').read_bytes(); need(len(cpuinfo)<=4<<20,'bounded CPU identity')
    env.update(torch_version=torch.__version__,torch_threads=torch.get_num_threads(),
      torch_interop_threads=torch.get_num_interop_threads(),deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
      torch_build_configuration=option(torch.__config__.show),torch_parallel_runtime_info=option(torch.__config__.parallel_info),
      loaded_native_libraries_before=loaded_native_libraries(),precision_flags={k:option(f) for k,f in flags.items()},
      cpuinfo_sha256=sha(cpuinfo),cpuinfo_prefix=cpuinfo[:32768].decode('ascii','replace'),
      selected_environment={k:os.environ.get(k) for k in ('MKL_CBWR','MKL_DEBUG_CPU_TYPE','ATEN_CPU_CAPABILITY',
       'OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','ONEDNN_DEFAULT_FPMATH_MODE','DNNL_DEFAULT_FPMATH_MODE')},
      FP32_precision_modes_changed=False,backend_bit_identity_assumed=False)
    rng=bytes(torch.get_rng_state().tolist()); packets=[]; embeddings=[]
    for row in spec['train']:
        raw=incoming[row['file']]; embeddings.append(raw); values=struct.unpack('<3072f',raw)
        need(all(math.isfinite(v) for v in values),'finite encoder words')
        embedding=torch.tensor(values,dtype=torch.float32,device='cpu').reshape(4,768)
        mask=torch.ones(4,dtype=torch.float32,device='cpu')
        need(M.tensor_words(embedding)==raw,'embedding tensor original words'); packets.append((embedding,mask))
    accepted=M.from_checkpoint(incoming['checkpoint.f32le'],parse(incoming['checkpoint.layout.json']))
    untouched=M.from_checkpoint(incoming['checkpoint.f32le'],parse(incoming['checkpoint.layout.json']))
    for model in (accepted,untouched):
        for parameter in model.parameters(): parameter.requires_grad_(False)
    need(accepted.checkpoint()[0]==untouched.checkpoint()[0]==incoming['checkpoint.f32le'],'two full loader roundtrips')
    wr=M.tensor_words(accepted.weights['adapter_w']); br=M.tensor_words(accepted.weights['adapter_b'])
    need(wr==incoming['checkpoint.f32le'][:49152] and br==incoming['checkpoint.f32le'][49152:49216],'adapter byte slices')
    all_affine,all_tanh,all_roots,metadata=[],[],[],[]
    for index,(embedding,mask) in enumerate(packets):
        original_grad_mode=torch.is_grad_enabled()
        with torch.no_grad():
            root_grad_mode=torch.is_grad_enabled(); need(root_grad_mode is False,'original tree no_grad context')
            M.codec.need(tuple(embedding.shape)==(4,768) and tuple(mask.shape)==(4,),'input shape')
            M.codec.need(bool(torch.all((mask==0)|(mask==1))) and float(mask.sum())>0,'mask')
            affines,nonlinear,blocks=[],[],[]
            for m in range(4):
                budget(); REPORT['affine_entered']+=1
                a=M.TF.linear(embedding[m],accepted.weights['adapter_w'][m],accepted.weights['adapter_b'][m])
                REPORT['affine_returned']+=1; REPORT['tanh_entered']+=1
                t=torch.tanh(a); REPORT['tanh_returned']+=1
                block=t*mask[m]; affines.append(a); nonlinear.append(t); blocks.append(block)
            h=torch.cat(blocks)
        need(torch.is_grad_enabled()==original_grad_mode,'restore prior grad mode')
        ar=b''.join(M.tensor_words(v) for v in affines); tr=b''.join(M.tensor_words(v) for v in nonlinear); hr=M.tensor_words(h)
        need(len(ar)==len(tr)==len(hr)==64,'complete sixteen-word root')
        all_affine.append(ar); all_tanh.append(tr); all_roots.append(hr); REPORT['roots_completed']+=1
        TRACE.append({'video_id':TRAIN[index],'affine_f32_hex':ar.hex(),'tanh_f32_hex':tr.hex(),'root_f32_hex':hr.hex()})
        metadata.append({'video_id':TRAIN[index],'embedding_shape':list(embedding.shape),'embedding_stride':list(embedding.stride()),
         'weight_shape':list(accepted.weights['adapter_w'].shape),'weight_stride':list(accepted.weights['adapter_w'].stride()),
         'embedding_pointer_mod64':embedding.data_ptr()%64,'weight_pointer_mod64':accepted.weights['adapter_w'].data_ptr()%64,
         'bias_pointer_mod64':accepted.weights['adapter_b'].data_ptr()%64,'dtype':'torch.float32','device':'cpu','requires_grad':False,
         'in_root_grad_enabled':root_grad_mode,'prior_grad_enabled':original_grad_mode,'grad_mode_restored':torch.is_grad_enabled()==original_grad_mode})
    need(bytes(torch.get_rng_state().tolist())==rng,'no random draws')
    need(accepted.checkpoint()[0]==untouched.checkpoint()[0]==incoming['checkpoint.f32le'],'all parameter words unchanged')
    exact_raw,exact=exact_reference(embeddings,wr,br); saved=parse(incoming['reference_roots.json'])['roots']; comparisons=[]
    need(type(saved) is list and len(saved)==8,'exact saved root schedule')
    for i,(ar,tr,hr,old) in enumerate(zip(all_affine,all_tanh,all_roots,saved)):
        need(old['video_id']==TRAIN[i],'saved root identity'); reference=exact_raw[64*i:64*(i+1)]
        comparisons.append({'video_id':TRAIN[i],'matches_old_saved_root':hr.hex()==old['old_state_f32_hex'],
         'matches_failed_GHA_saved_root':hr.hex()==old['new_gha_state_f32_hex'],'affine_equals_once_rounded_exact_dot':ar==reference,
         'affine_reference_different_words':[j for j in range(16) if ar[4*j:4*j+4]!=reference[4*j:4*j+4]],
         'tanh_equals_masked_root':tr==hr,'mismatch_is_not_an_acceptance_decision':True})
    payloads={'embeddings.f32le':b''.join(embeddings),'masks.f32le':b''.join(M.tensor_words(p[1]) for p in packets),
     'adapter_w.f32le':wr,'adapter_b.f32le':br,'affine.f32le':b''.join(all_affine),'tanh.f32le':b''.join(all_tanh),
     'roots.f32le':b''.join(all_roots),'exact_dot_rne.f32le':exact_raw}
    for name,raw in payloads.items(): out.write(name,raw)
    out.json('exact_dot_reference.json',exact); out.json('tensor_metadata.json',metadata)
    out.json('comparisons.json',{'rows':comparisons,'previous_affine_or_preactivation_words_available':False,
      'one_profile_does_not_identify_a_cross_backend_cause':True})
    env['cgroup_final']=cgroup(); env['loaded_native_libraries_after']=loaded_native_libraries()
    out.json('runtime_resources.json',env)
    REPORT.update(expected_calls={'affine':32,'tanh':32,'scalar_outputs_each':128},exact_reference_products=98304,
      model_parameter_loads=2,initial_operator_order_preserved=True,initial_grad_mode_matches_tree_no_grad=True,
      omitted_original_work=['media codec prelude','interleaved full trees','head','policy','advance','CE'],
      full_original_process_prelude_or_allocation_history_reproduced=False,
      effective_precision_flags_observed_without_setting_them=True,scientific_acceptance_not_performed=True)

def main():
    out,source,spec=None,b'',None; incoming={}; exit_code=1
    try:
        p=argparse.ArgumentParser()
        for name in ('input','input-sha256','source-sha256','data-root','output-root'): p.add_argument('--'+name,required=True)
        args=p.parse_args(); env=resources()
        ip=plain(args.input)
        with ip.open('rb') as f: raw=f.read(65537)
        need(len(raw)<=65536 and sha(raw)==args.input_sha256,'frozen INPUT SHA')
        spec=parse(raw)
        need(spec['schema']=='hepta.f32-initial-diagnostic.input.v1' and tuple(r['video_id'] for r in spec['train'])==TRAIN,'only eight training contexts')
        need(len(spec['files'])==14 and all(r['split']=='train' and r['mask']==[1,1,1,1] for r in spec['train']),'exact data scope')
        with open(__file__,'rb') as f: source=f.read(65537)
        need(len(source)<=65536 and sha(source)==args.source_sha256,'frozen source SHA')
        profile=spec['execution_profile']; need(list(sys.version_info[:3])==profile['python_version'],'explicit Python version')
        need(Path(sys.executable)==Path(profile['python_entry']),'explicit interpreter entry')
        resolved=Path(sys.executable).resolve(); py=read_fixed(resolved,profile['resolved_python'],'python',16<<20)
        env.update(resolved_python={'path':str(resolved),'bytes':len(py),'sha256':sha(py)},execution_profile=profile,
          old_lock_is_provenance_not_complete_backend_identity=True)
        data=plain(args.data_root)
        for name,item in spec['files'].items():
            need(Path(name).name==name and name not in ('.','..'),'flat data namespace')
            incoming[name]=read_fixed(data/name,item,name)
        need(all(sha(incoming[name])==expected for name,expected in FIXED.items()),'fixed scientific byte identities')
        out=Output(args.output_root)
        copies={'source.original.py':source,'input.original.json':raw,'checkpoint.original.f32le':incoming['checkpoint.f32le'],
         'checkpoint.layout.json':incoming['checkpoint.layout.json'],'legacy_model.original.py':incoming['legacy_model.py'],
         'codec.original.py':incoming['codec.py'],'runtime_lock.original.json':incoming['runtime_lock.json'],
         'reference_roots.original.json':incoming['reference_roots.json']}
        for name,value in copies.items(): out.write(name,value)
        out.json('input_admission.json',{'input_sha256':sha(raw),'source_sha256':sha(source),'reads':READS,
          'raw_input_bytes':sum(len(x) for x in incoming.values()),'no_targets_or_development_payloads':True})
        run(spec,incoming,out,env)
        for name,item in spec['files'].items(): need(read_fixed(data/name,item,name)==incoming[name],'original data unchanged')
        need(Path(__file__).read_bytes()==source and ip.read_bytes()==raw,'source/INPUT unchanged')
        need(set(r['name'] for r in out.files)==set(CAPS)-{'TRACE.json','RESULT.json','RECEIPT.json','ARTIFACT_MANIFEST.json'},'complete payload namespace')
        need(REPORT['affine_entered']==REPORT['affine_returned']==REPORT['tanh_entered']==REPORT['tanh_returned']==32 and REPORT['roots_completed']==8,'fixed operation schedule')
        REPORT['complete']=True; exit_code=0
    except BaseException as exc:
        REPORT.update(exception_type=type(exc).__name__,exception=str(exc)[:2048],traceback=traceback.format_exc()[-8192:])
    finally:
        REPORT.update(program_exit_code=exit_code,wall_seconds=time.monotonic()-START,cpu_seconds=time.process_time()-CPU_START,
          peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,partial_prefix_is_not_complete=True,actual_model_root_cause=None)
        try:
            if out is not None:
                out.json('TRACE.json',TRACE); out.json('RESULT.json',REPORT)
                out.json('RECEIPT.json',{'schema':'hepta.f32-initial-diagnostic.receipt.v1','complete':REPORT['complete'],
                  'program_exit_code':exit_code,'single_process':True,'source_spawned_children':0,'normal_60_second_terminal_required':True,
                  'expected_success_files':25,'output_cap_bytes':8<<20,'bytes_before_receipt':sum(r['bytes'] for r in out.files),
                  'model_candidate_or_adoption':False,'wall_seconds':time.monotonic()-START,'cpu_seconds':time.process_time()-CPU_START})
                out.json('ARTIFACT_MANIFEST.json',{'schema':'hepta.f32-initial-diagnostic.artifacts.v1','complete':REPORT['complete'],
                  'files':out.files.copy(),'manifest_excludes_itself':True,'total_before_manifest':sum(r['bytes'] for r in out.files),'expected_success_files':25})
        except BaseException as exc:
            exit_code=2; print(json.dumps({'publication_error':type(exc).__name__+': '+str(exc)[:256],'complete':False}),flush=True)
        signal.setitimer(signal.ITIMER_REAL,0)
        print(json.dumps({'complete':REPORT['complete'] and exit_code==0,'exit_code':exit_code,'diagnostic_only':True,'committed':False},sort_keys=True),flush=True)
    raise SystemExit(exit_code)

if __name__=='__main__': main()
