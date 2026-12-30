"""Post hoc verification with perfect-label access, separate from pixel inference.

Regenerate only the published lab's synthetic boards. Predict EARLY's tap cost
from first discovery ranks and batch boundaries. Do not invoke the controller.
"""
from collections import Counter
from pathlib import Path
import json
import re

HERE = Path(__file__).resolve().parent
lens = (HERE.parent / "pixel_cell" / "Lens.java").read_text()
masks = [int(x) for x in re.findall(r"(\d+)L",lens)]
targets = re.findall(r'"(\d{4})"',lens)
assert len(masks)==12 and len(targets)==8


class Layout:
    # Replay the exact java.util.Random calls of mode 1, including rejected shapes.
    def __init__(self,seed):
        self.seed=(seed^0x5deece66d)&((1<<48)-1)
        known=masks[:]
        while len(known)<22:
            hi=self.bits(32)
            lo=self.bits(32)
            if lo >= 1<<31:
                lo-=1<<32
            x=((hi<<32)+lo)&((1<<35)-1)
            if x.bit_count()>=9 and all((x^m).bit_count()>=6 for m in known):
                known.append(x)
        self.order=list(range(12))
        self.move()

    def bits(self,k):
        self.seed=(self.seed*0x5deece66d+11)&((1<<48)-1)
        return self.seed>>(48-k)

    def index(self,n):
        while True:
            z=self.bits(31)
            if (n & (n-1)) == 0:
                return n*z>>31
            if z-z%n+n-1 < 1<<31:
                return z%n

    def move(self):
        previous=self.order[:]
        while True:
            for j in range(11,0,-1):
                k=self.index(j+1)
                self.order[j],self.order[k]=self.order[k],self.order[j]
            if self.order!=previous:
                return

    def probe_order(self):
        order=[]
        for _ in range(9):
            y=next(d for d in self.order if d<10 and d not in order)
            order.append(y)
            self.move()
            if len(order) in (4,8):
                self.move()
        return order+[next(d for d in range(10) if d not in order)]


def cost(seed,goal):
    order=Layout(seed).probe_order()
    t=min(9,max(1+order.index(int(d)) for d in set(goal)))
    complete=int(t==9)
    completed_batches=(t-1)//4
    prefix="".join(map(str,order[completed_batches*4:t]))
    reused=goal.startswith(prefix)
    clears_before_submit=completed_batches+int(not reused)
    final_digits=4-len(prefix)*int(reused)
    taps=t+clears_before_submit+final_digits+2
    return dict(n=1,probes=t,edits=t+complete,completions=complete,
                clears=clears_before_submit+1,reused=int(reused),
                saved_probes=9-t,saved_clears=3-clears_before_submit,
                saved_entries=4-final_digits,taps=taps,earlier=int(t<9),
                faster=int(taps<18))


def verify(data):
    report={}
    for group,base in data["seeds"].items():
        fixed_layout=group in ("prior","replay")
        heads=(base if isinstance(base,list) else [base]) if fixed_layout else [
            base+65537*r for r in range(8)]
        expected=Counter()
        histogram=Counter()
        for seed in heads:
            for i,target in enumerate(targets):
                c=cost(seed+31*i+1000*fixed_layout,target)
                expected.update(c)
                histogram[str(c["taps"])]+=1
        for noise in (0,1):
            bucket=data["groups"][group][f"1_{noise}_raw"]
            assert histogram==bucket["taps"]["EARLY"],(group,histogram,bucket)
            d=dict(zip(data["schema"]["counts"],bucket["counts"]["EARLY"]))
            for k in ("n","probes","edits","completions","clears","taps"):
                assert d[k]==expected[k],(group,k,d[k],expected[k])
        assert 18*expected["n"]-expected["taps"]==sum(expected[k] for k in
                        ("saved_probes","saved_clears","saved_entries"))
        report[group]=dict(totals=dict(expected),histogram=dict(histogram))
    return report


if __name__=="__main__":
    print(json.dumps(verify(json.loads((HERE/"RESULTS.json").read_text())),sort_keys=True,indent=2))
