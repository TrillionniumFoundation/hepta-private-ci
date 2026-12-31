"""Reproduce in a private scratch copy. Keep only aggregate files after successful or failed execution."""
from pathlib import Path
import sys,hashlib,json,tempfile,os,subprocess,shutil
ROOT=Path(__file__).resolve().parent
FIT='c7f3f29554e4b315ef4731594d41d1e9c14857de6507fd111b45797f665e4dfa'
SEAL='cac7180c0c7208e47cb4b1455b3bd9a9d7ea323e1cb0e4be83dcad0f1acd2dc5'
STAGES=('pizza_auto_inputs','pizza_autofit','pizza_autoseal','pizza_autoscore',
        'pizza_autohuman','pizza_autoflip','pizza_autopost','pizza_autoplus','pizza_autoport')
def execute(corpus,deps):
    os.umask(0o077)
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    corpus=Path(corpus).resolve();deps=Path(deps).resolve()
    with tempfile.TemporaryDirectory(prefix='pizza_auto_')as scratch:
        e=Path(scratch)/'editor';q=Path(scratch)/'evaluator'
        for folder in [e,q]:
            folder.mkdir()
            shutil.copy(ROOT/'pizza_blobs.json',folder)
        for name in 'pizza_machine.py pizza_scope.py pizza_hia.py pizza_hia_gen.py pizza_executor.hepta compiler.json pizza_fetch.py pizza_autolex.py PIZZA_AUTO_PLAN_ZH.md pizza_auto_plan.json pizza_autorun.py pizza_autohuman.py pizza_autopost.py pizza_autoplus.py pizza_autoport.py'.split():
            shutil.copy(ROOT/name,e/name)
        (e/'corpus/utils/catalogs').mkdir(parents=True)
        for n,_,_ in json.loads((e/'pizza_blobs.json').read_bytes())['blobs']:
            if n.startswith('utils/catalogs/') and n.endswith('.txt'):
                shutil.copy(corpus/n,e/'corpus'/n)
        (q/'corpus/data').mkdir(parents=True)
        shutil.copy(corpus/'data/PIZZA_dev.json',q/'corpus/data/PIZZA_dev.json')
        for name in ['pizza_autogram.py','pizza_autojudge.py','pizza_autoflip.py']:
            shutil.copy(ROOT/name,q/name)
        def run(folder,name,*args):
            subprocess.run([sys.executable,'-I','-B',str(folder/(name+'.py')),*map(str,args)],
                           cwd=folder,env=env,check=True,stdout=subprocess.DEVNULL)
        def check(part):
            generated=(q/(STAGES[part]+'.json')).read_bytes()
            expected=(ROOT/(STAGES[part]+'.json')).read_bytes()
            if expected!=generated:raise ValueError('different result '+STAGES[part])
            return hashlib.sha256(generated).hexdigest()
        run(q,'pizza_autogram',q);check(0)
        run(e,'pizza_autorun','adapt',q)
        if check(1)!=FIT:raise ValueError('wrong generation')
        run(e,'pizza_autorun','predict',q,FIT,deps)
        if check(2)!=SEAL:raise ValueError('wrong prediction')
        run(q,'pizza_autojudge',q);check(3)
        run(e,'pizza_autohuman',q);check(4)
        run(q,'pizza_autoflip',q);check(5)
        run(e,'pizza_autopost',q);check(6)
        run(e,'pizza_autoplus',q);check(7)
        run(e,'pizza_autoport',q);check(8)
        return {part:check(i)for i,part in enumerate(STAGES)}
if __name__=='__main__':print(json.dumps(execute(*sys.argv[1:]),sort_keys=True))
