"""Create only the declared same-path parents; compare any existing originals."""
import hashlib,json,os,re,resource,stat,sys
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(10,15))
resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
plan=json.load(sys.stdin)
root=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1')
assert plan['schema']=='ndu.cpu28.rog-samepath-environment-transfer.v1'
assert plan['destination_host']=='rog' and len(plan['files'])==10
assert plan['directory_scope']==['/home/qian-qi/HeptaRuntimeTasks',str(root),str(root/'environment_actual_v1')]
job=os.environ.get('HEPTA_RUNTIME_JOB_ID');assert isinstance(job,str) and re.fullmatch('[0-9a-f]+-[0-9a-f]+-[0-9a-f]+',job)
home=Path('/home/qian-qi');assert home.is_dir() and not home.is_symlink() and home.stat().st_uid==os.geteuid()
created=[];existing=[]
for name in plan['directory_scope']:
    p=Path(name)
    assert all(not q.is_symlink() for q in (p,*p.parents))
    if p.exists():assert p.is_dir() and p.stat().st_uid==os.geteuid()
    else:
        p.mkdir(mode=0o700,parents=False,exist_ok=False)
        fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        created.append(name)
for row in plan['files']:
    p=Path(row['destination']);assert p.parent in (root,root/'environment_actual_v1')
    assert p.name not in ('','.','..') and not p.is_symlink()
    if not p.exists():existing.append({'path':str(p),'state':'absent'});continue
    h=hashlib.sha256();n=0
    with p.open('rb') as f:
        a=os.fstat(f.fileno());assert stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==row['bytes']
        while True:
            raw=f.read(65536)
            if not raw:break
            n+=len(raw);h.update(raw)
        b=os.fstat(f.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert token(a)==token(b) and n==row['bytes'] and h.hexdigest()==row['sha256']
    existing.append({'path':str(p),'state':'same_original_exists','bytes':n,'sha256':h.hexdigest()})
print(json.dumps({'schema':'ndu.cpu28.rog-path-preparation.v1','passed':True,'normal_job':job,
    'created_directories':created,'files':existing,'model_or_target_or_candidate_calls':0},sort_keys=True,separators=(',',':')))
