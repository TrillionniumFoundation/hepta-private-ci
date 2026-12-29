"""Pinned, static call-site review of the real host-facing APIs used with G/H."""
from pathlib import Path
from hashlib import sha256
import json
import argparse
import runtime
import port
from port import A,W
HERE=Path(__file__).resolve().parent
CONTROL='codex-rs/hepta-infer-core/src/durable_control.rs'
CHECKS=[
    ('existing-cli', A+'main.rs',['.with_authbus_trust_file(','.with_authbus_checkpoint_file(','.with_objective_profile_file(', 'codex_hepta_agentd::run(config, arg0_paths).await?']),
    ('host-identity',A+'config.rs',['pub fn from_process_environment()', 'pub fn load(', 'pub fn with_authbus_trust_file(', 'pub fn with_objective_profile_file(', 'pub fn with_authbus_checkpoint_file(', 'fn install_intelligence_bootstrap(']),
    ('explicit-final-use',W+'final_use_authorizer.rs',['impl UnixFinalUseAuthorizer','pub fn open(', 'pub fn from_config(', 'FinalUseAuthority::open_state_dir(', 'impl TurnStartAuthorizer for UnixFinalUseAuthorizer']),
    ('independent-observer',W+'native_terminal_observer_transport.rs',['pub struct UnixNativeObserverConfigV1','impl UnixNativeTerminalObserverV1','pub fn new(', 'pub fn endpoint_digest(', 'pub fn principal_id(', 'async fn submit(']),
    ('control',CONTROL,['pub struct DurableInferenceControl', 'impl DurableInferenceControl', 'pub fn open(', 'file.try_lock()', 'NativeJournal::default()', 'NativeCaptureJournal::default()']),
    ('model-driver',W+'native_app_server.rs',['impl AppServerModelDriver', 'pub fn new(', 'pub fn with_turn_start_authorizer(', 'pub fn with_observation_owner(']),
    ('install',W+'ordinary_native.rs',['pub fn bind(', 'agentd.identity()', 'driver.turn_start_authorizer.is_none()', 'Arc::downgrade(&provider)', 'Arc::ptr_eq(&provider,', 'paired_handle()', 'bootstrap_agentd_intelligence_v1(']),
    ('consume',W+'ordinary_native.rs',['pub async fn serve<', 'self.bound_provider.upgrade()', 'run_ordinary_agentd_v1(', 'cancellation.cancelled()', 'self.turns.recv()', 'turn.run_id()', 'self.execute_turn(', 'report(OrdinaryNativeReportV1']),
    ('host-lifetime',A+'runtime.rs',['pub async fn run_ordinary_agentd_v1<', 'config.authbus_checkpoint_file().is_none()', 'config.objective_profile_file().is_none()', 'Arc::ptr_eq(&expected, &current)', 'async fn run_configured(', 'state.intelligence_invocation.set(', 'TextIngress::open(', 'ObjectiveRuntimeHost::open(', 'host.reconcile(', 'tasks.spawn_required("control-server"', '"shared-terminal-owner"', 'tasks.spawn_required("ordinary-native-turns"', 'tasks.shutdown()', '.run_until(']),
    ('supervision',A+'runtime_tasks.rs',['pub fn spawn_required<', 'pub async fn observe_next(', 'pub async fn run_until<', 'result = self.observe_next()', 'self.shutdown().await', 'pub async fn shutdown(']),
    ('client',A+'client.rs',['impl AgentdClient', 'pub fn new(', 'timeout: Duration::from_secs(2)', 'pub async fn objective_start(', 'AgentdRequest::objective_start(', 'ObjectiveStartOutcome::Admitted']),
    ('durable-run',W+'native_run_control.rs',['pub async fn run_intelligence(', 'native_source_payload_digest(', 'control.reserve_native(', 'self.reconcile_existing(', '.run_once(']),
    ('response',W+'native_terminal_durable_learning.rs',['pub async fn reconcile_capture(', 'pub async fn run_intelligence_with_durable_learning(', 'control.native_capture_record(', 'PrepareNativeTerminal {', 'control.begin_native_capture(', '.submit(&record.request,', 'control.record_native_capture_response(', 'CommitNativeTerminal {']),
]

def review(roots):
    merged=runtime.load(roots)['main']|runtime.patch(roots)
    pin=json.loads((HERE/'control.json').read_bytes())[CONTROL]
    for branch in ('main','latest'):
        raw=(roots[branch]/CONTROL).read_bytes()
        if port.blob(raw)!=pin:raise ValueError('control journal changed')
        merged[CONTROL]=raw.decode()
    positions=[]
    for phase,p,parts in CHECKS:
        src=merged[p]
        at=0
        lines=[]
        for needle in parts:
            try:i=src.index(needle,at)
            except ValueError:raise ValueError((phase,p,needle)) from None
            at=i+len(needle)
            lines.append(src.count('\n',0,i)+1)
        positions.append(dict(phase=phase,path=p,git_blob=port.blob(src.encode()),lines=lines))
    generated=json.dumps(dict(stage='H',runtime_observed=False,calls=positions),indent=2,sort_keys=True)+'\n'
    return generated
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:p.add_argument(k,type=Path)
    p.add_argument('--emit',type=Path)
    a=p.parse_args()
    out=review({k:getattr(a,k) for k in [*port.REVISIONS,'latest']})
    if a.emit:
        with a.emit.open('x') as f:f.write(out)
    elif out!=(HERE/'interfaces.json').read_text():raise ValueError('static interface trace changed')
    print(len(CHECKS),sum(len(row[-1]) for row in CHECKS),sha256(out.encode()).hexdigest())
