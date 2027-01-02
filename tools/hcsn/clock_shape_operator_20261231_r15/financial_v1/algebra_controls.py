"""Two fixed synthetic polynomial checks; no ODE or financial oracle."""
from fractions import Fraction as F
import time
LIMITS={"residual_h_products":6930,"residual_square_products":6534,
        "residual_source_products":66,"residual_constant_sources":2,
        "reference_h_products":6930,"reference_square_products":6534,
        "reference_source_products":66,"reference_constant_sources":2,
        "rhs_comparisons":650,"residual_comparisons":650,
        "normalization_comparisons":320,"tie_controls":6}
class Counter:
    def __init__(self,owner):
        self.owner=owner;self.counts={key:0 for key in LIMITS}
    def tick(self,key,amount=1):
        if key not in LIMITS or type(amount) is not int or amount<0:
            raise ValueError("Unregistered algebra count")
        if time.monotonic()-self.owner.started>self.owner.seconds:
            raise TimeoutError("Shared financial-clock scientific time")
        if self.counts[key]+amount>LIMITS[key]:
            raise RuntimeError("Fixed algebra budget: "+key)
        self.counts[key]+=amount
def need(value,message):
    if not value: raise ValueError(message)

def qualify(core,owner,result,checkpoint):
    result.update(status="started",accepted=False,panels=[],ties=[],checks={},new_ODE_solves=0,
                  synthetic_not_model_trajectories=True,counts={},failure=None)
    counter=Counter(owner);result["counts"]=counter.counts
    checkpoint()
    try:
        for index,(H,W) in enumerate(((192,2),(217,3))):
            row={"index":index,"H":H,"W":W,"status":"started","scalar_rows":[]}
            result["panels"].append(row);checkpoint()
            G=1<<192;B=H+192
            h=[(-1 if j%2 else 1)*((j+1)*(1<<(H-8))+12345*(j+1)) for j in range(21)]
            vectors=[[(-1 if (k+n)%2 else 1)*((k+1)*G+(n+1)*(k+3)*104729)
                      for n in range(33)] for k in range(5)]
            forcing=[(-1 if n%2 else 1)*((n+1)*G+(n+5)*15485863) for n in range(33)]
            row.update(h_units=h,state_units=vectors,forcing_units=forcing)
            hh=[F(v,1<<H) for v in h]
            vv=[[F(v,G) for v in vector] for vector in vectors]
            reference=[[F(0)]*65 for _ in range(5)]
            # Full polynomial products; the core instead sums per output order.
            counter.tick("reference_h_products",5*21*33)
            for k in range(5):
                for i in range(21):
                    for j in range(33): reference[k][i+j]+=hh[i]*vv[k][j]
            counter.tick("reference_constant_sources")
            reference[0][0]+=F(25,8)
            counter.tick("reference_source_products",33)
            for n in range(33):
                reference[1][n]+=F(25,8)*F(forcing[n],G)
            counter.tick("reference_square_products",3*33*33)
            for k,(i,j) in enumerate(((0,0),(0,1),(1,1))):
                for left in range(33):
                    for right in range(33):
                        reference[2+k][left+right]+=2*vv[i][left]*vv[j][right]
            row["reference_complete"]=True;checkpoint()
            for n in range(65):
                row["current_order"]={"n":n,"status":"started"};checkpoint()
                rhs=core._rhs(vectors,h,H,forcing,n,True,counter)
                shift=B+W-192
                for k in range(5):
                    item={"n":n,"state":k,"status":"started"}
                    row["scalar_rows"].append(item)
                    counter.tick("rhs_comparisons")
                    got=F(rhs[k],1<<B)
                    item.update(integer_rhs=rhs[k],rhs_denominator_bits=B,reference_rhs=reference[k][n])
                    need(got==reference[k][n],"Independent Fraction RHS mismatch")
                    derivative=(n+1)*vectors[k][n+1] if n<32 else 0
                    numerator=(derivative<<shift)-rhs[k]
                    upper=(abs(numerator)+(1<<shift)-1)>>shift
                    actual=abs(F(derivative,G)-F(1,1<<W)*reference[k][n])
                    counter.tick("residual_comparisons")
                    item.update(residual_abs_upper_units=upper,reference_residual_abs=actual)
                    need(actual<=F(upper,G) and F(upper,G)-actual<F(1,G),
                         "Complete residual coefficient enclosure")
                    if n<32:
                        counter.tick("normalization_comparisons")
                        normalized=core.nearest(rhs[k],(n+1)<<shift)
                        independent=round(F(G, (1<<W)*(n+1))*reference[k][n])
                        item.update(normalized_units=normalized,reference_normalized_units=independent)
                        need(normalized==independent,"Nearest-even normalized coefficient")
                    item["status"]="completed"
                row["current_order"]["status"]="completed";checkpoint()
            row["status"]="completed";checkpoint()
        for numerator,denominator,expected in ((1,2,0),(3,2,2),(5,2,2),
                                               (-1,2,0),(-3,2,-2),(-5,2,-2)):
            counter.tick("tie_controls")
            item={"numerator":numerator,"denominator":denominator,"expected":expected,
                  "status":"started"}
            result["ties"].append(item);checkpoint()
            item["actual"]=core.nearest(numerator,denominator)
            need(item["actual"]==expected,"Signed half-to-even control")
            item["status"]="completed";checkpoint()
        result["checks"]["two_dense_polynomial_panels"]=(len(result["panels"])==2
            and all(p["status"]=="completed" and len(p["scalar_rows"])==325 for p in result["panels"]))
        result["checks"]["six_signed_ties"]=(len(result["ties"])==6
            and all(t["status"]=="completed" for t in result["ties"]))
        result["checks"]["all_extra_arithmetic_counted"]=counter.counts==LIMITS
        result["accepted"]=all(v is True for v in result["checks"].values())
        result["status"]="completed" if result["accepted"] else "failed"
    except BaseException as error:
        result["status"]="failed";result["accepted"]=False
        result["failure"]={"type":type(error).__name__,"message":str(error)}
    checkpoint()
    return result
