"""Eliminate impossible one-update histories with integer interval intersections.
A surviving interval is NOT evidence that no sample was missed.
"""
from hashlib import sha256
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from temporal_decode import T,Q,vector,need
H,L=1<<61,1<<37


def box(observed,eps):
    return max(0,observed-eps)*L,min(H,(observed+eps+1)*L-1)


def intersect(start,stop,c,b):
    # c*d >= b. Python // also floors negative operands.
    if c>0:return max(start,-((-b)//c)),stop
    if c<0:return start,min(stop,b//c)
    return (start,stop) if b<=0 else (1,0)


def possible(x,y,dt,eps=0,jitter=0):
    """Candidate -> inclusive integer durations, relaxing reachability to input boxes."""
    need(type(eps) is int and eps>=0 and type(jitter) is int and jitter>=0
         and type(dt) is int and dt>0,'arguments')
    before=vector(x,eps)
    after=vector(y,eps)
    intervals={}
    for j in range(8):
        start=max(1,dt-jitter)
        stop=dt+jitter
        for i,(a,b) in enumerate(zip(before,after)):
            low,high=box(a,eps)
            small,large=box(b,eps)
            target=H if i==j else 0
            start,stop=intersect(start,stop,target-small,T*(small-high))
            start,stop=intersect(start,stop,large+1-target,T*(low-large-1)+1)
            if start>stop:break
        if start<=stop:intervals[j]=(start,stop)
    return intervals


def direct(x,y,d,e,j):
    # Independent inversion of the Q61 input interval at a fixed d.
    for i,(a,b) in enumerate(zip(x,y)):
        low,high=box(a,e)
        small,large=box(b,e)
        push=d*H*int(i==j)
        lo=((T+d)*small-push+T-1)//T
        hi=((T+d)*(large+1)-push-1)//T
        if max(low,lo)>min(high,hi):return False
    return True


def main():
    import temporal_cases as gen
    import temporal_eval as ev
    spec=ev.verify()
    report={}
    tested=0
    for name in spec['suites']:
        num=excluded=wrong_last=0
        for x,y,dt,e,jitter,last,n in gen.generate(name):
            got=possible(x,y,dt,e,jitter)
            num+=1
            excluded+=not got
            if got and (last not in got):wrong_last+=1
            if n==1:need(last in got,'false elimination')
            for d in range(max(1,dt-jitter),dt+jitter+1):
                for j in range(8):
                    tested+=1
                    row=got.get(j,(1,0))
                    need((row[0]<=d<=row[1])==direct(x,y,d,e,j),'interval inversion')
        report[name]=dict(n=num,single_impossible=excluded,compatible_with_single=num-excluded,
                         compatible_but_wrong_last=wrong_last)
    x=gen.read(gen.start(0))
    y=gen.read(gen.tick(gen.start(0),1,1))
    need(possible(x,y,1)=={1:(1,1)} and possible(x,y,2)=={},'short ambiguity')
    z=gen.read(gen.tick(gen.start(0),2381,1))
    need(possible(x,z,2381)=={1:(2381,2381)},'exact same visible state')
    return dict(suites=report,direct_checks=tested,service_actions=0,
                program=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
