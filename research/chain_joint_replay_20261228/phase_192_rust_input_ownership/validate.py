"""Run the independent source, metadata, aquery and consumer checks twice without contacting any repository."""
from pathlib import Path
import json,sys,subprocess as sp,hashlib,argparse
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from trees import need,sha,data,read
def prior(v):
    if not (D/('strict'+v+'.SHA256SUMS')).exists():return False
    lines=read('strict'+v+'.SHA256SUMS').decode().splitlines()
    pins={t.split('  ',1)[1]:t.split('  ',1)[0]for t in lines}
    need(len(lines)==len(pins),'basis manifest')
    for name in ['build'+v+'-terminal.json','action-inputs'+v+'.json','query'+v+'-actions.json','model-'+v+'.json','inputs.json','post1.json','query-result.json','common.py']:
        mapped={'inputs.json':'inputs'+v+'.json','post1.json':'post-'+v+'.json','query-result.json':'query-result-'+v+'.json','common.py':'common'+v+'.txt'}.get(name,name)
        need(sha(read(mapped))==pins[name],'primary evidence '+mapped)
    return sha(read('strict'+v+'.SHA256SUMS'))
def validate(mode,record=False):
    checks=[(['check_module.py'],'module-report.json'),(['check_surface.py'],'surface-report.json')]
    checks.append((['check_cargo_sets.py'],'cargo-dep-info.json'))
    if mode=='both':checks.append((['check_cargo_sets.py','--with-actions'],'cargo-and-bazel.json'))
    for f,n in [('check_owners','owners'),('verify','declarations'),('check_consumer','consumer')]:
        checks.append(([f+'.py','--mode',mode],n+'-'+mode+'.json'))
    results={}
    for opt in ['-IB','-IBO']:
        for args,stem in checks:
            job=sp.run([sys.executable,opt,*args],cwd=D,capture_output=True,timeout=90)
            need(job.returncode==0 and not job.stderr,('review failure',args,job.stderr.decode()[-900:]))
            need(results.setdefault(stem,job.stdout)==job.stdout,'mode parity '+stem)
            print(opt,*args,'OK')
    for k,raw in results.items():
        if record and not (D/k).exists():
            with (D/k).open('xb')as f:f.write(raw)
        need(read(k)==raw,'saved review '+k)
    attempt=data('read-attempt')
    need(attempt['program_sha256']==sha(read('read-attempt.py.txt'))and attempt['state']=='unknown'and
         attempt['exit']is None and not attempt['evidence_used']and not attempt['terminal_inferred'],'unresolved observer excluded')
    owners=data('owners-'+mode);tests=data('consumer-'+mode);declarations=data('declarations-'+mode)
    need(owners['562']['scope_count']==427 and declarations['source_delta']==[2,7],'known source boundary')
    bound={}
    if mode!='source':
        bound['562']=prior('562')
        need(owners['562']['action_match']['exact_source_set_matches']==427 and tests['prior']['direct_archives']==12,'first supplement')
    if mode=='both':
        bound['883']=prior('883')
        need(owners['883']['action_match']['exact_source_set_matches']==429 and tests['joined']['direct_archives']==12,'joined supplement')
        need(all(bound.values()),'both archived strict witnesses required')
        need(tests['prior']['compiler']==tests['joined']['compiler'],'same rustc executable')
    return dict(mode=mode,primary_archives=bound,observer_excluded=True,proof_count=len(results),
        source_only=mode=='source',completed_analyses=len(bound),consumer_built_at_replay=False,
        runtime_verified=False,activation=False)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--mode',choices=['source'],default='source')
    ap.add_argument('--record',action='store_true')
    args=ap.parse_args()
    print(json.dumps(validate(args.mode,args.record),sort_keys=True))
