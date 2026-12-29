"""Additional retrospective checks on raw comparison masks and backward references."""
from history import load,HERE,verified,register,check,unpack,features,events
from extract import OPS
from pathlib import Path
import argparse
import re


def verify(raw):
    panel=load(HERE/'data/events.json')
    records=iter(unpack(HERE/'data/features.npz',{k:v for k,v in panel.items() if v}))
    n=0
    for name,h,size in register()['files']:
        text=verified(raw,name,h,size).decode()
        try:
            rows=events(text)
        except ValueError:
            check(panel[name] is None,'invalid')
            continue
        check(rows==panel[name],'unmodified events')
        if not rows:
            continue
        expected,side=next(records)
        check(expected==rows and features(text,rows)==side,'stored features')
        def replace(m):
            return 'compare.'+OPS[(1+OPS.index(m.group(1)))%len(OPS)]
        modified=re.sub(r'compare\.(eq|ne|lt|ge|gt|le)\b',replace,text)
        shuffled=events(modified)
        check(len(shuffled)==len(expected) and all(a[:2]==b[:2] and a[2]!=b[2] for a,b in
              zip(expected,shuffled,strict=True)),'comparison mask')
        check(features(modified,shuffled)==side,'signature')
        n+=len(rows)
    print('unchanged keys and operand signatures after label rotation',n)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    verify(p.parse_args().cache)

