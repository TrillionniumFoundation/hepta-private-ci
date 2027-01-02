"""Split-only weak bounds and the reused independent dyadic chain arithmetic."""
from fractions import Fraction as F
import numpy as np
import mpmath as mp

from ..state_projection_20261230_r3.arith import run_chain, display
from ..state_projection_20261230_r3.model import dyadic, outward
from .primitive import old, float_bounds, RESET, TMAX

TIMES = (F(1,5),F(3,5),F(6,5))


class References:
    """Thirty-six observation components and three tail values, shared by grids."""
    def __init__(self, gaussian, budget, record):
        self.gaussian,self.budget,self.record = gaussian,budget,record
        self.targets,self.tails,self.operators = {},{},{}
        record.update(status="initialized",drifts={},
                      full_nodal_reference_table=False,top_level_value_requests=0)

    def build_mu(self, mu):
        key = str(mu)
        data = {"status":"started","components":[],"targets":{},"tail":None}
        self.record["drifts"][key] = data
        operator = old.FirstPassage(mu,self.gaussian,self.budget)
        self.operators[key] = operator
        targets = {}
        self.targets[key] = targets
        with self.budget.scope("checkpoint_reference_drift",mu=key):
            for duration in TIMES:
                values = []
                settings = ((F(9,20),duration),(F(1,4),duration),(F(5,4),duration),
                            (RESET,duration-F(1,10)))
                for distance,time in settings:
                    row = {"status":"started","distance":str(distance),"time":str(time)}
                    data["components"].append(row)
                    self.record["top_level_value_requests"] += 1
                    value = operator.value(distance,time)
                    row.update(status="completed",enclosure=list(float_bounds(value)))
                    values.append(value)
                for kind,value in (("fresh",values[0]),
                    ("mixed",values[1]/2+values[2]/4+values[3]/4)):
                    lo,hi = float_bounds(value)
                    targets[(kind,duration)] = (dyadic(lo),dyadic(hi))
                    data["targets"][kind+"@"+str(duration)] = [str(dyadic(lo)),str(dyadic(hi))]
            row = {"status":"started","distance":"4","time":str(TMAX)}
            data["tail"] = row
            self.record["top_level_value_requests"] += 1
            tail = operator.value(F(4),TMAX)
            lo,hi = float_bounds(tail)
            self.tails[key] = dyadic(hi)
            row.update(status="completed",enclosure=[lo,hi])
        data["status"] = "completed"

    def finish(self):
        if len(self.targets)!=3 or self.record["top_level_value_requests"]!=39:
            raise ArithmeticError("The fixed thirty-nine reference requests were not completed")
        if any(v["status"]!="completed" for v in self.record["drifts"].values()):
            raise ArithmeticError("Incomplete reference components")
        self.record["status"] = "completed"


