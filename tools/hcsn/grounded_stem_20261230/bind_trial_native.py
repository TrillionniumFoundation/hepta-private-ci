"""Independent native execution of the longest balanced sign set at the largest permitted gap."""
from pathlib import Path
import hashlib,json,sys,subprocess
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bind_slow as slow
import evidence_bind_physical as e
from bind_slow import need
SEED='6379229fc8757e899c4da13e31c90a9ec9af0a99'
def run(tree,build=None):
    panel=subprocess.check_output(['node',str(Path(__file__).with_name('bind_trial.cjs')),'emit',SEED,'16384'])
    sha=hashlib.sha256(panel).hexdigest()
    need(sha=='e4555b2bcd5635fb997638f5741ba6354c865bfb75f3b085795dfc4c8cd74193','panel')
    base,native=e.make(tree,build)
    models,records=slow.chain(base)
    output=[]
    total=0
    for r in panel.splitlines()[:4]:
        events=json.loads(r)['events']
        index=[i for i,x in enumerate(events) if any(x)]
        i,j=index[-2:]
        need(len(events)-j==16384 and j-i==513,'distance')
        label=int(np.sign(sum(events[i])*sum(events[j])))
        frames=np.zeros((len(events)+1,32),dtype='<f8')
        frames[:-1,:2]=events
        frames[index,2]=1
        old=None
        for model in [base,models[-1]]:
            state=model.initial()
            trace=hashlib.sha256()
            for x in frames:
                y,state,_=model.step(x,state,native=native)
                trace.update(y[8:].tobytes())
            total+=state.cursor
            if old is None:
                old=trace.hexdigest()
                need(not np.any(y[4:8]),'empty')
            else:
                need(old==trace.hexdigest() and state.cursor==len(frames),'PRED changed')
                need(y[5]*label>y[6] and y[6]==float(slow.margin(8192)),'MEM')
                output.append(dict(label=label,prior=float(y[9]),score=float(y[5]),threshold=float(y[6]),trace=old,steps=state.cursor))
    need([r['label'] for r in output]==[1,-1,-1,1],'sign quartet')
    need(not native or native.calls==16*total,'native calls')
    return dict(seed=SEED,panel=sha,name=models[-1].identity,backend=base.backend,
                calls=native.calls if native else 0,steps=total,rows=output)
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
