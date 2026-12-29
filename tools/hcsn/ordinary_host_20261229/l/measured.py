"""Attach a real child process to a copy of the built-in test-only capture adapter."""
from hashlib import sha256
from pathlib import Path
import base64
import json
import zlib
import update
import direct
from update import HERE,KEYS,verify_h,once,port
PATH='codex-rs/hepta-agentd/src/native_terminal_capture_tests.rs'
SUPPORT=PATH.replace('_tests.rs','_test_support.rs')

def program(roots):
    support=(roots['current']/SUPPORT).read_text()
    support=once(support,'pub async fn new() -> Self','pub async fn new(word:u8, inverted:bool) -> Self')
    support=once(support,'let request = decision("native-capture");','''let mut request = decision("int02-measured");
        let input = Digest32::of_parts(&[b"int02.fixture.input", &[word]]);
        let policy = Digest32::of_parts(&[b"int02.fixture.readout", &[u8::from(inverted)]]);
        request.support_digest = input;
        request.run_snapshot_digest = input;
        request.completeness.state_digest = input;
        request.policy_digest = policy;''')
    support=once(support,'request_digest: digest("capture-request").to_string()', 'request_digest: input.to_string()')
    support=once(support,'body_digest: digest("capture-body").to_string()', 'body_digest: input.to_string()')
    support=once(support,'artifact_set_digest: digest("capture-artifacts").to_string()', 'artifact_set_digest: policy.to_string()')
    support=once(support,'let context = digest("capture-context");','let context = input;')
    support=once(support,'let envelope = digest("capture-envelope");','let envelope = policy;')
    marker='''        run_method(
            &fixture,
            crate::AgentdMethod::RunObserveTerminal {'''
    support=once(support,marker,'        let output = super::int02_run_child(word, inverted);\n'+marker)
    support=once(support,'native_payload_digest: digest("capture.native-payload"),','native_payload_digest: input,')
    support=once(support,'model: "fixture-model".into(),','model: "int02-fixture-parity".into(),')
    support=once(support,'model_provider: "fixture-provider".into(),','model_provider: "local-child-fixture".into(),')
    support=once(support,'output_digest: digest("fixture physical output"),','output_digest: Digest32::of_bytes(output.as_bytes()),')
    support=once(support,'output_tokens: Some(9),','output_tokens: None,')
    support=once(support,'        censored: bool,','        correct: bool,')
    support=once(support,'observed_at: if censored { None } else { Some(now - 10) },','observed_at: Some(now),')
    support=once(support,'value: if censored { None } else { Some(FixedQ32::ONE) },','value: Some(if correct { FixedQ32::ONE } else { FixedQ32::ZERO }),')
    support=once(support,'unit_profile_digest: digest("capture.units"),','unit_profile_digest: digest("int02.fixture.exact-parity"),')
    support=support[:support.index('                terminality: if censored')] + '''                terminality: OutcomeTerminalityV1::Terminal,
                censoring_reason: None,
''' + support[support.index('                correction_predecessor: None,'):]
    assert 'censored' not in support
    verify_h.sequence(support,'RunStart {','RunAttachContext {','RunMarkDispatched {',
                      'super::int02_run_child(', 'RunObserveTerminal {', 'Digest32::of_bytes(output.as_bytes())',
                      'Request::PrepareNativeTerminal', 'outcome_signing_payload_v2(&outcome)', 'native_terminal_outcome_relation_payload_v1(binding')
    model=direct.source().decode().split('fn model(',1)[1]
    return '\nmod measured_support {\n'+support+'}\nfn int02_model('+model+(HERE/'measured.rs').read_text()

def compute(roots):
    info,*_=update.compute(roots)
    assert info==json.loads((HERE/'K2.json').read_bytes())
    _,_,h,change,_=update.postrun.compute(roots)
    files={}
    for i in range(3):files.update(update.proof(HERE.parent/f'h/proof-{i}.tsv'))
    for path,_,after in json.loads((HERE.parent/'h/current.json').read_bytes())['changed']:files[path]=tuple(after)
    for path,after in json.loads((HERE/'source.json').read_bytes())['changed'].items():files[path]=tuple(after)
    for path,text in (h|change).items():files[path[9:]]=('100644',port.blob(text.encode()))
    assert verify_h.tree(files)==info['candidate_tree']
    old=(roots['current']/PATH).read_text()
    assert files[PATH[9:]]==('100644',port.blob(old.encode()))
    new=old+program(roots)
    files[PATH[9:]]=('100644',port.blob(new.encode()))
    delta=port.render({PATH:old},{PATH:new}).encode()
    return dict(source=info['candidate_tree'],trial=verify_h.tree(files),sha256=sha256(delta).hexdigest(),
               test=update.PREFIX+'int02_measured_commit',child=update.PREFIX+'int02_kernel_child',
               qualified=False),delta,old,new

