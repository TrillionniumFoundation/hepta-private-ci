"""Descriptive empirical-mixture bounds; these are not population confidence bounds."""
from fractions import Fraction as F
from common import require
from pair_gate import COHORTS,LAWS,POLICIES,GRID_PENALTY

class EmpiricalMixtures:
    def __init__(self,subject,pairs):
        self.s,self.np,self.core=subject,subject.np,subject.core
        self.pairs=pairs
        self.count={c:0 for c in COHORTS}
        self.low={(c,l,p):self.np.zeros(len(subject.grid[c])+2,dtype=self.np.int64)
                  for c in COHORTS for l in LAWS for p in POLICIES}
        self.high={k:self.np.zeros_like(v) for k,v in self.low.items()}
        self.functional_vectors=0

    def update(self,record):
        split=record["split"]
        parsed=self.s.parse_record(record,split)
        for cohort in (split,"pooled"):
            for law in LAWS:
                for policy in POLICIES:
                    d=parsed[law,policy]
                    lo,hi=self.core.functional_bounds(d["pmf"],self.s.grid_vectors[cohort])
                    mean=self.core.fraction_interval(d["mean"])
                    calls=self.core.fraction_interval(d["calls"])
                    lower=self.np.r_[lo,mean[0],calls[0]]
                    upper=self.np.r_[hi,mean[1],calls[1]]
                    require(self.np.all(lower>=-128) and self.np.all(upper<=128)
                            and self.np.all(lower<=upper),"DESCRIPTIVE_DOMAIN")
                    key=cohort,law,policy
                    self.low[key]+=self.np.floor(lower*(1<<40)).astype(self.np.int64)
                    self.high[key]+=self.np.ceil(upper*(1<<40)).astype(self.np.int64)
                    self.functional_vectors+=1
            self.count[cohort]+=1
            require(self.count[cohort]<=2*self.pairs<=2048,"DESCRIPTIVE_COUNT_CAP")

    def report(self):
        require(self.count=={"iid":self.pairs,"ood":self.pairs,"pooled":2*self.pairs},
                "ALL_EMPIRICAL_MIXTURE_COMPONENTS")
        rows=[]
        for (cohort,law,policy),lower in self.low.items():
            n=self.count[cohort]
            lo=[F(int(x),n*(1<<40)) for x in lower]
            hi=[F(int(x),n*(1<<40)) for x in self.high[cohort,law,policy]]
            risk_lo,risk_hi=min(lo[:-2])-GRID_PENALTY,min(hi[:-2])
            Jlo=lo[-2]-risk_hi/4-hi[-1]/100
            Jhi=hi[-2]-risk_lo/4-lo[-1]/100
            rows.append({"cohort":cohort,"law":law,"policy":policy,
                         "world_PMF_components":n,
                         "intervals":{"mean":list(map(str,(lo[-2],hi[-2]))),
                                      "risk":list(map(str,(risk_lo,risk_hi))),
                                      "calls":list(map(str,(lo[-1],hi[-1]))),
                                      "J":list(map(str,(Jlo,Jhi)))}})
        return {"schema":"hepta.learned-lsq159.empirical-mixture-descriptions.v1",
                "rows":rows,"functional_vectors":self.functional_vectors,
                "pooled_CVaR_taken_after_equal_weight_PMF_mixture":True,
                "not_average_per_world_CVaR":True,
                "pooled_confidence_sample_size_remains_number_of_pairs":self.pairs,
                "not_population_confidence_intervals":True}
