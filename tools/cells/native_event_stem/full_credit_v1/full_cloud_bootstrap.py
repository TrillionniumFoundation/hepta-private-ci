"""Official private-input transport; no scientific sample or threshold choices."""
BOOTSTRAP = r'''"""Execute the frozen HIA qualification in an allocated Linux CPU runtime."""
import base64,gzip,hashlib,json,os,platform,subprocess,sys,time,traceback
from pathlib import Path
REQUEST_ID=__REQUEST_ID__
SCOPE=__SCOPE__
PACKED_SHA=__PACKED_SHA__
BUNDLE_SHA=__BUNDLE_SHA__
FILE_MANIFEST=__FILE_MANIFEST__
ARTIFACT_PREFIX=__ARTIFACT_PREFIX__
PART_COUNT=12
PART_BYTES=2*1024*1024
def sha(x):return hashlib.sha256(x).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def main():
    if len(sys.argv)>1 and not (len(sys.argv)==2 and Path(sys.argv[1]).resolve()==Path(__file__).resolve()):
        raise ValueError('only the official single duplicate-self-path launcher argument is accepted')
    if platform.system()!='Linux' or platform.machine()!='x86_64':raise RuntimeError('Linux x86_64 required')
    packed=(Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])/'full_credit_bundle.json.gz').read_bytes()
    if sha(packed)!=PACKED_SHA:raise ValueError('private bundle digest')
    raw=gzip.decompress(packed)
    if sha(raw)!=BUNDLE_SHA:raise ValueError('expanded bundle digest')
    root=Path('work_'+REQUEST_ID).resolve();root.mkdir(exist_ok=False)
    decoded=json.loads(raw)
    if sorted(decoded)!=sorted(FILE_MANIFEST):raise ValueError('private bundle inventory')
    for name,value in decoded.items():
        relative=Path(name)
        if relative.is_absolute() or '..' in relative.parts:raise ValueError('unsafe relative path')
        data=base64.b64decode(value,validate=True);expected=FILE_MANIFEST[name]
        if len(data)!=expected['bytes'] or sha(data)!=expected['sha256']:raise ValueError('private file identity '+name)
        path=root/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    evidence={'schema':'hepta.full-credit-resource-observation.v1','request_id':REQUEST_ID,
              'provider_requested':'colab','resource_profile_requested':'private-ml-cpu600-as16g-art96m-v1',
              'allocation_status':'payload_running; externally checked against official allocation receipts',
              'private_input_delivery':'HEPTA_PRIVATE_INPUT_ROOT; exact declared bundle verified',
              'payload_platform':platform.platform(),'credential_material_included':False}
    (root/'resource_evidence.json').write_bytes(canonical(evidence))
    env=dict(os.environ);env['OPENBLAS_NUM_THREADS']='1';env['OMP_NUM_THREADS']='1';env['MKL_NUM_THREADS']='1'
    command=[sys.executable,str(root/'forward/full_credit_v1/qualify_full.py'),
       '--artifact',str(root/'event_credit.so'),'--receipt',str(root/'receipt.json'),
       '--output',str(root/'qualification'),'--root',str(root),
       '--parameters',str(root/'parameters.json'),'--resource-evidence',str(root/'resource_evidence.json'),
       '--scope',SCOPE]
    start=time.perf_counter_ns()
    completed=subprocess.run(command,env=env,capture_output=True,check=False)
    (root/'qualification.stdout').write_bytes(completed.stdout)
    (root/'qualification.stderr').write_bytes(completed.stderr)
    print(completed.stdout.decode(errors='replace'),flush=True)
    if completed.stderr:print(completed.stderr.decode(errors='replace'),file=sys.stderr,flush=True)
    files={str(f.relative_to(root)):f.read_bytes() for f in sorted(root.rglob('*'))
           if f.is_file() and '__pycache__' not in f.parts}
    inventory={name:{'bytes':len(data),'sha256':sha(data)} for name,data in files.items()}
    archive=gzip.compress(canonical({name:base64.b64encode(data).decode() for name,data in files.items()}),mtime=0)
    if len(archive)>PART_COUNT*PART_BYTES:raise ValueError('complete evidence exceeds declared artifact capacity; no truncation')
    parts=[]
    for i in range(PART_COUNT):
        data=archive[i*PART_BYTES:(i+1)*PART_BYTES];name=ARTIFACT_PREFIX+'_part_'+format(i,'02')+'.json'
        value={'schema':'hepta.full-credit-evidence-part.v1','request_id':REQUEST_ID,'index':i,
               'bytes':len(data),'sha256':sha(data),'data_base64':base64.b64encode(data).decode()}
        encoded=canonical(value)
        with open(name,'xb') as f:f.write(encoded)
        parts.append({'name':name,'index':i,'artifact_bytes':len(encoded),'artifact_sha256':sha(encoded),
                      'archive_bytes':len(data),'archive_sha256':sha(data)})
    summary_path=root/'qualification/summary.json'
    summary=json.loads(summary_path.read_text()) if summary_path.exists() else None
    result={'schema':'hepta.full-credit-cloud-result.v1','request_id':REQUEST_ID,'scope':SCOPE,
       'returncode':completed.returncode,'qualification_summary':summary,'wall_ns':time.perf_counter_ns()-start,
       'complete_archive_bytes':len(archive),'complete_archive_sha256':sha(archive),'parts':parts,
       'files':inventory,'source_bundle_sha256':BUNDLE_SHA,'packed_input_sha256':PACKED_SHA}
    encoded=canonical(result)
    with open(ARTIFACT_PREFIX+'_result.json','xb') as f:f.write(encoded)
    print(json.dumps({'request_id':REQUEST_ID,'returncode':completed.returncode,
          'qualification_summary':summary,'archive_bytes':len(archive),'result_sha256':sha(encoded)}),flush=True)
    return completed.returncode
if __name__=='__main__':raise SystemExit(main())
'''
