"""Reconstruct six exact Rust subtree IDs and check both detached and current upgrades."""
from pathlib import Path
from hashlib import sha1,sha256
from tempfile import TemporaryDirectory
from types import ModuleType
import argparse
import json
import runtime
import current
import port
import recheck_h

HERE=Path(__file__).resolve().parent
OLD='943bbe1ad909bef56b2cd645e038f1c41473aeae'
NEW='9ab4449f864a1980701a543d692f1061be63c013'


def tree(files):
    groups={}
    rows={}
    for path,value in files.items():
        parent,sep,tail=path.partition('/')
        if sep:
            groups.setdefault(parent,{})[tail]=value
        else:
            rows[path]=value
    for group,entries in groups.items():
        assert group not in rows
        rows[group]=('040000',tree(entries))
    def order(name):
        return name.encode()+(b'/' if rows[name][0]=='040000' else b'')
    raw=bytearray()
    for k in sorted(rows,key=order):
        mode,oid=rows[k]
        assert mode in ('100644','100755','120000','040000')
        raw.extend((mode.lstrip('0')+' '+k+'\0').encode()+bytes.fromhex(oid))
    return sha1(b'tree %d\0'%len(raw)+raw).hexdigest()


def proof(roots,src,g,h):
    old={}
    for i in range(3):
        for line in (HERE/f'proof-{i}.tsv').read_text().splitlines():
            mode,oid,path=line.split('\t')
            assert path not in old
            old[path]=(mode,oid)
    assert len(old)==486 and tree(old)==OLD
    doc=json.loads((HERE/'current.json').read_bytes())
    new=old.copy()
    for p,prev,after in doc['changed']:
        assert (list(old[p]) if p in old else None)==prev
        new[p]=tuple(after)
    assert tree(new)==doc['rust']==NEW
    assert all(k.startswith("hepta-neuron/src/") for k,_,_ in doc['changed'])
    for key,oid in doc['runtime_packages'].items():
        assert tree({k[len(key)+1:]:v for k,v in new.items() if k.startswith(key+'/')})==oid
    for k,value in src.items():
        p=k.removeprefix('codex-rs/')
        if p in old:
            assert old[p]==new[p] and old[p][1]==port.blob(value.encode())
    def with_code(base,outputs):
        proof=base.copy()
        for p,s in outputs.items():
            path=p.removeprefix('codex-rs/')
            assert path.startswith(('hepta-agentd/src/','hepta-infer-worker-host/src/'))
            assert (path in base)==(p in src)
            proof[path]=('100644',port.blob(s.encode()))
        assert len(proof)==len(base)+6
        return tree(proof)
    for label,out in [('g',g),('h',h)]:
        sig=json.loads((HERE.parent/label/(label.upper()+'.json')).read_bytes())
        assert with_code(old,out)==sig['candidate_tree']
        assert with_code(new,out)==doc['with_'+label]
    for path,(mode,oid) in doc['extra'].items():
        assert mode=='100644' and port.blob((roots['latest']/path).read_bytes())==oid


def apply_and_reverse(script,old,new,patch,real_previous,real_destination):
    run=ModuleType('checked_update')
    exec(compile(script,'trial','exec'),run.__dict__)
    assert run.CANDIDATE==real_destination
    if real_previous is not None:assert run.OLDTRIAL==real_previous
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        def git(*args,stdin=b''):
            return run.git(root,*args,stdin=stdin)
        def put(data):
            for path,text in data.items():
                f=root/path
                f.parent.mkdir(exist_ok=True,parents=True)
                f.write_bytes(text.encode())
            git('add','-f','--','codex-rs')
            return git('write-tree','--prefix=codex-rs/').decode().strip()
        def state():
            return {p.relative_to(root).as_posix():p.read_bytes().decode()
                    for p in (root/'codex-rs').rglob('*') if p.is_file()}
        git('init','-q')
        # These constants refer only to the reduced checkout. Full Rust roots
        # are independently recomputed from the compact Git witnesses above.
        run.CANDIDATE=put(new)
        git('rm','-rfq','--','codex-rs')
        run.PUBLIC=run.OLD=run.OLDTRIAL=put(old)
        git('update-ref','refs/isolated/public-tree',run.PUBLIC)
        git('update-ref','refs/isolated/old-main',run.OLD)
        if real_previous is None:
            git('apply','--check','--index','-',stdin=patch)
            git('apply','--index','-',stdin=patch)
        else:
            assert run.switch(root)['previous']==run.OLDTRIAL
            assert run.switch(root)['previous']==run.CANDIDATE
        assert state()==new
        git('apply','--reverse','--index','-',stdin=patch)
        assert state()==old


