"""Use independent processes and temp output directories. No service calls or writes to chain."""
import argparse,hashlib,os,sys,tempfile,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
SEED='e729c1510720222bd27b45b0e5f507f6b0854bd5'
PIN='4bd0b42d89ea02bd38af6f93cf20a0ab0cbda9d9'

def check(path,*args,match=None,files=None,stdin=None):
    folder=D/Path(path).parent
    proc=subprocess.run([sys.executable,'-B',Path(path).name,*map(str,args)],cwd=folder,
                        input=stdin,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if proc.returncode or (match and proc.stdout!=(folder/match).read_bytes()):
        print((proc.stdout+proc.stderr)[-1400:].decode('utf8','replace'),file=sys.stderr)
        raise RuntimeError(path+' exited '+str(proc.returncode)+' or output mismatch')
    if files:
        for name in files.split():
            if (folder/name).read_bytes()!=(Path(args[-1])/name).read_bytes():
                raise ValueError(f'{path} changed {name}')
    print(('PASS '+path+' '+(match or files or '')).rstrip(),flush=True)

def main():
    if not __debug__:
        raise RuntimeError('enable assertions')
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('hepta','chain','chain-git','planning','tau','cache'):
        ap.add_argument('--'+name,type=lambda x:Path(x).resolve())
    ap.add_argument('--execute',action='store_true',help='also recreate planner, HIA and retail artifacts in temporary directories')
    ap.add_argument('--walks',action='store_true',help='also refit the new relational, menu and focus experiments')
    ap.add_argument('--circuit',action='store_true',help='retrain full nested policy selection, high memory and time')
    a=ap.parse_args()
    if a.walks and not (a.hepta and a.planning):
        ap.error('--walks requires --hepta --planning')
    if a.execute and not all([a.hepta,a.chain,a.planning,a.tau]):
        ap.error('--execute requires --hepta --chain --planning --tau')
    for name in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']:
        os.environ[name]='1'
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    os.environ['PYTHONHASHSEED']='0'
    for name in ['R14','R15','HEPTA_QUALIFICATION','PYTHONOPTIMIZE']:
        os.environ.pop(name,None)
    if (D/'SHA256SUMS').exists():
        for row in (D/'SHA256SUMS').read_text().splitlines():
            digest,path=row.split('  ',1)
            if hashlib.sha256((D/path).read_bytes()).hexdigest()!=digest:
                raise ValueError(path)
        print('PASS SHA256SUMS',flush=True)
    if a.planning:
        assert subprocess.check_output(['git','-C',a.planning,'rev-parse','HEAD']).decode().strip()==PIN
        subprocess.run(['git','-C',a.planning,'diff','--exit-code',PIN,'--','classical'],check=True,stdout=subprocess.DEVNULL)
    check('audit/progress.py',match='obligations.csv')
    check('audit/reconcile.py')
    if a.cache and a.hepta and a.chain_git:
        check('audit/coexist.py',a.hepta,a.chain_git,match='coexist.json')
    check('design/verify.py',match='checks.txt')
    check('design/plan.py',match='results.json')
    check('retrieve/check.py','--neighbors' if a.execute else '--verify')
    if a.execute:
        check('design/simulate.py',match='simulation.json')
        for entry,target in [('tree','results'),('short','short'),('live','live')]:
            check('request/'+entry+'.py',match=target+'.json')
        for name in ('run','reserve','abstain','paired'):
            check('organize/'+name+'.py',match=('results' if name=='run' else name)+'.json')
    with tempfile.TemporaryDirectory() as td:
        td=Path(td)
        (td/'schema.json').write_bytes((D/'bridge/schema.json').read_bytes())
        check('bridge/sidecar.py',td,'--create',stdin=(D/'bridge/example.jsonl').read_bytes(),match='example.out')
    check('bridge/check.py')
    check('bridge/demo.py',match='result.json')
    check('adapter/interleave.py',match='states.json')
    check('adapter/demo.py',match='result.json')
    check('edit/check.py')
    check('edit/summary.py')
    check('edit/run.py','--quick')
    for name in ('compare_heads','hybrid','matched'):
        check('refit/'+name+'.py','--verify')
    check('complement/verify.py')
    check('complement/complement.py',match='results.json')
    check('consensus/verify.py',*(['--chain',a.chain_git] if a.chain_git else []))
    opts=(['--hepta',a.hepta] if a.hepta else [])+(['--chain',a.chain] if a.chain else [])
    check('account/verify.py',*opts)
    check('uniform/verify.py')
    check('uniform/uniform.py',match='results.json')
    check('utility/check.py','--verify')
    check('recursive/replay.py','--verify')
    check('protected/fit.py',match='results.json')
    check('protected/integer.py',match='integer.json')
    check('graph/learn.py',match='results.json')
    check('graph/confidence.py',match='confidence.json')
    check('scale/scale.py','--verify')
    check('referee/verify.py',match='checks.txt')
    for name in ('transfer','gray'):
        check('transfer/'+name+'.py','--replay' if a.execute else '--verify')
    if a.hepta:
        check('kernel/run.py',a.hepta,'--verify')
    if a.execute:
        for name in ('run','guard','credit','isolate'):
            check('sequence/'+name+'.py',match=('results' if name=='run' else name)+'.json')
        check('federated/run.py',match='results.json')
    if a.tau:
        check('sequence/catalog.py',a.tau)
        check('online/ceiling.py',a.tau,match='ceiling.json')
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'groups.json'
            check('online/replay.py',a.tau,out,match='results.json')
            assert out.read_bytes()==(D/'online/groups.json').read_bytes()
    check('review/small.py',match='small.json')
    check('prefix/check.py')
    if a.chain:
        check('online/use.py',a.chain,match='use.json')
        check('chain/verify.py',a.chain)
        check('chain/power.py',a.chain,match='power.json')
    if a.planning:
        for name,output in [('chain/roster','prior'),('chain/equivalence','equivalence'),('review/audit','audit'),('edges/index','results')]:
            check(name+'.py',a.planning,match=output+'.json')
        check('review/proof.py',a.planning)
        check('parallel/check.py',a.planning)
        if a.execute:check('induce/run.py',a.planning,match='results.json')
        check('active/check.py',a.planning)
        check('local/check.py',a.planning)
        if a.hepta:
            check('joint/check.py',a.planning,a.hepta)
            check('probe/run.py',a.planning,a.hepta,match='results.json')
            check('binding/check.py',a.planning,a.hepta)
            check('focus/exhaust.py',a.planning,a.hepta,match='exhaust.json')
            if a.walks:
                check('parallel/run.py',a.planning,a.hepta,'--verify')
                check('relay/study.py',a.planning,a.hepta,'--verify')
                check('menu/choose.py',a.planning,a.hepta,match='results.json')
                check('focus/proof.py',a.planning,a.hepta,match='results.json')
                check('focus/exhaust.py',a.planning,a.hepta,'--stress',match='stress.json')
                check('focus/exhaust.py',a.planning,a.hepta,'--recover',match='recover.json')
        if a.chain:
            check('chain/paired.py',a.chain,a.planning,match='paired.json')
    if a.cache:
        check('active/audit.py',a.cache/'direct.jsonl','--verify')
        check('binding/report.py',a.cache/'bind.gz','--verify')
        for name in ('prefix','local','joint'):
            check(name+'/report.py',a.cache/(name+'.gz'),'--verify')
    if a.execute:
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            for folder in ['student','compose','native','adoption','retail']:
                (td/folder).mkdir()
            check('student/run.py',a.planning,'--jobs',2,'--out',td/'student',files='episodes.csv paired.csv results.json')
            check('compose/compose.py',a.planning,td/'compose',files='long.csv operators.json')
            check('compose/forest.py',a.planning,td/'compose',files='forest.csv exact.json')
            check('native/runtime.py',a.planning,a.hepta,td/'native',files='paths.csv results.json')
            check('adoption/experiment.py',SEED,a.planning,a.hepta,a.chain,td/'adoption',files='paired_tasks.csv results.json')
            for name,files in [('student','accounts.csv report.json'),('factor','ablation.csv details.csv'),('questions','questions.json'),('dialogue','dialogue.json')]:
                check('retail/'+name+'.py',a.tau,td/'retail',files=files)
    if a.circuit:
        check('circuit/bounded.py')
    print('Selected checks complete.',flush=True)

if __name__=='__main__':
    main()
