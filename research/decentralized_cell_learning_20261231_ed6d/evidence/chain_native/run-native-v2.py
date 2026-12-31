#!/usr/bin/env python3
import argparse, hashlib, json, os, pathlib, platform, re, subprocess, sys, time

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1048576), b''): h.update(b)
    return h.hexdigest()

def git(repo,*args):
    return subprocess.run(['/usr/bin/git',*args],cwd=repo,check=True,capture_output=True,text=True).stdout.strip()

p=argparse.ArgumentParser()
p.add_argument('--binary',required=True)
p.add_argument('--manifest',required=True)
p.add_argument('--output',required=True)
a=p.parse_args()
repo=pathlib.Path('/home/qian-qi/work/chain-decentral-native-ed6d/repository')
out=pathlib.Path(a.output)
out.mkdir(mode=0o700,parents=False,exist_ok=False)
files=['scripts/dev_native_head_evaluation_v2.py','scripts/dev_native_head_partitions_v2.py','scripts/test_dev_native_head_evaluation_v2.py','scripts/dev_native_head_evaluation.py','scripts/dev_owned_evaluation.py','scripts/w1_owned_process_collector_v1.py','scripts/dev_owned_wait4_timeval.py']
before={x:{'bytes':(repo/x).stat().st_size,'sha256':digest(repo/x),'git_blob':git(repo,'hash-object',x)} for x in files}
identity={'commit':git(repo,'rev-parse','HEAD'),'tree':git(repo,'rev-parse','HEAD^{tree}'),'branch':git(repo,'branch','--show-current'),'status_before':git(repo,'status','--porcelain=v1'),'python':sys.version,'platform':platform.platform(),'source_files_before':before,'executable_path':str(pathlib.Path(a.binary).resolve()),'executable_sha256':digest(pathlib.Path(a.binary)),'manifest_path':str(pathlib.Path(a.manifest).resolve()),'manifest_sha256':digest(pathlib.Path(a.manifest))}
(out/'source-before.json').write_text(json.dumps(identity,indent=2)+'\n')
pre=subprocess.run(['/usr/bin/bash','scripts/project-preflight.sh','--dev'],cwd=repo,capture_output=True)
(out/'preflight.stdout').write_bytes(pre.stdout)
(out/'preflight.stderr').write_bytes(pre.stderr)
if pre.returncode: raise SystemExit(pre.returncode)
if identity['commit']!='264ee88493062598a507d50c68f8c590554a4cf8' or identity['status_before']: raise SystemExit('fixed clean source required')
env=os.environ.copy()
env.update(TRNM_NATIVE_HEAD_EVAL=str(pathlib.Path(a.binary).resolve()),TRNM_NATIVE_HEAD_BUILD_MANIFEST=str(pathlib.Path(a.manifest).resolve()),TRNM_NATIVE_V2_TEST_ARTIFACTS=str(out/'native-artifacts'),PYTHONDONTWRITEBYTECODE='1')
argv=[sys.executable,'-B','-m','unittest','-v','test_dev_native_head_evaluation_v2']
started=time.monotonic()
try:
    r=subprocess.run(argv,cwd=repo/'scripts',env=env,capture_output=True,timeout=900)
    stdout,stderr,exit_code,timed_out=r.stdout,r.stderr,r.returncode,False
except subprocess.TimeoutExpired as e:
    stdout,stderr,exit_code,timed_out=e.stdout or b'',e.stderr or b'',None,True
elapsed=time.monotonic()-started
(out/'tests.stdout').write_bytes(stdout)
(out/'tests.stderr').write_bytes(stderr)
after={x:{'bytes':(repo/x).stat().st_size,'sha256':digest(repo/x),'git_blob':git(repo,'hash-object',x)} for x in files}
status_after=git(repo,'status','--porcelain=v1')
log=stderr.decode('utf8','replace')+'\n'+stdout.decode('utf8','replace')
counts=re.findall(r'Ran (\d+) tests? in',log)
summary={'schema':'trnm-native-head-v2-retained-unittest-execution-ed6d-v1','argv':argv,'cwd':str(repo/'scripts'),'exit_code':exit_code,'timed_out':timed_out,'elapsed_seconds':elapsed,'reported_test_count':int(counts[-1]) if counts else None,'reported_native_lines':[x for x in log.splitlines() if 'ActualPartitionV2NativeTests' in x],'source_files_after':after,'source_unchanged':before==after,'status_after':status_after,'stdout_sha256':digest(out/'tests.stdout'),'stderr_sha256':digest(out/'tests.stderr'),'production_activation':False,'independent_user_qualification':False,'training_lineage_verified':False}
(out/'execution-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
inventory=[]
for q in sorted(out.rglob('*')):
    if q.is_file(): inventory.append({'path':str(q.relative_to(out)),'bytes':q.stat().st_size,'sha256':digest(q)})
(out/'artifact-inventory.json').write_text(json.dumps(inventory,indent=2)+'\n')
print(json.dumps(summary,indent=2),flush=True)
print('ARTIFACT_ROOT='+str(out),flush=True)
if timed_out or exit_code or before!=after or status_after: raise SystemExit(exit_code or 2)
