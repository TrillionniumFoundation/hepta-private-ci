"""Finite learned-law selection; pooled CVaR is bounded after mixing worlds."""
from fractions import Fraction as F
import bisect
import hashlib
import json
from common import require, DIRECT, ADAM, wire
from pair_gate import PairedPopulationStatistics

SCALES = (F(0),F(1,4),F(1,2),F(3,4),F(1))
SCALE_WORDS = ("0","1/4","1/2","3/4","1")

def menu_key(arm,index):
    require(arm in (DIRECT,ADAM) and 0 <= index < 5,"MENU_KEY")
    return "zero159" if index == 0 else arm+"__scale"+str(index)

class SelectionStatistics:
    def __init__(self,root,expected_worlds,endpoint_pins):
        self.base = PairedPopulationStatistics(root,expected_pairs=2,
            evidence_scope="prospective-fixed-pairs-external-provenance-required",
            candidate_eta="1",candidate_bindings=endpoint_pins)
        self.np,self.core = self.base.np,self.base.core
        self.grid = self.base.grid["iid"]
        self.threshold = self.base.grid_vectors["iid"]
        self.labels = ("e6","zero159",*(menu_key(DIRECT,k) for k in range(1,5)),
                       *(menu_key(ADAM,k) for k in range(1,5)))
        require(expected_worlds == 64,"FIXED_SELECTION_COUNT")
        self.expected,self.count = expected_worlds,0
        self.low = {k:self.np.zeros(len(self.grid)+2,dtype=self.np.int64) for k in self.labels}
        self.high = {k:self.np.zeros(len(self.grid)+2,dtype=self.np.int64) for k in self.labels}
        self.equal_e6 = {k:True for k in self.labels}
        self.input_chains = {k:hashlib.sha256() for k in self.labels}

    def update(self,distributions):
        np=self.np
        require(tuple(distributions) == self.labels and self.count < self.expected,"COMPLETE_SELECTION_WORLD")
        encoded = {}
        from exact import encode_pmf
        for label,d in distributions.items():
            require(sum(d["payoff"].values(),F()) == 1,"SELECTION_PMF_MASS")
            pmf=tuple((-r,p) for r,p in d["payoff"].items())
            for loss,mass in pmf:
                pos=bisect.bisect_left(self.grid,loss)
                require(-1 <= loss <= self.base.upper["iid"] and 0 <= mass <= 1
                        and pos < len(self.grid) and 0 <= self.grid[pos]-loss <= F(1,1<<38),
                        "SELECTION_SOURCE_GRID_COVERAGE")
            lower,upper=self.core.functional_bounds(pmf,self.threshold)
            mean=self.core.fraction_interval(d["mean"])
            calls=self.core.fraction_interval(d["calls"])
            lo=np.r_[lower,mean[0],calls[0]]
            hi=np.r_[upper,mean[1],calls[1]]
            require(np.isfinite(lo).all() and np.isfinite(hi).all()
                    and np.all(lo<=hi) and np.all(lo>=-128) and np.all(hi<=128),
                    "SELECTION_INTERVAL_DOMAIN")
            # 64 * 128 * 2^48 = 2^61, below signed 64-bit accumulation range.
            self.low[label] += np.floor(lo*(1<<48)).astype(np.int64)
            self.high[label] += np.ceil(hi*(1<<48)).astype(np.int64)
            encoded[label]=wire(encode_pmf(d))
            self.input_chains[label].update(encoded[label])
        for label in self.labels:
            self.equal_e6[label] &= encoded[label] == encoded["e6"]
        self.count+=1

    def report(self):
        require(self.count == self.expected,"COMPLETE_SELECTION_ENSEMBLE")
        self.base.verify_inputs_unchanged()
        result={}
        for label in self.labels:
            lo=[F(int(x),self.count*(1<<48)) for x in self.low[label]]
            hi=[F(int(x),self.count*(1<<48)) for x in self.high[label]]
            risk_lo=min(lo[:-2])-F(1,1<<38)
            risk_hi=min(hi[:-2])
            result[label]={
                "mean":(lo[-2],hi[-2]),"risk":(risk_lo,risk_hi),
                "calls":(lo[-1],hi[-1]),
                "J":(lo[-2]-risk_hi/4-hi[-1]/100,hi[-2]-risk_lo/4-lo[-1]/100),
            }
        chosen={}
        for arm in (DIRECT,ADAM):
            candidates=[]
            gates=[]
            for i in range(5):
                key=menu_key(arm,i)
                v,b=result[key],result["e6"]
                # Equality of every full PMF is an exact zero difference, not an interval tolerance.
                equal=self.equal_e6[key]
                safe=equal or (v["mean"][0]>=b["mean"][1] and v["risk"][1]<=b["risk"][0]
                               and v["calls"][1]<=b["calls"][0])
                strict=not equal and v["J"][0]>b["J"][1]
                eligible=safe and strict
                gates.append({"index":i,"scale":SCALE_WORDS[i],"label":key,
                              "all_worlds_identical_to_e6":equal,"eligible":eligible})
                if eligible:
                    candidates.append((v["J"][0],-i,i))
            index=max(candidates)[2] if candidates else 0
            chosen[arm]={"index":index,"scale":SCALE_WORDS[index],
                "label":menu_key(arm,index),"fallback_to_zero159":not bool(candidates),
                "fallback_is_not_a_claim_of_E6_safety":not bool(candidates),"gates":gates}
        return {
            "schema":"hepta.learned-lsq159.selection-summary.v1",
            "worlds":self.count,"conditional_PMFs_requested":self.count*len(self.labels),
            "metric_intervals":{k:{j:list(map(str,b)) for j,b in v.items()} for k,v in result.items()},
            "choices":chosen,"distribution_chain_sha256":{k:v.hexdigest() for k,v in self.input_chains.items()},
            "pooled_CVaR_computed_after_world_mixture":True,
            "not_population_confidence_intervals":True,
            "selection_policy":"best J lower bound among strict E6 improvements in all three budgets; earliest scale tie; otherwise zero159",
        }
