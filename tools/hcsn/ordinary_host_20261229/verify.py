"""Check applying and reverting the candidate, input identity and recorded component receipts."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import argparse
import json
import os
import subprocess
import port
import offline
import assemble

HERE=Path(__file__).resolve().parent


def ordered(s,*parts):
    start=0
    for part in parts:
        start=s.index(part,start)+len(part)


def audit(roots):
    if not __debug__:
        raise RuntimeError('run without optimization')
    current=port.source(roots)
    changes=port.patch(current)
    pins=json.loads((HERE/'result.json').read_bytes())
    main=current['main']
    diff=port.render(main,changes).encode()
    assert sha256(diff).hexdigest()==pins['diff_sha256']
    assert {k:port.blob(t.encode()) for k,t in changes.items()}==pins['git_blobs']
    assert len(changes)==17 and len(changes.keys()-main.keys())==5
    env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,
               GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file')
    with TemporaryDirectory() as tmp:
        base=Path(tmp)
        def git(*args):
            return subprocess.run(['git',*args],cwd=base,input=diff,env=env,
                                  check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        git('init','-q')
        for p,s in main.items():
            (base/p).parent.mkdir(parents=True,exist_ok=True)
            (base/p).write_bytes(s.encode())
        snapshot=lambda:{str(p.relative_to(base)):p.read_bytes().decode() for p in (base/'codex-rs').rglob('*') if p.is_file()}
        git('apply','--check','-')
        git('apply','-')
        assert snapshot()==main|changes
        git('apply','--check','--reverse','-')
        git('apply','--reverse','-')
        assert snapshot()==main
    # These are source-order checks, never evidence of a live signature,
    # dispatch, Outcome or a recovery after interruption.
    A=port.A
    ordered(changes[A+'objective_runtime.rs'],'compile_and_publish_objective_run_v1(',
            'let record = state\n                .journal\n                .get(&run_id)',
            'authentication_is_current(', 'AgentdCanonicalObjectiveMaterialV1::new(',
            'start_published_intelligence(&record, Some(&material))')
    ordered(changes[A+'state.rs'],'provider.build_published(', 'invocation.validate(',
            '.prepare_published(', 'authenticate_with_ordinary(', '.attach_context(',
            'finish_canonical_admission(', 'stage.deliver(')
    ordered(changes[A+'intuition_policy_serving.rs'],'.prepare_intuition_policy_v3(',
            'require_outcome_parity(', 'stage.prepare(', '.commit_intuition_policy_v3(')
    ordered(changes[A+'ordinary_run.rs'],'material.require_record(record)?','self.owner.open(',
            'material.require_inputs(', 'fn prepare(', 'prepared.production_decision()',
            'self.text.try_recv()', 'try_reserve_owned()', '.evidence(prepared, predecessor)?',
            'fn deliver(', 'admitted.policy_receipt()', 'run_receipt.idempotent','pending.permit.send(')
    ordered(changes[port.W+'ordinary_native.rs'],'Arc::ptr_eq(', 'paired_handle()',
            'bootstrap_agentd_intelligence_v1(agentd, bootstrap)?','self.turns.recv()',
            'turn.into_local_turn(', 'context_query:None','NativeDurableTerminalLearningV1::new(',
            'run_intelligence_with_durable_learning(')
    # Existing signed capture flow and native dispatch remain unaltered.
    assert all(p not in changes for p in (port.W+'native_terminal_durable_learning.rs',
           port.W+'native_run_control.rs',A+'native_terminal_capture.rs'))
    ordered(main[port.W+'native_terminal_durable_learning.rs'],'pub async fn run_intelligence_with_durable_learning(',
            '.run_intelligence(', 'control.native_capture_record(', 'capture_observation(',
            'PrepareNativeTerminal {','capture_prepared(')
    rust=sha256(json.dumps(changes,sort_keys=True).encode()).hexdigest()
    assert ('Rust source parse OK 17 '+rust) in (HERE/'syntax.log').read_text()
    for flag,n,path in ((False,5,'slice.log'),(True,8,'handoff.log')):
        src=offline.prepare(offline.pinned(roots['main'],HERE,flag))
        sig=sha256(json.dumps(src,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        text=(HERE/path).read_text()
        assert f'int02-component {len(src)} {sig}' in text and f'{n} passed; 0 failed;' in text
    installer=assemble.pack(roots)
    print(json.dumps(dict(files=len(changes),patch_roundtrip=True,ordering_checks=6,
          receipt_tests=[5,8],installer_sha256=sha256(installer).hexdigest(),
          component_receipts_only=True),sort_keys=True))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for key in [*port.REVISIONS,'latest']:
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    audit({k:getattr(args,k) for k in [*port.REVISIONS,'latest']})