class BoundTables:
    def __init__(self, model, references, budget, record):
        self.model,self.references,self.budget,self.record = model,references,budget,record
        self.interior = np.full((model.N,model.m),np.nan,dtype="<f8")
        self.boundary = np.full_like(self.interior,np.nan)
        self.age = np.full_like(self.interior,np.nan)
        self.total = np.full_like(self.interior,np.nan)
        self.products = 0
        record.update(status="initialized",times_completed=0,partial_row=None,
            integer_dot_terms=0,method="Split curvature + boundary + hit-age + one tail + storage + arithmetic",
            full_nodal_reference_table=False,total_defect_fallback_allowed=False)

    def build(self):
        model = self.model
        variance = [[dyadic(v) for v in row] for row in model.variance_high]
        boundary = [dyadic(v) for v in model.lambda_high]
        hit = [dyadic(v) for v in model.hit_high]
        for k in range(model.N):
            self.interior[k] = self.boundary[k] = self.age[k] = self.total[k] = 0.
            with self.budget.scope("bound_time",grid=model.grid,mu=str(model.mu),k=k):
                if k:
                    curve = [dyadic(v) for v in model.curvature_upper[k]]
                    first = dyadic(model.first_upper[k])
                    age_factor = model.dt*model.dt*dyadic(model.age_upper[k])/8
                    for i in range(model.A):
                        self.record["partial_row"] = {"time_index":k,"row":i,"status":"started"}
                        with self.budget.scope("bound_row",grid=model.grid,mu=str(model.mu),k=k,row=i):
                            interior = sum((a*b for a,b in zip(curve,variance[i])),F(0))/2
                            edge = first*boundary[i]
                            age = age_factor*hit[i]
                            self.products += len(curve)+2
                            self.interior[k,i] = outward(interior,True)
                            self.boundary[k,i] = outward(edge,True)
                            self.age[k,i] = outward(age,True)
                            total = (dyadic(self.interior[k,i])+dyadic(self.boundary[k,i])
                                     +dyadic(self.age[k,i]))
                            self.total[k,i] = outward(total,True)
                        self.record["partial_row"]["status"] = "completed"
                self.record.update(times_completed=k+1,integer_dot_terms=self.products)
        if not all(np.isfinite(a).all() and np.min(a)>=0
                   for a in (self.interior,self.boundary,self.age,self.total)):
            raise ArithmeticError("Incomplete split bounds")
        if np.any(self.total[0]):
            raise ArithmeticError("Terminal zero value acquired a spurious boundary reward")
        self.record.update(status="completed",partial_row=None,k_zero_defect_exact=True,
                           saved_array_bytes=sum(a.nbytes for a in self.saved_arrays().values()))

    def checkpoint(self, n, initial, histories, floating_count):
        model = self.model
        if initial == model.initial("fresh"):
            kind = "fresh"
        elif initial == model.initial("mixed"):
            kind = "mixed"
        else:
            raise ValueError("Only exact anchored initial measures")
        duration = n*model.dt
        reference_low,reference_high = self.references.targets[str(model.mu)][(kind,duration)]
        accumulated = {"interior":F(0),"boundary":F(0),"age":F(0)}
        weight_correction = F(0)
        for j in range(n):
            k = n-1-j
            qnum,qden,_ = histories[j]
            for name,table in (("interior",self.interior),("boundary",self.boundary),("age",self.age)):
                accumulated[name] += sum(
                    (q*dyadic(value) for q,value in zip(qnum,table[k])),F(0))/qden
                self.products += model.m
            maximum = max(dyadic(v) for v in self.total[k])
            weight_correction += j*model.epsilon_p*maximum
        exact_count = histories[n][2]
        arithmetic = abs(dyadic(floating_count)-exact_count)
        tail = self.references.tails[str(model.mu)]
        coefficient = n*model.epsilon_r+F(n*(n-1),2)*model.epsilon_p
        bound = sum(accumulated.values(),F(0))+weight_correction+tail+coefficient+arithmetic
        observed = max(abs(reference_low-dyadic(floating_count)),
                       abs(reference_high-dyadic(floating_count)))
        contained = observed<=bound
        return {"n":n,"time":str(duration),"reference_interval":[str(reference_low),str(reference_high)],
            "stored_chain_exact_count":str(exact_count),"floating_count":float(floating_count),
            "interior_bound":display(accumulated["interior"]),
            "boundary_bound":display(accumulated["boundary"]),"age_bound":display(accumulated["age"]),
            "visitation_weight_bound":display(weight_correction),"tail_bound":display(tail),
            "matrix_reward_bound":display(coefficient),"actual_arithmetic_error":display(arithmetic),
            "split_bound":display(bound),"selected_bound":display(bound),
            "reference_error_upper":display(observed),"reference_enclosed":contained,
            "tolerance":str(model.tolerance),"strict_bound_pass":bound<=model.tolerance,
            "accepted":contained and bound<=model.tolerance,"total_nodal_defect_used":False}

    def saved_arrays(self):
        return {"interior_upper":self.interior,"boundary_upper":self.boundary,
                "age_upper":self.age,"total_upper":self.total}
