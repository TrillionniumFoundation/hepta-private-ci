import json,sys,os,time,hashlib,stat,traceback
from pathlib import Path
started=time.monotonic()
data=json.load(sys.stdin)
root=Path(data['root'])
root.mkdir(parents=True,exist_ok=False)
def put(path,item):
    with path.open('x') as f:
        json.dump(item,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
def sha(raw):return hashlib.sha256(raw).hexdigest()
def git_sha(raw):return hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest()
put(root/'DEPLOYMENT_STARTED.json',{'schema':'pft.physical-path-floor.deployment-start.v1','source_commit':data['source_commit'],'started_unix':time.time(),'pid':os.getpid()})
put(root/'HARDWARE_ADMISSION.json',data['hardware_admission'])
put(root/'INITIAL_FILE_ADMISSION.json',data['initial_metadata_queries'])
report={'schema':'pft.physical-path-floor.deployment.v1','complete':False,'source_commit':data['source_commit'],
        'root':str(root),'source_relative':data['source_relative'],'files':[],'copies':[],
        'model_files':{},'raw_npz_members_opened':0,'model_imports':0,'model_forwards':0,
        'owner_dispatches':0,'source_mutations':0}
try:
    for row in data['text_files']:
        raw=row['text'].encode()
        if git_sha(raw)!=row['git_sha'] or ('sha256' in row and sha(raw)!=row['sha256']):
            raise ValueError('published source bytes differ: '+row['destination'])
        path=root/row['destination'];path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        report['files'].append({'path':row['destination'],'bytes':len(raw),'sha256':sha(raw),'git_sha':git_sha(raw)})
    for row in data['copies']:
        original=Path(row['source'])
        if original.is_symlink() or not stat.S_ISREG(original.stat().st_mode):
            raise ValueError('copy source is not an ordinary fixed file')
        raw=original.read_bytes()
        if sha(raw)!=row['sha256']:raise ValueError('bound source copy hash differs: '+row['source'])
        path=root/row['destination'];path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        if sha(path.read_bytes())!=row['sha256']:raise ValueError('staged copy readback differs')
        report['copies'].append({**row,'bytes':len(raw),'git_sha':git_sha(raw)})
    source=root/data['source_relative']
    freeze_raw=(source/'SOURCE_FREEZE.json').read_bytes()
    if sha(freeze_raw)!=data['source_freeze_sha256']:raise ValueError('authoritative freeze differs')
    freeze=json.loads(freeze_raw)
    checked=[]
    for section,base in [('files',source),('input_files',source),('model',Path(data['model_directory']))]:
        for name,expected in freeze[section].items():
            path=base/name
            with path.open('rb') as f:
                digest=hashlib.file_digest(f,'sha256').hexdigest()
            if digest!=expected:raise ValueError('frozen file differs: '+section+'/'+name)
            checked.append({'section':section,'name':name,'bytes':path.stat().st_size,'sha256':digest})
            if section=='model':report['model_files'][name]=digest
    if not Path(data['python']).is_file():raise ValueError('registered existing venv Python is missing')
    report.update(complete=True,source_freeze_sha256=sha(freeze_raw),frozen_files_checked=checked,
                  actual_frozen_files_checked=len(checked),python=data['python'])
except BaseException as error:
    report['error']=repr(error);report['traceback']=traceback.format_exc()
finally:
    report['wall_seconds']=time.monotonic()-started
    put(root/'DEPLOYMENT_RESULT.json',report)
    print(json.dumps({'complete':report['complete'],'source_files':len(report['files']),
                      'cache_copies':len(report['copies']),'frozen_files_checked':report.get('actual_frozen_files_checked'),
                      'wall_seconds':report['wall_seconds'],'error':report.get('error')}),flush=True)
if not report['complete']:raise SystemExit(1)
