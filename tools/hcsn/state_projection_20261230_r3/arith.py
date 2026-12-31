"""Exact dyadic audits and weak-defect bounds for the fixed stored chain."""
from fractions import Fraction
import time
import numpy as np

from .model import DENOMINATOR, dyadic, outward

UNIT = 1 << 1074


def scaled(value):
    number, denominator = float(value).as_integer_ratio()
    if UNIT % denominator:
        raise ArithmeticError("Finite binary64 denominator not covered")
    return number*(UNIT//denominator)


def display(value):
    return {"exact": str(value), "upper": outward(value, True)}


class BoundTables:
    def __init__(self, model, budget, record):
        self.model, self.budget, self.record = model, budget, record
        self.low = [[scaled(v) for v in row] for row in model.v_low]
        self.high = [[scaled(v) for v in row] for row in model.v_high]
        self.edge_low = [[scaled(v) for v in row] for row in model.edge_low]
        self.edge_high = [[scaled(v) for v in row] for row in model.edge_high]
        self.defect_low, self.defect_high, self.cell_core = [], [], []
        self.cell_extra, self.cell_max = [], []
        self.products = 0
        record.update(status="initialized", times_completed=0, integer_dot_terms=0,
                      cell_method="Monotone endpoint enclosures, not sampled derivative maxima")

    def build(self):
        model, denominator = self.model, DENOMINATOR
        for k in range(model.N):
            with self.budget.scope("bound_time", grid=model.grid, mu=str(model.mu), k=k):
                lo, hi, core = [0]*model.m, [0]*model.m, [0]*model.m
                cell = [max(0, self.edge_high[k][i]-self.low[k][i],
                            self.high[k][i]-self.edge_low[k][i+1])
                        for i in range(model.A)]
                new, old = max(0,k-model.L+1), max(0,k-model.L)
                age = max(0,self.high[new][model.a_index]-self.low[old][model.a_index])
                maximum = max(cell+[age,0])
                for i in range(model.A):
                    sum_low = sum_high = sum_cell = 0
                    for j, probability in model.sparse[i]:
                        sum_low += probability*self.low[k][j]
                        sum_high += probability*self.high[k][j]
                        if j < model.A:
                            sum_cell += probability*cell[j]
                        elif j == model.r0:
                            sum_cell += probability*age
                        self.products += 2+(j < model.A or j == model.r0)
                    reward = int(model.reward_counts[i])*UNIT
                    lo[i] = self.low[k+1][i]*denominator-reward-sum_high
                    hi[i] = self.high[k+1][i]*denominator-reward-sum_low
                    core[i] = sum_cell
                # Exact age/return/tail identities, not cancellation of uncertain intervals.
                for j in range(model.L):
                    i = model.A+j
                    target = i+1 if j+1 < model.L else model.a_index
                    if model.sparse[i] != [(target,denominator)] or model.reward_counts[i]:
                        raise ArithmeticError("Age structural identity lost")
                if model.sparse[model.tail] != [(model.tail,denominator)]:
                    raise ArithmeticError("Absorbing tail identity lost")
                extra = model.epsilon_p*Fraction(maximum,UNIT)
                self.defect_low.append(lo); self.defect_high.append(hi)
                self.cell_core.append(core); self.cell_extra.append(extra)
                self.cell_max.append(Fraction(max(core),denominator*UNIT)+extra)
                self.record.update(times_completed=k+1, integer_dot_terms=self.products)
        self.record["status"] = "completed"

    def checkpoint(self, n, initial, histories, floating_count):
        model = self.model
        total_low = total_high = 0
        cells = Fraction(0)
        for j in range(n):
            k = n-1-j
            qnum, qden, _ = histories[j]
            low_dot = sum(q*self.defect_low[k][i] for i,q in enumerate(qnum))
            high_dot = sum(q*self.defect_high[k][i] for i,q in enumerate(qnum))
            shift = 48*(n-j-1)
            total_low += low_dot << shift
            total_high += high_dot << shift
            core_dot = sum(q*self.cell_core[k][i] for i,q in enumerate(qnum))
            cells += Fraction(core_dot,qden*DENOMINATOR*UNIT)
            cells += Fraction(sum(qnum[:model.A]),qden)*self.cell_extra[k]
            # True projected P versus stored P: row-L1 telescoping <= j*epsilon_p.
            cells += j*model.epsilon_p*self.cell_max[k]
            self.products += 3*model.m
        q0, initial_denominator = initial
        reference_low = Fraction(sum(q*v for q,v in zip(q0,self.low[n])),
                                 initial_denominator*UNIT)
        reference_high = Fraction(sum(q*v for q,v in zip(q0,self.high[n])),
                                  initial_denominator*UNIT)
        self.products += 2*model.m
        denominator = initial_denominator*(DENOMINATOR**n)*UNIT
        defect_low, defect_high = Fraction(total_low,denominator), Fraction(total_high,denominator)
        exact_count = histories[n][2]
        actual_arithmetic = abs(dyadic(floating_count)-exact_count)
        defect_bound = max(abs(defect_low),abs(defect_high))+actual_arithmetic
        tail = Fraction(self.edge_high[model.N][-1],UNIT)
        coefficient = n*model.epsilon_r+Fraction(n*(n-1),2)*model.epsilon_p
        split_bound = cells+tail+coefficient+actual_arithmetic
        bound = min(split_bound,defect_bound)
        observed_upper = max(abs(reference_low-dyadic(floating_count)),
                             abs(reference_high-dyadic(floating_count)))
        contained = observed_upper <= bound
        return {"n":n,"time":str(n*model.dt),"reference_interval":[str(reference_low),str(reference_high)],
            "stored_chain_exact_count":str(exact_count),"floating_count":float(floating_count),
            "total_defect_interval":[str(defect_low),str(defect_high)],
            "cell_bound":display(cells),"tail_bound":display(tail),
            "matrix_reward_bound":display(coefficient),"actual_arithmetic_error":display(actual_arithmetic),
            "split_bound":display(split_bound),"total_defect_bound":display(defect_bound),
            "selected_bound":display(bound),"reference_error_upper":display(observed_upper),
            "reference_enclosed":contained,"tolerance":str(model.tolerance),
            "strict_bound_pass":bound<=model.tolerance,"accepted":contained and bound<=model.tolerance}


def run_chain(model, certificates, kind, budget, record, holder):
    initial = model.initial(kind)
    qnum, denominator = list(initial[0]), initial[1]
    count_numerator = 0
    probabilities = np.asarray(qnum,dtype=np.float64)/denominator
    count_float = 0.
    holder["states"] = np.full((model.N+1,model.m),np.nan,dtype="<f8")
    holder["counts"] = np.full(model.N+1,np.nan,dtype="<f8")
    holder["states"][0], holder["counts"][0] = probabilities, 0.
    histories = [(qnum.copy(),denominator,Fraction(0))]
    holder["exact_history"] = histories
    trace = []
    record.update(status="started", initial=kind, steps_completed=0, trace=trace,
                  transition_integer_terms=0,reward_integer_terms=0,floating_dense_dot_terms=0,
                  floating_seconds=0.,integer_seconds=0.,audit_seconds=0.,checkpoints=[])
    unit = Fraction(1,1<<53)
    gamma_q = (2*model.m+3)*unit/(1-(2*model.m+3)*unit)
    gamma_c = (2*model.m+5)*unit/(1-(2*model.m+5)*unit)
    error_q_bound = error_c_bound = Fraction(0)
    for n in range(1,model.N+1):
        step = {"n":n,"status":"started"}
        trace.append(step)
        with budget.scope("chain_step",grid=model.grid,mu=str(model.mu),initial=kind,n=n):
            old_probability, old_count = probabilities, count_float
            begin = time.perf_counter()
            count_float = float(count_float+float(probabilities@model.reward))
            probabilities = probabilities@model.matrix
            record["floating_seconds"] += time.perf_counter()-begin
            record["floating_dense_dot_terms"] += model.m*model.m+model.m
            holder["states"][n], holder["counts"][n] = probabilities, count_float
            if not np.isfinite(probabilities).all() or not np.isfinite(count_float) or np.min(probabilities)<0:
                raise ArithmeticError("Invalid floating state")
            begin = time.perf_counter()
            next_num = [0]*model.m
            reward_sum = 0
            for i,mass in enumerate(qnum):
                if not mass:
                    continue
                for j,probability in model.sparse[i]:
                    next_num[j] += mass*probability
                    record["transition_integer_terms"] += 1
                reward = int(model.reward_counts[i])
                if reward:
                    reward_sum += mass*reward
                    record["reward_integer_terms"] += 1
            count_numerator = count_numerator*DENOMINATOR+reward_sum
            denominator *= DENOMINATOR
            qnum = next_num
            if min(qnum)<0 or sum(qnum)!=denominator:
                raise ArithmeticError("Exact stored chain lost probability mass")
            exact_count = Fraction(count_numerator,denominator)
            histories.append((qnum.copy(),denominator,exact_count))
            record["integer_seconds"] += time.perf_counter()-begin
            begin = time.perf_counter()
            norm = sum(abs(dyadic(x)) for x in old_probability)
            eta_q = gamma_q*norm+Fraction(model.m*(4*model.m+4),UNIT)
            eta_c = gamma_c*(abs(dyadic(old_count))+norm)+Fraction(4*model.m+8,UNIT)
            error_c_bound += error_q_bound+eta_c
            error_q_bound += eta_q
            actual_q = sum(abs(dyadic(x)-Fraction(q,denominator))
                           for x,q in zip(probabilities,qnum))
            actual_c = abs(dyadic(count_float)-exact_count)
            mass_error = abs(sum(map(dyadic,probabilities))-1)
            if actual_q>error_q_bound or actual_c>error_c_bound:
                raise ArithmeticError("Observed floating operations exceed declared arithmetic enclosure")
            initial_float = np.asarray(initial[0],dtype=np.float64)/initial[1]
            backward_float = float(initial_float@model.backward[n])
            backward_dot_error = gamma_q*max(map(dyadic,abs(model.backward[n])))+Fraction(4*model.m+4,UNIT)
            backward_bound = model.backward_error[n]+backward_dot_error
            backward_error = abs(dyadic(backward_float)-exact_count)
            forward_backward = abs(dyadic(count_float)-dyadic(backward_float))
            if backward_error>backward_bound or forward_backward>actual_c+backward_bound:
                raise ArithmeticError("Forward/backward discrepancy exceeds arithmetic enclosure")
            record["floating_dense_dot_terms"] += model.m
            record["audit_seconds"] += time.perf_counter()-begin
            step.update(status="completed", exact_count=str(exact_count),
                float_count=count_float,actual_state_l1_error=display(actual_q),
                actual_count_error=display(actual_c),mass_error=display(mass_error),
                analytic_state_error_bound=display(error_q_bound),
                analytic_count_error_bound=display(error_c_bound),
                denominator_bit_length=denominator.bit_length(),
                backward_count=backward_float,backward_error=display(backward_error),
                backward_error_bound=display(backward_bound),
                forward_backward_difference=display(forward_backward),
                forward_backward_difference_bound=display(actual_c+backward_bound))
            record["steps_completed"] = n
    checkpoints = [int(Fraction(1,5)/model.dt),int(Fraction(3,5)/model.dt),model.N]
    for n in checkpoints:
        partial = {"n":n,"status":"started"}
        record["checkpoints"].append(partial)
        with budget.scope("checkpoint",grid=model.grid,mu=str(model.mu),initial=kind,n=n):
            begin = time.perf_counter()
            answer = certificates.checkpoint(n,initial,histories,float(holder["counts"][n]))
            partial.update(answer,status="completed",seconds=time.perf_counter()-begin)
    record.update(status="completed",accepted=all(x["accepted"] for x in record["checkpoints"]),
                  initial_quantization_error=0,initial_storage_error=0,
                  finite_state_payload_bytes=int(holder["states"].nbytes+holder["counts"].nbytes),
                  exact_history_retained=True)
    return record
