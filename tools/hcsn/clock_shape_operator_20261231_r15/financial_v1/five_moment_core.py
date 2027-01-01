"""Five Green states for the frozen financial exponential-clock family.

Pure library: import creates no field, solve, file or process. The audited
R14 factories prepare the field; this module does not call their ODE solver.
All numerical work is bounded and records actual attempted operation slots.
"""
from fractions import Fraction as Q
from types import MappingProxyType
import time
from tools.hcsn.parameter_taylor_field_20261231_r14 import jet_core as FIELD
from tools.hcsn.parameter_taylor_field_20261231_r14 import error_kernels as EK

D=Q(8,25)
RESET=Q(17,20)
LENGTH=Q(16)
EPSILON=Q(1,10)
CENTRE=FIELD.CENTRE
CONSTANTS=FIELD.CONSTANTS
GRID=1<<192
DEGREE=32
NAMES=("m0","m1","V00","V01","V11")
LIMITS={
    "solves":4,"steps":349,"lambda_panel_checks":349,
    "exp_calls":353,"exp_squares":1765,"exp_square_roundings":3530,
    "reward_coefficients":11517,"reward_bounds":349,
    "tail_formula_values":20,"tail_square_roundings":8,
    "initial_coefficient_rounds":20,"initial_error_rounds":8,
    "dyadic_h_coefficients":7329,
    "recurrence_h_products":806190,"recurrence_square_products":552816,
    "residual_h_products":1209285,"residual_square_products":1140183,
    "recurrence_source_products":11168,"residual_source_products":11517,
    "recurrence_constant_sources":349,"residual_constant_sources":349,
    "coefficient_rounds":55840,"residual_abs_rounds":113425,
    "physical_residual_rounds":698,"endpoint_coefficient_visits":57585,
    "readout_panels":349,"readout_antiderivative_terms":115170,
    "readout_rounds":1745,"readout_error_rounds":698,
    "field_error_values":20,"moment_interval_rounds":40,"moment_table_reads":4,
    "kernel_calls":1400,"kernel_terms":70000,"kernel_roundings":715000,
    "error_bound_calls":349,"readout_error_calls":349,
}

def need(condition,message):
    if not condition:raise ValueError(message)