def build(roots):
    info,delta,old,new=compute(roots)
    assert info==json.loads((HERE/'measured.json').read_bytes())
    base=update.build(roots).decode()
    verify_h.apply_and_reverse(base,{PATH:old},{PATH:new},delta,None,info['source'])
    preamble=base[:base.index('PAYLOAD =')]+base[base.index('ENV = '):base.index('def check(dst,tests=False):')]
    preamble+=base[base.index('EXTRA='):base.index('def scan(dst):')]
    setup=base[base.index('from tempfile import TemporaryDirectory'):base.index('def probe(dst):')]
    start=setup.index("    if mode=='cli':")
    end=setup.index("    cmd=['cargo'",start)
    setup=setup[:start]+"""    require(mode=='actor','test only')
    target='codex_hepta_agentd'
    args=['test','--no-run','--lib','-p',agent]
"""+setup[end:]
    job=preamble+setup+'\nINFO='+repr(info)+'\n'
    job+='PATCH='+repr(base64.b64encode(zlib.compress(delta,9)).decode())+'\n'
    job+="""
def exact(dst):
    extra(dst)
    require(identity(dst)==CANDIDATE==INFO['source'],'K2 required')
    delta=zlib.decompress(base64.b64decode(PATCH,validate=True))
    require(hashlib.sha256(delta).hexdigest()==INFO['sha256'],'test source changed')
    print(json.dumps(dict(start=CANDIDATE,trial=INFO['trial'])),flush=True)
    git(dst,'apply','--check','--index','-',stdin=delta)
    git(dst,'apply','--index','-',stdin=delta)
    try:
        require(identity(dst)==INFO['trial'],'test tree')
        build,exe=cargo_target(dst,'actor')
        summary=dict(INFO,build=build,exit=build['exit'])
    finally:
        require(identity(dst)==INFO['trial'],'unexpected source change')
        git(dst,'apply','--reverse','--index','-',stdin=delta)
        require(identity(dst)==CANDIDATE,'failed to restore')
    if exe:
        with TemporaryDirectory(prefix='a2-',dir='/tmp') as tmp:
            result=subprocess.run([str(exe),'--exact','--test-threads=1',INFO['test']],
                cwd=tmp,env=isolated_env(tmp),stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
            text=result.stdout.decode(errors='replace')
            passed=(result.returncode==0 and ('test '+INFO['test']+' ... ok') in text and '1 passed; 0 failed;' in text)
            labels=['clock','wrong','Binding','Evidence','owner','outcome','invalid','expired','expected','lock','Busy',
                    'admit','attach','dispatch','prepare','claim','child','kernel','fixture','historical','signature']
            summary.update(exit=result.returncode or int(not passed),test_exit=result.returncode,exact_match=passed,
                           test_log_sha256=hashlib.sha256(result.stdout).hexdigest(),
                           signals=[] if passed else [s for s in labels if s.lower() in text.lower()],
                           source_lines=re.findall(r'native_terminal_capture_tests[.]rs:([0-9]+)',text))
    require(identity(dst)==CANDIDATE,'source drift')
    summary['restored']=CANDIDATE
    extra(dst)
    return summary
if __name__=='__main__':
    os.umask(0o077)
    if len(sys.argv)!=3 or sys.argv[1]!='measured':raise SystemExit('measured NEW')
    data=exact(Path(sys.argv[2]).resolve())
    print(json.dumps(data,sort_keys=True),flush=True)
    sys.exit(data['exit'])
"""
    compile(job,'measured','exec')
    return job.encode()

if __name__=='__main__':
    p=update.arguments()
    p.add_argument('--job',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    info,*_=compute(roots)
    if a.job:
        job=build(roots)
        with a.job.open('xb') as f:f.write(job)
        print(len(job),sha256(job).hexdigest())
    else:print(json.dumps(info,sort_keys=True,indent=2))
