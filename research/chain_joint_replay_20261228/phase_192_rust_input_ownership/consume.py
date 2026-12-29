"""Independent Rust type check against sealed rlibs. No linking, execution, fetch or library rebuild."""
from pathlib import Path
import base64,fcntl,hashlib,json,os,re,shutil,subprocess as sp,sys,time,zlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from declare import qualify,read,pin,protect,clock
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def run(v,trial):
    c=qualify(v)
    need=c.need
    need(trial in ('01','02','03')and os.nice(0)>=12 and shutil.disk_usage(HERE).free>=52*2**30,'single low-priority trial')
    mutex=(c.D/'run.lock').open('rb')
    fcntl.flock(mutex,fcntl.LOCK_EX|fcntl.LOCK_NB)
    with (c.D/'out/lock').open('rb')as f:
        fcntl.flock(f,fcntl.LOCK_SH|fcntl.LOCK_NB);fcntl.lockf(f,fcntl.LOCK_SH|fcntl.LOCK_NB)
    pre=protect(c,v);before=clock()
    analysis=read(HERE/('extra-'+v)/'projection.json')
    full=read(HERE/('extra-'+v)/'result.json')
    need(full['rc']==0 and full['same_after'] and full['before']==pre,'prior seven-target analysis')
    need(analysis['query']==c.sh(HERE/('extra-'+v)/'result.json')and analysis['version']==v,'projected declarations')
    query=read(c.D/('query'+v+'-actions.json'))
    qpath=c.D/('query'+v)/'query.json'
    need(query['summary']['raw_sha256']==c.sh(qpath),'same declared actions')
    raw=read(qpath);selected={r['action_sha256']:r for r in query['selected']}
    need(len(selected)==7,'primary scope')
    root=c.D/'out/execroot/_main'
    out=HERE/('check-'+v+'-'+trial)
    directories=set();inputs={};tools=set();sysroots=set();chosen=set();links={}
    def add(name,path,saved,info):
        need(re.fullmatch('[a-z_0-9]+',name)and name not in inputs,'unique crate')
        need(path.resolve().is_relative_to(c.D/'out')and path.suffix=='.rlib'and pin(c,path)==info,'same local rlib')
        if saved is not None:
            need(not path.samefile(saved)and not saved.is_symlink()and pin(c,saved)==info,'protected archive')
        inputs[name]=dict(raw=str(path.relative_to(root)),archive=str(saved.relative_to(HERE.parent))if saved else None,**info)
        if saved is not None:links[name]=saved
    for action in raw['actions']:
        key=digest(action)
        if key not in selected:continue
        row=selected[key];name,=row['crate'];args=action['arguments']
        need(digest(args)==row['argv_sha256'] and '--target=x86_64-unknown-linux-gnu'in args and ('--edition=2021'if name.startswith('trnm_')else'--edition=2024')in args,'configured command')
        need(key not in chosen,'one action')
        chosen.add(key)
        location=root/'bazel-out/local_linux-fastbuild/bin'/row['output']
        group='saved-build'if name.startswith('codex_')else'public-build'
        backup=c.D/(group+v)/location.name
        add(name,location,backup,row['materialized'])
        for s in args:
            if s.startswith('-Ldependency='):directories.add(s.partition('=')[2])
            if s.endswith('/bin/rustc'):tools.add(s)
            if s.startswith('--sysroot='):sysroots.add(s.partition('=')[2])
        if name!='codex_hepta_agentd':continue
        for item in ['bellman_operator','ndu','types','learning_ledger','learning_artifacts']:
            lib='codex_hepta_'+item
            prefix='--extern='+lib+'='
            value,=[x[len(prefix):]for x in args if x.startswith(prefix)]
            path=root/value;need('..'not in Path(value).parts and value.startswith('bazel-out/local_linux-fastbuild/bin/codex-rs/'),'declared relative archive')
            if item.startswith('learning_'):add(lib,path,None,pin(c,path))
            else:
                kind=lib.removeprefix('codex_').replace('_','-')
                k='//codex-rs/'+kind+':'+kind
                rec=pre['products'][k]
                need(rec['path']==value==analysis['libraries'][k]['archive'],'research owner')
                add(lib,path,HERE.parent/'strict883'/('linked-'+v)/path.name,rec['materialized'])
    need(chosen==set(selected)and len(inputs)==12 and len(links)==10,'all product references')
    tool,=tools;sysroot,=sysroots
    need(tool==sysroot+'/bin/rustc'and sysroot.startswith('bazel-out/local_linux-fastbuild/bin/external/')and '..'not in Path(tool).parts,'compiler location')
    compiler=root/tool
    need(compiler.is_file()and os.access(compiler,os.X_OK),'compiler')
    search=sorted(directories)
    need(all(k.startswith('bazel-out/')and '..'not in Path(k).parts for k in search),'only target output searches')
    roots=[root/k for k in search]
    out.mkdir(mode=0o700)
    for lib,item in sorted(inputs.items()):
        if lib in links:continue
        path=root/item['raw'];backup=out/path.name
        c.write(backup,path.read_bytes())
        need(not backup.samefile(path) and pin(c,path)==pin(c,backup),'protected learned archive')
        links[lib]=backup
        item['archive']=str(backup.relative_to(HERE.parent))
    sources=['shared.rs']+(['portfolio.rs']if v=='883'else[])
    body=b'\n'.join((HERE/k).read_bytes()for k in sources)
    need(sorted(re.findall(r'(?m)^pub extern crate ([a-z_0-9]+)',body.decode()))==sorted(links),'import inventory')
    c.write(out/'consumer.rs',body)
    env=dict(HOME=str(out),TMPDIR=str(out),LANG='C.UTF-8',LC_ALL='C.UTF-8',PATH='/usr/local/bin:/usr/bin:/bin',
        CARGO_NET_OFFLINE='true',GIT_ALLOW_PROTOCOL='file',GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',
        RAYON_NUM_THREADS='1',OMP_NUM_THREADS='1',CARGO_BUILD_JOBS='1')
    def invoke(cmd):
        return sp.run(cmd,cwd=out,env=env,capture_output=True,timeout=90)
    ver=invoke([compiler,'-vV'])
    need(ver.returncode==0 and not ver.stderr and b'release: 1.96.0'in ver.stdout,'pinned compiler')
    base=['--crate-type=lib','--crate-name=joint_api_check','--edition=2024','--target=x86_64-unknown-linux-gnu',
          '--emit=metadata=api.rmeta,dep-info=api.d','-Dwarnings','--error-format=json','consumer.rs']
    cmd=[compiler,'--sysroot='+str(root/sysroot),*base]+['--extern='+k+'='+str(links[k])for k in sorted(links)]+['-Ldependency='+str(p)for p in roots]
    begin=clock();t=time.monotonic_ns();proc=invoke(cmd);elapsed=time.monotonic_ns()-t;finish=clock()
    c.write(out/'stdout',proc.stdout);c.write(out/'stderr',proc.stderr)
    diagnostics=[]
    for line in proc.stderr.splitlines():
        try:row=json.loads(line)
        except Exception:diagnostics.append(dict(kind='plain',bytes=len(line)));continue
        message=row.get('message','').replace(str(c.R),'$R4')
        diagnostics.append(dict(level=row.get('level'),code=(row.get('code')or{}).get('code'),
            text=message[:280]if not re.search('/(home|Users)/',message)else None))
    products={p.name:pin(c,p)for p in [out/'api.rmeta',out/'api.d']if p.is_file()}
    saved={p.name for p in out.iterdir()}
    allowed={'consumer.rs','api.rmeta','api.d','stderr','stdout'}|{p.name for p in links.values()if p.parent==out}
    changed=sorted(saved-allowed)
    stable=pre==protect(c,v)and all(pin(c,links[k])==pin(c,root/inputs[k]['raw'])=={u:inputs[k][u]for u in ('bytes','sha256')}for k in links)
    result=dict(version=v,trial=trial,script=c.sh(Path(__file__)),version_line=ver.stdout.decode(),compiler=tool,
        tool=pin(c,compiler),sysroot=sysroot,primary=pre['primary'],supplement=analysis['query'],terminal=pre['terminal'],
        sources={k:c.sh(HERE/k)for k in sources},body=c.shex(body),args=base,archives=inputs,
        directories=len(search),materialized_directories=sum(p.is_dir()for p in roots),search_digest=digest(search),
        argv_digest=digest([str(q).replace(str(c.R),'$R4')for q in cmd]),nice=os.nice(0),
        began=before,compiler_start=begin,compiler_end=finish,checked=clock(),elapsed_ns=elapsed,code=proc.returncode,
        stdout=pin(c,out/'stdout'),stderr=pin(c,out/'stderr'),diagnostics=diagnostics,products=products,
        extra_output_count=len(changed),same_after=stable,linking=False,runtime_execution=False,production_activation=False)
    raw=(json.dumps(result,sort_keys=True,indent=1)+'\n').encode()
    c.write(out/'result.json',raw)
    print('CONSUMER',c.shex(raw),base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)
    need(proc.returncode==0 and not proc.stdout and not proc.stderr and not changed and stable,'clean type check')
    need(set(products)=={'api.rmeta','api.d'}and all(s['bytes']for s in products.values()),'metadata and source receipt')
if __name__=='__main__':run(*sys.argv[1:])
