from pathlib import Path
import datetime,hashlib,json,os,resource,stat,zipfile
resource.setrlimit(resource.RLIMIT_CPU,(120,120))
resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE,(128*1024**2,128*1024**2))
os.nice(10)
sha=lambda b:hashlib.sha256(b).hexdigest()
root=Path('/tmp/wsp601614-q147-evidence-collection-v1');root.mkdir(mode=0o700,exist_ok=False)
out=root/'ALL_EVIDENCE.private.zip';rows=[]
def read(path,expected=None,size=None):
    a=path.lstat();assert stat.S_ISREG(a.st_mode) and a.st_nlink==1
    raw=path.read_bytes();b=path.lstat();fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
    assert tuple(getattr(a,k) for k in fields)==tuple(getattr(b,k) for k in fields)
    assert expected is None or sha(raw)==expected
    assert size is None or len(raw)==size
    return raw
def put(z,name,raw):
    assert not Path(name).is_absolute() and '..' not in Path(name).parts
    assert name not in {r['path'] for r in rows}
    info=zipfile.ZipInfo(name,(2026,12,18,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100600<<16
    z.writestr(info,raw);rows.append({'path':name,'bytes':len(raw),'sha256':sha(raw)})
with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for label,ph,bh in [('v1','f7186406553b710be2e03370a6123d9acb4978e7053afb1c49b4dba47f452936','d2bcb8023d706a370a23478775c94729040e8161b7196afc12b067a5145a9fce'),('v2','49fbc23bcd0a03541f76be83db102036f228899c9310b90cef8d0c4a844b4d8d','3fd7f683941728b6437cb6aa5425a3adc8d3587dd8cb32f12377a2f184684f32')]:
        src=Path('/tmp/wsp601614-bp4-conditional-q147-20261218-'+label)
        raw=read(src/'PROTOCOL_FROZEN.json',ph);p=json.loads(raw);put(z,label+'/PROTOCOL_FROZEN.json',raw)
        receipt=json.loads(read(src/'EXECUTION_RECEIPT.json'))
        assert receipt['state']=='exited' and receipt['exit_code']==(1 if label=='v1' else 0)
        assert receipt['protocol_sha256']==ph and receipt['bundle_sha256']==bh
        for name,h in p['source_pins'].items():put(z,label+'/'+name,read(src/name,h))
        put(z,label+'/BUNDLE.zip',read(Path('/tmp/wsp601614-bp4-q147-bundle-'+label+'.zip'),bh))
        for name in ['METHOD.md','EXECUTION_RECEIPT.json','EXECUTION.log','LAUNCH_CLAIM.json']:put(z,label+'/'+name,read(src/name))
        raw=read(src/'OUTPUT_MANIFEST.json');put(z,label+'/OUTPUT_MANIFEST.json',raw);manifest=json.loads(raw)
        assert len({r['path'] for r in manifest['files']})==len(manifest['files'])
        for row in manifest['files']:
            rel=Path(row['path']);assert not rel.is_absolute() and '..' not in rel.parts and rel.parts[0]=='output'
            put(z,label+'/'+row['path'],read(src/rel,row['sha256'],row['bytes']))
    master=Path('/tmp/wsp2a7-matched161-complete-snapshot-v1/SCIENTIFIC_OUTPUT_MANIFEST.json')
    raw=read(master,'08dfa55d7572556e87145fb3a93a826c857a2729eb6174f171f9b43a6f88c585')
    put(z,'inputs/SCIENTIFIC_OUTPUT_MANIFEST.json',raw);pins={r['path']:r for r in json.loads(raw)['files']}
    dataset=Path('/tmp/wsp2a7-matched161-recovery-v2')
    names=['output/candidate_04/TRAIN_INPUT_MANIFEST.json','output/candidate_04/train_inputs/R_HEAD.npz','output/candidate_04/train_inputs/REPRESENTATIONS.npz','output/candidate_04/train_inputs/GROUPS.json','output/candidate_04/STATE_CONSTRAINTS.private.json.gz','output/candidate_04/CANDIDATE_FROZEN.safetensors','inputs/models/robust_f32.safetensors','NUMERIC_PROFILE_FROZEN.json','SANITIZED_WORLD_INDEX.json','inputs/parent_template.private.json.gz','inputs/original_sources/ORIGINAL_SOURCE_PINS.json','inputs/original_sources/legacy_task.py','inputs/original_sources/joint_task.py','inputs/original_sources/joint_deploy.py']
    for name in names:
        pin=pins[name];put(z,'inputs/'+name,read(dataset/name,pin['sha256'],pin['bytes']))
    meta={'schema':'hepta.Q147.collection_contents.v1','files':rows,'new_solver_calls':0,'new_Actor_calls':0,'scope':'all outputs of both attempts, source closures, narrow original inputs; full original161 world corpus remains master-manifest bound'}
    z.writestr('COLLECTION_CONTENTS.json',json.dumps(meta,sort_keys=True,indent=2)+'\n')
raw=read(out)
receipt={'schema':'hepta.Q147.evidence_collection_receipt.v1','path':str(out),'bytes':len(raw),'sha256':sha(raw),'file_count_without_collection_manifest':len(rows),'uncompressed_bytes_without_collection_manifest':sum(r['bytes'] for r in rows),'original_v1_exit_code':1,'original_v2_exit_code':0,'new_solver_calls':0,'new_Actor_calls':0,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
with (root/'COLLECTION_RECEIPT.json').open('x') as f:json.dump(receipt,f,sort_keys=True,indent=2)
print(json.dumps(receipt,sort_keys=True),flush=True)
