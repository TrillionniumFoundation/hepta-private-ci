"""First-subset pruning. Use no held-out labels; compare all second choices against exhaustive."""
import sys
import time
from pathlib import Path
import json
import numpy as np
import torch
import natural as nt
from recourse import solve, conditional_choices, second_table, bits
from delivery import integrate, forecast, compress, MASK, REQUIRED
from sweep import screen


def fast(tab,prices):
    ans=screen(tab,prices)
    s=np.array(ans['S'])
    # 70 restricted entries are recomputed so the routine needs no persistent mutable cache.
    small=second_table(tab[1][s],tab[2][s],tab[4][s],772)
    choices=conditional_choices(small,8,np.arange(8),bits(8))[0]
    return ans,s[choices]


def check(tab,ix):
    # Interleave order to avoid always warming caches on the same method.
    prices=(0.,.0001,.0003)
    order=['pruned','full']
    if ix%2:
        order.reverse()
    times={}
    for method in order:
        begin=time.perf_counter()
        if method=='pruned':
            ans,t=fast(tab,prices)
        else:
            ref=solve(*tab)
            a=conditional_choices(ref['T_table'],16,ref['S'],bits(8))[0]
        times[method]=time.perf_counter()-begin
    gap=abs(ans['value']-ref['value'])
    assert ans['finished'] and gap<1.e-9
    assert np.array_equal(ans['S'],ref['S']) and np.array_equal(t,a)
    return dict(seconds=times,error=float(gap),roots=ans['considered'],four=ans['T_count'],tables_including_replay=ans['T_count']+70,
                initial_gap=ans['value']-ans['first_bound'])


@torch.inference_mode()
def main(root,folder):
    nt.configure()
    x=nt.first(root,folder,'fit')
    u=nt.mid(root,'fit',range(96))
    z=nt.reveal(root,'fit',range(96))
    pair=nt.read_pair(root,folder,nt.SEEDS[0])
    raw=nt.score_matrices(pair,x,u,z,nt.targets(root,'fit'))
    law=nt.Law(nt.features(x,u,z),raw)
    values=integrate(raw)
    rows=[]
    legal=MASK[None,:]&REQUIRED[:,None]==REQUIRED[:,None]
    for key in ('evaluation','external','replica'):
        assert all(r['sha256']==c['packet'] for r,c in nt.select_rows(root,key))
        x=nt.first(root,folder,key)
        for sp,ix in nt.group(root,key,x):
            h=nt.visible(x[0][ix],x[2][ix]).numpy()
            tab=compress(forecast(law,h,values),legal)[0]
            rows.append(dict(cohort=key,speaker=sp,**check(tab,len(rows))))
    print(json.dumps(dict(rows=rows,seed=nt.SEEDS[0]),allow_nan=False))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
