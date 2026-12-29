"""Verify C source identity, patch equivalence, V2 role fence and captured receipts."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json
import argparse
import os
import subprocess
import candidate
import checks
import increment
import port
import offline
from verify import ordered

HERE=Path(__file__).resolve().parent


def test(roots):
    if not __debug__:
        raise ValueError('assertions must be enabled')
    evidence=json.loads((HERE/'C.json').read_bytes())
    source=candidate.load(roots)
    main=source['main']
    a=port.patch(source)
    b=candidate.patch(source)
    assert len(b)==19
    assert sum(p not in main for p in b)==6
    assert {k:port.blob(v.encode()) for k,v in b.items()}==evidence['git_blobs']
    for base,key in ((main,'from_main'),(main|a,'after_a'),(main|increment.patch(source),'after_b')):
        changes={p:t for p,t in b.items() if base.get(p)!=t}
        delta=port.render(base,changes).encode()
        assert sha256(delta).hexdigest()==evidence[key]
        with TemporaryDirectory() as tmp:
            work=Path(tmp)
            def git(*args):
                env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
                env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,
                           GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file')
                subprocess.run(['git',*args],cwd=work,env=env,input=delta,check=True,capture_output=True)
            git('init','-q')
            for p,t in base.items():
                (work/p).parent.mkdir(exist_ok=True,parents=True)
                (work/p).write_bytes(t.encode())
            state=lambda:{p.relative_to(work).as_posix():p.read_bytes().decode() for p in (work/'codex-rs').rglob('*') if p.is_file()}
            git('apply','--check','-')
            git('apply','-')
            assert state()==main|b
            git('apply','--reverse','-')
            assert state()==base
    reg=b[port.A+'prompt_runtime_registry.rs']
    ordered(reg,'fn registry_for_read(', 'try_lock()', 'fn enumerate_current_candidates(',
            'enumerate_factors_v1(', 'fn verify_item(', 'PromptRoleV2::UserTemplate',
            'fn verify_delivery(', 'delivery.validate()', 'fn read(', 'dereference_realization_v2(',
            'verify_delivery(&self.candidate', 'fn resolve(', 'token.read()?.payload', 'guard.send(token)')
    flow=b[port.A+'ordinary_run.rs']
    assert 'pub text:' not in flow
    ordered(flow,'bind_registry_text(', 'self.guard.try_recv()', 'guard.refresh()?', 'try_reserve_owned()',
            'evidence(prepared, predecessor)?', 'pending.guard.refresh()?', 'pending.permit.send(')
    ordered(b[port.W+'native_app_server.rs'],'authorizer.claim(','.run_mark_dispatched(',
            'authorizer.recheck_prompt(&started.model)', 'verified_use.enter(', 'send_authorized_turn_start(')
    source_sha=sha256(json.dumps(b,sort_keys=True).encode()).hexdigest()
    assert source_sha==evidence['syntax_sha256'] and source_sha in (HERE/'syntax.log').read_text()
    ordered(flow,'let mapping=bind_actions(', 'bind_registry_text(', 'self.mapping.get(id)',
            'input.compile(prompt,', 'self.mapping.get(candidate_id)', '.open(prompt,', 'guard.refresh()?')
    files=checks.files(roots)
    component_sha=sha256(json.dumps(files,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    log=(HERE/'binding.log').read_text()
    assert component_sha in log and '14 passed; 0 failed' in log
    print(json.dumps(dict(apply_and_reverse=['main','A','B'],files=len(b),source_sha256=source_sha,
            component_sha256=component_sha,receipt_tests=14,
            isolated_sha256=sha256(candidate.pack(roots)).hexdigest()),sort_keys=True))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:
        parser.add_argument(k,type=Path)
    args=parser.parse_args()
    test({k:getattr(args,k) for k in [*port.REVISIONS,'latest']})
