"""Constructive positive shooting with exact saved polynomial residuals."""
from fractions import Fraction as F
import math
import time
from types import MappingProxyType

DEGREE = 48
DENOMINATOR = 1 << 256
LENGTH = F(16)
MAX_WIDTH = F(1,8)
MATRIX_NORM = F(7,2)
LIMITS = {"steps":384,"field_transform_terms":88704,
          "rounded_s_coefficients":18432,"integrated_r_coefficients":18816,
          "recurrence_convolution_terms":400000,"residual_convolution_terms":600000,
          "queries":16}

class Budget:
    def __init__(self, seconds=180, record_hook=None):
        self.started = time.perf_counter()
        self.seconds = seconds
        self.counts = {key:0 for key in LIMITS}
        self.runs = []
        self.rejections = []
        self.record_hook = record_hook
    def emit(self, kind, record):
        if self.record_hook is not None:
            self.record_hook(kind,dict(record))
    def tick(self, key, amount=1):
        elapsed = time.perf_counter()-self.started
        reason = ("time_limit" if elapsed>self.seconds else
                  "operation_limit" if self.counts[key]+amount>LIMITS[key] else None)
        if reason is not None:
            self.rejections.append({"operation":key,"requested":amount,
                                    "count_before":self.counts[key],"reason":reason,
                                    "elapsed_seconds":elapsed})
            if reason=="time_limit": raise TimeoutError("Frozen shooting time limit")
            raise RuntimeError("Frozen operation limit: "+key)
        self.counts[key] += amount

def rounded(value):
    """Nearest ties-to-even on a fixed dyadic coefficient grid."""
    value = F(value)
    q,r = divmod(value.numerator*DENOMINATOR,value.denominator)
    if 2*r > value.denominator or (2*r == value.denominator and q%2):
        q += 1
    return F(q,DENOMINATOR)

