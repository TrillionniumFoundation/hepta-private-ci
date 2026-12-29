"""One supplemental aquery, following successful strict build and primary aquery. Never execute actions."""
from pathlib import Path
import fcntl,time,re,sys,os,json,base64,zlib,shutil,subprocess as sp
HERE=Path(__file__).resolve().parent
def clock():return time.strftime('%FT%TZ',time.gmtime())
def qualify(version):
    if version not in ('562','883')or HERE.name!='research-pass':raise ValueError('scope')
    work=HERE.parent/('strict'+version)
    sys.path.insert(0,str(work))
    import common as c
    c.need(c.D==work and c.PRIVATE.startswith(version),'revision')
    return c
def selection(c):
    return ['//codex-rs/'+pkg+':'+pkg for pkg in [*c.PKGS,'hepta-bellman-operator','hepta-ndu','hepta-types']]
def read(path):return json.loads(path.read_bytes())
def pin(c,path):return dict(sha256=c.sh(path),bytes=path.stat().st_size)
def protect(c,version):
    root=c.D/'out/execroot/_main'
    label='build'+version
    old=c.D/'cuts'/(label+'-terminal.json');x=read(old)
    c.need(x['source']==c.tree_copy()==c.EXPECTED and x['terminal']['rc']==0 and x['terminal']['locks']==c.LOCKS,'successful strict build')
    meta=read(c.D/'post1.json')
    c.need(meta['passed']and meta['version']==version and meta['terminal']==c.sh(old),'primary analysis completed')
    q=c.D/('query'+version)
    first=read(q/'result.json')
    c.need(first['exit']==0 and first['tree']==c.EXPECTED and first['bundle']==c.sh(old),'first query result')
    c.need(first['raw_sha256']==c.sh(q/'query.json')and first['log_sha256']==c.sh(q/'query.log'),'stable primary query')
    c.need(all(pin(c,c.D/('saved-'+label)/name)==x['retained'][name]for name in x['retained']),'retained originals')
    for k,r in x['external'].items():
        path=root/'bazel-out/local_linux-fastbuild/bin'/r['output']
        snapshot=c.D/('public-'+label)/path.name
        c.need(pin(c,path)==pin(c,snapshot)==dict(sha256=r['sha256'],bytes=r['bytes']),'protected public binary')
    model=HERE.parent/'strict883'/('model-'+version+'.json')
    record=read(model);link=record['observed']['//codex-rs/hepta-agentd:hepta-agentd']['imports']
    c.need(record['tree']==c.EXPECTED and record['raw']==first['raw_sha256']and len(link)==3,'linked declarations')
    data={}
    for k,v in x['events']['completed'].items():
        path='bazel-out/local_linux-fastbuild/bin/'+v['output']
        data[k]=dict(path=path,materialized=dict(sha256=v['digest'],bytes=v['bytes']))
    for key,row in link.items():
        name=key.removeprefix('codex_').replace('_','-')
        path=row['path'];backup=HERE.parent/'strict883'/('linked-'+version)/Path(path).name
        c.need(pin(c,backup)==row['materialized'],'linked backup')
        data['//codex-rs/'+name+':'+name]=dict(path=path,materialized=row['materialized'])
    c.need(set(data)==set(selection(c)) and len(data)==7,'publications selected')
    for k,v in data.items():
        artifact=root/v['path']
        c.need(artifact.resolve().is_relative_to(c.D/'out')and pin(c,artifact)==v['materialized'],'stable linkage')
    return dict(tree=c.EXPECTED,terminal=c.sh(old),primary=c.sh(q/'result.json'),post=c.sh(c.D/'post1.json'),
        model=c.sh(model),original_files=len(x['retained']),products=data)
def run(version):
    c=qualify(version)
    mutex=(c.D/'run.lock').open('rb')
    fcntl.flock(mutex,fcntl.LOCK_EX|fcntl.LOCK_NB)
    with (c.D/'out/lock').open('rb')as f:
        fcntl.flock(f,fcntl.LOCK_SH|fcntl.LOCK_NB);fcntl.lockf(f,fcntl.LOCK_SH|fcntl.LOCK_NB)
    c.need(shutil.disk_usage(HERE).free>=54*2**30,'room')
    c.need(os.nice(0)>=12,'priority')
    out=HERE/('extra-'+version)
    c.need(not out.exists(),'single invocation')
    prior=protect(c,version)
    first=read(c.D/('query'+version)/'result.json')
    original=first['argv']
    split=original.index('aquery');c.need(original[split+1]==first['query'],'first analysis')
    c.need('--nofetch'in original and '--lockfile_mode=error'in original and '--jobs=2'in original,'same strict controls')
    expr='mnemonic("Rustc", set('+' '.join(selection(c))+'))'
    new=original[:split+1]+[expr]+original[split+2:]
    cmd=[token.replace('$R4',str(c.R))for token in new]
    c.need(cmd[0]==str(c.BZ)and all('/home/'not in token for token in new),'tool and path scope')
    home=c.D/'home';tmp=home/'tmp'
    env=dict(HOME=str(home),TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp),USER=os.environ.get('USER',''),
        PATH='/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin',LANG='C.UTF-8',LC_ALL='C.UTF-8',
        GIT_ALLOW_PROTOCOL='file',GIT_CONFIG_GLOBAL=str(c.GC),GIT_CONFIG_NOSYSTEM='1',GIT_NO_LAZY_FETCH='1',
        GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0',CARGO_NET_OFFLINE='true',ASPECT_TOOLS_TELEMETRY='-all',
        JOBS='2',CARGO_BUILD_JOBS='2',OMP_NUM_THREADS='2',NO_PROXY='127.0.0.1,localhost')
    out.mkdir(mode=0o700)
    began=clock();tick=time.monotonic_ns()
    with (out/'query.json').open('xb')as f,(out/'query.log').open('xb')as log:
        rc=sp.run(cmd,cwd=c.S,env=env,stdout=f,stderr=log,timeout=300).returncode
    ended=clock();elapsed=time.monotonic_ns()-tick
    record=dict(version=version,script=c.sh(Path(__file__)),argv=new,rc=rc,query=pin(c,out/'query.json'),log=pin(c,out/'query.log'),
        before=prior,same_after=prior==protect(c,version),start=began,end=ended,elapsed_ns=elapsed,nice=os.nice(0))
    raw=(json.dumps(record,sort_keys=True,indent=1)+'\n').encode()
    c.write(out/'result.json',raw)
    print('SUPPLEMENT',c.shex(raw),base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)
    c.need(rc==0 and record['same_after'],'read-only supplemental result')
if __name__=='__main__':run(sys.argv[1])
