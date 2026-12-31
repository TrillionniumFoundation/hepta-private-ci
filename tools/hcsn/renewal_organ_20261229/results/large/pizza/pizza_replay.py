"""Offline deterministic replay with a private throwaway output directory."""
from pathlib import Path
import sys,json,tempfile,hashlib,os,shutil,subprocess,time
ROOT=Path(__file__).resolve().parent
def replay(deps,*,test=None):
    os.umask(0o077)
    devseal='d4ca29a17ca726a1372137c242c600468cab6d1788bdc358bf82e58716e9c674'
    pre=json.loads((ROOT/'pizza_lock.json').read_bytes())
    tasks=[('pizza_dev.py',[]),('pizza_score.py',[]),('pizza_trial.py',['develop',str(deps)]),
           ('pizza_cross.py',['dev',devseal])]
    checks=['pizza_initial.json','pizza_development.json','pizza_lock.json','pizza_dev_seal.json','pizza_dev_score.json','pizza_dev_cross.json']
    if test:
        tasks.extend([('pizza_trial.py',['predict',str(deps)]),('pizza_trial.py',['score',test]),
                      ('pizza_cross.py',['test',test])])
        checks.extend(['pizza_test_'+suffix+'.json'for suffix in ('seal','score','cross')])
    costs=[]
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='fresh-')as temp:
        p=Path(temp)
        (p/'corpus').symlink_to(ROOT/'corpus',target_is_directory=True)
        for f in list(pre['source'])+['pizza_cross.py']:
            if f not in checks:shutil.copyfile(ROOT/f,p/f)
        for script,opt in tasks:
            t=time.perf_counter()
            proc=subprocess.run([sys.executable,'-I','-B',script,*opt],cwd=p,timeout=120,capture_output=True)
            if proc.returncode:raise RuntimeError(script+' failed, '+str(proc.returncode))
            costs.append([script,round(time.perf_counter()-t,4)])
        for name in checks:
            if (p/name).read_bytes()!=(ROOT/name).read_bytes():raise ValueError('disagreement '+name)
    return dict(files=len(checks),stages=costs)

if __name__=='__main__':
    print(json.dumps(replay(Path(sys.argv[1]).resolve(),test=sys.argv[2]if len(sys.argv)>2 else None)))
