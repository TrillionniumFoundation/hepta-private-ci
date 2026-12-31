"""Exercise the finite branch thresholds without any recording or training data."""
import itertools,json
import numpy as np
import repair as R
import micro
from package_head import receiver
from waveform import need


def suite():
    probes=[]
    gates=[]
    expect=[]
    options=itertools.product((.35,.5),(.0,.01,.07,.14,.15,.17,-.1),(.1,.28,.38,.49,.5),
             (.12,.32,.45,.5),(11.9,12.,12.1),(2,3,4),(8.4,8.5,8.6))
    for a,g,b,c,t,n,u in options:
        z=[0.]*10
        z[6],z[8],z[0],z[9]=a,a-g,b,c
        order=sorted(range(10),key=lambda i:(-z[i],i))
        route=(order[0]==6 and z[order[0]]>z[order[1]] and 8 in order[:3]
               and z[6]-z[8]<=.15 and t>=12 and n<=2 and u>=8.5)
        probes.append(z)
        gates.append([t,n,0,0,0,u])
        expect.append(route)
    z,e,q=map(np.array,(probes,gates,expect))
    v=np.eye(10)[6]-np.eye(10)[8]
    p=np.eye(10)-np.outer(v,v)
    need(np.array_equal(p@p,np.eye(10)))
    out=dict(inputs=len(z),eligible=int(q.sum()))
    for key in ('native','small'):
        ear=receiver(key)
        if key=='native':cut,gap=(ear.reader.cfg[j]for j in ('cut','gap'))
        else:cut,gap=ear.reader.cfg[7:9]
        tally=0
        for allow in (True,False):
            d=micro.decision(z,cut,gap,allow)
            z1,d1,s=R.edit(z,d,e,ear.fields)
            need(np.array_equal(s,q))
            need(np.array_equal(z1[q],z[q]@p)and np.array_equal(z1[~q],z[~q]))
            need(np.array_equal(micro.decision(z1,cut,gap,allow),d1))
            need(np.array_equal(d<0,d1<0))
            tally+=int((d!=d1).sum())
        need(ear.hear_pcm(np.zeros(300,dtype='<i2'),8000)['digit']is None)
        need(ear.hear_wav(b'')['digit']is None)
        need(tally>0)
        out[key]=dict(changed=tally,mismatch=0)
    return out


if __name__=='__main__':
    print(json.dumps(suite(),sort_keys=True,indent=1))
