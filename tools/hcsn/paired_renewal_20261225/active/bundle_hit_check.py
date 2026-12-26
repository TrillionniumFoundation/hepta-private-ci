"""Replay all GPU price/inverse kernels with CPU-only independent resolvent validation."""

from pathlib import Path
import hashlib
from bundle_hit import build

PRIOR = "bf4a4503fa234c62ff0cba2bef3d2e9749ae01a01ba7528ff359c6252227e624"


def checked():
    src = build()
    assert hashlib.sha256(src.encode()).hexdigest() == PRIOR
    before = "ref = matrix(mu[:m], s[:m], b[:m], w[:m])"
    after = (
        "ref = matrix(mu[:m].cpu(), s[:m].cpu(), b[:m].cpu(), w[:m].cpu()).to(device)"
    )
    assert src.count(before) == 1
    src = src.replace(before, after)
    snippet = Path("hit_scale.py").read_text().split("def run(")[0]
    add = f"install('hit_scale',{snippet!r})\n"
    add += """from hit_precision import sample,digest,assess,moments,rates,sync
from hit_scale import quote,unit,read,quantize,inverse
out['check_device']='cpu'
for r in out['rows']:
    n,kind=r['n'],r['kind']
    raw=sample(n,r['size'],kind)
    assert [digest(x) for x in raw]==r['hash']
    mu,s,b,w=[x.cuda() for x in raw]
    stamp=sync('cuda')
    h=moments(rates(mu,s,b,n),w)[0]
    for scheme in ['log','odds']:
        p=quote(unit(h,scheme))
        r[scheme]={}
        for bits in (None,16,24):
            v=read(quantize(p,bits))
            r[scheme][str(bits)]=assess(inverse(v,scheme),w,mu,s,b,kind=='center')
    r['extra_seconds']=sync('cuda')-stamp
out['peak']=int(torch.cuda.max_memory_allocated())
assert 0<out['peak']<8*1024**3
"""
    src = src.replace("Path('pairhit_cuda.json')", add + "Path('pairhit_check.json')")
    compile(src, "replay_hit.py", "exec")
    assert len(src.encode()) < 256 * 1024
    return src


if __name__ == "__main__":
    print(checked(), end="")
