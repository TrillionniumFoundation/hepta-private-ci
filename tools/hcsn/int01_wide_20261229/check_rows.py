"""Verify all fifteen physical HIA patch identities and their shared correction, without NumPy."""
from pathlib import Path
import argparse
import json
import struct

from readonly import Q,parent_values,trunc,sha,need,canonical,OUT
from normalize import BRIDGE,checked


def inspect(repo,label):
    item=json.loads((OUT/f'READ_{label}.json').read_bytes())
    bridge=json.loads(checked(repo/'research/hcsn_int01_20261229/BRIDGE.json',BRIDGE))
    orig=next(row for row in bridge['results'] if row['size']==item['size'])
    n=item['width']
    raw=parent_values(n)
    a=[round(w*Q) for w in raw]
    delta=item['ternary']
    need(len(delta)==n and len(orig['candidates'])==5,'profile')
    # HIA input uses signed i64, bounded here even before final cancellation.
    bound=8*Q*(sum(map(abs,a))+sum(map(abs,delta)))+Q*Q//2
    results=[]
    signed=[]
    for s,patch in enumerate(orig['candidates']):
        content=struct.pack('<'+'f'*(n+1),*[value/2 for value in raw],(4+s)/12)
        need(s==patch['successes'] and sha(content)==patch['patch_sha256'],'candidate identity')
        coeff=[round(value*Q) for value, in struct.iter_unpack('<f',content)]
        need([2*c-z for c,z in zip(coeff,a)]==delta,'common residual')
        b=coeff[-1]
        need(bound+abs(2*b-Q//2)*Q<2**63,'bounded correction')
        for amplitude in [-8*Q,-Q,-1,0,1,Q,8*Q]:
            for alt in [False,True]:
                x=[amplitude*(-1 if alt and i%2 else 1) for i in range(n)]
                u=sum(y*t for y,t in zip(a,x))+Q*Q//2
                w=sum(y*t for y,t in zip(delta,x))
                v=sum(y*t for y,t in zip(coeff,x))+b*Q
                need(2*v==u+w+(2*b-Q//2)*Q,'independent synthetic projection')
                if s==3:
                    signed.append([u,w,v,trunc(v,Q)])
        # Cross-check against direct row for anti-aligned hidden coordinates.
        for polarity in [-1,1]:
            x=[polarity*Q*(1 if u>0 else -1 if u<0 else 0) for u in a]
            u=sum(v*h for v,h in zip(a,x))+Q*Q//2
            v=sum(v*h for v,h in zip(coeff,x))+b*Q
            w=sum(v*h for v,h in zip(delta,x))
            need(2*v==u+w+(2*b-Q//2)*Q,'correlated signs')
        results.append(dict(successes=s,patch_sha256=sha(content),bias_q24=b))
    return dict(size=item['size'],checked=results,common_nonzero_terms=sum(x!=0 for x in delta),
                synthetic_projections=16*len(results),signed_result_sha256=sha(canonical(signed)),
                projected_coefficients=5*(n+1))


def verify(repo,native):
    report={}
    for k in ['SMALL','HALF','ONE']:
        a=inspect(repo,k)
        need(a['signed_result_sha256']==native['observed'][k]['signed_result_sha256'],'native signed probes')
        report[k]=a
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,json.loads((OUT/'NATIVE.json').read_bytes())),indent=2))
