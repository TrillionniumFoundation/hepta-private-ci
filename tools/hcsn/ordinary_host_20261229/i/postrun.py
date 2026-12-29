"""Recheck the owner after post-source I/O. Preserve existing recovery semantics."""
from hashlib import sha256
from pathlib import Path
import json
import re
import modify
import replay
from modify import A,HERE,KEYS,port,once,verify_h

PATH=A+'native_terminal_capture.rs'
PREFIX='shared_terminal_runtime::native_capture::int02_post_run_091::'

def addition(raw):
    old='''            .and_then(|source| {
                bind_current_source(
                    source,
                    prepared.binding.observation.clone(),
                    &prepared.decision,
                    prepared.binding.decision_event_digest,
                    prepared.binding.run.clone(),
                )
                .ok()
            })'''
    new='''            .and_then(|source| {
                // Replay I/O may have spanned a lifecycle change. Any failure
                // below must fall through to the post-commit recovery path.
                Self::require_admission(state, cancellation).ok()?;
                let run = current_post_run(
                    &prepared.binding.run,
                    state.native_terminal_capture_run(&prepared.binding.observation),
                )?;
                bind_current_source(
                    source,
                    prepared.binding.observation.clone(),
                    &prepared.decision,
                    prepared.binding.decision_event_digest,
                    run,
                )
                .ok()
            })'''
    body=once(raw,old,new)+modify.snippet('postrun')
    verify_h.sequence(body, 'let post_source = self.replay.read_source(&prepared.policy_id).await;',
          'Self::require_admission(state, cancellation).ok()?', 'let run = current_post_run(',
          'state.native_terminal_capture_run(&prepared.binding.observation)', 'bind_current_source(',
          'prepared.binding.decision_event_digest,','run,','current == prepared.binding',
          'if !unchanged', 'Error::AdmissionChanged', 'SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append)')
    assert body.count('writer.append_outcome(')==raw.count('writer.append_outcome(')==1
    assert 'prepared.binding.run.clone()' not in body
    return body

def compute(roots):
    pin,src,h,ich,jch,*_=replay.compute(roots)
    assert pin==json.loads((HERE/'J.json').read_bytes()) and PATH not in h|ich|jch
    base=src|h|ich|jch
    change={PATH:addition(base[PATH])}
    data=json.loads((HERE.parent/'h/current.json').read_bytes())
    proof={}
    for i in range(3):
        for line in (HERE.parent/'h'/f'proof-{i}.tsv').read_text().splitlines():
            mode,oid,path=line.split('\t')
            assert path not in proof
            proof[path]=(mode,oid)
    for p,prev,after in data['changed']:proof[p]=tuple(after)
    assert verify_h.tree(proof)==verify_h.NEW
    for p,t in (h|ich|jch).items():proof[p[9:]]=('100644',port.blob(t.encode()))
    assert verify_h.tree(proof)==pin['candidate_tree']
    assert proof[PATH[9:]]==('100644',port.blob(src[PATH].encode()))
    proof[PATH[9:]]=('100644',port.blob(change[PATH].encode()))
    patches={'j':port.render(base,change).encode(),
             'h':port.render(src|h,ich|jch|change).encode(),
             'main':port.render(src,h|ich|jch|change).encode()}
    cases=sorted(PREFIX+n for n in re.findall(r'    #\[test\]\n    fn ([a-z0-9_]+)\(',modify.snippet('postrun')))
    assert len(set(cases))==len(cases)==3
    info=dict(base=data['revision'],candidate_tree=verify_h.tree(proof),previous_tree=pin['candidate_tree'],
              git_blobs=pin['git_blobs']|{PATH:proof[PATH[9:]][1]},test_cases=cases,qualified=False,
              **{'after_'+k:sha256(v).hexdigest() for k,v in patches.items()})
    return info,src,h,ich|jch|change,patches

def build(roots):
    sig,src,h,change,patches=compute(roots)
    assert sig==json.loads((HERE/'K.json').read_bytes())
    # Reuse the immutable I installer template and bind it to the J26 tree.
    aux=dict(candidate_tree=sig['candidate_tree'],after_i=sig['after_j'])
    job=modify.integrate.runner.driver(roots['latest'],'i',aux,patches['j'],'266_k').decode()
    prevsig=json.loads((HERE/'I.json').read_bytes())
    job=once(job,'OLDTRIAL = '+repr(prevsig['candidate_tree']),'OLDTRIAL = '+repr(sig['previous_tree']))
    prev=replay.build(roots).decode()
    suites=prev[prev.index('CASES=['):prev.index('if __name__=="__main__":')]
    cases=json.loads((HERE.parent/'g/G.json').read_bytes())['test_cases']
    suites=once(suites,'REGRESS='+repr(cases),'REGRESS='+repr(sorted(cases+sig['test_cases'])))
    suites=suites.replace('266_j.log','266_k.log').replace('==20','==23').replace('count=20','count=23')
    suites=once(suites,"'20 passed; 0 failed;'","'23 passed; 0 failed;'")
    regex=r'(?:ordinary_run|prompt_runtime::registry_read)::int02_ordinary_091_(?:queue|selection|registration)::'
    suites=once(suites,regex,'(?:'+regex+'|'+PREFIX+')')
    job=job[:job.index('if __name__=="__main__":')]+suites+prev[prev.index('if __name__=="__main__":'):]
    compile(job,'K','exec')
    script=job.encode()
    result=src|h|change
    for k,original in [('j',result|{PATH:src[PATH]}),('h',src|h),('main',src)]:
        verify_h.apply_and_reverse(script,original,result,patches[k],
                                   sig['previous_tree'] if k=='j' else None,sig['candidate_tree'])
    return script

if __name__=='__main__':
    p=modify.roots_parser()
    p.add_argument('--job',type=Path)
    p.add_argument('--direct',type=Path)
    p.add_argument('--after-h',type=Path)
    p.add_argument('--after-j',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    sig,_,_,_,patches=compute(roots)
    for path,key in [(a.direct,'main'),(a.after_h,'h'),(a.after_j,'j')]:
        if path:
            with path.open('xb') as f:f.write(patches[key])
    if a.job:
        script=build(roots)
        with a.job.open('xb') as f:f.write(script)
        print(len(script),sha256(script).hexdigest())
    else:print(json.dumps(sig,sort_keys=True,indent=2))
