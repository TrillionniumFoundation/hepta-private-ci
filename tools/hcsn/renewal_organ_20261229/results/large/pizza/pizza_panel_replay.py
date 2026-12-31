"""Use a fresh private directory. Only synthetic inputs, prior numeric weights and catalog resources."""
from pathlib import Path
import os,sys,subprocess,tempfile,hashlib,json
ROOT=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def verify(deps):
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='pizza_panel_')as name:
        d=Path(name)
        work=d/'app';work.mkdir()
        env=dict(os.environ,QT_QPA_PLATFORM='offscreen',QT_SCALE_FACTOR='1',
           XDG_RUNTIME_DIR=str(d),HOME=str(d),OPENBLAS_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
        def go(prog,*args):
            subprocess.run([sys.executable,'-I','-B',str(ROOT/('pizza_panel_'+prog+'.py')),*map(str,args)],
                           cwd=d,check=True,env=env)
        go('synth',d)
        if (d/'pizza_panel_input.json').read_bytes()!=(ROOT/'pizza_panel_input.json').read_bytes():
            raise ValueError('synthetic inputs changed')
        go('control',deps,d)
        go('wire',d)
        if (d/'mobile_blind.json').read_bytes()!=(ROOT/'pizza_panel_wire.json').read_bytes():
            raise ValueError('mobile stream changed')
        go('run',d/'packet.json','3edd91f273a04bb28985ad298a8022f22257b27c17ce7b761525f5051fe9ac75',work)
        go('score',d,work)
        q=(work/'summary.json').read_bytes()
        if q!=(ROOT/'pizza_panel_result.json').read_bytes():raise ValueError('pixel replay or aggregates changed')
        print('replayed',sha(q))
if __name__=='__main__':verify(Path(sys.argv[1]).resolve())
