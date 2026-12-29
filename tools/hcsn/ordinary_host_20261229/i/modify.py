"""Preserve the ordinary H signatures and add an opt-in live trace at every exit."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'h'))
import runtime
import current
import verify_h
from runtime import port,integrate,combined,A,W,once
KEYS=[*port.REVISIONS,'latest','current']
DURABLE=W+'native_terminal_durable_learning.rs'
HOST=W+'ordinary_native.rs'
BASE='cdff6fc2262477eca6af8cb80e68d20421657ded'

def snippet(name):return (HERE/(name+'.rs')).read_text()

def extend_durable(raw):
    start=raw.index('impl AppServerModelDriver {')
    raw=raw[:start]+snippet('trace')+'\n'+raw[start:]
    start=raw.index('    pub async fn run_intelligence_with_durable_learning(')
    stop=raw.index('        let request_id = request.admission.request_id.clone();',start)
    header=raw[start:stop]
    name='run_intelligence_with_durable_learning'
    detail=once(once(header,name,name+'_detailed'),'Result<NativeDurableLearningRunOutputV1>',
                'Result<(NativeDurableLearningRunOutputV1, NativeAppendTraceV1)>')
    inner=once(once(header,'pub async fn '+name,'async fn run_durable_traced'),
               '    ) -> Result<','        trace: &mut NativeAppendTraceV1,\n    ) -> Result<')
    head=header+'''        self.run_intelligence_with_durable_learning_detailed(
            control, request, learning, cancellation,
        ).await.map(|(out, _)| out)
    }

    /// Single execution. The trace is live metadata, never a proof or approval.
'''+detail+'''        let mut trace = NativeAppendTraceV1::unavailable();
        let out = self.run_durable_traced(
            control, request, learning, cancellation, &mut trace,
        ).await?;
        Ok((out, trace))
    }

'''+inner
    raw=once(raw,header,head)
    raw=once(raw,'''                            prepared,
                            deadline,
                            cancellation,
''','''                            prepared,
                            (deadline, cancellation),
                            trace,
''')
    raw=once(raw,'''    deadline: Instant,
    cancellation: &CancellationToken,
) -> NativeDurableCaptureV1 {''','''    limit: (Instant, &CancellationToken),
    trace: &mut NativeAppendTraceV1,
) -> NativeDurableCaptureV1 {
    let (deadline, cancellation) = limit;''')
    for condition,message in [('Pending','"Observer response pending"'),
                              ('Refused','&format!("Observer refused: {reason}")')]:
        token='            return pending(&record, '+message+');'
        raw=once(raw,token,'            trace.stage = NativeAppendStageV1::LiveObserver'+condition+';\n'+token)
    raw=once(raw,'    let commit = learning\n',snippet('join')+'    let commit = learning\n')
    start=raw.index('    let recovery = match reply {')
    stop=raw.index('    NativeDurableCaptureV1::KnownCommit {',start)
    return raw[:start]+snippet('commit')+raw[stop:]+snippet('tests')

def extend_host(raw):
    raw=once(raw,'use std::sync::Arc;','use super::NativeAppendTraceV1;\nuse std::sync::Arc;')
    call='        self.execute_turn(turn, control, cancellation).await'
    name='    pub async fn run_next('
    header=raw[raw.index(name):raw.index('        let turn = tokio::select!')]
    old='Result<NativeDurableLearningRunOutputV1>'
    detail='Result<(NativeDurableLearningRunOutputV1, NativeAppendTraceV1)>'
    assert raw.count(old)==3
    raw=once(raw,header,header+'''        self.run_next_detailed(control, cancellation).await.map(|(out, _)| out)
    }

'''+once(once(header,name,name.replace('next','next_detailed')),old,detail))
    pos=raw.index('    async fn execute_turn(')
    raw=raw[:pos]+raw[pos:].replace(old,detail,1)
    raw=once(raw,'driver.run_intelligence_with_durable_learning(','driver.run_intelligence_with_durable_learning_detailed(')
    name='    pub async fn serve<R>('
    header=raw[raw.index(name):raw.index('        let provider = self.bound_provider.upgrade()')]
    legacy=header.replace('mut self,','self,').replace('mut control:','control:')
    raw=once(raw,header,legacy+'''        self.serve_detailed(
            agentd, arg0_paths, control, move |old, _| report(old),
        ).await
    }

    /// Reports the live-only trace alongside the original unmodified result.
'''+once(once(header,name,name.replace('serve','serve_detailed')),
         'FnMut(OrdinaryNativeReportV1)','FnMut(OrdinaryNativeReportV1, NativeAppendTraceV1)'))
    return once(raw,'''                    let result = self.execute_turn(turn, &mut control, &cancellation).await;
                    report(OrdinaryNativeReportV1 { run_id, result })?;''','''                    let (result, trace) = match self.execute_turn(turn, &mut control, &cancellation).await {
                        Ok((out, trace)) => (Ok(out), trace),
                        Err(error) => (Err(error), NativeAppendTraceV1::unavailable()),
                    };
                    report(OrdinaryNativeReportV1 { run_id, result }, trace)?;''')

def changed(roots):
    src=runtime.load(roots)['main']
    h=runtime.patch(roots)
    verify_h.proof(roots,src,combined.change(roots),h)
    current.neuron_files(roots['latest'],roots['current'])
    main=W+'native_app_server.rs'
    lib=A+'lib.rs'
    base=src|h
    token='pub use shared_terminal_runtime::SignedNativeTerminalOutcomeV1;'
    agent=once(base[lib],token,token+'\npub use codex_hepta_learning_ledger::OutcomeTerminalityV1 as NativeObserverTerminalityV1;')
    token='pub use durable_learning::NativeDurableCaptureV1;'
    worker=once(base[main],token,token+'''
pub use durable_learning::NativeAppendStageV1;
pub use durable_learning::NativeAppendTraceV1;
pub use durable_learning::NativeObserverAttributionV1;''')
    changes={lib:agent,main:worker,DURABLE:extend_durable(base[DURABLE]),HOST:extend_host(base[HOST])}
    return src,h,changes

def compute(roots):
    if not __debug__:raise ValueError('assertions required')
    files={}
    for i in range(3):
        for line in (HERE.parent/'h'/f'proof-{i}.tsv').read_text().splitlines():
            mode,oid,path=line.split('\t')
            assert path not in files
            files[path]=(mode,oid)
    data=json.loads((HERE.parent/'h/current.json').read_bytes())
    assert verify_h.tree(files)==verify_h.OLD
    for p,prev,after in data['changed']:
        assert (list(files[p]) if p in files else None)==prev
        files[p]=tuple(after)
    assert verify_h.tree(files)==verify_h.NEW
    src,h,changes=changed(roots)
    for layer in (h,changes):
        for path,s in layer.items():
            rel=path.removeprefix('codex-rs/')
            if layer is changes:
                assert files[rel]==('100644',port.blob((src|h)[path].encode()))
            files[rel]=('100644',port.blob(s.encode()))
        if layer is h:assert verify_h.tree(files)==data['with_h']==BASE
    delta=port.render(src|h,changes).encode()
    direct=port.render(src,h|changes).encode()
    names=sorted('native_app_server::durable_learning::int02_commit_091::'+n
                 for n in re.findall(r'    #\[test\]\n    fn ([a-z0-9_]+)\(',snippet('tests')))
    assert len(names)==len(set(names))==6
    assert len(changes)==4 and len(h|changes)==21
    signature=dict(base=data['revision'],previous_tree=BASE,candidate_tree=verify_h.tree(files),
                   git_blobs={p:port.blob(s.encode()) for p,s in sorted((h|changes).items())},
                   after_h=sha256(delta).hexdigest(),after_main=sha256(direct).hexdigest(),
                   test_cases=names,qualified=False)
    return signature,src,h,changes,delta,direct

def roots_parser():
    p=argparse.ArgumentParser()
    for k in KEYS:p.add_argument(k,type=Path)
    return p

if __name__=='__main__':
    p=roots_parser()
    p.add_argument('--direct',type=Path)
    p.add_argument('--delta',type=Path)
    a=p.parse_args()
    sig,_,_,_,delta,direct=compute({k:getattr(a,k) for k in KEYS})
    for path,body in [(a.direct,direct),(a.delta,delta)]:
        if path:
            with path.open('xb') as f:f.write(body)
    print(json.dumps(sig,sort_keys=True,indent=2))
