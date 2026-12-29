"""Check main→F/G, C→F/G and F→G on frozen public source. No upstream execution."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from types import ModuleType
import json
import sys
import argparse
import combined
import integrate
import turns
import candidate
import port

ROOT=Path(__file__).resolve().parent.parent


def ordered(text,*needles):
    cursor=0
    for needle in needles:
        cursor=text.index(needle,cursor)+len(needle)


def run(roots):
    if not __debug__:raise ValueError("assertions required")
    src=candidate.load(roots)
    main=src['main']
    assert all((roots['latest']/k).read_bytes()==t.encode() for k,t in main.items())
    variants={'c':candidate.patch(src),'f':turns.change(src),'g':combined.change(roots)}
    pins={k:json.loads((ROOT/k/(k.upper()+'.json')).read_bytes()) for k in variants}
    jobs={}
    digests={}
    for tag,fn,log,n in [('f',turns.files,'queue.log',18),('g',combined.components,'combined.log',20)]:
        code=variants[tag]
        pin=pins[tag]
        assert len(code)==19 and len(set(code)-set(main))==6
        assert pin['git_blobs']=={p:port.blob(t.encode()) for p,t in code.items()}
        source=sha256(json.dumps(code,sort_keys=True).encode()).hexdigest()
        assert source==pin['syntax_sha256'] and source in (ROOT/tag/'syntax.log').read_text()
        tests=fn(roots)
        hashed=sha256(json.dumps(tests,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        recorded=(ROOT/tag/log).read_text()
        assert hashed in recorded and f'{n} passed; 0 failed;' in recorded
        digests[tag]=hashed
        ordered(code[combined.ORD],'self.guard.try_recv()', 'guard.refresh()?', 'self.output.reserve()',
                'evidence(prepared, predecessor)?','admitted.policy_receipt()', 'pending.guard.refresh()?',
                'self.output.enqueue(pending.permit,','self.tx.try_send(turn(permit))')
        assert 'pending.permit.send(' not in code[combined.ORD]
        ordered(code[port.A+'state.rs'],'finish_canonical_admission(', 'stage.deliver(',
                'AdmissionFailedAfterPolicy {')
        for base in (['main','c'] if tag=='f' else ['main','c','f']):
            old=main if base=='main' else main|variants[base]
            change={p:v for p,v in code.items() if old.get(p)!=v}
            delta=port.render(old,change).encode()
            assert sha256(delta).hexdigest()==pin['from_main' if base=='main' else 'after_'+base]
            job=(integrate.runner.build(roots) if tag=='f' else
                 integrate.build(roots, 'f' if base=='main' else base))
            label=base+'-'+tag
            if base!='main':jobs[label]=sha256(job).hexdigest()
            runtime=ModuleType('_installer')
            exec(compile(job,'installer','exec'),runtime.__dict__)
            assert runtime.CANDIDATE==pin['candidate_tree']
            if base!='main':assert runtime.OLDTRIAL==pins[base]['candidate_tree']
            if tag=='g':assert runtime.CASES==combined.test_names(roots)
            with TemporaryDirectory() as t:
                work=Path(t)
                def git(*args,stdin=b''):
                    return runtime.git(work,*args,stdin=stdin)
                def put(tree):
                    for p,text in tree.items():
                        path=work/p
                        path.parent.mkdir(exist_ok=True,parents=True)
                        path.write_bytes(text.encode())
                    git('add','-f','--','codex-rs')
                    return git('write-tree','--prefix=codex-rs/').decode().strip()
                def state():
                    return {p.relative_to(work).as_posix():p.read_text()
                            for p in (work/'codex-rs').rglob('*') if p.is_file()}
                git('init','-q')
                runtime.PUBLIC=runtime.OLD=put(main)
                git('update-ref','refs/isolated/public-tree',runtime.PUBLIC)
                git('update-ref','refs/isolated/old-main',runtime.OLD)
                runtime.CANDIDATE=put(code)
                git('rm','-rfq','--','codex-rs')
                runtime.OLDTRIAL=put(old)
                if base=='main':
                    git('apply','--check','--index','-',stdin=delta)
                    git('apply','--index','-',stdin=delta)
                else:
                    # Replacement tree constants correspond only to the reduced fixture.
                    assert runtime.switch(work)['previous']==runtime.OLDTRIAL
                    assert runtime.switch(work)['previous']==runtime.CANDIDATE
                assert state()==main|code
                git('apply','--index','--reverse','-',stdin=delta)
                assert state()==old
    assert 'verify_token_price(selected,binding)?;' in variants['g'][combined.REG]
    assert 'verify_token_price(' not in variants['f'][combined.REG]
    assert set(variants['f'])==set(variants['g'])
    assert {p for p,v in variants['g'].items() if variants['f'][p]!=v}=={combined.ORD,combined.REG}
    print(json.dumps(dict(roundtrips=5,fixture_only=True,component_sources=digests,installer_sha256=jobs),
                     sort_keys=True))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:p.add_argument(k,type=Path)
    a=p.parse_args()
    run({k:getattr(a,k) for k in [*port.REVISIONS,'latest']})
