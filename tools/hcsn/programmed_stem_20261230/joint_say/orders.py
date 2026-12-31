"""Force every serial order of two separate pulls and one revocation on three threads."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import itertools,threading,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sample import Portable
from delivery import announcement,CHUNK
from projection import require


def run():
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'joint_confirm_voice'))
    from combine import Session
    q=Portable()
    fixed=q.render([10,2])
    class Frozen:
        bank=q.bank
        def render(self,ids):
            require(ids==[10,2])
            return fixed
    class Fixture:
        def read(self,a,b):return a if a==b else -1
    s=Session(Fixture())
    data=fixed.tobytes()
    frames=[data[i:i+2*CHUNK] for i in range(0,len(data),2*CHUNK)]
    counts={0:0,1:0,2:0}
    checked=0
    with ThreadPoolExecutor(max_workers=3) as pool:
        for depth in [0,5,16,25,37,len(frames)-1]:
            for order in itertools.permutations('ABW'):
                t=s.begin()
                s.offer((t,2),(t,2))
                c=announcement(s,t,s.rev,Frozen())
                require([next(c) for _ in range(depth)]==frames[:depth])
                start=threading.Barrier(3,timeout=10)
                switches=[threading.Event() for i in range(4)]
                switches[0].set()
                def operate(name):
                    i=order.index(name)
                    start.wait()
                    require(switches[i].wait(timeout=10))
                    result=s.withdraw(t)['status'] if name=='W' else next(c,None)
                    switches[i+1].set()
                    return result
                jobs={x:pool.submit(operate,x) for x in 'ABW'}
                sequence=[jobs[k].result() for k in order]
                j=order.index('W')
                prior=frames[depth:depth+j]
                require(sequence[:j]==prior+[None]*(j-len(prior)))
                require(sequence[j]=='withdrawn' and sequence[j+1:]==[None]*(2-j))
                require(next(c,None) is None)
                counts[len(prior)]+=1
                checked+=1
    return dict(ordered_schedules=checked,prior_pulls=counts,stale=0)

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
