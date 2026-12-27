"""Read-only GPU result admission. Never imports Torch, a model or a candidate."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import zipfile

def need(value, code):
    if not value: raise ValueError(code)
def load(path, descriptor, cap):
    path=Path(path)
    need(path.is_absolute() and all(not p.is_symlink() for p in (path,*path.parents)), 'Canonical original')
    with path.open('rb') as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap,'Bounded original')
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(token(a)==token(b) and len(raw)==a.st_size,'Complete stable original')
    need(len(raw)==descriptor['bytes'] and hashlib.sha256(raw).hexdigest()==descriptor['sha256'],'Original bytes')
    return raw
def obj(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            need(k not in d,'Duplicate JSON key');d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:need(False,'Nonfinite JSON'))
def unwrap(value):
    if isinstance(value,dict) and 'content' in value:
        need(not value.get('isError'),'Normal tool error')
        texts=[x['text'] for x in value['content'] if x.get('type')=='text']
        need(len(texts)==1,'One actual normal original');return obj(texts[0])
    return value

def normal(binding):
    s=unwrap(obj(load(binding['status']['path'],binding['status'],1<<20)))
    l=unwrap(obj(load(binding['logs']['path'],binding['logs'],20<<20)))
    need(s['job_id']==l['job_id']==binding['job_id'] and s['state']=='succeeded'
        and s['exit_code']==0 and s['output_complete'] is True and s['output_durable'] is True
        and not s.get('timed_out') and not s.get('cancelled'),'Actual complete successful normal process')
    streams={}
    for name in ('stdout','stderr'):
        row=l[name];raw=bytes.fromhex(row['bytes_hex'])
        need(row['offset']==0 and row['eof'] is True and row['next_offset']==row['size']==len(raw)
            and s['log_bytes'][name]['seen']==s['log_bytes'][name]['stored']==len(raw)
            and not s['log_truncated'][name] and s['log_synced'][name] is True,'Complete original normal streams')
        streams[name]=raw
    return streams

def tensor_domains(value):
    """Validate recorded tensor descriptors without framework or numerical replay."""
    if type(value) in (tuple,list):
        for item in value:tensor_domains(item)
    elif type(value) is dict:
        if value.get('kind')=='torch-tensor-values-v1':
            widths={'torch.float32':4,'torch.float64':8,'torch.float16':2,'torch.bfloat16':2,
                    'torch.int64':8,'torch.int32':4,'torch.int16':2,'torch.int8':1,'torch.uint8':1,'torch.bool':1}
            shape=value['shape'];raw=value['contiguous_value_bytes'];dtype=value['dtype']
            need(type(shape) is tuple and all(type(n) is int and n>=0 for n in shape)
                 and dtype in widths and value['byteorder']=='little' and value['layout']=='torch.strided'
                 and value['device'] in ('cpu','cuda:0') and len(value['stride'])==len(shape)
                 and type(raw) is bytes and math.prod(shape)*widths[dtype]==len(raw)==value['nbytes']
                 and hashlib.sha256(raw).hexdigest()==value['sha256'],'Complete actual typed tensor words')
        for item in value.values():tensor_domains(item)

def admit_encoder(binding, output_root):
    """Require actual normal, cloud receipt, full archive, return graphs and 28 pairs.

    binding contains exact actual file descriptors; null/future pins fail closed.
    output_root is an independent create-only extraction directory.
    """
    streams=normal(binding['normal'])
    cloud=obj(load(binding['cloud_result']['path'],binding['cloud_result'],1<<20))
    need(obj(streams['stdout'])==cloud,'Actual normal stdout contains this complete cloud result')
    need(cloud['state']=='succeeded' and cloud['submit_attempts']==1
        and cloud['endpoint']==binding['endpoint'] and cloud['kernel_id']==binding['kernel_id']
        and cloud['session_id']==binding['session_id'] and cloud['payload_sha256']==binding['payload_sha256']
        and cloud['code_sha256']==binding['code_sha256'],'Exact cloud execution')
    receipt=cloud['cloud_receipt']
    need(receipt['cloud_execution_stopped'] is True and receipt['cloud_process_group_alive'] is False
        and receipt['exit_code']==0 and receipt['wait_contract']=='waitid-WNOWAIT-sole-owner-v1',
        'Cloud completion and owned process-group closure')
    need([p['phase'] for p in receipt['phase_history']]==['provider_preparation','science'], 'Two real phases')
    for p in receipt['phase_history']:
        need(p['exit_code']==0 and p['stopped'] is True and p['unique_reap_count']==1
            and p['group_quiet_before_reap'] is True and p['reason'] is None,'Complete actual phase')
    archive=Path(binding['archive']['path'])
    need(archive.stat().st_size==binding['archive']['bytes']<=100<<20,'Bounded full artifact')
    h=hashlib.sha256()
    with archive.open('rb') as f:
        while True:
            raw=f.read(1<<20)
            if not raw:break
            h.update(raw)
    need(h.hexdigest()==binding['archive']['sha256'],'Whole scientific ZIP identity')
    entry=cloud['artifacts']['GPU_ENCODER.original.zip']
    need(entry['size']==binding['archive']['bytes'] and entry['sha256']==binding['archive']['sha256'],
         'Cloud manifest to complete scientific artifact')
    root=Path(output_root)
    need(root.is_absolute() and all(not p.is_symlink() for p in (root,*root.parents)), 'New canonical output')
    root.mkdir(mode=0o700,exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist();names=[r.filename for r in infos]
        need(len(names)==len(set(names))<=4096 and sum(r.file_size for r in infos)<=100<<20,'Archive namespace/cap')
        need(z.getinfo('FILE_MANIFEST.json').file_size<=8<<20 and not z.comment,'Bounded manifest')
        manifest=obj(z.read('FILE_MANIFEST.json'));expected={r['name']:r for r in manifest['files']}
        need(manifest['schema']=='ndu.gpu-science-files.v1' and len(expected)==len(manifest['files']), 'Exact unique manifest')
        need(set(names)==set(expected)|{'FILE_MANIFEST.json'},'Full original manifest namespace')
        for row in infos:
            parts=row.filename.split('/')
            need(not row.filename.startswith('/') and all(p not in ('','.','..') for p in parts)
                 and not row.is_dir() and stat.S_ISREG(row.external_attr>>16)
                 and not row.flag_bits&1 and row.compress_type==zipfile.ZIP_STORED,'Canonical archived regular member')
            destination=root.joinpath(*parts);destination.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            h=hashlib.sha256();size=0
            with z.open(row) as f,destination.open('xb') as out:
                while True:
                    raw=f.read(1<<20)
                    if not raw:break
                    out.write(raw);h.update(raw);size+=len(raw)
                out.flush();os.fsync(out.fileno())
            if row.filename in expected:
                need(size==expected[row.filename]['bytes'] and h.hexdigest()==expected[row.filename]['sha256'],
                     'Every original archive member, SHA/CRC/EOF')
    return verify_saved(root,binding)

def verify_saved(root,binding):
    import sys
    reader=Path(binding['reader_source_root'])
    for name in ('gpu_io.py','gpu_returns.py'):
        load(reader/name,binding['reader_sources'][name],64<<10)
        need(binding['reader_sources'][name]==binding['science_sources'][name], 'Same actual writer/reader source bytes')
        if name[:-3] in sys.modules:
            need(Path(sys.modules[name[:-3]].__file__).resolve()==(reader/name).resolve(), 'No unrelated cached reader module')
    sys.path.insert(0,str(reader))
    from gpu_returns import read_closed,decode_graph
    process=obj((root/'PROCESS.json').read_bytes());result=obj((root/'RESULT.json').read_bytes())
    need(process['passed'] is True and process['error'] is None and process['finalization_errors']==[],
         'Scientific process complete')
    need(result['schema']=='ndu.modal4.prospective-gpu-encoder-seven.v1' and result['passed'] is True
        and result['new_target_reads']==result['new_media_reads']==result['candidate_updates']==0,'Public encoder scope')
    need(result['binding']=={k:binding['gpu_binding'][k] for k in ('bytes','sha256')},'Original bound request')
    gpu=obj(load(binding['gpu_binding']['path'],binding['gpu_binding'],1<<20))
    need(result['environment']==gpu['environment'] and result['model_assets']==gpu['model_assets']
        and result['public_manifest']==gpu['public_manifest'],'Exact new environment/assets/input gate')
    cloud=obj(load(binding['cloud_result']['path'],binding['cloud_result'],1<<20))
    identity={k:cloud[k] for k in ('job_id','payload_sha256','endpoint','kernel_id','session_id')}
    controls={}
    for name,desc in binding['cloud_artifacts'].items():
        value=obj(load(desc['path'],desc,8<<20))
        controls[name]=value;entry=cloud['artifacts'][name]
        need(entry['size']==desc['bytes'] and entry['sha256']==desc['sha256'],'Cloud artifact to actual original control')
        if name=='GPU_PREPARATION.json':
            need(value['success'] is True and value['error'] is None and value['details']['model_loads']==0,
                 'Actual separate asset preparation')
            need(value['identity']==identity and value['recipe_sha256']==binding['preparation_recipe_sha256'],
                 'Preparation actual job and reviewed complete recipe')
            expected=[{k:r[k] for k in ('name','bytes','sha256')} for r in gpu['model_assets']]
            need(value['details']['assets']==expected and value['details']['returned_body_bytes']==1525810627,
                 'All fifteen whole monolithic assets')
            need(value['details']['foundation_forwards']==0 and 15<=value['details']['http_requests']<=90,
                 'Separate bounded preparation did not run encoder')
            need(value['details']['python_identity']==gpu['environment']['python']
                 and value['details']['python_executable']==gpu['environment']['python']['executable'],
                 'Original preparation invocation and resolved binary match the actual GPU lock')
            for record in value['details']['records']:
                raw=record['original_text'].encode('utf8')
                need(len(raw)==record['bytes'] and hashlib.sha256(raw).hexdigest()==record['sha256'],
                     'All original request/header/terminal preparation records')
        elif name=='GPU_SOURCE_AFTER.json':
            need(value['passed'] is True and value['files']==binding['science_sources'], 'Complete actual source-after pins')
        elif name=='GPU_ENCODER_RECEIPT.json':
            need(value['process']['passed'] is True and not value['process']['finalization_errors']
                 and value['archive']=={k:binding['archive'][k] for k in ('bytes','sha256')},'Archive finalization')
    need(set(binding['cloud_artifacts'])=={'GPU_PREPARATION.json','GPU_ASSET_INVENTORY.json',
        'GPU_ENCODER_RECEIPT.json','GPU_SOURCE_AFTER.json','hepta-input-attestation.json','hepta-process-resources.json'},
        'Complete external resource/input/preparation controls')
    need(controls['GPU_ASSET_INVENTORY.json']=={'assets':expected,'complete':True},'Complete asset inventory')
    resource=controls['hepta-process-resources.json']
    need(resource['schema']=='hepta-colab-private-process-resource-owned-gpu-v1'
         and resource['identity']==identity and resource['code_sha256']==cloud['code_sha256']
         and resource['profile']==binding['process_profile'] and resource['cgroup_enforced'] is False
         and resource['source_imports_before_limits'] is False
         and resource['address_space_inherited_unchanged'] is True
         and resource['hard_gpu_memory_limit_claimed'] is False,'Exact scoped resource original')
    for name,bounds in {'CPU':(550,560),'FSIZE':(128<<20,128<<20),'NOFILE':(128,128),'CORE':(0,0)}.items():
        need(len(resource['actual_rlimits'][name])==2 and all(type(v) is int and 0<=v<=bound
             for v,bound in zip(resource['actual_rlimits'][name],bounds)),'Actual lower process limits')
    need(len(resource['affinity'])==1 and type(resource['affinity'][0]) is int and resource['nice']>=15,
         'One CPU affinity and retained nice')
    inp=controls['hepta-input-attestation.json']
    need(inp['schema']=='hepta-colab-private-input-attestation-owned-gpu-v1'
         and all(inp[k]==v for k,v in identity.items())
         and inp['manifest_sha256']==binding['transport_manifest']['sha256']
         and inp['all_file_bytes_verified_before_child'] is True
         and inp['all_file_bytes_unchanged_after_child'] is True,'Original transport before/after gate')
    transport=obj(load(binding['transport_manifest']['path'],binding['transport_manifest'],128<<10))
    need(inp['files']==[{k:r[k] for k in ('name','bytes','sha256')} for r in transport['files']]
         and inp['total_bytes']==transport['total_bytes']<=8<<20 and len(inp['files'])==32,
         'All thirty-two original transport files')
    need(cloud['cloud_receipt']['resource_contract']==binding['resource_contract'], 'Exact published resource contract')
    summary=read_closed(root/'returns');close=obj((root/'returns/CLOSE.json').read_bytes())
    need(summary['records']==372,'Complete fixed GPU retention count')
    captures={};intents=[]
    for row in close['records']:
        graph=obj((root/'returns'/row['name']).read_bytes())
        need(graph['label'] not in captures or graph['label']=='encoder_call_intent','Distinct named snapshots')
        value=decode_graph(graph['value'],root/'returns')
        tensor_domains(value)
        label=graph['label']
        # All bytes and tensor descriptors were decoded and checked above.
        # Keep only the needed index for large requests/returns; originals stay
        # complete in the immutable archive. Do not hold 112 tensor graphs.
        if label.startswith('encoder_request_'):
            captures[label]={'full_typed_request_read':True}
        elif label.startswith('encoder_return_'):
            captures[label]={'id':value['id'],'role':value['role']}
        elif label!='encoder_call_intent':captures[label]=value
        else:intents.append(value)
    need(len(intents)==112,'All actual call intent returns')
    for number,intent in enumerate(intents,1):
        role=('processor','input_to_cuda','model_forward','pooling')[(number-1)%4]
        request_name='encoder_request_%06d'%number
        returned_name='encoder_return_%06d_%s'%(number,role)
        need(intent=={'id':number,'role':role,'request_capture':request_name}
             and request_name in captures and returned_name in captures
             and captures[returned_name]['id']==number and captures[returned_name]['role']==role,
             'Complete ordered request/intent/return triples')
    final=result['final']
    need(captures['encoder_final_assets_and_counts']['assets_after']==captures['gpu_environment_and_assets_before']['assets']
         and captures['encoder_final_assets_and_counts']['environment_after']==captures['gpu_environment_and_assets_before']['environment'],
         'Whole original model/ten-source/interpreter/distribution before and after identity')
    need(final['complete'] is True and final['actual_foundation_forwards']==28
        and final['towers']=={'vision':14,'audio':7,'language':28},'Actual 28 forwards and modality towers')
    for role in ('processor','input_to_cuda','model_forward','pooling'):
        need(final['calls'][role]=={'attempted':28,'returned':28,'retained':28},'All four call stages complete')
        retained=[v for k,v in captures.items() if k.startswith('encoder_return_') and k.endswith('_'+role)]
        need(len(retained)==28,'Twenty-eight complete typed returns per stage')
    public=captures['gpu_complete_public_inputs']['manifest']
    original_public=obj(load(binding['input_manifest']['path'],binding['input_manifest'],256<<10))
    original_source=obj(load(binding['source_public_manifest']['path'],binding['source_public_manifest'],256<<10))
    need(public==original_public and {k:binding['input_manifest'][k] for k in ('bytes','sha256')}==gpu['public_manifest']
         and all(public['source_public_manifest'][k]==binding['source_public_manifest'][k] for k in ('bytes','sha256')),
         'Complete original public manifests, not a regenerated projection')
    need(public['model_freeze_identity']==original_source['model_freeze_identity']
         and public['model_freeze_identity']==binding['model_freeze_identity'], 'Preselection model checkpoint lock')
    need(gpu['encoder_source_manifest_sha256']==binding['source_manifest_sha256'], 'Exact frozen encoder source identity')
    need(tuple(r['episode_id'] for r in public['rows'])==('P17_01','P17_02','P17_03','P17_04','P37_101','P37_102','P37_103')
         and len(result['rows'])==len(original_source['rows'])==7,'Complete fixed seven-row export')
    need(len(captures['gpu_complete_public_inputs']['original_observed_payloads'])==28,'Full original public input return')
    projection=[]
    for i,(row,source) in enumerate(zip(result['rows'],public['rows'])):
        for key in ('episode_id','participant_id','window_identity','source_asset_identity','public_producer_identity',
                    'observation_source_identity'):
            need(row[key]==source[key],'Actual source identity in original fixed order')
        exports=[]
        for mode,name in enumerate(('text','image','audio','video')):
            observed=captures['gpu_complete_public_inputs']['original_observed_payloads'][i*4+mode]
            need(len(observed)==source['observed'][mode]['bytes'] and hashlib.sha256(observed).hexdigest()==source['observed'][mode]['sha256'],
                 'Every original observed input byte read back')
            pair=row['embeddings'][name];file=pair['file'];raw=load(root/file['path'],file,6144)
            need(len(raw)==6144 and pair['mode']==mode and pair['input_sha256']==source['observed'][mode]['sha256'],
                 'Complete modal F32 pair bound to original observed bytes')
            values=struct.unpack('<1536f',raw)
            need(all(math.isfinite(x) for x in values) and abs(math.sqrt(sum(x*x for x in values[768:]))-1)<=1e-5,
                 'Finite original F32 vector and original normalization tolerance')
            need(pair['raw_f32_sha256']==hashlib.sha256(raw[:3072]).hexdigest()
                and pair['unit_f32_sha256']==hashlib.sha256(raw[3072:]).hexdigest(),'Both original F32 halves')
            actual=captures['encoder_f32_return_%03d'%(i*4+mode)]
            need(actual['raw_and_unit_f32le']==raw and actual['input_sha256']==pair['input_sha256']
                and actual['mode']==mode and actual['shape']==(2,768),'Typed actual return to exported bytes')
            exports.append({'file':{'path':str(root/file['path']),**{k:file[k] for k in ('bytes','sha256')}},
                **{k:pair[k] for k in ('raw_f32_sha256','unit_f32_sha256','input_sha256','mode')}})
        projection.append({k:row[k] for k in row if k!='embeddings'}|{'observed':source['observed'],'embeddings':exports})
    return {'schema':'ndu.modal4.gpu-encoder-admission.v1','passed':True,'rows':projection,
            'model_freeze_identity':public['model_freeze_identity'],
            'input_manifest':binding['input_manifest'],'source_public_manifest':binding['source_public_manifest'],
            'source_manifest_sha256':binding['source_manifest_sha256'],
            'proof':{'normal':binding['normal'],'cloud_result':binding['cloud_result'],'archive':binding['archive'],
                     'source_after':binding['cloud_artifacts']['GPU_SOURCE_AFTER.json']},
            'complete_typed_readback':summary,'actual_foundation_forwards':28,'output_pairs':28,
            'target_release_authorized':False,'not_a_memory_packet_identity':True}
