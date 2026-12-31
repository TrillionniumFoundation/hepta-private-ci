"""Synthetic, deliberately out-of-grammar stress cases after broad-panel scoring."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from quantity_bridge import Cell,image
from quantity_symbolic.field import image as fields
from quantity_symbolic.exact import need

def probes():
    for k in range(2,12):
        yield "remainder",f"多项式 f(x)=x^2+{k} 除以 x-{k}，求余式",F(k*k+k)
        yield "slope",f"求直线 {k}x+2y={3*k} 的斜率与 y 轴截距之和",F(k)

def stress():
    model,plain=Cell(fields(),image()),Cell(None,None)
    tallies={}
    for op,text,answer in probes():
        for name,tail,expected in (("core","",answer),("twice","的两倍",2*answer),
                                   ("negate","的相反数",-answer),("inverse","的倒数",1/answer)):
            prompt=text+tail+"。"
            value=model.answer(prompt)
            need(value==plain.answer(prompt))
            if name=="core":need(value==str(answer))
            z="abstain" if value is None else "hit" if value==str(expected) else "miss"
            tallies.setdefault(op+"_"+name,Counter())[z]+=1
    return dict(after_results=True,groups=tallies,
                total=sum(sum(c.values()) for c in tallies.values()))

if __name__=="__main__":
    print(json.dumps(stress(),indent=2,sort_keys=True))
