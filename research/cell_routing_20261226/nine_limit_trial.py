"""Boundary control for a statistic. Does not measure or run any actual model."""
from collections import Counter
from fractions import Fraction as F
import sys

from massive_panel import body,require
from nine_capacity import SUPPORT,reference

SCOPE="synthetic-component-qualification"


def stress(m,split,index):
    fee={"iid":F(21,40),"ood":F(21,20)}[split]
    def arm(parent):
        reward=-(1+fee) if parent else F(1)
        return dict(payoff=[[str(reward),"1"]],mean=str(reward),calls="7" if parent else "1",
                    fees=str(fee) if parent else "0",completion="0" if parent else "1")
    return dict(split=split,index=index,name=f"artificial-counter-only-{split}-{index}",
                laws={l:{p:arm(p=="e6") for p in m.POLICIES} for l in m.LAWS})


def trial(n):
    m=reference()
    require(n in (934,935),"frozen boundary")
    labels={p:m.identity(("artificial identical success for "+p).encode())
            for p in m.CANDIDATES}
    state=m.NineReadoutPairStatistics(SUPPORT,expected_pairs=n,evidence_scope=SCOPE,
        candidate_eta=m.COHORT_ETA_TEXT,candidate_bindings=labels)
    for i in range(n):
        state.accumulate_pair(i,stress(m,"iid",i),stress(m,"ood",i))
        if i%250==0:
            print("numerical control",n,i+1,file=sys.stderr,flush=True)
    report=state.report()
    require(report["binding"]["evidence_scope"]==SCOPE and
            not report["current_population_qualification"] and not report["production_adoption"],
            "component only")
    counts=Counter()
    details={}
    for row in report["summaries"]:
        against_bad_constant=row["parent"]=="e6"
        passed=row["finite_sample_inequalities_pass"]
        require(passed==(against_bad_constant and n==935),"boundary")
        counts["opposite" if against_bad_constant else "equal"]+=int(passed)
        if against_bad_constant:
            cohort=row["cohort"]
            b=row["lower_bounds"]
            require(details.setdefault(cohort,b)==b,"same synthetic arms")
            require((F(b["risk"])>0)==(n==935),"risk sign")
        else:
            require(F(row["lower_bounds"]["calls"])<0,"equal call counts")
    return dict(count=n,coordinates=report["interval_coordinates"],component_only=True,
                actual_models_run=0,actual_worlds=0,passes=dict(counts),opposite=details)


if __name__=="__main__":
    sys.stdout.buffer.write(body(trial(int(sys.argv[1])))+b"\n")
