"""Literal loopback variant of the test-only Rust caller, with process-local egress limits."""
from hashlib import sha256
from pathlib import Path
import json
import base64
import zlib
import update
import fixture
import refine_probe
from update import HERE,KEYS,port,once,verify_h

def rust(roots):
    raw=fixture.test_source(roots).decode()
    host=(roots['current']/'codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs').read_text()
    expected='identity.home_root.join("config.toml")'
    assert host.count(expected)==1
    pattern=r'model = \"mock-model\"\n'
    extra=r'check_for_update_on_startup = false\nchatgpt_base_url = \"{base_url}/backend-api\"\nopenai_base_url = \"{base_url}/v1\"\nanalytics.enabled = false\nfeedback.enabled = false\n'
    host=once(host,pattern,pattern+extra)
    host=once(host,'    pub async fn start(base_url: &str) -> TestResult<Self> {','''    pub async fn start(base_url: &str) -> TestResult<Self> {
        let selected: u16 = std::env::var("INT02_LOOPBACK_PORT")?.parse()?;
        if base_url != format!("http://127.0.0.1:{selected}") {
            return Err("unexpected test endpoint".into());
        }''')
    raw=once(raw,'#[path = "support/native_capture_driver_host.rs"]\nmod host;', 'mod host {\n'+host+'}\n')
    raw=once(raw,'responses::start_mock_server().await','local_server().await?')
    raw+=(HERE/'loopback.rs').read_text()
    verify_h.sequence(raw,'base_url != format!("http://127.0.0.1:{selected}")','analytics.enabled = false',
                      'base_url = \\"{base_url}/v1','run_intelligence_with_durable_learning_detailed(',
                      'child_read(&journal,','TcpListener::bind((Ipv4Addr::LOCALHOST, selected))')
    return raw.encode()

def describe(roots):
    info=fixture.describe(roots)
    assert info==json.loads((HERE/'test.json').read_bytes())
    code=rust(roots)
    return dict(base_rust=info['base_rust'],test_file=info['test_file'],bytes=len(code),
                sha256=sha256(code).hexdigest(),git_blob=port.blob(code),pure=info['pure'],actor=info['actor'])

def build(roots):
    info=describe(roots)
    assert info==json.loads((HERE/'localrun.json').read_bytes())
    base=fixture.build(roots).decode()
    job=base[:base.index('INFO={')]
    job+='INFO='+repr(info)+'\n'
    job+='SOURCE='+repr(base64.b64encode(zlib.compress(rust(roots),9)).decode())+'\n'
    job+=base[base.index('def materialize('):base.index('# Only bring up')]
    job+=refine_probe.source().split("if __name__=='__main__':")[0]
    job+='GUARD='+repr((HERE/'guard.in').read_text())+'\n'
    job+=(HERE/'localrun.in').read_text()
    compile(job,'localrun','exec')
    return job.encode()

if __name__=='__main__':
    p=update.arguments()
    p.add_argument('--job',type=Path)
    p.add_argument('--rust',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    info=describe(roots)
    if a.rust:
        with a.rust.open('xb') as f:f.write(rust(roots))
    if a.job:
        job=build(roots)
        with a.job.open('xb') as f:f.write(job)
        print(len(job),sha256(job).hexdigest())
    else:print(json.dumps(info,sort_keys=True,indent=2))
