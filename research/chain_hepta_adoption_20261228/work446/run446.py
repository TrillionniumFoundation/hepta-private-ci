"""Real upstream qualification input tests in disposable local Git projections only."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
PROJECTION=BASE/'local443'
QUAL='tools/hcsn/qualification_20261229'
WORKFLOW='.github/workflows/hcsn-numerics.yml'
TEST=QUAL+'/renewal_inputs_tests.py'
HIST='tools/hcsn/renewal_risk_20261229/RESULTS.local.v1.json'
PIN='87b884726bfe0c5cf079982603f5a821edbc83a0f4f94d9a9fcab9e1f70f6030'
REV='a546cf02c065f827c64e78e4f67b74b3a77018a5'
sha=lambda b: hashlib.sha256(b).hexdigest()
blob=lambda b: hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()
def check(ok,msg):
    if not ok:
        raise ValueError(msg)

def assertions(src):
    tests={}
    for n in ast.walk(ast.parse(src)):
        if isinstance(n,ast.FunctionDef) and n.name.startswith('test_'):
            calls=[ast.dump(k,include_attributes=False) for k in ast.walk(n)
                   if isinstance(k,ast.Call) and isinstance(k.func,ast.Attribute)
                   and k.func.attr.startswith('assert')]
            tests[n.name]=(len(calls),sha('\n'.join(calls).encode()))
    return tests

def inventory():
    index=(PROJECTION/'index.json').read_bytes()
    check(sha(index)=='5b6bd0a34834c29f8bb44aa7c8dbafc02559334b2a7810bc829c4a189caea1ba','source index')
    pins={x['path']:x for x in json.loads(index)}
    raw={}
    for rel in (TEST,QUAL+'/renewal_inputs.py',QUAL+'/run_cpu.py',WORKFLOW):
        raw[rel]=(PROJECTION/rel).read_bytes()
        check((blob(raw[rel]),len(raw[rel]))==(pins[rel]['sha'],pins[rel]['size']),'fixed program')
    raw[HIST]=(BASE/'local431'/HIST).read_bytes()
    check(sha(raw[HIST])==PIN,'historical receipt')
    fixed=json.loads(raw[HIST])['frozen_before_sha256']
    check(fixed==json.loads(raw[HIST])['frozen_after_sha256'] and len(fixed)==39,'39 unchanged')
    for rel,h in fixed.items():
        options=[BASE/k/rel for k in ('local364','local396','local420')]
        matches=[p for p in options if p.is_file() and sha(p.read_bytes())==h]
        check(len(matches)==1,'exact historical inputs')
        raw[rel]=matches[0].read_bytes()
    check(len(raw)==44,'projection inputs')
    return raw,fixed

def snapshot(source):
    # Include even the ephemeral donor Git metadata in the read-only comparison.
    entries={str(p.relative_to(source)):sha(p.read_bytes()) for p in source.rglob('*') if p.is_file()}
    return sha(json.dumps(entries,sort_keys=True).encode())

def exercise(source,env,expected):
    before=snapshot(source)
    cmd=[sys.executable,'-B','-m','unittest','discover','-s',QUAL,'-p','*_tests.py','-v']
    run=subprocess.run(cmd,cwd=source,env={**env,'GIT_NO_LAZY_FETCH':'1'},capture_output=True,text=True,timeout=90)
    after=snapshot(source)
    results={n:v for n,v in re.findall(r'(?m)^(test_\w+) \([^\n]+\) \.\.\. (ok|FAIL|ERROR)$',run.stderr)}
    check(set(results)==set(expected) and 'Ran 8 tests in ' in run.stderr,'all eight tests reported')
    return dict(rc=run.returncode,passed=sorted(n for n,v in results.items() if v=='ok'),
                errors={k:v for k,v in results.items() if v!='ok'},source_unchanged=before==after,
                reported_ok=run.stderr.rstrip().endswith('OK'),clone128=('clone' in run.stderr and 'exit status 128' in run.stderr))

def one(binary,files,checks,*,outside=False,diagnose=False):
    with tempfile.TemporaryDirectory(dir=HERE) as d:
        home=Path(d)
        env=dict(PATH=str(binary.parent)+':/usr/bin:/bin',HOME=d,TMPDIR=d,LC_ALL='C',
                 GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null',GIT_TERMINAL_PROMPT='0',
                 GIT_ALLOW_PROTOCOL='file',PYTHONDONTWRITEBYTECODE='1',
                 GIT_AUTHOR_DATE='2001-01-01T00:00:00Z',GIT_COMMITTER_DATE='2001-01-01T00:00:00Z')
        def git(cwd,*args,stdin=None):
            z=subprocess.run(['git',*args],cwd=cwd,env=env,timeout=30,input=stdin,
                             capture_output=True,text=True)
            check(z.returncode==0,'temporary git '+args[0])
            return z.stdout.strip()
        def commit(cwd,name):
            git(cwd,'-c','user.name=fixture','-c','user.email=fixture@example.invalid',
                'commit','--quiet','--allow-empty','-m',name)
        version=git(home,'--version')
        src=home/'donor'
        git(home,'init','--quiet','-b','main',str(src))
        commit(src,'previous')
        for path,raw in files.items():
            p=src/path
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(raw)
        if outside:
            # A normally omitted blob in a separate cone. Avoid inspecting or fetching its bytes.
            omitted='unrelated/docs/anchor.txt'
            p=src/omitted
            p.parent.mkdir(parents=True)
            p.write_text('unselected fixture\n')
        git(src,'add','-f','.')
        commit(src,'fixture')
        check(len(git(src,'ls-tree','-r','--name-only','HEAD').splitlines())==44+int(outside),'projection tree')
        head=git(src,'rev-parse','HEAD')
        sparse=[]
        for line in files[WORKFLOW].decode().split('sparse-checkout: |\n')[1].splitlines():
            if not line.startswith('            '):
                break
            sparse.append(line.strip())
        check(len(sparse)==15,'workflow cones')
        rows=[]
        for mode in ('full','shallow','shallow_detached_sparse','shallow_detached_sparse_partial'):
            if outside and not mode.endswith('_partial'):
                continue
            workspace=src
            if mode!='full':
                workspace=home/mode
                git(home,'init','-q','-b','main',str(workspace))
                git(workspace,'remote','add','origin',src.as_uri())
                partial=mode.endswith('_partial')
                args=['fetch','--quiet','--no-tags','--depth=1']
                if partial:
                    git(src,'config','uploadpack.allowFilter','true')
                    git(workspace,'config','remote.origin.promisor','true')
                    git(workspace,'config','remote.origin.partialclonefilter','blob:none')
                    args+=['--filter=blob:none']
                git(workspace,*args,'origin',head)
                if 'sparse' in mode:
                    git(workspace,'sparse-checkout','set','--cone','--stdin',stdin='\n'.join(sparse)+'\n')
                    git(workspace,'checkout','--quiet','--detach',head)
                    check(not (workspace/WORKFLOW).exists(),'workflow from Git object')
                    check(git(workspace,'show','HEAD:'+WORKFLOW)==files[WORKFLOW].decode().strip(),'local workflow')
                else:
                    git(workspace,'checkout','--quiet','-B','main',head)
                check(git(workspace,'rev-list','--count','HEAD')=='1','one layer')
            check(git(workspace,'rev-parse','HEAD')==head,'projected head')
            meta=dict(profile=mode,shallow=git(workspace,'rev-parse','--is-shallow-repository')=='true',
                      history=int(git(workspace,'rev-list','--count','HEAD')),
                      detached=git(workspace,'rev-parse','--abbrev-ref','HEAD')=='HEAD',
                      workflow_from_git=not (workspace/WORKFLOW).is_file())
            if outside:
                oid=git(src,'rev-parse','HEAD:'+omitted)
                def missing():
                    return [v[1:] for v in git(workspace,'rev-list','--objects','--missing=print','HEAD').splitlines() if v.startswith('?')]
                check(not (workspace/omitted).exists() and missing()==[oid], 'one unmaterialized unrelated blob')
                meta['omitted_blob']=oid
            if diagnose:
                before=snapshot(workspace)
                cmd=['git','clone','--shared','--no-checkout','--quiet',str(workspace),str(home/'observer')]
                job=subprocess.run(cmd,env={**env,'GIT_NO_LAZY_FETCH':'1'},cwd=home,
                                   timeout=60,capture_output=True,text=True)
                simple=job.stderr.replace(str(home),'[TEMP]').replace(oid,'[OMITTED]')
                relevant=sorted(line.strip() for line in simple.splitlines() if
                                'lazy fetching disabled' in line or 'could not fetch [OMITTED]' in line)
                rows.append(dict(**meta,rc=job.returncode,stderr_markers=relevant,
                    source_unchanged=before==snapshot(workspace)))
            else:
                rows.append(dict(**meta,**exercise(workspace,env,checks)))
            if outside:
                rows[-1]['omitted_remains_unfetched']=(missing()==[oid])
        return dict(git=version,projection_commit=head,rows=rows)

def main():
    inputs,fixed=inventory()
    old=inputs[TEST]
    candidate=(HERE/'renewal_inputs_tests.py').read_bytes()
    checks=assertions(old)
    check(len(checks)==8 and checks==assertions(candidate),'same eight tests, all assertions')
    tail=b'        for selected in (directories,'
    check(old.split(tail)[1]==candidate.split(tail)[1],'same sparse checks')
    check(old.split(b'        revision = subprocess')[0]==candidate.split(b'        # A sparse or shallow')[0],
          'same preceding source')
    if sys.argv[1:]==['--inventory']:
        print(json.dumps({k:blob(v) for k,v in inputs.items()},indent=2,sort_keys=True))
        return
    check(sys.argv[1:] in ([],["--outside"],["--diagnose"]), "option")
    outside=bool(sys.argv[1:])
    diagnose=sys.argv[1:]==["--diagnose"]
    trials=[]
    for binary in (Path('/usr/bin/git'), Path('/usr/local/bin/git')):
        if not binary.exists():
            continue
        for label,program in (('original',old),('candidate',candidate)):
            if not diagnose or label=='original':
                trials.append(dict(version=label,**one(binary,dict(inputs,**{TEST:program}),checks,
                                                       outside=outside,diagnose=diagnose)))
    check(trials,'Git required')
    if diagnose:
        print(json.dumps(trials,indent=2,sort_keys=True))
        return
    print(json.dumps(dict(commit=REV,python=sys.version.split()[0],test_path=TEST,
           pins={k:dict(sha256=sha(raw),blob=blob(raw),size=len(raw)) for k,raw in
                 [('original',old),('candidate',candidate),('workflow',inputs[WORKFLOW]),
                  ('preflight',inputs[QUAL+'/renewal_inputs.py']),('driver',inputs[QUAL+'/run_cpu.py'])]},
           historical_pin=PIN,required=len(fixed),empty=sum(not inputs[k] for k in fixed),
           files=sorted((k,len(inputs[k]),h) for k,h in fixed.items()),
           assertion_syntax=checks,tests=trials),indent=2,sort_keys=True))

if __name__=='__main__':
    main()
