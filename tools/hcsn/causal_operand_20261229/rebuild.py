"""Reproduce source features or retrieve only the frozen public large HIA slice."""
from pathlib import Path
from urllib.parse import quote
import argparse
from operand import (ROOT,REPO,REF,register,verified,check,load,source_data,pack)
from cohort import request


def retrieve(folder):
    cohort=register()
    check(cohort==load(ROOT/'sources.json'),'inventory')
    folder.mkdir(exist_ok=True)
    for name,blob,n in cohort['files']:
        p=folder/(blob+'.hepta')
        if not p.exists():
            raw=request(f'https://raw.githubusercontent.com/{REPO}/{REF}/{quote(name)}')
            with p.open('xb') as f:
                f.write(raw)
        verified(folder,name,blob,n)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('cache',type=Path)
    parser.add_argument('--source-output',type=Path)
    args=parser.parse_args()
    if args.source_output:
        pack(args.source_output,source_data(args.cache))
    else:
        retrieve(args.cache)
