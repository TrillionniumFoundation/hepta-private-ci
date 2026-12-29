"""I26 plus explicit disposition and correction lineage. No new service calls."""
from pathlib import Path
from hashlib import sha256
import json
import re
import modify
import check
from modify import HERE,KEYS,verify_h,once,port,A,W,DURABLE

def additions(code):
    term='pub use codex_hepta_learning_ledger::OutcomeTerminalityV1 as NativeObserverTerminalityV1;'
    agent=once(code[A+'lib.rs'],term,
               term+'\npub use codex_hepta_learning_ledger::AppendDisposition as NativeAppendDispositionV1;')
    worker=code[DURABLE]
    status='codex_hepta_agentd::NativeAppendDispositionV1'
    worker=once(worker,'    pub outcome_record_id: codex_hepta_types::StableId,','''    pub outcome_record_id: codex_hepta_types::StableId,
    pub outcome_id: codex_hepta_types::StableId,
    pub correction_predecessor: Option<codex_hepta_types::StableId>,''')
    worker=once(worker,'        outcome_record_id: signed.outcome.record_id.clone(),','''        outcome_record_id: signed.outcome.record_id.clone(),
        outcome_id: signed.outcome.outcome_id.clone(),
        correction_predecessor: signed.outcome.watermark.correction_predecessor.clone(),''')
    worker=once(worker,'pub struct NativeAppendTraceV1 {',
                'pub struct NativeAppendTraceV1 {\n    disposition: Option<'+status+'>,')
    worker=once(worker,'Self { stage: NativeAppendStageV1::NoFreshAppendReply, observation: None }',
                'Self { stage: NativeAppendStageV1::NoFreshAppendReply, disposition: None, observation: None }')
    worker=once(worker,'    pub fn observation(&self)', '''    /// A live reply may acknowledge an idempotent replay. None means
    /// unknown for this execution, including cold historical reconciliation.
    pub fn disposition(&self) -> Option<codex_hepta_agentd::NativeAppendDispositionV1> {
        self.disposition
    }

    /// Only a newly appended record with completed postchecks. A correction
    /// can be a new record for an existing episode. Never count it twice.
    pub fn observation(&self)''')
    token='fn after_checks<T>(stage: NativeAppendStageV1, evidence: T) -> Option<T> {'
    worker=once(worker,token,'''fn fresh_observation<T>(
    stage: NativeAppendStageV1,
    disposition: codex_hepta_agentd::NativeAppendDispositionV1,
    evidence: T,
) -> Option<T> {
    use codex_hepta_agentd::NativeAppendDispositionV1;
    match disposition {
        NativeAppendDispositionV1::Appended => after_checks(stage, evidence),
        NativeAppendDispositionV1::IdempotentReplay => None,
    }
}

'''+token)
    worker=once(worker,'''    let witnessed = matches!(&recovery, SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(_));
    let stage = append_stage(path, witnessed);
    *trace = NativeAppendTraceV1 {
        stage,
        observation: after_checks(stage, candidate),
    };''','''    let (witnessed, disposition) = match &recovery {
        SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(receipt) => (true, receipt.disposition),
        SharedTerminalRuntimeRecoveryV1::LedgerCommittedUnacknowledged(receipt) => (false, receipt.disposition),
        _ => return stored(&record, "unexpected append recovery"),
    };
    let stage = append_stage(path, witnessed);
    *trace = NativeAppendTraceV1 {
        stage,
        disposition: Some(disposition),
        observation: fresh_observation(stage, disposition, candidate),
    };''')
    assert worker.endswith(modify.snippet('tests'))
    worker=worker[:-2]+modify.snippet('replay')+'}\n'
    return {A+'lib.rs':agent,DURABLE:worker}

def compute(roots):
    sig,src,h,ich,_,_=modify.compute(roots)
    assert sig==json.loads((HERE/'I.json').read_bytes())
    base=src|h|ich
    change=additions(base)
    data=json.loads((HERE.parent/'h/current.json').read_bytes())
    files={}
    for i in range(3):
        for line in (HERE.parent/'h'/f'proof-{i}.tsv').read_text().splitlines():
            mode,oid,path=line.split('\t')
            assert path not in files
            files[path]=(mode,oid)
    for p,prev,after in data['changed']:files[p]=tuple(after)
    assert verify_h.tree(files)==verify_h.NEW
    for p,t in (h|ich).items():files[p[9:]]=('100644',port.blob(t.encode()))
    assert verify_h.tree(files)==sig['candidate_tree']
    for p,t in change.items():files[p[9:]]=('100644',port.blob(t.encode()))
    delta=port.render(base,change).encode()
    after_h=port.render(src|h,ich|change).encode()
    direct=port.render(src,h|ich|change).encode()
    cases=sorted(sig['test_cases']+['native_app_server::durable_learning::int02_commit_091::'+n
              for n in re.findall(r'    #\[test\]\n    fn ([a-z0-9_]+)\(',modify.snippet('replay'))])
    assert len(set(cases))==len(cases)==8
    pin=dict(base=data['revision'],candidate_tree=verify_h.tree(files),previous_tree=sig['candidate_tree'],
             git_blobs={p:port.blob(t.encode()) for p,t in sorted((h|ich|change).items())},
             after_i=sha256(delta).hexdigest(),after_h=sha256(after_h).hexdigest(),
             after_main=sha256(direct).hexdigest(),test_cases=cases,qualified=False)
    return pin,src,h,ich,change,delta,after_h,direct

def build(roots):
    sig,src,h,ich,ch,delta,after_h,direct=compute(roots)
    assert sig==json.loads((HERE/'J.json').read_bytes())
    job=modify.integrate.runner.driver(roots['latest'],'i',sig,delta,'266_j').decode()
    prev=check.build(roots).decode()
    suites=prev[prev.index('REGRESS=['):prev.index('if __name__=="__main__":')]
    suites=suites.replace('266_i.log','266_j.log').replace('==6','==8').replace('count=6','count=8')
    suites=once(suites,"'6 passed; 0 failed;'","'8 passed; 0 failed;'")
    job=job[:job.index('if __name__=="__main__":')]+'CASES='+repr(sig['test_cases'])+'\n'+suites+prev[prev.index('if __name__=="__main__":'):]
    compile(job,'J','exec')
    script=job.encode()
    result=src|h|ich|ch
    verify_h.apply_and_reverse(script,src|h|ich,result,delta,sig['previous_tree'],sig['candidate_tree'])
    verify_h.apply_and_reverse(script,src|h,result,after_h,None,sig['candidate_tree'])
    verify_h.apply_and_reverse(script,src,result,direct,None,sig['candidate_tree'])
    return script

if __name__=='__main__':
    p=modify.roots_parser()
    p.add_argument('--job',type=Path)
    p.add_argument('--direct',type=Path)
    p.add_argument('--after-h',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    sig,*_,after_h,direct=compute(roots)
    for path,body in [(a.direct,direct),(a.after_h,after_h)]:
        if path:
            with path.open('xb') as f:f.write(body)
    if a.job:
        script=build(roots)
        with a.job.open('xb') as f:f.write(script)
        print(len(script),sha256(script).hexdigest())
    else:
        print(json.dumps(sig,sort_keys=True,indent=2))