def sequence(s,*tokens):
    at=0
    for token in tokens:
        at=s.index(token,at)+len(token)


def verify(roots):
    if not __debug__:raise ValueError('assertions required')
    src=runtime.load(roots)['main']
    g=runtime.combined.change(roots)
    h=runtime.patch(roots)
    assert len(g)==19 and len(h)==20
    proof(roots,src,g,h)
    prev=json.loads((HERE.parent/'g/G.json').read_bytes())['candidate_tree']
    pin=json.loads((HERE/'H.json').read_bytes())
    assert pin['git_blobs']=={p:port.blob(t.encode()) for p,t in h.items()}
    assert pin['syntax_sha256']==sha256(json.dumps(h,sort_keys=True).encode()).hexdigest()
    assert 'Rust source parse OK 20 '+pin['syntax_sha256'] in (HERE/'syntax.log').read_text()
    stage=pin['candidate_tree']
    newest=json.loads((HERE/'current.json').read_bytes())['with_h']
    before,after=current.neuron_files(roots['latest'],roots['current'])
    script=recheck_h.build(roots)
    fresh=current.build(roots,'g')
    resume=current.build(roots,'h')
    full=runtime.delta(roots,'main')
    incremental=runtime.delta(roots,'g')
    assert sha256(full).hexdigest()==pin['from_main']
    assert sha256(incremental).hexdigest()==pin['after_g']
    apply_and_reverse(script,src,src|h,full,None,stage)
    apply_and_reverse(fresh,src|after,src|after|h,full,None,newest)
    apply_and_reverse(script,src|g,src|h,incremental,prev,stage)
    apply_and_reverse(fresh,src|g|before,src|h|after,current.delta(roots,'g'),prev,newest)
    apply_and_reverse(resume,src|h|before,src|h|after,current.delta(roots,'h'),stage,newest)
    t=h[port.A+'runtime.rs']
    sequence(t,'run_configured(config, arg0_paths, None)', 'config.authbus_trust_file().is_none()',
             'config.authbus_checkpoint_file().is_none()', 'config.objective_profile_file().is_none()',
             'Arc::ptr_eq(&expected, &current)', 'run_configured(config, arg0_paths, Some(task))',
             'ordinary.is_some() && shared_terminal_runtime.is_none()', 'state.intelligence_invocation.set(',
             'TextIngress::open(', 'ObjectiveRuntimeHost::open(', 'host.reconcile(',
             'tasks.spawn_required("control-server"', '"shared-terminal-owner"', 'spawn_automation_service(',
             'tasks.spawn_required("ordinary-native-turns", consume(cancellation.child_token()))?',
             'tasks.shutdown().await;', '.run_until(')
    sequence(h[port.W+'ordinary_native.rs'],'Arc::downgrade(&provider)', 'bootstrap_agentd_intelligence_v1(',
             'async fn execute_turn(', 'turn.into_local_turn(', 'run_intelligence_with_durable_learning(',
             'pub async fn serve<', 'self.bound_provider.upgrade()', 'run_ordinary_agentd_v1(',
             'self.turns.recv()', 'turn.run_id().to_string()', 'self.execute_turn(', 'report(OrdinaryNativeReportV1')
    sequence(src[port.A+'client.rs'],'pub async fn objective_start(', 'AgentdRequest::objective_start(',
             'ObjectiveStartOutcome::Admitted')
    assert 'codex_hepta_agentd::run(config, arg0_paths).await?' in src[port.A+'main.rs']
    result={'proof_rows':486,'git_roots_checked':6,'apply_and_reverse':5,'run_or_deploy':False,
            'installer_sha256':{k:sha256(b).hexdigest() for k,b in
                [('G-H',script),('G-266H',fresh),('H-266H',resume)]}}
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest','current']:p.add_argument(k,type=Path)
    a=p.parse_args()
    verify({k:getattr(a,k) for k in [*port.REVISIONS,'latest','current']})
