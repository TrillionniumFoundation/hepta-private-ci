"""Post-freeze check for direct leakage through the operand signature."""
from pathlib import Path
import argparse
import re
from operand import (register, verified, features, events, unpack, load, ROOT, OPS, check)


def check_masks(folder):
    panel=load(ROOT/'data/events.json')
    side=unpack(ROOT/'data/features.npz',{k:v for k,v in panel.items() if v})
    known=iter(side)
    total=0
    for name,h,n in register()['files']:
        text=verified(folder,name,h,n).decode()
        try:
            rows=events(text)
        except ValueError:
            check(panel[name] is None,'unsupported')
            continue
        check(rows==panel[name],'raw data')
        if not rows:
            continue
        prior,x=next(known)
        check(rows==prior and features(text,rows)==x,'operand definitions')
        def rotate(match):
            k=OPS.index(match.group(1))
            return 'compare.'+OPS[(k+1)%len(OPS)]
        perturbed=re.sub(r'compare\.(eq|ne|lt|ge|gt|le)\b',rotate,text)
        masked=events(perturbed)
        check(len(masked)==len(rows) and all(a[:2]==b[:2] and a[2]!=b[2] for a,b in
                                              zip(masked,rows,strict=True)),'key shift')
        check(features(perturbed,masked)==x,'features encode target')
        total+=len(rows)
    return total


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    args=p.parse_args()
    print('all comparison labels rotated, identical type features and keys',check_masks(args.cache))
