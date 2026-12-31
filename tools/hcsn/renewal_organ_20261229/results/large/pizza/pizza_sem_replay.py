"""Offline replay. Only the independent synthetic generator writes task labels."""
import tempfile,os,sys,json,subprocess,shutil,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def sha(x):return hashlib.sha256(x).hexdigest()
def replay(deps,screen=True):
    os.umask(0o077)
    p=(ROOT/'pizza_sem_plan.json').read_bytes()
    if sha(p)!='586cc243d3c331a533008e4dafe97785edbd4171ca460881f7c5e82e6445b80f':raise ValueError('plan')
    plan=json.loads(p)
    with tempfile.TemporaryDirectory(prefix='pizza_sem_repro_')as tmp:
        root=Path(tmp)
        qa=root/'qa';engine=root/'engine';out=root/'output'
        qa.mkdir();engine.mkdir();out.mkdir()
        env=dict(os.environ,HOME=tmp,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
                 XDG_RUNTIME_DIR=tmp,QT_QPA_PLATFORM='offscreen',CUDA_VISIBLE_DEVICES='')
        for side,names in ((qa,plan['qa']),(engine,plan['engine'])):
            for name,h in names.items():
                if sha((ROOT/name).read_bytes())!=h:raise ValueError('dependency '+name)
                shutil.copy(ROOT/name,side/name)
        for stage in ('train','forward','extra','ui'):
            shutil.copy(ROOT/('pizza_sem_'+stage+'.py'),engine)
        for stage in ('source','judge','check','limits'):
            shutil.copy(ROOT/('pizza_sem_'+stage+'.py'),qa)
        shutil.copy(ROOT/'pizza_sem_plan.json',engine)
        if screen:
            for n in ['pizza_panel.py','pizza_panel_reader.py','pizza_panel_input.json','pizza_panel_run.py']:shutil.copy(ROOT/n,engine)
        (engine/'corpus/utils/catalogs').mkdir(parents=True)
        meta=json.loads((ROOT/'pizza_blobs.json').read_bytes())
        for name,_,_ in meta['blobs']:
            if name.startswith('utils/catalogs/')and name.endswith('.txt'):
                shutil.copy(ROOT/'corpus'/name,engine/'corpus'/name)
        def stage(place,process,record,*args):
            subprocess.run([sys.executable,'-I','-B',str(place/('pizza_sem_'+process+'.py')),str(out),*args],
                           cwd=place,stdout=subprocess.DEVNULL,check=True,env=env)
            f='pizza_sem_'+record+'.json'
            value=(out/f).read_bytes()
            if (ROOT/f).read_bytes()!=value:raise ValueError('mismatch '+f)
            print(f,sha(value),flush=True)
        stage(qa,'source','input')
        stage(engine,'train','books')
        stage(engine,'forward','seal',deps)
        stage(qa,'judge','result')
        stage(engine,'extra','extra',deps)
        stage(qa,'check','check')
        stage(qa,'limits','limits')
        if screen:stage(engine,'ui','ui',deps)
if __name__=='__main__':replay(str(Path(sys.argv[1]).resolve()),'--no-ui'not in sys.argv)
