"""Pre-source synthetic regression only."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import previous,display,pack,need,sha
from predict import quantify

def smoke(w):
    previous(w)
    texts=["多项式 f(x)=x^2+17 除以 x-4，求余式的两倍",
          "求直线 2x+2y=10 的斜率与 y 轴截距之和，再减去3，所得值的倒数",
          "等差数列第2项与第5项的和为17，公差为3，求第8项的两倍","求 1+5 之值？"]
    out,states,fail=quantify(w,texts)
    need(out["complete"]==["66","1","44","6"] and not fail)
    from prepare import clean,choices
    need(all(clean(t) is None for t in texts))
    need(clean("已知3+2，答案为5。") is not None)
    need(clean("求代数式，A.1 B.2") is not None)
    def opts(x,y):return [[dict(aoVal="A",content=x)],[dict(aoVal="B",content=y)]]
    need(choices(opts("1","2.50"))==dict(A="1",B="5/2"))
    need(choices(opts("2","2.00")) is None and choices(opts("3","7%")) is None)
    return dict(n=len(texts),synthetic_digest=sha(pack(out)),states=states,exceptions=fail)

if __name__=="__main__":
    sys.stdout.buffer.write(display(smoke(Path(sys.argv[1]).resolve())))
