"""Construct a fixed public Actions panel from minimized metadata."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

REPOS = (
    'pytorch/pytorch',
    'huggingface/transformers',
    'jax-ml/jax',
    'apache/arrow',
    'apache/spark',
    'dask/dask',
    'pola-rs/polars',
    'pydantic/pydantic',
    'pytest-dev/pytest',
    'fastapi/fastapi',
    'astral-sh/ruff',
    'astral-sh/uv',
    'psf/requests',
    'encode/httpx',
    'scikit-image/scikit-image',
    'sympy/sympy',
    'ipython/ipython',
    'jupyterlab/jupyterlab',
    'pydata/xarray',
    'pypa/pip',
)
PAGES = 8


def select(records):
    panel = []
    for repo in REPOS:
        unique = {}
        for request in records[repo]:
            for event in request:
                unique.setdefault(event[0],event)
        by_workflow = defaultdict(list)
        for rid,wid,t,conclusion in unique.values():
            if conclusion in ['success','failure']:
                by_workflow[wid].append((t,rid,int(conclusion=='success')))
        ordered = []
        for wid,rows in by_workflow.items():
            counts = Counter(x[0] for x in rows)
            keep = sorted(x for x in rows if counts[x[0]]==1)
            if len(keep)>=48:
                ordered.append((-len(keep),wid,keep))
        for _,wid,rows in sorted(ordered)[:2]:
            t,r,y = zip(*rows[-128:])
            panel.append(dict(repo=repo,workflow=wid,t=list(t),run_ids=list(r),y=list(y)))
    return panel


if __name__=='__main__':
    records = json.loads(Path(sys.argv[1]).read_bytes())
    print(json.dumps(select(records),separators=(',',':')))
