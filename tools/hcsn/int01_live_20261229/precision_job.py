"""Build an independent numerical reproduction with the same worker and no answer fields."""
import argparse
import base64
import lzma
from pathlib import Path
from build_peer import HERE,SIZES,build,sha,need
from live_job import input_plan


def make(repo,assets,size):
    worker,ids=build(repo,assets,size)
    plan=input_plan(repo,size,worker,ids)
    src=(HERE/'precision.py').read_text()
    for k,b in [('worker',worker),('plan',plan)]:
        src+='\n'+k+'=lzma.decompress(base64.b85decode('+repr(base64.b85encode(lzma.compress(b)))+'))\n'
        src+='validate(sha256('+k+').hexdigest()=='+repr(sha(b))+',\'transport\')\n'
    src+='print(json.dumps(precision(worker,plan),sort_keys=True,separators=(",",":")))\n'
    compile(src,'separate-numeric-reproduction','exec')
    return src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    p.add_argument('size',choices=SIZES)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    raw=make(a.repo,a.assets,a.size)
    with a.output.open('xb') as f:
        f.write(raw)
    print(len(raw),sha(raw))
