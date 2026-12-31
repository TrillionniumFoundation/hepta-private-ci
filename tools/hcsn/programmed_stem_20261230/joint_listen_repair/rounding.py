"""Diagnose the slow-window disagreement between two saturating sums."""
import sys,json,math
from pathlib import Path
import numpy as np
import repair,edges,sumcheck,offer_ready
from package_head import receiver
from waveform import need


def run(folder):
    rows=offer_ready.altered(offer_ready.collect(folder)[0],'slower')
    cfg=receiver('native').fields
    observed=[]
    for row in rows:
        fft=repair.observe(row,cfg)
        direct=sumcheck.alternate(row)
        if (fft[0]>=12)==(direct[0]>=12):continue
        p,_=edges.analyse(row)
        y=p[:,(edges.HZ>=200)&(edges.HZ<1400)].sum(1)
        start,stop=np.flatnonzero(y>=.08*y.max())[[0,-1]]
        v=y[start:stop+1]/y.max()
        n=len(row)
        u=row.astype('f8')-row.mean()
        m=math.ceil((n-200)/80)+1
        a=np.pad(u,(0,200+80*(m-1)-n))
        z=a[np.arange(m)[:,None]*80+np.arange(200)]@sumcheck.basis
        power=(z.real*z.real+z.imag*z.imag)[:,3:41].sum(1)
        j,k=np.flatnonzero(power>=.08*power.max())[[0,-1]]
        alt=power[j:k+1]/power.max()
        observed.append(dict(frame_count=[len(v),len(alt)],
            capped=[int(np.sum(v>=.1)),int(np.sum(alt>=.1))],
            fft_then_sum=float(fft[0]),sum_then_divide=float(direct[0]),
            divide_then_sum=float(math.fsum(min(10*x,1)for x in alt))))
    return dict(n=len(rows),different=observed)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
