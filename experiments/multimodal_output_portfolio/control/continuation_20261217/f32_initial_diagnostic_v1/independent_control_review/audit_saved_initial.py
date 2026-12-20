"""Only saved bytes and integer arithmetic; no Torch, model, codec, or diagnostic import."""
from pathlib import Path
import base64, hashlib, io, json, lzma, stat, struct, zipfile

BASE=Path('/workspace/scratch/722d298732ac/.audit_tmp/f32_initial_diagnostic_v1')
P=BASE/'actual_received'; OUT=Path(__file__).resolve().parent
CHECKS=[]
def ck(name,ok):
    CHECKS.append({'name':name,'passed':bool(ok)})
    if not ok:raise ValueError(name)
def identity(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def load(p):return json.loads(p.read_bytes())
def raw(p):
    s=p.lstat();ck('regular/'+p.name,stat.S_ISREG(s.st_mode) and not p.is_symlink())
    b=p.read_bytes();t=p.lstat();ck('stable/'+p.name,(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns));return b
def response(r):
    if 'value' in r:r=r['value']
    ck('normal_success_response',r.get('isError') is False)
    return r['structuredContent'] if r.get('structuredContent') else json.loads(r['content'][0]['text'])
def words(b):
    ck('aligned_u32',len(b)%4==0);return [x[0] for x in struct.iter_unpack('<I',b)]
def integer_word(w):
    e=(w>>23)&255;f=w&0x7fffff
    if e==255:raise ValueError('nonfinite saved input')
    a=f if e==0 else (0x800000+f)<<(e-1)
    return -a if w>>31 else a
def once_rne_by_neighbours(n):
    # Independent of the submitted bit-shift algorithm: bracket neighbouring F32 values.
    # Saved exact dot is n * 2^-298. Positive F32 bit order is numeric order.
    if n==0:return 0
    sign=0x80000000 if n<0 else 0;a=abs(n)
    if a >= (1<<426)-(1<<401):return sign|0x7f800000
    lo,hi=0,0x7f7fffff
    while lo<hi:
        m=(lo+hi+1)//2
        if integer_word(m)<<149 <= a:lo=m
        else:hi=m-1
    lower=integer_word(lo)<<149
    if lower==a or lo==0x7f7fffff:return sign|lo
    upper=integer_word(lo+1)<<149
    dl,du=a-lower,upper-a
    chosen=lo if dl<du or (dl==du and lo%2==0) else lo+1
    return sign|chosen
def ordered(w):return (~w&0xffffffff) if w>>31 else (w|0x80000000)

def main():
    data={p.name:raw(p) for p in sorted(P.iterdir())};manifest=json.loads(data['ARTIFACT_MANIFEST.json'])
    rec=load(BASE/'receive_evidence/RECEPTION.json');reads=load(BASE/'receive_evidence/READS.original.json')
    ck('25_namespace',len(data)==25 and {r['name'] for r in manifest['files']}==set(data)-{'ARTIFACT_MANIFEST.json'})
    ck('25_total',sum(map(len,data.values()))==3645905 and sum(r['bytes'] for r in manifest['files'])==manifest['total_before_manifest']==3642882)
    for r in manifest['files']:
        v=identity(data[r['name']]);ck('manifest/'+r['name'],v['bytes']==r['bytes'] and v['sha256']==r['sha256'])
    for name,b in data.items():ck('reception/'+name,identity(b)==rec['files'][name])
    ck('manifest_identity',identity(data['ARTIFACT_MANIFEST.json'])['sha256']=='d9eee37b8520ee7e09e8c25f4ed13b2543eca146049f6402a5695e5f8d5703de')
    chunks={};versions={};failures=[];infos=[]
    for sequence,item in enumerate(reads['reads'],1):
        ck('normal_read_sequence',item['sequence']==sequence and item['arguments']['host']=='desktop')
        r=item['result'];arg=item['arguments'];name=Path(arg['path']).name
        ck('normal_known_dir',str(Path(arg['path']).parent)==reads['remote_dir'])
        if r.get('isError'):
            failures.append({'sequence':sequence,'name':name,'result':r});continue
        o=response(r)
        if item['kind']=='file_info':
            ck('file_info/'+name,o['size']==len(data[name]) and o['sha256']==identity(data[name])['sha256']);infos.append((name,o));continue
        ck('only_binary_or_file_info',item['kind']=='binary_read' and arg['limit']==65536)
        b=base64.b64decode(o['data_base64'],validate=True);at=o['offset']
        ck('chunk/'+name,b==data[name][at:at+len(b)] and o['chunk_sha256']==hashlib.sha256(b).hexdigest() and at==arg['offset'] and o['next_offset']==at+len(b) and o['size']==len(data[name]))
        ck('chunk_version/'+name,name not in versions or versions[name]==o['version'])
        if at:ck('continuation_version/'+name,arg['expected_version']==versions[name])
        versions[name]=o['version'];chunks.setdefault(name,[]).append((at,b,o['eof']))
    ck('two_read_failures',len(failures)==2 and {x['name'] for x in failures}=={'legacy_model.original.py','embeddings.f32le'})
    ck('24_downloads_25_chunks',len(chunks)==24 and sum(map(len,chunks.values()))==25 and 'checkpoint.original.f32le' not in chunks)
    for name,rows in chunks.items():
        rows.sort();at=0;pieces=[]
        for offset,b,eof in rows:ck('contiguous/'+name,offset==at);at+=len(b);pieces.append(b)
        ck('complete_download/'+name,b''.join(pieces)==data[name] and rows[-1][2])
    cp_infos=[o for name,o in infos if name=='checkpoint.original.f32le']
    ck('checkpoint_reuse_complete',len(cp_infos)==2 and cp_infos[0]['version']==cp_infos[1]['version'] and rec['checkpoint_reused_by_complete_remote_size_sha'] and not rec['checkpoint_new_full_binary_downloaded'] and raw(Path(rec['checkpoint_local_source']))==data['checkpoint.original.f32le'])
    normal=response(reads['normal_status']);logs=response(reads['normal_logs'])
    ck('normal_terminal',normal['job_id']=='1a291607c19-774e-ab21' and normal['exit_code']==0 and normal['state']=='succeeded' and normal['output_complete'] and normal['output_durable'] and normal['terminal_publication_confirmed'] and not normal['timed_out'])
    rootnormal=load(BASE/'ROOT_NORMAL_OPERATION.json');rootend=response(rootnormal['normal_terminal'])
    ck('same_root_terminal',all(normal[k]==rootend[k] for k in ('job_id','exit_code','state','output_complete','output_durable','terminal_publication_confirmed','log_bytes')) and rootnormal['first_status_error']['isError'] and rootnormal['result_read_errors_observed_before_success']['count']==2)
    result=json.loads(data['RESULT.json']);receipt=json.loads(data['RECEIPT.json']);spec=json.loads(data['input.original.json']);admission=json.loads(data['input_admission.json'])
    ck('source_pin',identity(data['source.original.py'])==spec['source'] and spec['source']['git_blob']=='7a879017dabaab625b031358c9626430c4684153')
    ck('input_pin',identity(data['input.original.json'])['git_blob']=='d3f3ca468f55d7e1e8171ce39ea5cdb131e44d80' and admission['input_sha256']==identity(data['input.original.json'])['sha256'] and admission['source_sha256']==spec['source']['sha256'])
    copies={'checkpoint.f32le':'checkpoint.original.f32le','checkpoint.layout.json':'checkpoint.layout.json','codec.py':'codec.original.py','legacy_model.py':'legacy_model.original.py','runtime_lock.json':'runtime_lock.original.json','reference_roots.json':'reference_roots.original.json'}
    for role,name in copies.items():ck('input/'+role,identity(data[name])==spec['files'][role])
    ck('14_inputs',len(spec['files'])==14 and admission['raw_input_bytes']==3472947 and len(spec['train'])==8)
    for i,row in enumerate(spec['train']):
        b=data['embeddings.f32le'][12288*i:12288*(i+1)];ck(f'embedding{i}',identity(b)==spec['files'][row['file']] and row['split']=='train' and row['mask']==[1]*4)
    for role,pin in spec['files'].items():
        saved=admission['reads'][role];ck('admission/'+role,saved['bytes']==pin['bytes'] and saved['sha256']==pin['sha256'] and saved['stat'][2]==pin['bytes'] and saved['stat'][-1]==1)
    layout=json.loads(data['checkpoint.layout.json']);offset=0
    for row in layout['layout']:
        count=1
        for n in row['shape']:count*=n
        ck('layout/'+row['name'],row['offset']==offset and row['bytes']==4*count);offset+=row['bytes']
    ck('full_checkpoint',offset==len(data['checkpoint.original.f32le'])==4*layout['parameters'] and layout['sha256']==identity(data['checkpoint.original.f32le'])['sha256'])
    ck('adapter_slices',data['adapter_w.f32le']==data['checkpoint.original.f32le'][:49152] and data['adapter_b.f32le']==data['checkpoint.original.f32le'][49152:49216])
    ck('all_masks_one',words(data['masks.f32le'])==[0x3f800000]*32)
    refs=json.loads(data['reference_roots.original.json']);newraw=raw(BASE.parent/'f32_exact_failure_50559105032/Shared_Audio_Exact_F32_50559105032_Originals.zip');oldxz=raw(BASE.parent/'originals_59_failed_prefix.zip.xz')
    ck('old_new_archive_pins',identity(newraw)==refs['new_artifact'] and identity(oldxz)==refs['old_archive'])
    znew=zipfile.ZipFile(io.BytesIO(newraw));old_input=znew.read('INPUT.json')
    ck('old_archive_binding_input',identity(old_input)['git_blob']=='2f702e5af394b9373b058430809c7cc4b2054358')
    ap=json.loads(old_input)['archives']['failed59'];dec=lzma.LZMADecompressor(memlimit=64<<20);oldraw=dec.decompress(oldxz,max_length=(96<<20)+1)
    ck('one_complete_old_xz',dec.eof and not dec.unused_data and len(oldraw)==ap['zip_bytes']==23360175 and identity(oldraw)['sha256']==ap['zip_sha256'])
    zold=zipfile.ZipFile(io.BytesIO(oldraw))
    for i,ref in enumerate(refs['roots']):
        for key,z,label in [('old_tree',zold,'old_state_f32_hex'),('new_tree',znew,'new_gha_state_f32_hex')]:
            pin=ref[key];b=z.read(pin['member']);t=json.loads(b)
            ck(f'reference_original{i}/{key}',all(identity(b)[k]==pin[k] for k in ('bytes','sha256','git_blob')) and t['video_id']==ref['video_id'] and t['policy_nodes'][0]['state_f32_hex']==ref[label])
    exact=json.loads(data['exact_dot_reference.json']);trace=json.loads(data['TRACE.json']);comparison=json.loads(data['comparisons.json']);metadata=json.loads(data['tensor_metadata.json'])
    x=[integer_word(w) for w in words(data['embeddings.f32le'])];w=[integer_word(u) for u in words(data['adapter_w.f32le'])];b=[integer_word(u) for u in words(data['adapter_b.f32le'])]
    ck('array_dimensions',(len(x),len(w),len(b))==(24576,12288,16));ck('128_reference_rows',len(exact['rows'])==128 and exact['scalar_affines']==128 and exact['exact_products']==98304 and not exact['DAZ'] and not exact['FTZ'])
    actual=words(data['affine.f32le']);saved=words(data['exact_dot_rne.f32le']);independent=[];dots=[]
    for c in range(8):
        for m in range(4):
            for j in range(4):
                k=16*c+4*m+j;at=(4*m+j)*768
                n=sum(w[at+i]*x[c*3072+m*768+i] for i in range(768))+(b[4*m+j]<<149)
                r=once_rne_by_neighbours(n);e=exact['rows'][k]
                ck(f'dot{k}/numerator',e=={'context':c,'modality':m,'coordinate':j,'exact_numerator':str(n),'denominator_power_of_two':298,'rne_word_u32':r} and abs(n).bit_length()<=564)
                ck(f'dot{k}/word',r==saved[k]);independent.append(r)
                dots.append({'context':c,'modality':m,'coordinate':j,'exact_numerator':str(n),'denominator_power_of_two':298,'independent_RNE_word':r,'actual_affine_word':actual[k],'ULP_word_distance':abs(ordered(r)-ordered(actual[k])),'matches':r==actual[k]})
    ck('full_rne_bytes',struct.pack('<128I',*independent)==data['exact_dot_rne.f32le'])
    roots=[]
    for i in range(8):
        ar=data['affine.f32le'][64*i:64*i+64];tr=data['tanh.f32le'][64*i:64*i+64];hr=data['roots.f32le'][64*i:64*i+64];ref=refs['roots'][i];comp=comparison['rows'][i];meta=metadata[i]
        ck(f'root{i}/trace',trace[i]=={'video_id':spec['train'][i]['video_id'],'affine_f32_hex':ar.hex(),'tanh_f32_hex':tr.hex(),'root_f32_hex':hr.hex()})
        bad=[j for j in range(16) if actual[16*i+j]!=independent[16*i+j]]
        ck(f'root{i}/comparison',comp['video_id']==ref['video_id']==spec['train'][i]['video_id'] and comp['matches_old_saved_root']==(hr.hex()==ref['old_state_f32_hex']) and comp['matches_failed_GHA_saved_root']==(hr.hex()==ref['new_gha_state_f32_hex']) and comp['affine_equals_once_rounded_exact_dot']==(not bad) and comp['affine_reference_different_words']==bad and comp['tanh_equals_masked_root']==(tr==hr))
        ck(f'root{i}/metadata',meta['embedding_shape']==[4,768] and meta['embedding_stride']==[768,1] and meta['weight_shape']==[4,4,768] and meta['weight_stride']==[3072,768,1] and meta['in_root_grad_enabled'] is False and meta['prior_grad_enabled'] is True and meta['grad_mode_restored'] is True and meta['requires_grad'] is False)
        roots.append({'video_id':ref['video_id'],'matches_old':hr.hex()==ref['old_state_f32_hex'],'matches_failed_GHA':hr.hex()==ref['new_gha_state_f32_hex'],'affine_RNE_different_count':len(bad),'tanh_equals_root':tr==hr})
    ck('counters',result['affine_entered']==result['affine_returned']==result['tanh_entered']==result['tanh_returned']==32 and result['roots_completed']==8 and result['model_parameter_loads']==2 and result['exact_reference_products']==98304)
    for key in ('CE_calls','advance_calls','autograd_calls','development_payload_reads','encoder_calls','feedback_calls','head_calls','initializer_calls','parameter_updates','policy_calls'):ck('no_calls/'+key,result[key]==0)
    ck('complete_not_adopted',result['complete'] and not result['committed'] and result['actual_model_root_cause'] is None and receipt['complete'] and result['program_exit_code']==receipt['program_exit_code']==0 and receipt['source_spawned_children']==0)
    env=json.loads(data['runtime_resources.json'])
    ck('declared_runtime',env['torch_version']=='2.14.1+cpu' and env['torch_threads']==env['torch_interop_threads']==1 and env['nice']==15 and len(env['affinity'])==1 and env['deterministic_algorithms'] and not env['backend_bit_identity_assumed'])
    ck('same_group',env['cgroup_initial']['membership']==env['cgroup_final']['membership'])
    for phase in ('cgroup_initial','cgroup_final'):
        g=env[phase];ck(phase+'/limits',g['memory_max_bytes']==1073741824 and g['cpu_max']==['100000','100000'] and g['memory.swap.max']=='max\n')
    ck('kernel_still_unknown',all(env[k]['dispatched_gemv_or_tanh_kernel_identity'] is None and env[k]['paths_are_not_full_binary_hashes'] for k in ('loaded_native_libraries_before','loaded_native_libraries_after')))
    ck('within_observed_budget',receipt['cpu_seconds']<40 and receipt['wall_seconds']<50 and result['peak_rss_bytes']<1<<30 and int(env['cgroup_final']['memory.peak'])<1<<30)
    report={'schema':'hepta.eight-root.control.saved-integer-audit.v1','status':'ALL_SAVED_WORDS_AND_REFERENCE_ARITHMETIC_VERIFIED','checks':len(CHECKS),'all_passed':True,'input_and_original_identities':{n:identity(b) for n,b in data.items()},'roots':roots,'dots':dots,'actual_affine_equal_RNE_words':sum(d['matches'] for d in dots),'actual_affine_different_RNE_words':sum(not d['matches'] for d in dots),'maximum_saved_ULP_word_distance':max(d['ULP_word_distance'] for d in dots),'maximum_exact_numerator_bits':max(abs(int(d['exact_numerator'])).bit_length() for d in dots),'new_model_Torch_codec_calls':0,'source_imports':0,'new_exp_log_DP_LP_calls':0,'normal_read_failures_preserved':failures,'checkpoint_reuse_not_redownload':True,'resources':{'cgroup_initial':env['cgroup_initial'],'cgroup_final':env['cgroup_final'],'rlimits':env['rlimits'],'result_cpu_seconds':result['cpu_seconds'],'result_wall_seconds':result['wall_seconds'],'result_peak_rss_bytes':result['peak_rss_bytes']},'limitations':['Once-rounded exact dot is not an emulation or required result of TF.linear/BLAS.','No independent tanh recomputation; old affine/tanh intermediates were unavailable.','Eight initial states matching does not establish full tree/law equivalence.','swap.max is max, not zero; actual dispatched kernel identity remains unknown.']}
    for name,value in [('REPORT.json',report),('CHECKS.json',CHECKS)]:
        with (OUT/name).open('x') as f:json.dump(value,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps({'checks':len(CHECKS),'all_passed':True,'old_root_matches':sum(r['matches_old'] for r in roots),'failed_GHA_root_matches':sum(r['matches_failed_GHA'] for r in roots),'RNE_equal':report['actual_affine_equal_RNE_words'],'RNE_different':report['actual_affine_different_RNE_words'],'max_ULP':report['maximum_saved_ULP_word_distance']}))
if __name__=='__main__':main()
