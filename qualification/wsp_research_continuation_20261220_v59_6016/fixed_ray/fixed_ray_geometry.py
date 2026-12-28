"""Exact geometry kernel only. No binder, CLI, execution request, or candidate writer.
Inputs correspond to normalized86, saved body48x86, and saved head4x49.
A future separately frozen binder must prove every source/anchor identity.
"""
from fractions import Fraction as F

class ScopeError(ValueError):
    pass

class Arithmetic:
    def __init__(self,cap=200000,bits=8192):
        self.cap=cap;self.bits=bits
        self.counts={"add":0,"sub":0,"mul":0,"div":0,"decision_order":0}
    def checked(self,x):
        if type(x) is not F:
            raise ScopeError("only original-word exact Fraction inputs")
        if abs(x.numerator).bit_length()>self.bits or x.denominator.bit_length()>self.bits:
            raise ScopeError("normalized Fraction bit bound")
        return x
    def tick(self,name):
        self.counts[name]+=1
        if sum(self.counts.values())>self.cap:
            raise ScopeError("fixed exact operation envelope")
    def add(self,a,b):
        self.tick("add");return self.checked(a+b)
    def sub(self,a,b):
        self.tick("sub");return self.checked(a-b)
    def mul(self,a,b):
        self.tick("mul");return self.checked(a*b)
    def div(self,a,b):
        self.tick("div")
        if b==0:raise ScopeError("zero divisor")
        return self.checked(a/b)
    def le(self,a,b):
        self.tick("decision_order");return a<=b

def vector(values,n,op):
    if type(values) not in (list,tuple) or len(values)!=n:
        raise ScopeError("fixed exact vector extent")
    return tuple(op.checked(x) for x in values)

def matrix(values,rows,cols,op):
    if type(values) not in (list,tuple) or len(values)!=rows:
        raise ScopeError("fixed exact matrix extent")
    return tuple(vector(x,cols,op) for x in values)

def dot(x,y,op):
    if len(x)!=len(y):raise ScopeError("matched coordinates")
    value=F(0)
    for a,b in zip(x,y):value=op.add(value,op.mul(a,b))
    return value

def norm2(x,op):
    return dot(x,x,op)

def norm2_difference(x,y,op):
    if len(x)!=len(y):raise ScopeError("matched difference coordinates")
    z=tuple(op.sub(a,b) for a,b in zip(x,y))
    return norm2(z,op)

def body_ray_table(u,current,reference,kappa_min,op,body_budget_squared=None):
    """All48 fixed source families, closed kappa>=kappa_min; no F32 rounding."""
    if reference is None:
        raise ScopeError("BODY_REFERENCE_UNBOUND; no inferred reference body")
    u=vector(u,86,op)
    current=matrix(current,48,86,op);reference=matrix(reference,48,86,op)
    kappa_min=op.checked(kappa_min)
    if not op.le(F(0),kappa_min):raise ScopeError("nonnegative fixed kappa minimum")
    if body_budget_squared is not None:
        body_budget_squared=op.checked(body_budget_squared)
        if not op.le(F(0),body_budget_squared):raise ScopeError("nonnegative declared radius")
    A=norm2(u,op)
    if A<=0:raise ScopeError("nonzero proved separator direction")
    current_row_distances=tuple(norm2_difference(a,r,op) for a,r in zip(current,reference))
    total=F(0)
    for z in current_row_distances:total=op.add(total,z)
    rows=[]
    for j in range(48):
        B=dot(u,reference[j],op)
        fixed_other=op.sub(total,current_row_distances[j])
        C=op.add(fixed_other,norm2(reference[j],op))
        unconstrained=op.div(B,A)
        kappa=unconstrained if op.le(kappa_min,unconstrained) else kappa_min
        q=op.add(op.sub(op.mul(A,op.mul(kappa,kappa)),
                           op.mul(F(2),op.mul(B,kappa))),C)
        if q<0:raise ScopeError("nonnegative distance identity")
        rows.append({"source_unit":j,"A":str(A),"B":str(B),"C":str(C),
            "other_unchanged_body_distance_squared":str(fixed_other),
            "closed_ray_kappa_at_minimum":str(kappa),
            "gate_positive_kappa_attained":kappa>0,
            "required_anchor_radius_squared":str(q),
            "declared_body_radius_squared":None if body_budget_squared is None else str(body_budget_squared),
            "necessary_unrounded_body_geometry_passed":None if body_budget_squared is None else op.le(q,body_budget_squared),
            "actual_gate_or_F32_admission":False})
    return {"scope":"unrounded real parameter geometry; stored exclusion needs a rounding bound",
        "families":rows,"family_count":48,"separator_A":str(A),
        "unmodified_body_anchor_distance_squared":str(total),
        "zero_kappa_is_only_closed_ray_lower_bound":True}

