"""Optional checks of frozen public inputs; never executes source programs."""
import argparse
from pathlib import Path
from urllib.parse import quote
from history import (register,verified,load,HERE,save,check,build_support,prior_contexts,REPO,REF)
from cohort import request


def collect(dest):
    profile=register()
    check(profile==load(HERE/'sources.json'),'selection')
    dest.mkdir(exist_ok=True)
    for name,b,n in profile['files']:
        path=dest/(b+'.hepta')
        if not path.exists():
            raw=request(f'https://raw.githubusercontent.com/{REPO}/{REF}/{quote(name)}')
            with path.open('xb') as f:
                f.write(raw)
        verified(dest,name,b,n)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    p.add_argument('--earlier',type=Path)
    p.add_argument('--first',type=Path)
    a=p.parse_args()
    if a.first:
        build_support(a.cache,a.first)
    elif a.earlier:
        save(a.earlier,prior_contexts(a.cache))
    else:
        collect(a.cache)
