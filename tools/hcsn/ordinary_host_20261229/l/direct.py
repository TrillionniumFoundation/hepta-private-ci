"""Network-free finite-state outcome and cross-process witnessed ledger inspection."""
from hashlib import sha256
from pathlib import Path
import base64
import zlib
import json
import update
from update import HERE,KEYS,port,verify_h,once
TARGET='int02_local_direct'
FILE='codex-rs/hepta-agentd/tests/'+TARGET+'.rs'

def source():
    p=(HERE/'parity.rs').read_text()
    model=p[p.index('fn model('):p.index('fn select_input(')]
    return ((HERE/'direct.rs').read_text()+'\n'+model).encode()

def describe(roots):
    head,*_=update.compute(roots)
    assert head==json.loads((HERE/'K2.json').read_bytes())
    ledger=update.proof(HERE.parent/'i/ledger-proof.tsv')
    for key in ('lib','witness','ledger','model'):
        p='src/'+key+'.rs'
        b=(roots['current']/'codex-rs/hepta-learning-ledger'/p).read_bytes()
        assert ledger[p]==('100644',port.blob(b))
    body=source()
    assert all(x not in body for x in (b'AgentdClient',b'connect(',b'UnixStream',b'wiremock',b'http://',b'NativeRunOutput'))
    verify_h.sequence(body.decode(),'writer.append_decision(', 'observed = model(',
       'word.count_ones()', 'LearningEvidenceRoleV1::Observer', 'mismatched.value = Some',
       'writer.snapshot()?, before', 'let append = writer.append_outcome(', 'AppendDisposition::IdempotentReplay',
       'writer.historical_outcome_receipt(', 'HistoricalAppendStateV1::WitnessAcknowledged',
       'drop(writer)', 'drop(signing)', 'std::process::Command::new(std::env::current_exe()?)',
       'child.status.success()', 'assert_eq!(before, [fingerprint(', 'fn int02_child_inspect()',
       'LedgerWitnessStore::recover(File::open(', 'inspect_ledger(File::open(',
       'AuthenticatedOutcomeTerminality::Terminal', 'let stale = LedgerAnchor')
    return dict(base_rust=head['candidate_tree'],test_file=FILE,bytes=len(body),
                sha256=sha256(body).hexdigest(),git_blob=port.blob(body),pure='int02_direct')

def build(roots):
    info=describe(roots)
    assert info==json.loads((HERE/'direct.json').read_bytes())
    base=update.build(roots).decode()
    preamble=base[:base.index('PAYLOAD =')]+base[base.index('ENV = '):base.index('def check(dst,tests=False):')]
    preamble+=base[base.index('EXTRA='):base.index('def scan(dst):')]
    setup=base[base.index('from tempfile import TemporaryDirectory'):base.index('def probe(dst):')]
    start=setup.index("    if mode=='cli':")
    end=setup.index("    cmd=['cargo'",start)
    setup=setup[:start]+"""    require(mode=='direct','only direct')
    target='int02_local_direct'
    args=['test','--no-run','--test',target,'-p',agent]
"""+setup[end:]
    job=preamble+setup+'\nINFO='+repr(info)+'\n'
    job+='SOURCE='+repr(base64.b64encode(zlib.compress(source(),9)).decode())+'\n'
    code=(HERE/'run.in').read_text()
    make=code[code.index('def materialize('):code.index('# Only bring')].replace('int02_local_parity','int02_local_direct')
    job+=once(make,"cargo_target(dst,'paired')","cargo_target(dst,'direct')")
    job+="""
def exact(dst):
    require(identity(dst)==CANDIDATE==INFO['base_rust'],'wrong trial')
    extra(dst)
    print(json.dumps(dict(start=CANDIDATE,fixture=INFO['sha256'])),flush=True)
    build,exe=materialize(dst)
    summary=dict(source=CANDIDATE,build=build,fixture=INFO['sha256'],exit=build['exit'],qualified=False)
    if exe:
        with TemporaryDirectory(prefix='a2-',dir='/tmp') as tmp:
            result=subprocess.run([str(exe),'--exact','--test-threads=1','int02_direct'],
                cwd=tmp,env=isolated_env(tmp),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                timeout=60)
            text=result.stdout.decode(errors='replace')
            passed=(result.returncode==0 and 'test int02_direct ... ok' in text and '1 passed; 0 failed;' in text)
            labels=['WitnessLag','Binding','Evidence','Role','outcome','invalid','expired','expected','lock','Busy']
            summary.update(exit=result.returncode or int(not passed),test_exit=result.returncode,
                           exact_match=passed,test_log_sha256=hashlib.sha256(result.stdout).hexdigest(),
                           signals=[] if passed else [s for s in labels if s.lower() in text.lower()],
                           source_lines=re.findall(r'int02_local_direct[.]rs:([0-9]+)',text))
    require(identity(dst)==CANDIDATE,'source drift')
    extra(dst)
    return summary
if __name__=='__main__':
    os.umask(0o077)
    if len(sys.argv)!=3 or sys.argv[1]!='direct':raise SystemExit('direct NEW')
    data=exact(Path(sys.argv[2]).resolve())
    print(json.dumps(data,sort_keys=True),flush=True)
    sys.exit(data['exit'])
"""
    assert all(x not in job for x in ('unshare','def namespace(', 'HEPTA_COGNITIVE_TEST_CODEX_EXE'))
    compile(job,'direct','exec')
    return job.encode()

if __name__=='__main__':
    p=update.arguments()
    p.add_argument('--job',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in KEYS}
    info=describe(roots)
    if a.job:
        job=build(roots)
        with a.job.open('xb') as f:f.write(job)
        print(len(job),sha256(job).hexdigest())
    else:print(json.dumps(info,sort_keys=True,indent=2))
