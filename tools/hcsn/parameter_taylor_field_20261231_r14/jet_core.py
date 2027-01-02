"""Fixed p6 jet and dyadic degree32 spatial polynomials, full degree64 residuals.

Nominal state coefficients are Q192 integers. Common-denominator integer RHS
products are exact; normalization rounds are included in complete residuals.
No import-time model execution.
"""
from fractions import Fraction as Q
from types import MappingProxyType
import hashlib,json,math,re,time
from tools.hcsn.parameter_taylor_field_20261231_r14 import error_kernels as EK
D=Q(8,25)
EPSILON=Q(1,10)
LENGTH=Q(16)
RESET=Q(17,20)
REFRACTORY=Q(1,5)
RADIUS=Q(1,200)
CENTRE=Q(-1944656781398585,4503599627370496)
GRID=1<<192
DEGREE=32
ORDER=6
COMPACT_BYTES=1003249
COMPACT_SHA="7871f2217a41c5f855de1645ea0c172acc7560f6071bc800e75afc18fb8288eb"
VERIFICATION_BYTES=11081
VERIFICATION_SHA="b1196aa544f094d0b4a9c5fdff5735ab82ef4fddd42523e27e3399664891db52"
FIELD_SHA="46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
EXTRACTOR_SHA="de7d0e94ec97d6640a4f3e76d546a1f253d6fa9d36fc3b83783431776daafe7e"
VERIFIER_SHA="9f627488203d93516077cdc2eba1c66b49c2a53f87cc5906828efb0987f42070"
CONSTANTS=(Q(-7,10),Q(-1,2),Q(-3,10))
_RATIONAL=re.compile(r"[+-]?[0-9]+(?:/[1-9][0-9]*)?\Z")
LIMITS={"compact_loads":1,"field_prepares":2,"prepared_cells":221,
"field_transform_terms":51051,"solves":4,"steps":349,"lambda_panel_checks":349,
"initial_coefficient_rounds":56,"initial_error_rounds":8,"dyadic_h_coefficients":7329,
"recurrence_h_products":2257332,"recurrence_square_products":5159616,
"recurrence_shift_products":134016,"coefficient_rounds":156352,
"residual_h_products":3385998,"residual_square_products":10641708,
"residual_shift_products":138204,"residual_abs_rounds":317590,
"endpoint_coefficient_visits":161238,"readout_panels":349,
"readout_antiderivative_terms":322476,"readout_rounds":4886,"readout_error_rounds":698,
"field_error_coefficients":56,"kernel_calls":1047,"kernel_terms":52350,
"kernel_roundings":535000,"error_bound_calls":349,"readout_error_calls":349,
"moment_query_calls":210,"horner_steps":2940,"field_error_terms":2940,
"query_roundings":15960}

def need(value,message):
    if not value: raise ValueError(message)
def exact(value):
    if type(value) in (int,Q): return Q(value)
    if type(value) is str and _RATIONAL.fullmatch(value): return Q(value)
    raise ValueError("Exact native int/Fraction/rational string required")
def nearest_ratio(numerator,denominator):
    need(denominator>0,"Positive normalization denominator")
    n,r=divmod(numerator,denominator)
    return n+(2*r>denominator or (2*r==denominator and n%2!=0))
def units(value):
    return nearest_ratio(value.numerator*GRID,value.denominator)
