import datetime,hashlib,json,os,pathlib,subprocess,time
root=pathlib.Path('/home/qian-qi/hepta-operator-runtime-stage02-dcd208d0bfcd')
out=root/'pure_public_preflight_01'
out.mkdir(mode=0o700,exist_ok=False)
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def durable(name,value):
    data=(json.dumps(value,indent=2)+'\n').encode()
    fd=os.open(out/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:os.write(fd,data);os.fsync(fd)
    finally:os.close(fd)
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        while b:=f.read(1024*1024):h.update(b)
    return h.hexdigest()
begin=utc();error=None;code=1
try:
    public_path=root/'public-frozen-task-inputs.json'
    public_data=public_path.read_bytes()
    assert hashlib.sha256(public_data).hexdigest()=='10bdc262dccf61e1df3707565b2a726adf815a993249d42ec3657ef4822b7735'
    public=json.loads(public_data)
    original_config=root/'attempt_02_native/binary-artifacts/success-config.json'
    config=json.loads(original_config.read_text())
    for field in ['input_origin','ordered_candidates','instruction','score_semantics','profile','tasks']:
        config[field]=public[field]
    config['run_id']='frozen-eight-input-validation-only'
    config['cell_id']='frozen-eight-input-validation-cell'
    config['run_root']=str(out/'no-runtime-created')
    config['custody_root']=str(out/'no-authority-created')
    config['agentd_socket']=str(out/'intentionally-absent.sock')
    for k in ['run_root','custody_root','agentd_socket']:assert not pathlib.Path(config[k]).exists(),k
    durable('public-input-validation-config.json',config)
    manifest=json.loads((root/'overlay_07/OVERLAY_MANIFEST.json').read_text())
    for e in manifest['files']:assert digest(root/'source'/e['path'])==e['sha256'],e['path']
    binary=pathlib.Path('/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1/debug/hepta-operator-self-imitation')
    bh=digest(binary)
    durable('INPUT_BOUNDARY.json',{'input_commit':'b44c2807a0f3686d378530981730b5ef720aef3a',
       'input_blob':'f4d3b4e288e28c96902efda4d3980ba0ec8cc317','input_sha256':hashlib.sha256(public_data).hexdigest(),
       'source_manifest_blob':'3b9a3ceda7b645592a1060db944d8306a10889b1','source_files_verified':len(manifest['files']),
       'operator_binary_path':str(binary),'operator_binary_sha256':bh,
       'runtime_fields':'synthetic fixture metadata from original attempt02; deliberately absent socket',
       'original_config_sha256':digest(original_config),'expected_provider_calls':0,
       'actual_endpoint_verified':False,'real_user_training':False,'pouw':False})
    t=time.monotonic()
    argv=[str(binary),'--validate-config',str(out/'public-input-validation-config.json')]
    with (out/'stdout.log').open('xb') as stdout,(out/'stderr.log').open('xb') as stderr:
        p=subprocess.run(['/usr/bin/time','-v','-o',str(out/'time.txt'),*argv],cwd=root,stdout=stdout,stderr=stderr,timeout=60)
        stdout.flush();os.fsync(stdout.fileno());stderr.flush();os.fsync(stderr.fileno())
    durable('COMMAND_RECEIPT.json',{'argv':argv,'returncode':p.returncode,'elapsed_seconds':time.monotonic()-t})
    assert p.returncode==0,f'pure validation exit {p.returncode}'
    value=json.loads((out/'stdout.log').read_text())
    assert value['planned_tasks']==8 and value['distinct_q24_inputs']==8,value
    assert value['authority_created'] is False and value['live_endpoint_verified'] is False,value
    assert value['provider_calls']==0,value
    for k in ['run_root','custody_root','agentd_socket']:assert not pathlib.Path(config[k]).exists(),k
    assert digest(binary)==bh,'binary bytes changed during pure validation'
    code=0
except BaseException as e:error=repr(e)
finally:
    durable('SUMMARY.json',{'started_utc':begin,'ended_utc':utc(),'exit_code':code,'error':error,
      'scope':'independent completion of previously authorized pure eight-input preflight only',
      'native_integration_failures_unchanged':True,'provider_calls':0,'authority_created':False,
      'real_user_training':False,'pouw':False})
    fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
print(json.dumps({'output':str(out),'exit_code':code,'error':error}),flush=True)
raise SystemExit(code)
