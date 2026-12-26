"""Use the pinned HIA program on actual E6 head rows. All individual cases are transient."""
import argparse
from collections import Counter
from fractions import Fraction as F
import math
from pathlib import Path
import struct
import tempfile
import time

import numpy as np

from budget159.reproduce import check, prepare, read, REV
from .replay import compare, verified, require, IMAGE, save

METHODS = ("direct_raw","adam_raw")
PACK = struct.Struct("<d")


def ordered(left,right):
    running = 0.
    for a,b in zip(left,right,strict=True):
        term = a*b
        running = running+term
    require(math.isfinite(running),"nonfinite dot")
    return running


def exact(parent,left,right):
    """A finite double has an integer numerator and a power-of-two denominator."""
    n,d = parent.as_integer_ratio()
    for (a,b),(c,e) in zip(left,right,strict=True):
        scale = b*e
        if scale>d:
            n,d = n*(scale//d)+a*c,scale
        else:
            n += a*c*(d//scale)
    return F(n,d)


def hard_case():
    # Within radius. The third component cancels the first after the small second term was lost.
    x = [1.,1.,1.]+[0.]*50
    w = [.25,2.**-56,-.25]+[0.]*50
    return w,x


class NativeBatch:
    def __init__(self,kernel,fixture,reference):
        self.kernel,self.c,self.r = kernel,fixture,reference
        self.batch,self.cost,self.count = [],Counter(),Counter()

    def accept(self,name,data,value,root):
        case = self.c.byte_case(name,"transient",data)
        expected = int.from_bytes(PACK.pack(value),"little")
        require(self.r.result_status(expected)==0,"nonfinite expected")
        if root:
            require(expected==self.r.expected(case),"exact lattice crosscheck")
            self.count["rational_cases"] += 1
        self.batch.append(dict(function=name,arguments=case["arguments"],
                               expected=self.r.observation(case,expected)))
        self.count[name] += 1
        if len(self.batch)>=448:
            self.flush()

    def verify(self,left,right,parent,root):
        require(len(left)==len(right)==53,"shape")
        dot = ordered(left,right)
        total = parent+dot
        self.accept("f64_dot53_rne",struct.pack("<106d",*left,*right),dot,root)
        self.accept("f64_add_rne",struct.pack("<dd",parent,dot),total,root)
        return dot,total

    def flush(self):
        if self.batch:
            self.cost.update(compare(self.kernel,self.batch))
            self.count["batches"] += 1
            self.batch.clear()


def winner(scores,mask):
    return max((i for i,m in enumerate(mask) if m),key=scores.__getitem__)


def record(w,world,delta,batch):
    counters = Counter()
    worst = Counter()
    lefts = delta.tolist()
    ratios = [[q.as_integer_ratio() for q in row] for row in lefts]
    decisions = w.actions(world,delta)
    all_native = bytearray()
    all_real = bytearray()
    for j,(i,_) in enumerate(world["augmented"]["keys"]):
        phi,parent = world["phi"][j],world["out"][i,:3]
        mask = world["law"]["masks"][i]
        post = world["posterior"][i]
        action,scores = w.policy.action(np,parent,0.,phi,post,mask,"direct159",delta)
        right = phi.tolist()
        denoms = [q.as_integer_ratio() for q in right]
        numpy_dots = delta@phi
        native = scores.tolist()
        actual = [F(z) for z in native]
        require(winner(native,mask)==decisions[j]==action,"reference decoder")
        for a in range(3):
            p = float(parent[a])
            dot,total = batch.verify(lefts[a],right,p,j==0)
            truth = exact(p,ratios[a],denoms)
            counters["dots"] += 1
            counters["dot_word_changes"] += int(PACK.pack(dot)!=PACK.pack(numpy_dots[a]))
            counters["score_word_changes"] += int(PACK.pack(total)!=PACK.pack(native[a+1]))
            for k,z in (("native_vs_real",total),("numpy_vs_real",native[a+1])):
                worst[k] = max(worst[k],float(abs(F(z)-truth)))
            worst["numpy_vs_native"] = max(worst["numpy_vs_native"],abs(total-native[a+1]))
            native[a+1],actual[a+1] = total,truth
        new = winner(native,mask)
        full = winner(actual,mask)
        all_native.append(new)
        all_real.append(full)
        counters["states"] += 1
        counters["action_changes"] += int(new!=action)
        counters["numpy_vs_real_action_changes"] += int(action!=full)
        counters["native_vs_real_action_changes"] += int(new!=full)
        counters["root_changes"] += int(j==0 and action!=new)
        counters["real_ties"] += int(sum(actual[a]==actual[full] and m for a,m in enumerate(mask))>1)
    counters["pmf_changes"] += int(w.evaluate(world,bytes(all_native))!=w.evaluate(world,decisions))
    counters["exact_pmf_changes"] += int(w.evaluate(world,bytes(all_real))!=w.evaluate(world,decisions))
    return counters,worst

def measure(root,primitives,src,checkpoint,tmp):
    start = time.monotonic()
    batch = NativeBatch(*verified(root,primitives))
    _,impl = prepare(src,checkpoint,tmp)
    check(src,tmp,impl)
    _,model = impl.checked(tmp)
    assets = impl.context.load_model_context(model)
    deltas = {k:np.fromfile(tmp/(k+".f64le"),dtype="<f8").reshape(3,53) for k in METHODS}
    clock = dict(build_fit_s=time.monotonic()-start)
    phase = time.monotonic()
    summary = {name:Counter() for name in METHODS}
    maxima = {name:Counter() for name in METHODS}
    counts = Counter()
    for j,pub in enumerate(read(src/"results","TEST_PUBLICS.json")):
        world = impl.w.prepare(*assets,pub,model,F(1),counts,teacher=False)
        for name,delta in deltas.items():
            metrics,largest = record(impl.w,world,delta,batch)
            summary[name].update(metrics)
            for k,v in largest.items():
                maxima[name][k] = max(maxima[name][k],v)
        if j%4==3:
            print(j+1,counts["augmented_states"],batch.count["batches"],flush=True)
    batch.flush()
    totals = dict(batch.count)
    require(totals["f64_dot53_rne"]==totals["f64_add_rne"]==31475*3*2,"workload size")
    require(totals["rational_cases"]==64*2*3*2,"root checks")
    left,right = hard_case()
    _,score = batch.verify(left,right,0.,True)
    batch.flush()
    require(score==0. and sum(map(F,left))==F(1,2**56),"counterexample")
    clock.update(full_panel_and_counterexample_s=time.monotonic()-phase,runner=dict(batch.cost))
    return dict(native=IMAGE,source=REV,counts=dict(counts),batch=totals,
                summary={k:dict(v) for k,v in summary.items()},maxima={k:dict(v) for k,v in maxima.items()},
                counterexample=dict(real="1/72057594037927936",ordered=score,calls=2),
                new_trials=0,adoptions=0),clock


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    for name in ("hepta","source","src","checkpoint","out"):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=args.out) as directory:
        save(args.out,*measure(args.hepta.resolve(),args.source.resolve(),args.src.resolve(),
                               args.checkpoint,Path(directory)))