def upward(value):
    value = F(value)
    return F(-((-value.numerator*DENOMINATOR)//value.denominator),DENOMINATOR)

def exp_upper(value):
    """Positive Taylor enclosure only on the declared small domain."""
    value = F(value)
    if not 0 <= value <= F(7,16):
        raise ValueError("Exponential proof domain")
    term = total = F(1)
    for j in range(1,49):
        term *= value/j
        total += term
    tail = term*value/49/(1-value/50)
    return upward(total+tail)

def evaluate(coefficients,argument):
    value = F(0)
    for coefficient in reversed(coefficients):
        value = value*argument+coefficient
    return value

def runtime_evaluate(coefficients,argument):
    value = 0.0
    for coefficient in reversed(coefficients):
        value = value*argument+float(coefficient)
    if not math.isfinite(value):
        raise ArithmeticError("Nonfinite binary64 polynomial evaluation")
    return value

def transform(coefficients,origin,slope,budget,progress):
    """Exact coefficients of G(origin-slope*s)."""
    output = []
    progress.update(phase="field_transform",field_prefix=())
    for k in range(21):
        budget.tick("field_transform_terms",21-k)
        output.append((-slope)**k*sum(
            (coefficients[j]*math.comb(j,k)*origin**(j-k) for j in range(k,21)),F(0)))
        progress["field_prefix"] = tuple(output)
    budget.emit("field_complete",progress)
    return tuple(output)

def segment(r0,s0,width,field,incoming_error,budget,progress):
    """R is the exact integral of S, hence its derivative is the same forward."""
    budget.tick("steps")
    r,s = [F(r0)],[F(s0)]
    progress.update(phase="recurrence",r_prefix=tuple(r),s_prefix=tuple(s),residual_prefix=())
    for n in range(DEGREE):
        budget.tick("integrated_r_coefficients")
        r.append(width*s[n]/(n+1))
        progress["r_prefix"] = tuple(r)
        count = min(n,20)+1
        budget.tick("recurrence_convolution_terms",count)
        product = sum((field[k]*s[n-k] for k in range(count)),F(0))
        budget.tick("rounded_s_coefficients")
        s.append(rounded(width*(F(25,8)*r[n]+F(5,16)*product)/(n+1)))
        progress["s_prefix"] = tuple(s)
    budget.tick("integrated_r_coefficients")
    r.append(width*s[DEGREE]/(DEGREE+1))
    progress.update(r_prefix=tuple(r),phase="residual")
    budget.emit("recurrence_complete",progress)
    assert all((j+1)*r[j+1] == width*s[j] for j in range(DEGREE+1))
    residual = []
    for j in range(DEGREE+21):
        first,last = max(0,j-DEGREE),min(j,20)
        budget.tick("residual_convolution_terms",max(0,last-first+1))
        product = sum((field[k]*s[j-k] for k in range(first,last+1)),F(0))
        derivative = (j+1)*s[j+1] if j<DEGREE else F(0)
        r_value = r[j] if j<len(r) else F(0)
        residual.append(derivative-width*(F(25,8)*r_value+F(5,16)*product))
        progress["residual_prefix"] = tuple(residual)
    progress["phase"] = "error_propagation"
    budget.emit("residual_complete",progress)
    rho = sum(map(abs,residual),F(0))
    z = MATRIX_NORM*width
    exponential = exp_upper(z)
    error = upward(exponential*incoming_error+(exponential-1)/z*rho)
    return {"r":tuple(r),"s":tuple(s),"residual":tuple(residual),
            "residual_l1":rho,"error":error,"exponential_upper":exponential,
            "r_end":sum(r,F(0)),"s_end":sum(s,F(0))}

def dyadic_power(value):
    value = F(value)
    return (value>0 and value.numerator & (value.numerator-1)==0
            and value.denominator & (value.denominator-1)==0)

def solve(pieces,field_error=F(0),budget=None):
    """Exact local field polynomials; separate proof of |g_ideal|<=1 required.

    The caller must justify uniform field_error. Here only representation and
    numerical residual propagation are checked, without financial oracle calls.
    """
    budget = budget if budget is not None else Budget()
    field_error = F(field_error)
    if not 0<=field_error<=F(1,10**12) or not 1<=len(pieces)<=256:
        raise ValueError("Declared field hypothesis")
    owned,previous = [],F(0)
    for row in pieces:
        left,right = F(row["left"]),F(row["right"])
        coefficients = tuple(F(x) for x in row["coefficients"])
        width = right-left
        if (left!=previous or not left<right<=LENGTH or len(coefficients)!=21
                or not dyadic_power(width) or width<F(1,256)
                or (left/width).denominator!=1):
            raise ValueError("Invalid frozen dyadic field coverage")
        owned.append((left,right,coefficients))
        previous = right
    if previous!=LENGTH:
        raise ValueError("Incomplete field")
    records,r0,s0,error = [],F(0),F(1),F(0)
    run = {"run_index":len(budget.runs),"status":"started","steps":[],
           "field_error":field_error,"start_counts":dict(budget.counts)}
    budget.runs.append(run)
    progress = None
    try:
        for left,right,coefficients in reversed(owned):
            whole = right-left
            count = 1
            while whole/count>MAX_WIDTH:
                count *= 2
            width = whole/count
            for i in range(count):
                x_right = right-i*width
                progress = {"step_index":len(records),"status":"started",
                            "x_left":x_right-width,"x_right":x_right,
                            "counts_before":dict(budget.counts)}
                run["steps"].append(progress)
                budget.emit("step_started",progress)
                origin,slope = (x_right-left)/whole,width/whole
                field = transform(coefficients,origin,slope,budget,progress)
                record = segment(r0,s0,width,field,error,budget,progress)
                record.update({"x_left":x_right-width,"x_right":x_right,
                               "field_coefficients":field,"incoming_error":error})
                records.append(record)
                r0,s0,error = record["r_end"],record["s_end"],record["error"]
                progress.clear()
                progress.update({"step_index":len(records)-1,"status":"completed",
                                 "record":dict(record),"counts_after":dict(budget.counts)})
                budget.emit("step_completed",progress)
        if r0<=0:
            raise ArithmeticError("Nonpositive stored normalization")
        run.update(status="constructed",end_counts=dict(budget.counts))
    except BaseException as error:
        run.update(status="failed",failure={"type":type(error).__name__,"message":str(error)},
                   end_counts=dict(budget.counts))
        if progress is not None and progress.get("status")!="completed":
            progress.update(status="failed",failure=dict(run["failure"]),
                            counts_at_failure=dict(budget.counts))
        try:
            budget.emit("run_failed",run)
        except BaseException as hook_error:
            run["failure_recording_error"]={"type":type(hook_error).__name__,"message":str(hook_error)}
        raise
    return MappingProxyType({"steps":tuple(MappingProxyType(row) for row in records),
            "denominator":r0,"endpoint_error":error,"field_error":field_error,
            "counts_at_solve":MappingProxyType(dict(budget.counts)),"budget":budget})

def query(solution,location):
    """Same real forward/derivative, plus actual binary64 evaluation error."""
    if isinstance(location,bool) or isinstance(location,complex):
        raise ValueError("Query must be a real state, not Boolean or complex")
    location = F(location)
    if not 0<=location<=LENGTH:
        raise ValueError("Query outside [0,16]")
    solution["budget"].tick("queries")
    record = next(row for row in solution["steps"]
                  if row["x_left"]<=location<=row["x_right"])
    width = record["x_right"]-record["x_left"]
    argument = (record["x_right"]-location)/width
    denominator = solution["denominator"]
    real_value = evaluate(record["r"],argument)/denominator
    real_derivative = -evaluate(record["s"],argument)/denominator
    fden = float(denominator)
    value = runtime_evaluate(record["r"],float(argument))/fden
    derivative = -runtime_evaluate(record["s"],float(argument))/fden
    if not math.isfinite(value) or not math.isfinite(derivative):
        raise ArithmeticError("Nonfinite binary64 result")
    numeric_value_error = ((record["error"]+solution["endpoint_error"])/denominator
                           +abs(F(value)-real_value))
    numeric_derivative_error = ((record["error"]+3*solution["endpoint_error"])/denominator
                                +abs(F(derivative)-real_derivative))
    field_error = solution["field_error"]
    return {"x":location,"value":value,"derivative":derivative,
            "real_value":real_value,"real_derivative":real_derivative,
            "numeric_value_error":numeric_value_error,"numeric_derivative_error":numeric_derivative_error,
            "ideal_value_error":numeric_value_error+F(3,10)*field_error,
            "ideal_derivative_error":numeric_derivative_error+F(53,100)*field_error,
            "scope":"finite [0,16], exact rational query, fixed field and D/q/epsilon"}