def head_merge_lower_bounds(current,reference,receivers,op,head_budget_squared):
    """One predeclared distinct receiver per source, all48 retained.
    Computes four-output and v3=0 geometric lower bounds, no readout candidate.
    """
    current=matrix(current,4,49,op);reference=matrix(reference,4,49,op)
    head_budget_squared=op.checked(head_budget_squared)
    if not op.le(F(0),head_budget_squared):
        raise ScopeError("nonnegative original head radius")
    if type(receivers) not in (list,tuple) or len(receivers)!=48:
        raise ScopeError("explicit fixed48 receiver map; no receiver search")
    if any(type(k) is not int or not 0<=k<48 or k==j for j,k in enumerate(receivers)):
        raise ScopeError("distinct in-range receiver for each source")
    curcols=tuple(tuple(current[r][j] for r in range(4)) for j in range(48))
    refcols=tuple(tuple(reference[r][j] for r in range(4)) for j in range(48))
    bias=tuple(current[r][48] for r in range(4))
    refbias=tuple(reference[r][48] for r in range(4))
    diffs=tuple(norm2_difference(c,r,op) for c,r in zip(curcols,refcols))
    total_columns=F(0)
    for z in diffs:total_columns=op.add(total_columns,z)
    bias_delta=tuple(op.sub(x,y) for x,y in zip(bias,refbias))
    bias_distance=norm2(bias_delta,op)
    result=[]
    for j,k in enumerate(receivers):
        fixed_other=op.sub(op.sub(total_columns,diffs[j]),diffs[k])
        merge_delta=tuple(op.sub(op.add(curcols[k][r],curcols[j][r]),refcols[k][r])
                          for r in range(4))
        receiver_distance=norm2(merge_delta,op)
        K=op.add(op.add(op.add(fixed_other,norm2(refcols[j],op)),
                         receiver_distance),bias_distance)
        center=tuple(op.sub(refcols[j][r],bias_delta[r]) for r in range(4))
        lower4=op.sub(K,op.mul(F(1,2),norm2(center,op)))
        lower3=op.sub(K,op.mul(F(1,2),norm2(center[:3],op)))
        if lower4<0 or lower3<lower4:
            raise ScopeError("exact quadratic minimum identity")
        result.append({"source_unit":j,"receiver_unit":k,
            "head_quadratic_constant":str(K),
            "unconstrained_v4_required_radius_squared":str(lower4),
            "v3_zero_required_radius_squared":str(lower3),
            "declared_original_head_radius_squared":str(head_budget_squared),
            "necessary_unrounded_head_geometry_v4_passed":op.le(lower4,head_budget_squared),
            "necessary_unrounded_head_geometry_v3_zero_passed":op.le(lower3,head_budget_squared),
            "readout_or_checkpoint_created":False})
    return {"scope":"unrounded real parameter geometry; stored exclusion needs a rounding bound",
        "families":result,"family_count":48,"receiver_selection_in_this_kernel":False}

def admission_stub(*args,**kwargs):
    raise ScopeError("SOURCE_ONLY: original checkpoint/reference/feature-order binder and unique request not frozen")
