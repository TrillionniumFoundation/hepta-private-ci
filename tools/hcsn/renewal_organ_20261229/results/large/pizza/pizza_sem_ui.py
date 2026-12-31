"""Optional replay of the old synthetic development screen, never a new semantic holdout."""
from pathlib import Path
import sys,os,hashlib,subprocess,json,tempfile
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import pizza_sem_guard as g
from pizza_sem_train import data,read,sha,write
from pizza_sem_forward import FIT
from pizza_panel_control import run as make
def trial(d,deps):
    fit=read(d/'pizza_sem_books.json',FIT)
    books=read(d/'output/books.json',fit['pinned'])
    trusted={'A':books['A']}
    packet=make(deps)
    ref=sha(data(packet))
    if ref!='3edd91f273a04bb28985ad298a8022f22257b27c17ce7b761525f5051fe9ac75':
        raise ValueError('old packet')
    held={}
    for arm,obj in packet['arms'].items():
        if arm=='rows_only':continue
        rejected=0
        for row in obj['items']:
            x={'text':row['text'],'focus':row['focus']}
            proposal=row['output']
            if g.guard_by_source(trusted,'B',x,proposal)is not None:raise ValueError('unbound realm')
            accepted=g.guard_by_source(trusted,'A',x,proposal)
            rejected+=int(accepted is None and proposal is not None)
            row['output']=accepted
        held[arm]=rejected
    with tempfile.TemporaryDirectory(prefix='pizza_sem_demo_')as tmp:
        folder=Path(tmp)
        pin=write(folder/'guarded.json',packet)
        proc=subprocess.run([sys.executable,'-I','-B',str(ROOT/'pizza_panel_run.py'),str(folder/'guarded.json'),pin,str(folder)],
            check=True,cwd=folder,capture_output=True,text=True,env=dict(os.environ,HOME=tmp,XDG_RUNTIME_DIR=tmp,QT_QPA_PLATFORM='offscreen'))
        result=read(folder/'visible.json',proc.stdout.strip())
        if result['packet']!=pin:raise ValueError('UI receipt')
    return dict(program=sha(Path(__file__).read_bytes()),old=ref,guarded=pin,blocked=held,
          arm_outputs={name:{'blank':sum(not row['saved']for row in seq),'draft':sum(row['saved']for row in seq),
                              'restored':sum(row['empty']for row in seq)}for name,seq in result['observations'].items()},
          local_input='prior 54 synthetic development items only',counts=result['tests'],same_parent=result['observations']['parent']==result['observations']['undo'],
          captures=result['captures'],sha=proc.stdout.strip())
if __name__=='__main__':
    os.umask(0o077)
    work=Path(sys.argv[1])
    stats=trial(work,sys.argv[2])
    print(write(work/'pizza_sem_ui.json',stats),stats)
