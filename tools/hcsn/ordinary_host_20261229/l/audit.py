"""Audit the specific module boundaries that these tests actually exercise."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import update
import fixture
import localrun
import direct
import measured
import refine_probe
import shm
import production
import stack
from update import HERE,KEYS,verify_h,port
from verify_h import sequence as seq

def scripts(roots):
    old=(HERE/'port_probe.py').read_text().replace("Path(__file__).with_name('guard.in').read_text()",repr((HERE/'guard.in').read_text()))
    payloads=dict(update=update.build(roots),fixture=fixture.build(roots),direct=direct.build(roots),
                  measured=measured.build(roots),localrun=localrun.build(roots),shm=shm.build(roots),
                  isolated_probe=(HERE/'linux_probe.py').read_bytes(),guard=old.encode(),
                  guard2=refine_probe.build(),guard3=shm.probe(),stack=stack.build(roots))
    return {k:{'sha256':sha256(v).hexdigest(),'bytes':len(v)} for k,v in payloads.items()}

def inspect(roots):
    if not __debug__:raise ValueError('assertions required')
    src={}
    for p,digest in json.loads((HERE/'sources.json').read_bytes()).items():
        assert '..' not in Path(p).parts and p.endswith('.rs')
        raw=(roots['current']/'codex-rs'/p).read_bytes()
        assert port.blob(raw)==digest
        src[p]=raw.decode()
    host=src['hepta-agentd/tests/support/native_capture_driver_host.rs']
    seq(host,'AgentdConfig::load(', 'SharedTerminalRuntimeBootstrapV1::',
        'HEPTA_COGNITIVE_TEST_CODEX_EXE','model_provider = ', 'base_url = ',
        'codex_hepta_agentd::run(', 'AgentdClient::new(', 'effect::start(',
        'AppServerModelDriver::new(', 'admit(&handle','async fn admit(',
        'owners::decision(name)?','SharedTerminalRuntimeRequestV1::Decision',
        'digest("capture-context")', 'digest("capture-envelope")')
    assert 'OrdinaryNativeWorkerV1' not in host
    app=src['hepta-agentd/src/app_runtime.rs']
    seq(app,'run_main_with_transport_options(', 'LoaderOverrides::default()', '/*strict_config*/ true',
        '/*default_analytics_enabled*/ false','AppServerTransport::UnixSocket')
    seq(src['core/src/client.rs'],'fn build_api_transport(', 'api_provider.url_for_path(endpoint)',
        'create_client_for_route(', 'ReqwestTransport::from_http_client(client)')
    seq(src['codex-api/src/provider.rs'],'pub struct Provider {', 'pub base_url: String',
        'pub fn url_for_path(', 'let base = self.base_url.trim_end_matches')
    fields=src['model-provider-info/src/lib.rs'].split('pub struct ModelProviderInfo {',1)[1].split('\n}',1)[0]
    assert 'pub base_url: Option<String>' in fields and 'unix_socket' not in fields
    seq(src['config/src/loader/mod.rs'],'/etc/codex/config.toml','/etc/codex/requirements.toml','/etc/codex/managed_config.toml')
    seq(src['config/src/loader/local.rs'],'system_config_toml_file_with_overrides(overrides)?',
        'load_config_toml_for_required_layer_raw(')
    seq(src['hepta-agentd/tests/support/native_capture_observer_endpoint.rs'],
        'UnixListener::bind(', 'NativeObserverOperationV1::Submit', 'payload.binding()?',
        '.attest(', 'NativeObserverResponseStateV1::Signed', 'file.sync_all()')
    observer=src['hepta-agentd/tests/support/native_capture_observer.rs']
    seq(observer,'binding.observation.output_digest', 'value: None', 'OutcomeTerminalityV1::Censored',
        'outcome_signing_payload_v2(', 'native_terminal_outcome_relation_payload_v1(')
    seq(src['hepta-agentd/tests/native_terminal_capture_durable_driver.rs'],
        'responses::start_mock_server()', 'ObserverMode::Censored', 'run_intelligence_with_durable_learning(',
        'NativeDurableCaptureV1::KnownCommit', 'assert_eq!(outcome.value, None)', 'drop(control)',
        'reconcile_capture(', 'HistoricalAppendStateV1::WitnessAcknowledged',
        'NativeDurableCaptureV1::NoReceiptObserved', 'let wrong_client =')
    test=fixture.test_source(roots).decode()
    seq(test,'wiremock::Respond for LocalResponse','select_input(req)', 'bit ^ usize::from(self.complement)',
        'host.admit_next()', 'request.prompt = TASK.to_owned()', 'run_intelligence_with_durable_learning_detailed(',
        'trace.disposition()', 'NativeAppendDispositionV1::Appended','join.correction_predecessor.is_none()',
        'assert!(mismatched.binding().is_err())', 'wrong.reconcile_capture(', 'NativeDurableCaptureV1::SignedIntentStored',
        'endpoint.stop()', 'drop(control)', 'child_read(&journal', 'control = DurableInferenceControl::open(',
        'learning.reconcile_capture(', 'HistoricalAppendStateV1::WitnessAcknowledged', 'host.shutdown().await')
    assert 'OrdinaryNativeWorkerV1' not in test and 'ObjectiveStart' not in test
    detail=localrun.rust(roots).decode()
    seq(detail,'base_url != format!("http://127.0.0.1:', 'analytics.enabled = false', 'feedback.enabled = false',
        'TcpListener::bind((Ipv4Addr::LOCALHOST, selected))', 'server.uri() != expected')
    assert 'start_mock_server()' not in detail
    seq(measured.program(roots),'decision("int02-measured")','RunStart {','RunAttachContext {','RunMarkDispatched {',
        'super::int02_run_child(word, inverted)','RunObserveTerminal {','model_provider: "local-child-fixture"',
        'Request::PrepareNativeTerminal','outcome_signing_payload_v2(&outcome)', 'native_terminal_outcome_relation_payload_v1(',
        'int02_measured_commit()', 'NativeTerminalSignedOutcomeWireV1::from_signed(',
        'unrelated.relation_evidence =', 'Error::CaptureRefused', 'altered.outcome.value =', 'Error::CaptureRefused',
        'Reply::Append(receipt)','HistoricalAppendStateV1::WitnessAcknowledged')
    assert production.describe(roots)==json.loads((HERE/'production.json').read_bytes())
    assert direct.describe(roots)==json.loads((HERE/'direct.json').read_bytes())
    assert measured.compute(roots)[0]==json.loads((HERE/'measured.json').read_bytes())
    assert localrun.describe(roots)==json.loads((HERE/'localrun.json').read_bytes())
    return dict(reviewed=len(src),provider_transport='HTTP Responses chosen by test host',
                agentd_app_transport='UnixSocket',role='shared process qualification identities',
                original_observation='Censored',ordinary_objective_path=False,
                real_user_evidence=False,selection_quality=False,qualified=False)

if __name__=='__main__':
    p=update.arguments()
    p.add_argument('--jobs',action='store_true')
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    print(json.dumps(scripts(roots) if a.jobs else inspect(roots),sort_keys=True,indent=2))
