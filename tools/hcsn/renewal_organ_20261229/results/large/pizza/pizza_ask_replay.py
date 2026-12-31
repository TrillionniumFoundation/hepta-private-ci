"""Recreate numerical records from private synthetic scratch, no user sources."""
from pathlib import Path
import sys,json,hashlib,tempfile,os,shutil,subprocess
ROOT=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def replay(deps,android=True):
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='pizza_examples_') as tmp:
        job=Path(tmp);actor=job/'actor';source=job/'simulator';out=job/'out'
        for p in [actor,source,out]:p.mkdir()
        def go(cwd,name,*args):
            subprocess.run([sys.executable,'-I','-B',str(cwd/(name+'.py')),*map(str,args)],
                         cwd=cwd,env=env,stdout=subprocess.DEVNULL,check=True)
        def check(f):
            b=(out/f).read_bytes()
            if b!=(ROOT/f).read_bytes():raise ValueError('receipt mismatch '+f)
            print(f,sha(b),flush=True)
            return sha(b)
        plan=(ROOT/'pizza_ask_plan.json').read_bytes()
        if sha(plan)!='ec60c14c3e8190d77c6cef18056ed57d04448d6cecd85cc0c1c433126b98cad9':
            raise ValueError('plan')
        for n,h in json.loads(plan)['source'].items():
            if sha((ROOT/n).read_bytes())!=h:raise ValueError(n)
            shutil.copy(ROOT/n,actor/n)
        for n in ('pizza_ask_plan.json','pizza_ask_predict.py','pizza_confirm.py'):
            shutil.copy(ROOT/n,actor/n)
        (actor/'corpus/utils/catalogs').mkdir(parents=True)
        for n,_,_ in json.loads((actor/'pizza_blobs.json').read_bytes())['blobs']:
            if n.startswith('utils/catalogs/')and n.endswith('.txt'):shutil.copy(ROOT/'corpus'/n,actor/'corpus'/n)
        for stem in ('pizza_ask','pizza_confirm'):
            for tail in ('source','score'):
                n=stem+'_'+tail+'.py';shutil.copy(ROOT/n,source/n)
        go(source,'pizza_ask_source','prepare',out)
        pin=check('pizza_ask_input.json')
        go(source,'pizza_ask_source','serve',actor,out,deps,pin)
        check('pizza_ask_seal.json')
        go(source,'pizza_ask_score',out)
        check('pizza_ask_score.json')
        go(source,'pizza_confirm_source','prepare',out,actor)
        supplement=check('pizza_confirm_plan.json')
        go(source,'pizza_confirm_source','serve',out,actor,deps,supplement)
        check('pizza_confirm_seal.json')
        go(source,'pizza_confirm_score',out,actor)
        check('pizza_confirm_score.json')
        if android:
            other=job/'support'
            other.mkdir()
            for n in ('pizza_sem_guard.py','pizza_sem_train.py','pizza_sem_forward.py','pizza_sem_plan.json',
                      'pizza_panel_wire.py','pizza_panel_wire.json','pizza_wordgate.py'):
                shutil.copy(ROOT/n,actor/n)
            for n in ('pizza_autogram.py','pizza_panel_synth.py','pizza_sem_source.py'):
                shutil.copy(ROOT/n,source/n)
            go(source,'pizza_sem_source',other)
            go(actor,'pizza_sem_train',other)
            go(actor,'pizza_wordgate',other,out)
            check('pizza_wordgate.json');check('pizza_wordgate_check.json')
if __name__=='__main__':replay(str(Path(sys.argv[1]).resolve()),'--skip-wordgate'not in sys.argv)
