"""Check locked sources, then reproduce receipts without replacing any file."""
from contextlib import redirect_stdout
from hashlib import sha256
import argparse
import io
import json
from pathlib import Path
import runpy
import sys

ROOT=Path(__file__).resolve().parent
ENGINE=ROOT.parent
LOCKS={
    'LOCK':(ENGINE,'85339160e7134b61598802d462bba398ba72846f64bff69fc036ebcf4b655730'),
    'GUARD_LOCK':(ROOT,'a56b5e759021a968825e61987eb7a32aa00a7d55262cb6b3bbcc5601edc9a946'),
    'FINAL_LOCK':(ROOT,'6ea2dd9544c01bae8fdc59256fe47fc530d09a244e266f58105f372cc3963b16'),
    'PAIR_LOCK':(ENGINE,'fbf7bb4041390bbd3de172c15bb63568bfb0c7260d4382def65a7c2bfb5ecd9b'),
    'BOUNDARY_LOCK':(ROOT,'f8edab7a7e23bdf1cf5e65eec5672f3bb308ef599e7dd978072f20aed5d272f0')
}
OUTPUT='f544ffc3a997da3b50b5b318923f4361a37886e9210ac574960058ab5051aba7'


def check():
    for name,(base,target) in LOCKS.items():
        raw=(ROOT/(name+'.json')).read_bytes()
        if sha256(raw).hexdigest()!=target:
            raise ValueError(name+' mismatch')
        for fn,digest in json.loads(raw)['sha256'].items():
            if sha256((base/fn).read_bytes()).hexdigest()!=digest:
                raise ValueError(fn+' mismatch')
    if sha256((ROOT/'BOUNDARY_RESULTS.json').read_bytes()).hexdigest()!=OUTPUT:
        raise ValueError('boundary results mismatch')


def replay(path,full):
    check()
    todo=[('checks','CHECKS',[]),('guard_checks','GUARD_CHECKS',[])]
    if full:
        todo += [('audit','RESULTS',[path]),('guard_audit','GUARD_RESULTS',[path])]
    todo += [('final_audit','FINAL_RESULTS',[path]),('pair_audit','PAIR_RESULTS',[path]),
             ('boundary_audit','BOUNDARY_RESULTS',[path])]
    for name,out,args in todo:
        f=ROOT/(name+'.py')
        original=sys.argv
        try:
            sys.argv=[str(f),*args]
            with redirect_stdout(io.StringIO()) as buf:
                runpy.run_path(str(f),run_name='__main__')
        finally:
            sys.argv=original
        got=buf.getvalue().encode()
        if got!=(ROOT/(out+'.json')).read_bytes():
            raise ValueError(out+' receipt mismatch')
        print(out,len(got),sha256(got).hexdigest(),flush=True)
    check()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder')
    p.add_argument('--full',action='store_true')
    a=p.parse_args()
    replay(a.folder,a.full)
