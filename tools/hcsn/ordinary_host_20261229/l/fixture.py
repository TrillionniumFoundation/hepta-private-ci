"""Test-only caller for the real Agentd fixture and wire. Never alters a project source."""
from hashlib import sha256
from pathlib import Path
import json
import update
from update import HERE,KEYS,once,port,verify_h
TARGET='int02_local_parity'
FILE='codex-rs/hepta-agentd/tests/'+TARGET+'.rs'

def test_source(roots):
    package=roots['current']/'codex-rs/hepta-agentd'
    docs=update.proof(HERE/'tests.tsv')
    keys=['native_terminal_capture_durable_driver.rs']+[
        'support/native_capture_'+x+'.rs' for x in ('driver_host','observer','observer_endpoint','effect','durable_response')]
    sources={}
    for path in keys:
        raw=(package/'tests'/path).read_bytes()
        assert docs[path]==('100644',port.blob(raw))
        sources[path.split('/')[-1]]=raw.decode()
    original=sources['native_terminal_capture_durable_driver.rs']
    head=original[:original.index('#[path = "support/native_capture_durable_response.rs"]')]
    head=head[:head.index('//!')]+'//! Local diagnostic only. Two public fixture roles, one isolated process.\n'+head[head.index('use std::sync::Arc;'):]
    observer=sources['native_capture_observer.rs']
    observer=once(observer,'//! Independent Observer fixture; physical completion remains censored usefulness.',
                  '//! Test-only role. Parity is measured solely against the fixed input contract.')
    observer=once(observer,'pub(super) enum ObserverMode {','''pub(super) enum ObserverMode {
    Parity { episode: codex_hepta_types::StableId, word: u8 },''')
    observer=once(observer,'let outcome = AuthenticatedOutcomeV1 {','let mut outcome = AuthenticatedOutcomeV1 {')
    token='            let evidence = self'
    observer=once(observer,token,(HERE/'observe.rs').read_text()+token)
    head=once(head,'#[path = "support/native_capture_observer.rs"]\nmod observer;', 'mod observer {\n'+observer+'}\n')
    body=head+(HERE/'parity.rs').read_text()+(HERE/'reopen.rs').read_text()
    verify_h.sequence(body,'binding.observation.output_digest','ObserverMode::Parity { episode, word }',
        'word.count_ones()', 'outcome.watermark.terminality = OutcomeTerminalityV1::Terminal',
        'outcome_signing_payload_v2(&outcome)', 'native_terminal_outcome_relation_payload_v1(binding, &outcome)',
        'select_input(req)', 'run_intelligence_with_durable_learning_detailed(', 'trace.disposition()', 'trace.observation()',
        'SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append)', 'LedgerEvent::AuthenticatedOutcomeV2(value)',
        'endpoint.stop().await?', 'control = DurableInferenceControl::open(', 'reconcile_capture(',
        'HistoricalAppendStateV1::WitnessAcknowledged','host.records().await?, before')
    host=sources['native_capture_driver_host.rs']
    verify_h.sequence(host,'std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE")', 'codex_hepta_agentd::run(',
        'AgentdClient::new(', 'effect::start(', 'AppServerModelDriver::new(', '.with_turn_start_authorizer(',
        'admit(&handle', 'pub fn request(&self)', 'async fn admit(', 'owners::decision(name)?',
        'SharedTerminalRuntimeRequestV1::Decision', 'AgentRunSnapshot {','digest("capture-context")','digest("capture-envelope")')
    return body.encode()

def describe(roots):
    sig,*_=update.compute(roots)
    assert sig==json.loads((HERE/'K2.json').read_bytes())
    body=test_source(roots)
    directory=update.proof(HERE/'tests.tsv')
    assert TARGET+'.rs' not in directory
    directory[TARGET+'.rs']=('100644',port.blob(body))
    _,_,h,change,_=update.postrun.compute(roots)
    items={}
    for i in range(3):items.update(update.proof(HERE.parent/f'h/proof-{i}.tsv'))
    for path,_,after in json.loads((HERE.parent/'h/current.json').read_bytes())['changed']:items[path]=tuple(after)
    for path,after in json.loads((HERE/'source.json').read_bytes())['changed'].items():items[path]=tuple(after)
    for path,text in (h|change).items():items[path[9:]]=('100644',port.blob(text.encode()))
    assert verify_h.tree(items)==sig['candidate_tree']
    items['hepta-agentd/tests']=('040000',verify_h.tree(directory))
    return dict(base_rust=sig['candidate_tree'],temporary_rust=verify_h.tree(items),test_file=FILE,
                bytes=len(body),sha256=sha256(body).hexdigest(),git_blob=port.blob(body),
                pure='int02_all_words_and_malformed_input',
                actor='int02_local_two_observations',
                upstream='actual_driver_journals_before_observer_and_cold_recovery_never_resubmits_or_appends')

def build(roots):
    record=describe(roots)
    assert record==json.loads((HERE/'test.json').read_bytes())
    base=update.build(roots).decode()
    preamble=base[:base.index('PAYLOAD =')]+base[base.index('ENV = '):base.index('def check(dst,tests=False):')]
    preamble+=base[base.index('EXTRA='):base.index('def scan(dst):')]
    setup=base[base.index('from tempfile import TemporaryDirectory'):base.index('def probe(dst):')]
    setup=once(setup,"    elif mode=='driver_build':","""    elif mode=='paired':
        target='int02_local_parity'
        args=['test','--no-run','--test',target,'-p',agent]
    elif mode=='driver_build':""")
    import base64,zlib
    job=preamble+setup+'\nINFO='+repr(record)+'\n'
    job+='SOURCE='+repr(base64.b64encode(zlib.compress(test_source(roots),9)).decode())+'\n'
    job+=(HERE/'run.in').read_text()
    compile(job,'fixture','exec')
    return job.encode()

if __name__=='__main__':
    p=update.arguments()
    p.add_argument('--job',type=Path)
    p.add_argument('--rust',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    info=describe(roots)
    if a.rust:
        with a.rust.open('xb') as f:f.write(test_source(roots))
    if a.job:
        script=build(roots)
        with a.job.open('xb') as f:f.write(script)
        print(len(script),sha256(script).hexdigest())
    else:print(json.dumps(info,sort_keys=True,indent=2))