def exact(value):return FIELD.exact(value)
def nearest(numerator,denominator):return FIELD.nearest_ratio(numerator,denominator)
def units(value):return nearest(value.numerator*GRID,value.denominator)
def up(value):return Q(-((-value.numerator*GRID)//value.denominator),GRID)
def down(value):return Q((value.numerator*GRID)//value.denominator,GRID)
def bits(value):return FIELD.dyadic_bits(value)
def wire(value):
    if type(value) is Q:return str(value)
    if isinstance(value,(dict,MappingProxyType)):return {str(k):wire(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [wire(v) for v in value]
    return value

class Budget:
    def __init__(self,hook=None):
        self.started=time.monotonic();self.seconds=120
        self.counts={key:0 for key in LIMITS};self.hook=hook
        self.runs=[];self.progress={};self.rejections=[];self._solutions=[]
    def tick(self,key,amount=1):
        need(type(amount) is int and amount>=0 and key in LIMITS,"Registered nonnegative budget")
        elapsed=time.monotonic()-self.started
        if elapsed>self.seconds or self.counts[key]+amount>LIMITS[key]:
            self.rejections.append({"operation":key,"amount":amount,
                                    "prior":self.counts[key],"elapsed":elapsed})
            if elapsed>self.seconds:raise TimeoutError("Fixed financial-clock science budget")
            raise RuntimeError("Fixed financial-clock operation budget: "+key)
        self.counts[key]+=amount
    def emit(self,kind,record):
        if self.hook is not None:self.hook(kind,wire(record))

def exp_negative(x,budget):
    """Enclose exp(-x) by one small-argument kernel and five squares."""
    x=exact(x);budget.tick("exp_calls")
    need(0<x<=LENGTH,"Frozen positive exponential argument at most16")
    record={"x":x,"scaled_x":x/32,"squares":[],"status":"started"}
    budget.progress["exponential_request"]=record
    kernel=EK.kernels(Q(1),x/32,budget)
    record["all_kernel_values"]=kernel
    lo,hi=kernel["e"]
    need(0<lo<=hi<=1,"Positive small-argument exponential")
    for index in range(5):
        budget.tick("exp_squares")
        budget.tick("exp_square_roundings",2)
        lo,hi=down(lo*lo),up(hi*hi)
        need(0<lo<=hi<=1,"Positive outward squared exponential")
        record["squares"].append({"index":index,"interval":(lo,hi)})
    record.update(status="completed",interval=(lo,hi))
    return (lo,hi),record

def reward_polynomial(right,width,budget):
    value,exp_record=exp_negative(right,budget)
    factor=Q(1);coeff=[];errors=[];intervals=[]
    record={"exponential":exp_record,"coefficients_units":coeff,
            "coefficient_intervals":intervals,"coefficient_errors":errors,
            "status":"started"}
    budget.progress["reward_polynomial"]=record
    for n in range(DEGREE+1):
        budget.tick("reward_coefficients")
        lo,hi=value[0]*factor,value[1]*factor
        proposed=units((lo+hi)/2)
        intervals.append((lo,hi));coeff.append(proposed)
        errors.append(max(abs(Q(proposed,GRID)-lo),abs(Q(proposed,GRID)-hi)))
        factor*=width/Q(n+1)
    budget.tick("reward_bounds")
    tail=value[1]*factor/(1-width/Q(DEGREE+2))
    uniform=up(sum(errors,Q(0))+tail)
    record.update(status="completed",tail_upper_exact=tail,uniform_error_upper=uniform)
    return tuple(coeff),uniform,record

def tail_initial(c0,budget):
    beta=-c0
    z,record=exp_negative(LENGTH,budget)
    budget.tick("tail_square_roundings",2)
    z2=(down(z[0]*z[0]),up(z[1]*z[1]))
    budget.tick("tail_formula_values",5)
    intervals=(
        (1/beta,1/beta),
        (z[0]/(beta+D),z[1]/(beta+D)),
        (2*D/beta**3,2*D/beta**3),
        (2*D*z[0]/(beta*(beta+D)**2),2*D*z[1]/(beta*(beta+D)**2)),
        (2*D*z2[0]/((beta+D)**2*(beta+2*D)),
         2*D*z2[1]/((beta+D)**2*(beta+2*D))),
    )
    nominal=[];errors=[]
    for lo,hi in intervals:
        budget.tick("initial_coefficient_rounds")
        value=units((lo+hi)/2)
        nominal.append(value)
        errors.append(max(abs(Q(value,GRID)-lo),abs(Q(value,GRID)-hi)))
    budget.tick("initial_error_rounds",2)
    incoming=(up(sum(errors[:2],Q(0))),up(sum(errors[2:],Q(0))))
    return tuple(nominal),incoming,{"exponential":record,"z_squared":z2,
        "formula_intervals":intervals,"nominal_units":tuple(nominal),
        "component_error_upper_exact":tuple(errors),"initial_error_l1":incoming}

def _rhs(vectors,h,H,forcing,n,residual,budget):
    """Exact physical RHS at common denominator2**(H+192)."""
    first=max(0,n-DEGREE) if residual else 0
    last=min(n,20);hc=max(0,last-first+1)
    lo=max(0,n-DEGREE) if residual else 0
    hi=min(n,DEGREE) if residual else n
    qc=max(0,hi-lo+1);group="residual" if residual else "recurrence"
    budget.tick(group+"_h_products",5*hc)
    hp=[sum(h[j]*v[n-j] for j in range(first,last+1)) for v in vectors]
    budget.tick(group+"_square_products",3*qc)
    products=[sum(vectors[i][k]*vectors[j][n-k] for k in range(lo,hi+1))
              for i,j in ((0,0),(0,1),(1,1))]
    B=H+192
    if n==0:
        budget.tick(group+"_constant_sources")
        hp[0]+=25<<(B-3)
    if n<=DEGREE:
        budget.tick(group+"_source_products")
        hp[1]+=(25*forcing[n])<<(B-195)
    return hp[:2]+[hp[2+i]+(products[i]<<(B-383)) for i in range(3)]

def _primitive(vector,t,budget):
    value=Q(0)
    for n in reversed(range(DEGREE+1)):
        budget.tick("readout_antiderivative_terms")
        value=value*t+Q(vector[n],GRID*(n+1))
    return value*t

def solve(field,field_budget,c0,budget):
    c0=exact(c0)
    need(isinstance(field_budget,FIELD.Budget) and isinstance(budget,Budget)
         and isinstance(field,MappingProxyType)
         and any(field is owned for owned in field_budget._factory_fields),
         "Audited R14 factory field and its owning Budget required")
    need((field["label"]=="financial" and c0==CENTRE)
         or (field["label"]=="constant" and c0 in CONSTANTS),
         "Four registered five-state solves only")
    need(not any(run["field"]==field["label"] and run["centre"]==c0
                 for run in budget.runs),"Duplicate five-state solve")
    eta=2*EPSILON*field["delta"];beta_s=-c0-eta
    need(beta_s>0,"Global strictly negative saved and ideal drifts")
    lam=beta_s/D
    budget.tick("solves")
    run={"index":len(budget.runs),"field":field["label"],"centre":c0,
         "status":"started","completed_steps":0,"start_counts":dict(budget.counts),
         "eta":eta,"beta_saved":beta_s,"lambda":lam,
         "factory_preparation_counts":dict(field_budget.counts)}
    budget.runs.append(run)
    try:
        budget.progress={"phase":"tail_initial","run":run["index"]}
        budget.emit("solve_started",run)
        initials,incoming,tail=tail_initial(c0,budget)
        run["tail_initial"]=tail;budget.emit("tail_initial",tail)
        moments=[0]*5;readout_error=(Q(0),Q(0))
        for index,cell in enumerate(field["cells"]):
            budget.tick("steps")
            width=cell["right"]-cell["left"];W=bits(width)
            need(width.numerator==1 and 0<width<=Q(1,4),"Frozen dyadic panel")
            budget.tick("lambda_panel_checks")
            need(0<lam*width<1,"Original error-kernel domain")
            progress={"phase":"reward","run":run["index"],"step":index,
                      "left":cell["left"],"right":cell["right"],
                      "incoming_error_l1":incoming}
            budget.progress=progress
            budget.emit("panel_started",{"run":run["index"],"step":index,
                                        "counts":dict(budget.counts)})

            forcing,forcing_error,reward=reward_polynomial(cell["right"],width,budget)
            exact_h=list(cell["h_without_c"]);exact_h[0]+=c0/D
            H=max(192,max(bits(value) for value in exact_h));h=[]
            for value in exact_h:
                budget.tick("dyadic_h_coefficients")
                h.append(value.numerator<<(H-bits(value)))
            B=H+192
            vectors=[[value] for value in initials]
            progress.update(phase="recurrence",H=H,h_units=tuple(h),
                            vectors=vectors,residual_abs_units=[[] for _ in range(5)])
            for n in range(DEGREE):
                progress["coefficient_order_started"]=n+1
                rhs=_rhs(vectors,h,H,forcing,n,False,budget)
                denominator=(n+1)<<(B+W-192)
                for vector,value in zip(vectors,rhs):
                    budget.tick("coefficient_rounds")
                    vector.append(nearest(value,denominator))
                progress["coefficient_order_completed"]=n+1
            progress["phase"]="residual"
            residuals=progress["residual_abs_units"];shift=B+W-192
            for n in range(2*DEGREE+1):
                progress["residual_order_started"]=n
                rhs=_rhs(vectors,h,H,forcing,n,True,budget)
                for vector,value,out in zip(vectors,rhs,residuals):
                    derivative=(n+1)*vector[n+1] if n<DEGREE else 0
                    numerator=(derivative<<shift)-value
                    budget.tick("residual_abs_rounds")
                    out.append((abs(numerator)+(1<<shift)-1)>>shift)
                progress["residual_order_completed"]=n
            budget.tick("physical_residual_rounds",2)
            eps_r=up(Q(sum(sum(v) for v in residuals[:2])<<W,GRID)+forcing_error/D)
            eps_w=up(Q(sum(sum(v) for v in residuals[2:])<<W,GRID))
            xlo=max(Q(0),cell["left"]);xhi=min(RESET,cell["right"])
            overlap=(cell["right"]-xhi,cell["right"]-xlo) if xhi>xlo else None
            progress["phase"]="error_propagation"
            bounds=EK.error_bounds(lam,width,incoming=incoming,residual=(eps_r,eps_w),
                                   true_R_bound=2/beta_s,readout=overlap,budget=budget)
            progress["error_bounds"]=bounds;readout_detail=None

            if overlap is not None:
                budget.tick("readout_panels")
                t0,t1=(value/width for value in overlap)
                additions=[];rounding=[]
                progress.update(readout_additions=additions,readout_rounding=rounding,
                                cumulative_moment_units=moments)
                for k,vector in enumerate(vectors):
                    addition=width*(_primitive(vector,t1,budget)-_primitive(vector,t0,budget))
                    target=Q(moments[k],GRID)+addition
                    budget.tick("readout_rounds")
                    proposed=units(target)
                    rounding.append(abs(Q(proposed,GRID)-target))
                    additions.append(addition);moments[k]=proposed
                numerical_integral=bounds["integral_upper"]
                budget.tick("readout_error_rounds",2)
                readout_error=(
                    up(readout_error[0]+numerical_integral[0]+sum(rounding[:2],Q(0))),
                    up(readout_error[1]+numerical_integral[1]+sum(rounding[2:],Q(0))))
                readout_detail={"physical_interval":(xlo,xhi),"panel_times":overlap,
                    "normalized_times":(t0,t1),"exact_nominal_additions":tuple(additions),
                    "rounding_errors":tuple(rounding),"cumulative_nominal_units":tuple(moments),
                    "cumulative_numeric_l1":readout_error}
            record={"run":run["index"],"step":index,"left":cell["left"],"right":cell["right"],
                    "width":width,"h_common_bits":H,"h_units":tuple(h),"state_grid_bits":192,
                    "state_units":tuple(tuple(v) for v in vectors),"reward":reward,
                    "residual_abs_upper_units":tuple(tuple(v) for v in residuals),
                    "residual_grid_bits":192,"residual_orders_inclusive":(0,64),
                    "residual_units_meaning":"Q192 upper of width times physical polynomial residual",
                    "forcing_residual_addition":forcing_error/D,
                    "physical_residual_l1":(eps_r,eps_w),"error_bounds":bounds,
                    "readout":readout_detail,"endpoint_jump_l1":(Q(0),Q(0))}
            budget.tick("endpoint_coefficient_visits",5*(DEGREE+1))
            initials=[sum(vector) for vector in vectors]
            incoming=bounds["endpoint_upper"]
            run.update(completed_steps=index+1,last_endpoint_units=tuple(initials),
                       last_endpoint_error_l1=incoming,numeric_readout_l1=readout_error)
            budget.progress={"phase":"panel_computed","run":run["index"],
                             "step":index,"record":record}
            budget.emit("panel_completed",{"record":record,"counts":dict(budget.counts)})
            budget.progress={"phase":"panel_completed","run":run["index"],"step":index}

        budget.tick("field_error_values",5)
        model_mean=up(RESET*eta/beta_s**2)
        model_cov=up(6*D*RESET*eta/beta_s**4)
        field_errors=(model_mean,model_mean,model_cov,model_cov,model_cov)
        enclosed=[]
        for k,value in enumerate(moments):
            radius=readout_error[0 if k<2 else 1]+field_errors[k]
            nominal=Q(value,GRID)
            budget.tick("moment_interval_rounds",2)
            enclosed.append((down(nominal-radius),up(nominal+radius)))
        solution=MappingProxyType({
            "schema":"hepta.hcsn.r15.financial-five-moment.v1",
            "run_index":run["index"],"field":field["label"],"centre":c0,
            "alpha":Q(1),"D":D,"reset":RESET,"saturation":LENGTH,
            "beta_saved":beta_s,"eta":eta,"lambda":lam,
            "nominal_moments":tuple(Q(value,GRID) for value in moments),
            "numeric_readout_l1":readout_error,"field_errors":field_errors,
            "moment_names":NAMES,"moment_intervals":tuple(enclosed),
            "prepared_panels":len(field["cells"]),"completed_panels":run["completed_steps"],
            "source_FIELD":field["source_FIELD"],
            "compact_sha256":field.get("compact_sha256"),
            "independent_verification_sha256":field.get("independent_verification_sha256"),
            "factory_preparation_counts":MappingProxyType(dict(field_budget.counts)),
            "budget":budget,
        })
        run.update(status="constructed",end_counts=dict(budget.counts))
        budget.progress={"phase":"solve_computed","run":run["index"],
                         "five_moment_table":record_solution(solution)}
        budget.emit("solve_completed",{"run":run,
                    "five_moment_table":budget.progress["five_moment_table"]})
        budget._solutions.append(solution)
        return solution

    except BaseException as error:
        run.update(status="failed",error={"type":type(error).__name__,"message":str(error)},
                   end_counts=dict(budget.counts))
        try:budget.emit("solve_failed",{"run":run,"partial":budget.progress})
        except BaseException as save_error:run["failure_recording_error"]=str(save_error)
        raise

def moment_intervals(solution,budget):
    need(isinstance(solution,MappingProxyType) and isinstance(budget,Budget)
         and solution.get("budget") is budget
         and any(solution is owned for owned in budget._solutions),
         "Successfully constructed table and owning Budget required")
    budget.tick("moment_table_reads")
    return MappingProxyType(dict(zip(NAMES,solution["moment_intervals"])))

def record_solution(solution):
    return wire({key:value for key,value in solution.items() if key!="budget"})
