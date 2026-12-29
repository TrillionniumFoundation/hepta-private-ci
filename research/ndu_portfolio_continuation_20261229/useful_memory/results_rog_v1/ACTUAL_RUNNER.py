"""Run the reviewed useful-memory experiment once in its isolated ROG directory."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    prep = json.loads((root/'PREPARATION.json').read_text())
    assert prep['source_freeze_sha256'] == '545b2234906ebfb2ba8ebf2c8fa475076a459fdcb10e676642f8e9b71300a531'
    repo = Path(prep['science_repo']); output = Path(prep['private_output'])
    assert not output.exists()
    for name,row in prep['source_identities'].items():
        assert sha(repo/name) == row['sha256'],name
    versions = {name:importlib.metadata.version(name) for name in ('torch','numpy')}
    assert versions == {'torch':'2.9.1+cpu','numpy':'2.3.5'}
    allowed = sorted(os.sched_getaffinity(0)); assert len(allowed) >= 2
    affinity = allowed[-2:]
    resource_file = root/'RESOURCE_LIMITS.json'
    launcher = ("import json,os,resource,sys\nfrom pathlib import Path\n"
        "os.sched_setaffinity(0,set("+repr(affinity)+"))\n"
        "resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))\n"
        "Path(sys.argv[1]).write_text(json.dumps({'cpu_affinity':sorted(os.sched_getaffinity(0)),"
        "'address_space_limit':list(resource.getrlimit(resource.RLIMIT_AS)),"
        "'threads':{k:os.environ[k] for k in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS']}})+'\\n')\n"
        "os.execv(sys.executable,[sys.executable]+sys.argv[2:])\n")
    env = dict(os.environ)
    env.update(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',
               OPENBLAS_NUM_THREADS='2',NUMEXPR_NUM_THREADS='2')
    run = repo/'research/ndu_portfolio_continuation_20261229/useful_memory/run.py'
    argv = [prep['python'],'-c',launcher,str(resource_file),str(run),'--repo',str(repo),
            '--source',prep['training_source']['path'],'--confirmation',prep['confirmation_source']['path'],
            '--output',str(output)]
    stdout,stderr = root/'training.stdout.log',root/'training.stderr.log'
    started = time.perf_counter(); timed_out = False
    print(json.dumps({'event':'starting_scientific_child','source_freeze_sha256':prep['source_freeze_sha256'],
                      'cpu_affinity':affinity,'timeout_seconds':900,'confirmation_body_read_by_wrapper':False}),flush=True)
    with stdout.open('xb') as out,stderr.open('xb') as err:
        process = subprocess.Popen(argv,cwd=repo,env=env,stdout=out,stderr=err,start_new_session=True)
        try:
            code = process.wait(timeout=900)
        except subprocess.TimeoutExpired:
            timed_out = True;os.killpg(process.pid,signal.SIGTERM)
            try:process.wait(timeout=3)
            except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=3)
            code = 124
    elapsed = time.perf_counter()-started
    source_unchanged = all(sha(repo/n)==r['sha256'] for n,r in prep['source_identities'].items())
    result = json.loads((output/'RESULT.json').read_text()) if (output/'RESULT.json').is_file() else {}
    complete = (code==0 and result.get('completed') is True and len(result.get('training',[]))==12
                and len(result.get('confirmation',[]))==12 and source_unchanged)
    files = {str(p.relative_to(output)):{'bytes':p.stat().st_size,'sha256':sha(p)}
             for p in sorted(output.rglob('*')) if p.is_file()}
    checkpoint_bound = (all(sha(output/r['checkpoint'])==r['checkpoint_sha256'] for r in result['training'])
                        if result else None)
    seal_bound = (sha(output/'TRAINING_SEAL.json')==result.get('training_seal_sha256') if result else None)
    receipt = dict(schema='hepta.useful-memory-actual-rog-receipt.v1',execution_passed=complete,
        exit_code=code,timed_out=timed_out,scientific_child_seconds=elapsed,timeout_seconds=900,
        child_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        source_freeze_sha256=prep['source_freeze_sha256'],source_unchanged=source_unchanged,
        runner_sha256=sha(Path(__file__)),preparation_sha256=sha(root/'PREPARATION.json'),
        python=platform.python_version(),executable=sys.executable,package_versions=versions,
        resource_enforcement=json.loads(resource_file.read_text()) if resource_file.is_file() else None,
        confirmation_body_read_by_wrapper=False,checkpoint_bytes_private=True,source_text_private=True,
        checkpoint_hashes_unchanged=checkpoint_bound,training_seal_unchanged=seal_bound,
        private_result_files=files,stdout_sha256=sha(stdout),stderr_sha256=sha(stderr),
        all_selected_checkpoints_trained=result.get('all_selected_checkpoints_trained'),
        hybrid_comparisons=result.get('hybrid_comparisons'),environment_installations=0,
        scope='Reviewed 12-run fixed experiment; ROG fallback, all quality failures retained. No new confirmation input is read by this wrapper.')
    (root/'RUN_RECEIPT.json').write_text(json.dumps(receipt,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in receipt.items() if k!='private_result_files'}),flush=True)
    return 0 if complete and checkpoint_bound and seal_bound else 1


if __name__ == '__main__':
    raise SystemExit(main())
