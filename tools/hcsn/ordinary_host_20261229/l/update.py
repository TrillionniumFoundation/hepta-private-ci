"""Rebuild the 3-source c2ac0ba delta on top of the isolated K26 trial."""
from pathlib import Path
from hashlib import sha256
import json
import re
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'i'))
import postrun
import modify
from modify import port,once,verify_h
KEYS=[*modify.KEYS,'later']
PREFIX='intuition_policy::shared_terminal_runtime_tests::capture::'

def proof(path):
    items={}
    for line in path.read_text().splitlines():
        mode,oid,p=line.split('\t')
        assert p not in items and not Path(p).is_absolute() and '..' not in Path(p).parts
        items[p]=(mode,oid)
    return items

def compute(roots):
    if not __debug__:raise ValueError('assertions required')
    info=json.loads((HERE/'source.json').read_bytes())
    k,src,h,change,_=postrun.compute(roots)
    assert k==json.loads((HERE.parent/'i/K.json').read_bytes())
    items={}
    for i in range(3):items.update(proof(HERE.parent/f'h/proof-{i}.tsv'))
    assert verify_h.tree(items)==verify_h.OLD
    for p,prev,after in json.loads((HERE.parent/'h/current.json').read_bytes())['changed']:items[p]=tuple(after)
    assert verify_h.tree(items)==verify_h.NEW
    old={}
    changed={}
    before=items.copy()
    for p,n in info['changed'].items():
        path='codex-rs/'+p
        assert p.startswith('hepta-neuron/src/') and n[0]=='100644'
        if p in before:
            raw=(roots['current']/path).read_bytes()
            assert before[p]==('100644',port.blob(raw))
            old[path]=raw.decode()
        else:assert not (roots['current']/path).exists()
        raw=(roots['later']/path).read_bytes()
        assert n[1]==port.blob(raw)
        changed[path]=raw.decode()
        items[p]=tuple(n)
    assert len(old)==2 and len(changed)==3
    assert verify_h.tree(items)==info['rust']
    assert verify_h.tree({p[13:]:v for p,v in items.items() if p.startswith('hepta-neuron/')})==info['neuron']
    root=proof(HERE/'root.tsv')
    assert root['codex-rs']==('040000',info['rust']) and verify_h.tree(root)==info['root']
    tests=proof(HERE/'tests.tsv')
    assert items['hepta-agentd/tests']==('040000',verify_h.tree(tests))==('040000',info['tests'])
    paths=['hepta-agentd/src/'+p+'.rs' for p in ('shared_terminal_runtime_tests','shared_terminal_runtime_test_support',
               'native_terminal_capture_tests','native_terminal_capture_test_support','native_terminal_owners_test_support')]
    for path in paths:
        raw=(roots['current']/'codex-rs'/path).read_bytes()
        assert items[path][1]==port.blob(raw)
    assert 'mod capture;' in (roots['current']/'codex-rs'/paths[0]).read_text()
    assert 'mod shared_terminal_runtime_tests;' in src[modify.A+'intuition_policy.rs']
    actor=(roots['current']/'codex-rs'/paths[2]).read_text()
    names=sorted(PREFIX+n for n in re.findall(r'^async fn (native_capture_\w+)\(\)',actor,flags=re.M))
    assert len(names)==len(set(names))==7
    for path,text in (h|change).items():
        new=('100644',port.blob(text.encode()))
        before[path[9:]]=items[path[9:]]=new
    assert verify_h.tree(before)==k['candidate_tree']
    candidate=verify_h.tree(items)
    delta=port.render(old,changed).encode()
    root['codex-rs']=('040000',candidate)
    result=dict(candidate_tree=candidate,previous_tree=k['candidate_tree'],base=info['revision'],
                candidate_root=verify_h.tree(root),actor=names,after_k=sha256(delta).hexdigest(),
                git_blobs=k['git_blobs'],qualified=False)
    return result,old,changed,delta

def build(roots):
    info,old,changed,delta=compute(roots)
    assert info==json.loads((HERE/'K2.json').read_bytes())
    aux=dict(candidate_tree=info['candidate_tree'],after_i=info['after_k'])
    job=modify.integrate.runner.driver(roots['latest'],'i',aux,delta,'k2').decode()
    old_id=json.loads((HERE.parent/'i/I.json').read_bytes())['candidate_tree']
    job=once(job,'OLDTRIAL = '+repr(old_id),'OLDTRIAL = '+repr(info['previous_tree']))
    spec=(HERE/'actor.in').read_text()
    job=once(job,'if __name__=="__main__":','ACTOR='+repr(info['actor'])+'\n'+spec+'\nif __name__=="__main__":')
    job=once(job,'    elif sys.argv[1] in ("check","tests"):', '''    elif sys.argv[1] in ("actor","probe","cli","driver_build"):
        require(identity(dst)==CANDIDATE,"apply new version first")
        extra(dst)
        record=invoke(dst,sys.argv[1])
        require(identity(dst)==CANDIDATE,"source drift")
        extra(dst)
    elif sys.argv[1] in ("check","tests"):''')
    script=job.encode()
    verify_h.apply_and_reverse(script,old,changed,delta,info['previous_tree'],info['candidate_tree'])
    return script

def arguments():
    p=modify.roots_parser()
    p.add_argument('later',type=Path)
    return p

if __name__=='__main__':
    p=arguments()
    p.add_argument('--job',type=Path)
    p.add_argument('--delta',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    info,_,_,delta=compute(roots)
    if a.delta:
        with a.delta.open('xb') as f:f.write(delta)
    if a.job:
        script=build(roots)
        with a.job.open('xb') as f:f.write(script)
        print(len(script),sha256(script).hexdigest())
    else:print(json.dumps(info,sort_keys=True,indent=2))