def up(value):
    return Q(-((-value.numerator*GRID)//value.denominator),GRID)
def dyadic_bits(value):
    d=value.denominator
    need(d>0 and d&(d-1)==0,"Fixed dyadic coefficient required")
    return d.bit_length()-1
def wire(value):
    if type(value) is Q: return str(value)
    if isinstance(value,(dict,MappingProxyType)):
        return {str(k):wire(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)): return [wire(v) for v in value]
    return value
def strict_json(raw):
    def pairs(items):
        out={}
        for k,v in items:
            need(k not in out,"Duplicate JSON key");out[k]=v
        return out
    def bad(value): raise ValueError("Nonfinite JSON: "+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

class Budget:
    def __init__(self,hook=None):
        self.started=time.monotonic();self.seconds=300
        self.counts={key:0 for key in LIMITS};self.hook=hook
        self.runs=[];self.progress={};self.rejections=[]
        self._factory_fields=[];self._constructed_solutions=[]
    def tick(self,key,amount=1):
        need(type(amount) is int and amount>=0 and key in LIMITS,"Registered nonnegative budget")
        elapsed=time.monotonic()-self.started
        if elapsed>self.seconds or self.counts[key]+amount>LIMITS[key]:
            self.rejections.append({"operation":key,"amount":amount,"prior":self.counts[key],"elapsed":elapsed})
            if elapsed>self.seconds: raise TimeoutError("Fixed R14 scientific budget")
            raise RuntimeError("Fixed R14 operation budget: "+key)
        self.counts[key]+=amount
    def emit(self,kind,record):
        if self.hook is not None: self.hook(kind,wire(record))

def transform(coefficients,origin,slope,budget):
    out=[]
    for k in range(21):
        budget.tick("field_transform_terms",21-k)
        out.append((-slope)**k*sum((coefficients[j]*math.comb(j,k)*origin**(j-k)
                                  for j in range(k,21)),Q(0)))
        budget.progress["transformed_prefix"]=tuple(out)
    return tuple(out)

def _prepare(pieces,delta,label,budget):
    budget.tick("field_prepares")
    need(label in ("constant","financial"),"Registered field")
    delta=exact(delta)
    need(0<=delta<=Q(1,10**12),"Uniform field error contract")
    owned=[];previous=Q(0);previous_value=None
    for row in pieces:
        left,right=exact(row["left"]),exact(row["right"])
        coeff=tuple(exact(v) for v in row["coefficients"])
        width=right-left
        need(len(coeff)==21 and left==previous and 0<width<=16,"Complete field geometry")
        wbits=dyadic_bits(width)
        need(width.numerator==1 or (wbits==0 and width==16),"Power-of-two source width")
        need(width>=Q(1,128) and (left/width).denominator==1,"Registered source cell")
        for v in coeff: dyadic_bits(v)
        if previous_value is not None: need(coeff[0]==previous_value,"Continuous original field")
        previous=right;previous_value=sum(coeff,Q(0));owned.append((left,right,coeff))
    need(previous==LENGTH,"Complete fixed field")
    terminal=previous_value;cells=[]
    for left,right,coeff in reversed(owned):
        count=1
        while (right-left)/count>Q(1,4): count*=2
        width=(right-left)/count
        for j in range(count):
            budget.tick("prepared_cells")
            xright=right-j*width
            budget.progress={"phase":"prepare","label":label,"left":xright-width,
                             "right":xright,"transformed_prefix":()}
            local=list(transform(coeff,(xright-left)/(right-left),width/(right-left),budget))
            local[0]-=terminal
            h=tuple(EPSILON*v/D for v in local)
            for v in h: dyadic_bits(v)
            row=MappingProxyType({"left":xright-width,"right":xright,"h_without_c":h})
            cells.append(row)
            budget.emit("prepared_panel",{"field":label,"index":len(cells)-1,"panel":row})
    need(len(cells)==(64 if label=="constant" else 157),"Fixed step count, no adaptive grid")
    return MappingProxyType({"label":label,"cells":tuple(cells),"delta":delta,
                             "terminal":terminal,"source_FIELD":FIELD_SHA if label=="financial" else None})

def constant_field(budget):
    field=_prepare([{"left":0,"right":16,"coefficients":[0]*21}],Q(0),"constant",budget)
    budget._factory_fields.append(field)
    return field

def compact_field(raw,verification_raw,budget):
    budget.tick("compact_loads")
    need(type(raw) is bytes and len(raw)==COMPACT_BYTES
         and hashlib.sha256(raw).hexdigest()==COMPACT_SHA,"Frozen ordinary compact bytes")
    need(type(verification_raw) is bytes and len(verification_raw)==VERIFICATION_BYTES
         and hashlib.sha256(verification_raw).hexdigest()==VERIFICATION_SHA,"Frozen independent verification")
    table,receipt=strict_json(raw),strict_json(verification_raw)
    need(receipt["accepted"] is True and receipt["qualified_for_science"] is True
         and len(receipt["checks"])==6 and all(x is True for x in receipt["checks"].values())
         and receipt["source_sha256_before"]==receipt["source_sha256_after"]==VERIFIER_SHA,
         "Independent saved-evidence premise")
    need(receipt["compact_identity"]["sha256"]==COMPACT_SHA
         and receipt["compact_identity"]["bytes"]==COMPACT_BYTES
         and receipt["compact_identity"]["original_FIELD_sha256"]==FIELD_SHA,"Input chain")
    need(table["schema"]=="hepta.hcsn.fixed-hx-compact-pieces.v1"
         and table["status"]=="source_complete" and table["degree"]==20
         and table["domain"]==["0","16"] and table["patch_count"]==157
         and len(table["patches"])==157 and table["admission"]["accepted"] is True
         and table["source_FIELD"]["sha256"]==FIELD_SHA
         and table["extractor_source_sha256"]==EXTRACTOR_SHA,"Compact fixed source")
    delta=exact(table["delta_g"])
    need(max(exact(p["error_terms"]["total"]) for p in table["patches"])==delta,
         "Original conservative total retained")
    pieces=tuple({"left":p["left"],"right":p["right"],"coefficients":tuple(p["coefficients"])}
                 for p in table["patches"])
    prepared=dict(_prepare(pieces,delta,"financial",budget))
    prepared["compact_sha256"]=COMPACT_SHA
    prepared["independent_verification_sha256"]=VERIFICATION_SHA
    field=MappingProxyType(prepared)
    budget._factory_fields.append(field)
    return field

def _rhs(vectors,h,H,n,residual,budget):
    """Return exact integer RHS numerators with denominator 2**(H+192)."""
    first=max(0,n-DEGREE) if residual else 0
    last=min(n,20)
    hc=max(0,last-first+1)
    lo=max(0,n-DEGREE) if residual else 0
    hi=min(n,DEGREE) if residual else n
    qc=max(0,hi-lo+1)
    group="residual" if residual else "recurrence"
    budget.tick(group+"_h_products",14*hc)
    hp=[sum(h[j]*v[n-j] for j in range(first,last+1)) for v in vectors]
    budget.tick(group+"_square_products",28*qc)
    square=[]
    for k in range(7):
        square.append(sum(vectors[j][i]*vectors[k-j][n-i]
                          for j in range(k+1) for i in range(lo,hi+1)))
    B=H+192
    output=[]
    budget.tick(group+"_shift_products",12 if n<=DEGREE else 0)
    for k in range(7):
        shift=(vectors[k-1][n]<<(B-198)) if k and n<=DEGREE else 0
        source=(25<<(B-3)) if k==0 and n==0 else 0
        output.append(hp[k]+shift+source)
    for k in range(7):
        shift=(vectors[7+k-1][n]<<(B-198)) if k and n<=DEGREE else 0
        output.append(hp[7+k]+shift+(square[k]<<(B-383)))
    return output

def _primitive(vector,t,budget):
    value=Q(0)
    for n in reversed(range(DEGREE+1)):
        budget.tick("readout_antiderivative_terms")
        value=value*t+Q(vector[n],GRID*(n+1))
    return value*t

def solve(field,c0,budget):
    c0=exact(c0)
    need(isinstance(field,MappingProxyType) and isinstance(budget,Budget)
         and any(field is owned for owned in budget._factory_fields),
         "This Budget factory field identity required")
    need((field["label"]=="financial" and c0==CENTRE)
         or (field["label"]=="constant" and c0 in CONSTANTS),"Four registered solves only")
    need(not any(r["field"]==field["label"] and r["centre"]==c0 for r in budget.runs),
         "Duplicate solve not registered")
    eta=2*EPSILON*field["delta"]
    beta=-c0-RADIUS
    beta_s=beta-eta
    need(beta_s>0,"Strict negative drift margin")
    lam=beta_s/D
    budget.tick("solves")
    run={"index":len(budget.runs),"field":field["label"],"centre":c0,"status":"started",
         "completed_steps":0,"start_counts":dict(budget.counts),"eta":eta,"beta_s":beta_s,
         "lambda":lam,"nominal_grid_bits":192,"residual_format":"absolute upper Q192 units"}
    budget.runs.append(run)
    try:
        budget.emit("solve_started",run)
        true_initial=tuple(RADIUS**k/(-c0)**(k+1) for k in range(7))+tuple(
            (k+1)*(k+2)*D*RADIUS**k/(-c0)**(k+3) for k in range(7))
        initials=[]
        for value in true_initial:
            budget.tick("initial_coefficient_rounds");initials.append(units(value))
        budget.tick("initial_error_rounds",2)
        er=up(sum((abs(Q(initials[k],GRID)-true_initial[k]) for k in range(7)),Q(0)))
        ew=up(sum((abs(Q(initials[7+k],GRID)-true_initial[7+k]) for k in range(7)),Q(0)))
        incoming=(er,ew);moments=[0]*14;readout_error=(Q(0),Q(0))
        run["exact_tail_initial"]=true_initial
        run["initial_units"]=tuple(initials);run["initial_error_l1"]=incoming
        budget.emit("initial_state",{"run":run["index"],"values":true_initial,
                                    "units":tuple(initials),"error_l1":incoming})
        for index,cell in enumerate(field["cells"]):
            budget.tick("steps")
            budget.emit("panel_started",{"run":run["index"],"step":index,"counts":dict(budget.counts)})
            width=cell["right"]-cell["left"];W=dyadic_bits(width)
            need(width.numerator==1 and width<=Q(1,4),"Fixed normalized dyadic panel")
            budget.tick("lambda_panel_checks")
            need(0<lam*width<1,"N48/49 kernel domain must hold on every panel")
            exact_h=list(cell["h_without_c"]);exact_h[0]+=c0/D
            H=max(192,max(dyadic_bits(v) for v in exact_h));h=[]
            for value in exact_h:
                budget.tick("dyadic_h_coefficients")
                h.append(value.numerator<<(H-dyadic_bits(value)))
            B=H+192
            vectors=[[value] for value in initials]
            progress={"phase":"recurrence","run":run["index"],"step":index,
                      "left":cell["left"],"right":cell["right"],"H":H,
                      "h_units":tuple(h),"incoming_error_l1":incoming,
                      "vectors":vectors,"residual_abs_units":[[] for _ in range(14)]}
            budget.progress=progress
            for n in range(DEGREE):
                progress["coefficient_order_started"]=n+1
                rhs=_rhs(vectors,h,H,n,False,budget)
                denominator=(n+1)<<(B+W-192)
                for vector,value in zip(vectors,rhs):
                    budget.tick("coefficient_rounds")
                    vector.append(nearest_ratio(value,denominator))
                progress["coefficient_order_completed"]=n+1
            progress["phase"]="residual"
            residuals=progress["residual_abs_units"]
            shift=B+W-192
            for n in range(2*DEGREE+1):
                progress["residual_order_started"]=n
                rhs=_rhs(vectors,h,H,n,True,budget)
                for vector,value,out in zip(vectors,rhs,residuals):
                    derivative=(n+1)*vector[n+1] if n<DEGREE else 0
                    numerator=(derivative<<shift)-value
                    budget.tick("residual_abs_rounds")
                    bound=(abs(numerator)+(1<<shift)-1)>>shift
                    out.append(bound)
                progress["residual_order_completed"]=n
            eps_r=Q(sum(sum(v) for v in residuals[:7])<<W,GRID)
            eps_w=Q(sum(sum(v) for v in residuals[7:])<<W,GRID)
            xlo=max(Q(0),cell["left"]);xhi=min(RESET,cell["right"])
            overlap=(cell["right"]-xhi,cell["right"]-xlo) if xhi>xlo else None
            progress["phase"]="error_propagation"
            bounds=EK.error_bounds(lam,width,incoming=incoming,residual=(eps_r,eps_w),
                                   true_R_bound=1/beta_s,readout=overlap,budget=budget)
            progress["error_bounds"]=bounds
            progress["cumulative_moment_units"]=moments
            readout_detail=None
            if overlap is not None:
                budget.tick("readout_panels")
                t0,t1=(value/width for value in overlap)
                additions=[];rounding=[]
                progress["readout_additions"]=additions
                progress["readout_rounding"]=rounding
                for k,vector in enumerate(vectors):
                    addition=width*(_primitive(vector,t1,budget)-_primitive(vector,t0,budget))
                    target=Q(moments[k],GRID)+addition
                    budget.tick("readout_rounds")
                    proposal=units(target)
                    rounding.append(abs(Q(proposal,GRID)-target))
                    additions.append(addition);moments[k]=proposal
                numerical_integral=bounds["integral_upper"]
                budget.tick("readout_error_rounds",2)
                readout_error=(
                    up(readout_error[0]+numerical_integral[0]+sum(rounding[:7],Q(0))),
                    up(readout_error[1]+numerical_integral[1]+sum(rounding[7:],Q(0))))
                readout_detail={"physical_interval":(xlo,xhi),"panel_times":overlap,
                    "normalized_times":(t0,t1),"exact_nominal_additions":tuple(additions),
                    "rounding_errors":tuple(rounding),"cumulative_nominal_units":tuple(moments),
                    "cumulative_numeric_l1":readout_error}
            record={"run":run["index"],"step":index,"left":cell["left"],"right":cell["right"],
                "width":width,"h_common_bits":H,"h_units":tuple(h),"state_grid_bits":192,
                "state_units":tuple(tuple(v) for v in vectors),
                "residual_abs_upper_units":tuple(tuple(v) for v in residuals),
                "residual_grid_bits":192,"residual_orders_inclusive":(0,64),
                "physical_residual_l1":(eps_r,eps_w),"error_bounds":bounds,
                "readout":readout_detail,"endpoint_jump_l1":(Q(0),Q(0))}
            budget.tick("endpoint_coefficient_visits",14*(DEGREE+1))
            initials=[sum(vector) for vector in vectors]
            incoming=bounds["endpoint_upper"]
            run["completed_steps"]=index+1
            run["last_endpoint_units"]=tuple(initials)
            run["last_endpoint_error_l1"]=incoming
            run["numeric_readout_l1"]=readout_error
            budget.progress={"phase":"panel_computed","run":run["index"],"step":index,"record":record}
            budget.emit("panel_completed",{"record":record,"counts":dict(budget.counts)})
            budget.progress={"phase":"panel_completed","run":run["index"],"step":index}
        fm=[];fv=[]
        for k in range(7):
            budget.tick("field_error_coefficients",2)
            fm.append(up(RADIUS**k*eta*(k+1)*RESET/beta_s**(k+2)))
            fv.append(up(RADIUS**k*eta*(k+1)*(k+2)*(k+3)*D*RESET/beta_s**(k+4)))
        solution=MappingProxyType({"schema":"hepta.hcsn.r14.moment-jet.v1",
            "run_index":run["index"],"field":field["label"],"centre":c0,"rho":RADIUS,
            "D":D,"reset":RESET,"refractory":REFRACTORY,"saturation":LENGTH,
            "beta_ideal":beta,"beta_saved":beta_s,"lambda":lam,"eta":eta,
            "m_nominal":tuple(Q(v,GRID) for v in moments[:7]),
            "v_nominal":tuple(Q(v,GRID) for v in moments[7:]),
            "numeric_l1":readout_error,"field_coeff_error":(tuple(fm),tuple(fv)),
            "prepared_panels":len(field["cells"]),"completed_panels":run["completed_steps"],
            "source_FIELD":field["source_FIELD"],
            "compact_sha256":field.get("compact_sha256"),
            "independent_verification_sha256":field.get("independent_verification_sha256"),
            "budget":budget})
        run.update(status="constructed",end_counts=dict(budget.counts))
        budget.emit("solve_completed",{"run":run,
            "coefficient_field":{k:v for k,v in solution.items() if k!="budget"}})
        budget._constructed_solutions.append(solution)
        return solution
    except BaseException as error:
        run.update(status="failed",error={"type":type(error).__name__,"message":str(error)},
                   end_counts=dict(budget.counts))
        try: budget.emit("solve_failed",{"run":run,"partial":budget.progress})
        except BaseException as save_error: run["failure_recording_error"]=str(save_error)
        raise

def query(solution,c):
    """No new ODE; c must already be the actual exact decoded scalar."""
    need(isinstance(solution,MappingProxyType),"Immutable coefficient field required")
    owner=solution.get("budget")
    need(isinstance(owner,Budget) and any(solution is owned for owned in owner._constructed_solutions),
         "Successfully constructed solution identity required")
    c=exact(c);d=c-solution["centre"]
    row=EK.query_moments(solution["m_nominal"],solution["v_nominal"],
        numeric_l1=solution["numeric_l1"],field_coeff_error=solution["field_coeff_error"],
        d=d,rho=solution["rho"],beta=solution["beta_ideal"],a=solution["reset"],
        D=solution["D"],budget=solution["budget"])
    row.update(c=c,centre=solution["centre"],run_index=solution["run_index"],field=solution["field"])
    solution["budget"].emit("moment_query",row)
    return row

def record(solution):
    """Serializable coefficient object; the exact query error contract is retained."""
    return wire({key:value for key,value in solution.items() if key!="budget"})
