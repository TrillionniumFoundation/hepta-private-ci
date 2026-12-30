"""Link one terminal per simulator episode via the exact R13 archive order and task identity."""
from pathlib import Path
import gzip
import hashlib
import json
import subprocess
import sys

D = Path(__file__).resolve().parent
BASE = D.parents[1]/'decentralized-cell-learning-r13-20261212'
PIN = 'd92229001ad574251e4696545abcae1e74c3edaf'


def extract(repo):
    index = json.loads((BASE/'organic/archive.json').read_text())['archives']
    split = json.loads(gzip.decompress((BASE/'organic/split.json.gz').read_bytes()))
    panel = json.loads((D.parent/'outcome/panel.json').read_text())['tasks']
    out = {}
    seen = set()
    for key,meta in index.items():
        domain,arm = key.split('_')
        raw = subprocess.check_output(['git','-C',repo,'show',PIN+':'+meta['path']])
        assert hashlib.sha256(raw).hexdigest() == meta['sha256']
        rows = [r for r in split if r[:2] == [domain,arm]]
        for r,e in zip(rows,json.loads(raw)['simulations'],strict=True):
            _,_,g,q,_,b,n,_ = r
            assert panel[q]['group']==g
            a = int(e['reward_info']['reward'])
            t = sum(m['role']=='assistant' for m in e['messages'])
            assert [a,t]==panel[q]['results'][arm][e['trial']]
            seen.add((q,arm,e['trial']))
            assert b+n-1 not in out
            out[b+n-1] = (b,a,min(t,64))
    assert len(seen)==len(out)==2624
    return ''.join(f'{i},{b},{a},{n}\n' for i,(b,a,n) in sorted(out.items()))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    print(extract(sys.argv[1]),end='')
