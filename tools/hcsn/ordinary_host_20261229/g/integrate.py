"""Run a precise suite from the ordinary package. No live service test or authorization."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import combined
import port
# Loaded by name to disambiguate f/recheck.py from a standalone entry point.
import importlib.util
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('queue_check',HERE.parent/'f/recheck.py')
runner=importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

HARNESS=r'''
def suite(dst):
    require(identity(dst)==CANDIDATE,"wrong version")
    extra(dst)
    require(len(CASES)==20 and len(set(CASES))==20,"unexpected cardinality")
    require(all(re.fullmatch(r"(?:ordinary_run|prompt_runtime::registry_read)::int02_ordinary_091_(?:queue|selection|registration)::[a-z0-9_]+",c) for c in CASES),"invalid test name")
    build=dst/'INT02Build'
    require(not build.is_symlink(),"target path")
    env=dict(ENV,CARGO_TARGET_DIR=str(build),RUSTUP_TOOLCHAIN="1.96.0",
             CARGO_INCREMENTAL="0",CARGO_PROFILE_DEV_DEBUG="0",CARGO_PROFILE_TEST_DEBUG="0",
             RUST_TEST_THREADS="1",TMPDIR=str(dst))
    args=["cargo","test","--locked","--offline","-j","1","--lib","-p","codex-hepta-agentd",
          "--message-format=short","--","--exact","--test-threads=1",*CASES]
    print(json.dumps(dict(start=CANDIDATE,package="codex-hepta-agentd",cases=len(CASES))),flush=True)
    log=dst/'test_g.log'
    with log.open('xb') as f:
        result=subprocess.run(args,cwd=dst/'codex-rs',env=env,stdin=subprocess.DEVNULL,
                              stdout=f,stderr=subprocess.STDOUT)
    text=log.read_text(errors='replace')
    passed=sorted(re.findall(r"^test ([a-z0-9_:]+) \.\.\. ok\s*$",text,flags=re.M))
    complete=(result.returncode==0 and passed==CASES and '20 passed; 0 failed;' in text)
    errors=[]
    for line in text.splitlines():
        if ': error' in line or line.startswith(('error:', 'error[')):
            errors.append(line[:260].replace(str(dst),'<trial>').replace(str(Path.home()),'<home>'))
    require(identity(dst)==CANDIDATE,"source drift")
    extra(dst)
    return dict(source=CANDIDATE,exit=(result.returncode or int(not complete)),
                actual_exit=result.returncode,expected_count=20,passed=passed,exact_match=complete,
                errors=errors[:10],lines=len(text.splitlines()),qualified=False,
                local_log_sha256=hashlib.sha256(log.read_bytes()).hexdigest())
'''

def build(roots,stage='f'):
    sig=json.loads((HERE/'G.json').read_bytes())
    if sig['test_cases']!=combined.test_names(roots):
        raise ValueError("test list changed")
    if {p:port.blob(t.encode()) for p,t in combined.change(roots).items()}!=sig['git_blobs']:
        raise ValueError("source changed")
    src=runner.driver(roots['latest'],stage,sig,combined.delta(roots,stage),'g').decode()
    src=port.once(src,'if __name__=="__main__":','CASES='+repr(sig['test_cases'])+'\n'+HARNESS+'\nif __name__=="__main__":')
    src=port.once(src,'    elif sys.argv[1] in ("check","tests"):', '''    elif sys.argv[1]=="suite":
        record=suite(dst)
    elif sys.argv[1] in ("check","tests"):''')
    src=port.once(src,'apply NEW or check NEW or tests NEW','apply NEW or check NEW or tests NEW or suite NEW')
    compile(src,'G','exec')
    return src.encode()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:p.add_argument(k,type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--previous',choices=('f','c'),default='f')
    a=p.parse_args()
    script=build({k:getattr(a,k) for k in [*port.REVISIONS,'latest']},a.previous)
    with a.output.open('xb') as f:f.write(script)
    print(len(script),sha256(script).hexdigest())
