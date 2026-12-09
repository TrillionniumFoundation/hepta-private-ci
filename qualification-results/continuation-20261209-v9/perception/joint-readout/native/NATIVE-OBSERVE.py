"""Exercise the learned native bundle through fresh Rust processes, a single durable owner, and two rejection controls."""
import hashlib,json,os,resource,subprocess,sys,time,zipfile,traceback
from pathlib import Path
p=Path.cwd();study=p/'native-runs';src=p/'NATIVE-BLIND-INPUTS.zip';build=Path('/home/qian-qi/hepta-source-perception-stem-6d95-20261209-v1');exe=build/'target/debug/examples/memory_cell_stem'
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(obj):return (json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n').encode()
def put(path,data):
    with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
def rec(name,data):put(study/name,enc(data))
def owner_digest():
    return {str(f.relative_to(study)):sha(f.read_bytes()) for d in ('data','custody') for f in (study/d).iterdir() if f.is_file()}
def main():
    study.mkdir(mode=0o700);m=study/'model';q=study/'queries'
    assert sha(src.read_bytes())==sys.argv[1]
    with zipfile.ZipFile(src) as z:
        for name in z.namelist():
            f=Path(name);assert not f.is_absolute() and '..' not in f.parts and (f==Path('INDEX.json') or f.parts[0] in ('model','queries'))
            (study/f).parent.mkdir(mode=0o700,exist_ok=True);put(study/f,z.read(name))
    index=json.loads((study/'INDEX.json').read_bytes());names=sorted(index);assert len(names)==23
    assert all(sha((q/n).read_bytes())==index[n] for n in names)
    for d in ('data','custody','receipts'):(study/d).mkdir(mode=0o700)
    binary=sha(exe.read_bytes());assert json.loads((build/'BUILD.json').read_bytes())['binary']==binary
    rec('PRERUN.json',dict(binary_sha256=binary,head='6f880686e9f3f4cd9ec6ecb9fdc4cc6f6206f82b',inputs=sha(src.read_bytes()),oracle_available_to_process=False,n=23))
    rows=[];seenpids=set()
    def go(mode,op,file,ok=True):
        i=len(rows);t=time.monotonic_ns();u=resource.getrusage(resource.RUSAGE_CHILDREN)
        cmd=['/usr/bin/bwrap','--unshare-user','--unshare-pid','--unshare-net','--unshare-ipc','--die-with-parent','--clearenv','--setenv','LANG','C',
             '--ro-bind','/usr','/usr','--ro-bind','/lib','/lib','--ro-bind','/lib64','/lib64','--dev','/dev','--proc','/proc',
             '--ro-bind',str(exe),'/stem','--ro-bind',str(m),'/selected','--ro-bind',str(file),'/packet',
             '--bind',str(study/'data'),'/data','--bind',str(study/'custody'),'/custody','--chdir','/']
        info=study/'receipts'/f'{i:03d}.pid-info'
        with info.open('xb') as f:
            cmd+=['--info-fd',str(f.fileno()),'--','/stem','/selected','/data','/custody',mode,op,'/packet']
            run=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,stdin=subprocess.DEVNULL,pass_fds=(f.fileno(),))
            out,err=run.communicate()
        hostinfo=json.loads(info.read_bytes());assert hostinfo.get('child-pid',0)>0
        v=resource.getrusage(resource.RUSAGE_CHILDREN)
        row={'i':i,'mode':mode,'op':op,'file':file.name,'pid':run.pid,'rc':run.returncode,'wall_ns':time.monotonic_ns()-t,'user_s':v.ru_utime-u.ru_utime,'sys_s':v.ru_stime-u.ru_stime,'stdout_sha':sha(out),'stderr_sha':sha(err)}
        rows.append(row);pr=study/'receipts'/f'{i:03d}'
        put(pr.with_suffix('.stdout'),out);put(pr.with_suffix('.stderr'),err);put(pr.with_suffix('.json'),enc(row))
        assert run.pid not in seenpids;seenpids.add(run.pid)
        if ok and run.returncode!=0:raise RuntimeError((mode,op,err.decode()[-1500:]))
        if not ok:
            if run.returncode==0 or b'observation outside enrolled corpus' not in err:raise ValueError(('unexpected negative',out,err))
            return None
        val=json.loads(out)
        if mode!='init':assert 0<val['pid']<=3 and val['effects']==0
        return val
    go('init','initial',q/names[0]);pre=owner_digest()
    inp=json.loads((q/names[0]).read_bytes())
    for k,(tag,mut) in enumerate([('unknown-identity',dict(source_sha256='0'*64)),('changed-terms',dict(identifiers=sorted(set(inp['identifiers'])|{'extraordinarilydistinctprobe'})))]):
        f=study/(tag+'.json');put(f,enc({**inp,**mut}));go('step',f'negative-{k}',f,False);assert owner_digest()==pre
    admitted=go('admit','source-000',q/names[0]);assert admitted['model_calls']==1 and not admitted['committed']
    results={};first=go('recover','source-000',q/names[0]);assert first['model_calls']==0 and first['readbacks']==1
    results[names[0]]=first
    for i,name in enumerate(names[1:],1):
        row=go('step',f'source-{i:03d}',q/name)
        assert row['model_calls']==1 and row['readbacks']==0 and row['input']==index[name] and row['after_sequence']==i+1
        results[name]=row
    history=go('replay','source-000',q/names[0]);assert history['before_sequence']==history['after_sequence']==23 and history['after_checkpoint']==first['after_checkpoint'] and history['owner_current_checkpoint']==results[names[-1]]['after_checkpoint'] and history['model_calls']==history['readbacks']==0
    out=dict(cases=results,all_calls=rows,history=history,admit=admitted,binary_sha256=binary,owner=owner_digest(),initial_rejections=2)
    rec('SEALED-OBSERVATIONS.json',out);print(json.dumps(dict(sha=sha((study/'SEALED-OBSERVATIONS.json').read_bytes()),n=len(results),processes=len(rows),effects=sum(r['effects'] for r in results.values()))),flush=True)
try:main()
except BaseException:
    if study.is_dir():rec('FAILED.json',dict(trace=traceback.format_exc()))
    raise
