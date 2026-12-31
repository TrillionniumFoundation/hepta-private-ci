"""Three routes chosen by signal statistics on a disjoint set of phrase strings."""
from collections import Counter
import json
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cases import DEV,TEST,NOVEL,condition,stamp,REGISTER,UNSEEN,text,synth
from adaptive import landscape,Routing

NEW=[tuple(map(int,b)) for b in '01 10 23 32 45 54 67 78 89 98 214 412 569 965'.split()]
NEW+=[(10+j,*map(int,t)) for j,t in enumerate(('8','2','6','07','49','55'))]
assert len(set(NEW))==20 and not set(NEW).intersection(DEV+TEST+NOVEL)
PROBES=('clean','white6','burst3','gust5')


def gust(x,seed):
    rng=np.random.default_rng(seed)
    t=np.arange(len(x))/8000
    length=rng.uniform(.14,.29)
    centers=np.arange(rng.uniform(0,length),t[-1]+length,length)
    amplitude=np.maximum(0,np.cos(2*np.pi*(t[:,None]-centers)/(2*length)))
    amplitude[np.abs(t[:,None]-centers)>length/2]=0
    env=.24+(amplitude**4)@rng.uniform(.6,2,len(centers))
    z=env*rng.standard_normal(len(x))
    mixed=x+z*np.linalg.norm(x.astype('f8'))/np.linalg.norm(z)*10**(-5/20)
    return np.rint(mixed).clip(-32768,32767).astype('<i2')


def run(image):
    head=Routing(image)
    result={}
    for i,voices in enumerate((REGISTER,UNSEEN)):
        table={k:dict(routes=Counter(),errors=[]) for k in PROBES}
        originals=[]
        for j,v in enumerate(voices):
            for n,t in enumerate(NEW):
                x=synth(v,text(t))
                originals.append(x)
                for f,k in enumerate(PROBES):
                    seed=280130+i*10000+j*1000+f*100+n
                    y=gust(x,seed) if k=='gust5' else condition(x,k,seed)
                    route,z=landscape(y)
                    first=head.v1.hear(y)
                    second=head.v2.hear(y)
                    switch=first if route=='lowFloor' else second
                    adaptive=head.v2.hear(z) if route=='changing' else switch
                    assert n or adaptive==head.hear(y.copy())
                    row=table[k]
                    row['routes'][route]+=1
                    for name,record in [('v1',first),('v2',second),('switch',switch),('adaptive',adaptive)]:
                        pred=' '.join(record['words'])
                        key='refused' if not pred else 'correct' if pred==text(t) else 'wrong'
                        count=row.setdefault(name,Counter(correct=0,wrong=0,refused=0))
                        count[key]+=1
                        if name=='adaptive' and key=='wrong':
                            row['errors'].append([text(t),pred])
        result['novel' if i else 'enrolled']=dict(single=table,n=2*len(NEW),sources=stamp(originals))
    return result


if __name__=='__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=1))
