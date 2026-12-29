"""Read-only verification on the ROG materialization. No Git writes or binary execution."""
from pathlib import Path
import subprocess,sys,os,json,hashlib,re,zlib,base64,time,collections,stat
def require(value,msg):
    if not value:raise ValueError(msg)
def digest(b):return hashlib.sha256(b).hexdigest()
def obj(kind,payload):
    return hashlib.sha1(kind.encode()+b' '+str(len(payload)).encode()+b'\0'+payload).hexdigest()
def utc():return time.strftime('%FT%TZ',time.gmtime())
def emit(tag,item):
    b=json.dumps(item,sort_keys=True,separators=(',',':')).encode()
    print(tag,digest(b),base64.b64encode(zlib.compress(b,9)).decode(),flush=True)
def check(folder):
    top=folder/'joint'
    os.nice(12)
    start=utc()
    wanted=set([".","codex-rs","codex-rs/core","codex-rs/core/tests","codex-rs/core/tests/common","codex-rs/hepta-agentd","codex-rs/hepta-agentd/src","codex-rs/hepta-agentd/tests","codex-rs/hepta-agentd/tests/support","codex-rs/hepta-automation","codex-rs/hepta-automation/tests","codex-rs/hepta-automation/tests/authorized_effect","codex-rs/hepta-bellman-operator","codex-rs/hepta-bellman-operator/src","codex-rs/hepta-fleet","codex-rs/hepta-fleet/src","codex-rs/hepta-infer-worker-host","codex-rs/hepta-infer-worker-host/src","codex-rs/hepta-learning-artifacts","codex-rs/hepta-learning-artifacts/src","codex-rs/hepta-learning-ledger","codex-rs/hepta-learning-ledger/src","codex-rs/hepta-ndu","codex-rs/hepta-ndu/src","codex-rs/hepta-ndu/src/bin","codex-rs/hepta-neuron","codex-rs/hepta-neuron/src","codex-rs/hepta-neuron/src/bin","codex-rs/hepta-neuron/src/bin/hepta-cell-population","docs","docs/learning","experiments","experiments/multimodal_output_portfolio","experiments/multimodal_output_portfolio/initial_state_hcsn_20261228","experiments/multimodal_output_portfolio/robust_joint_20261228","patches","research","research/hcsn_rollover_review_20261228","research/hcsn_rollover_review_20261228/har","research/hcsn_rollover_review_20261228/inventory","research/hcsn_rollover_review_20261228/runtime","research/ndu_portfolio_audit_20261228","scripts","tools","tools/hcsn","tools/hcsn/rollover_oracle_20261228","tools/hcsn/sequential_preserved_edit_20261227"])
    env=dict(os.environ,GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='file')
    def git(*args):return subprocess.check_output(['git','--no-optional-locks',*args],cwd=top,env=env,timeout=90)
    raw=git('ls-files','--stage','-z')
    require(raw.endswith(b'\0'),'index')
    rows={};dirs=collections.defaultdict(dict);payload=[];total=0
    for rec in raw[:-1].split(b'\0'):
        head,rel=rec.split(b'\t',1);mode,oid,stage=head.decode().split();name=rel.decode()
        require(stage=='0'and name not in rows and mode in ['100644','100755','120000'],'index records')
        path=top/name
        kind=path.lstat().st_mode
        require(stat.S_ISLNK(kind)or stat.S_ISREG(kind),'type')
        actual='120000'if stat.S_ISLNK(kind)else('100755'if kind&0o111 else'100644')
        b=os.fsencode(os.readlink(path))if actual=='120000'else path.read_bytes()
        require(actual==mode and obj('blob',b)==oid,'mode and file digest')
        rows[name]=(mode,oid);total+=len(b)
        payload.append([name,mode,len(b),digest(b)])
        dirs[str(Path(name).parent)][Path(name).name]=[mode,oid]
    require(len(rows)==22708,'index length')
    def tree(d):
        encoded=b''.join(m.encode()+b' '+k.encode()+b'\0'+bytes.fromhex(h)for k,(m,h)in sorted(d.items(),key=lambda t:t[0].encode()+(b'/'if t[1][0]=='40000'else b'')))
        return obj('tree',encoded)
    ancestors={str(d)for k in dirs for d in [Path(k),*Path(k).parents]}
    for name in sorted(ancestors,key=lambda s:-len(Path(s).parts)):
        if name!='.':dirs[str(Path(name).parent)][Path(name).name]=['40000',tree(dirs[name])]
    root=tree(dirs['.'])
    require(root=='15075b208bc4e39fe034aced83775f62954987c5','materialized tree')
    frontier={k:dirs[k]for k in wanted}
    locks={k:digest((top/k).read_bytes())for k in ['MODULE.bazel.lock','codex-rs/Cargo.lock']}
    log=(folder/'tasks.jsonl').read_bytes().splitlines(keepends=True)[:4]
    tasks=[json.loads(b)for b in log]
    require([t['task']for t in tasks]==['agent-portfolio','agent-retain','bellman','ndu'],'tasks')
    input_data=(folder/'cases158.json').read_bytes()
    require(digest(input_data)=='0006ff22a105bbd9dc8a4a937d3440c753a6ea1553e51d45eacf95784d84cd20','prior extract')
    cases=json.loads(input_data);names={};summary=[];sources={}
    for item,task in zip(cases,tasks,strict=True):
        require(item['record']==task and task['rc']==0,'actual passed')
        data=(folder/task['file']).read_bytes()
        require(digest(data)==task['sha256']and len(data)==task['bytes'],'full native output')
        suffix=item['log'].encode()
        require(data.endswith(suffix)and digest(suffix)==item['log_sha256'],'published part')
        pre=data[:-len(suffix)]
        declarations=re.findall(rb'(?m)^\s*Running unittests (.+?) \((.+?)\)$',pre)
        binaries=[Path(v.decode()).name for _,v in declarations]
        require(all(re.fullmatch(r'[A-Za-z0-9_-]+',s)for s in binaries),'simple filenames')
        summary.append(dict(task=task['task'],prefix_bytes=len(pre),prefix_sha256=digest(pre),suffix_bytes=len(suffix),
                full_sha256=digest(data),native_binaries=binaries,home_mentions=data.count(b'/home/')))
        pkg=task['argv'][9].removeprefix('codex-')
        pattern='codex-rs/'+pkg+'/src/'
        members={name:(top/name).read_text()for name in rows if name.startswith(pattern)and name.endswith('.rs')}
        for k in item['cases']:
            tail=k.rsplit('::',1)[1]
            z=re.compile(r'(?m)^[ \t]*(?:async\s+)?fn\s+'+re.escape(tail)+r'\s*\(')
            loc=[(name,text.count('\n',0,m.start())+1)for name,text in members.items()for m in z.finditer(text)]
            require(len(loc)==1 and k not in names,'one source '+tail)
            name,ln=loc[0];names[k]=[name,ln]
            sources[name]=[rows[name][1],digest(members[name].encode()),len(members[name].encode())]
    require(len(names)==39,'case total')
    require(git('ls-files','--stage','-z')==raw,'stable index')
    require((folder/'tasks.jsonl').read_bytes().startswith(b''.join(log)),'unchanged task prefix')
    record=dict(start=start,end=utc(),tree=root,files=len(rows),total_bytes=total,locks=locks,
       modes=dict(collections.Counter(m for m,_ in rows.values())),index_sha256=digest(raw),manifest_sha256=digest(json.dumps(payload,separators=(',',':')).encode()),
       git_head=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines(),tasks_prefix=b''.join(log).decode(),cases_sha256=digest(input_data),cases=names,
       receipts=summary,sources=sources,frontier_sha256=digest(json.dumps(frontier,sort_keys=True,separators=(',',':')).encode()))
    emit('BOUND',record);emit('NODES',frontier)
if __name__=='__main__':check(Path(sys.argv[1]))
