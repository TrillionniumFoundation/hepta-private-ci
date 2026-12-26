"""Cross-check all 18 outputs of the previous exposed panel before any new draws."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import tempfile
from fractions import Fraction as F
from ..causal.tree import expand,cut
from ..reproduce import require,read
from ..shared.fit import safe
from ..shared.train import HERE as SHARED,parse,save,train
from .score import evaluations

HERE = Path(__file__).parent


@contextmanager
def models(a):
    with tempfile.TemporaryDirectory(dir=a.out) as tmp:
        lock,clock,assets = train(a,Path(tmp))
        require(lock==read(SHARED,"lock.json"),"eight model lock")
        yield assets,clock


def previous(impl):
    return impl.w.sample(int((SHARED/"seed.txt").read_text(),16),256,"shared")


def replay(assets):
    ctx,actor,own,_,model,extra,actors,impl,_ = assets
    w = impl.w
    old = read(SHARED,"results.json")
    items = previous(impl)
    trees = []
    seal = sha256()
    for p in items:
        bundle = {k:expand(ctx,v,p)[0] for k,v in dict(e6=actor,**actors).items()}
        bundle["cut"] = cut(bundle["e6"])
        for k in actors:
            bundle[k+"_safe"] = bundle[k] if safe(bundle["e6"],bundle[k]) else bundle["e6"]
        seal.update(impl.context.canonical([p,bundle]).encode())
        trees.append(bundle)
    require(seal.hexdigest()==old["trace"],"decision digest")
    independent = impl.context.load_independent(extra,model["n_grid"])
    fields = 0
    for name,law in zip(("learned","independent"),(own,independent),strict=True):
        groups = [evaluations(ctx,p,law,model,bundle) for p,bundle in zip(items,trees,strict=True)]
        for k in groups[0]:
            point = w.pool([row[k] for row in groups],F(1))
            measured = {key:float(v) for key,v in point.items()}
            before = old["metrics"][name]
            require(measured==before["point"][k],"pooled summary "+k)
            up = sum(r[k]["mean"]>r["e6"]["mean"] for r in groups)
            down = sum(r[k]["mean"]<r["e6"]["mean"] for r in groups)
            require(dict(worse=down,better=up)==before["mean_change"][k],"counts "+k)
            fields += len(point)+2
    return dict(worlds=len(items),arms=len(trees[0]),laws=2,fields=fields,
                trace=seal.hexdigest(),previous_sha256=sha256((SHARED/"results.json").read_bytes()).hexdigest())


if __name__=="__main__":
    args = parse()
    with models(args) as (assets,_):
        save(args.out,"exposed.json",replay(assets))
