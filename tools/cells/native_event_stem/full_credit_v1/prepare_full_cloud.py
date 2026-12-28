"""Bind unexecuted native artifacts, frozen designs and exact parameters for Colab."""
import argparse,base64,gzip,hashlib,json,os,struct,sys
from pathlib import Path
from full_cloud_bootstrap import BOOTSTRAP

def sha(x):return hashlib.sha256(x).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def main():
    p=argparse.ArgumentParser()
    for n in ('stage','upstream','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--scope',choices=('heads','all'),required=True)
    p.add_argument('--request-id',required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False);os.chmod(a.output,0o700)
    sys.path[:0]=[str(a.stage/'forward'),str(a.upstream)]
    from reference import source_parameters
    from profile import SOURCE_COMMIT
    values,params=source_parameters()
    qb=struct.pack('<'+'q'*len(params),*params);fb=struct.pack('<'+'f'*len(values),*values)
    parameter={'schema':'hepta.full-credit-original-parameter-bytes.v1','source_commit':SOURCE_COMMIT,
      'q40_base64':base64.b64encode(qb).decode(),'f32_base64':base64.b64encode(fb).decode(),
      'q40_sha256':sha(qb),'f32_sha256':sha(fb),'parameter_count':len(params)}
    source_paths=('tools/hcsn/direct_stem_20261227/program.py',
       'tools/hcsn/direct_stem_20261227/upstream/config.py',
       'tools/hcsn/direct_stem_20261227/upstream/model.py',
       'tools/hcsn/foundation_20261227/artifacts.py')
    parameter['original_source_files']={n:sha((a.upstream/n).read_bytes()) for n in source_paths}
    files={}
    for folder in (a.stage/'forward',a.stage/'forward/eligibility_v1',a.stage/'forward/full_credit_v1'):
        for f in sorted(folder.glob('*.py')):files[str(f.relative_to(a.stage))]=f.read_bytes()
    for folder in (a.stage/'protocol',a.stage/'preregistration_0001'):
        for f in sorted(folder.iterdir()):
            if f.is_file() and f.suffix in ('.json','.md'):files[str(f.relative_to(a.stage))]=f.read_bytes()
    for n in source_paths:files['upstream/'+n]=(a.upstream/n).read_bytes()
    build=a.stage/'runs'/('build_heads_0001' if a.scope=='heads' else 'build_all_0001')
    receipt=(build/'receipt.json').read_bytes();record=json.loads(receipt)
    artifact=(build/'event_credit.so').read_bytes()
    if record['scope']!=a.scope or not record['ok'] or sha(artifact)!=record['artifact_sha256']:
        raise ValueError('native scope/build/artifact mismatch')
    for field,directory in (('full_sources','forward/full_credit_v1'),('forward_sources','forward'),
                            ('partial_sources','forward/eligibility_v1')):
        for n,expected in record[field].items():
            if sha(files[directory+'/'+n])!=expected:raise ValueError('build source mismatch '+n)
    files['event_credit.so']=artifact;files['receipt.json']=receipt;files['parameters.json']=canonical(parameter)
    files['native_build_SOURCE_SNAPSHOT.json']=(build/'SOURCE_SNAPSHOT.json').read_bytes()
    manifest={n:{'bytes':len(v),'sha256':sha(v)} for n,v in sorted(files.items())}
    raw=canonical({n:base64.b64encode(v).decode() for n,v in sorted(files.items())})
    packed=gzip.compress(raw,mtime=0);bundle=a.output/'full_credit_bundle.json.gz'
    if len(packed)>4*1024*1024:raise ValueError('private-input individual size bound')
    bundle.write_bytes(packed);os.chmod(bundle,0o600)
    prefix='full_credit_'+a.scope+'_0001'
    code=BOOTSTRAP.replace('__REQUEST_ID__',repr(a.request_id)).replace('__SCOPE__',repr(a.scope))
    code=code.replace('__PACKED_SHA__',repr(sha(packed))).replace('__BUNDLE_SHA__',repr(sha(raw)))
    code=code.replace('__FILE_MANIFEST__',repr(manifest)).replace('__ARTIFACT_PREFIX__',repr(prefix))
    if len(code.encode())>262144:raise ValueError('official source byte ceiling')
    (a.output/'cloud_full_credit.py').write_text(code)
    input_manifest={'schema':'hepta-private-input-manifest-v1','is_private':True,
      'license_name':'LicenseRef-Hepta-Task-Owned-Research','owning_task':a.request_id,'total_bytes':len(packed),
      'files':[{'name':bundle.name,'path':str(bundle.resolve()),'bytes':len(packed),'sha256':sha(packed)}]}
    (a.output/'private-input-manifest.json').write_bytes(canonical(input_manifest))
    artifacts=[prefix+'_result.json']+[prefix+'_part_'+format(i,'02')+'.json' for i in range(12)]
    binding={'schema':'hepta.full-credit-preexecution-transport-binding.v1','request_id':a.request_id,
      'scope':a.scope,'status':'packaged_not_scientifically_executed','premeasurement_commit':'22314480f689a5a986ea2bcd7c6f73f85e4c487c',
      'bundle_sha256':sha(raw),'packed_sha256':sha(packed),'packed_bytes':len(packed),'files':manifest,
      'source_bytes':len(code.encode()),'source_sha256':sha(code.encode()),'artifact_names':artifacts,
      'q40_sha256':sha(qb),'f32_sha256':sha(fb),'parameter_count':len(params),
      'resource_profile_requested':'private-ml-cpu600-as16g-art96m-v1','science_samples_modified_by_transport':False,
      'archive_part_count':12,'archive_part_max_raw_bytes':2*1024*1024,
      'i64_transport':'little-endian original bytes; no JSON number conversion'}
    (a.output/'PREEXECUTION_BINDING.json').write_text(json.dumps(binding,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:binding[k] for k in ('scope','status','source_sha256','source_bytes',
                                          'packed_sha256','packed_bytes','q40_sha256','f32_sha256')}))
if __name__=='__main__':main()
