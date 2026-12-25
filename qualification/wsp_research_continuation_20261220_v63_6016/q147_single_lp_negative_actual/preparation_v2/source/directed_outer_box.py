"""SOURCE_ONLY: original P196 box to inward finite F32 endpoints."""
from fractions import Fraction as F
import struct
import rational_f32 as rn
import exact_f32_round as lift

D=147
MAX32=0x7f7fffff
SIGN=1<<31

def need(ok,message):
    if not ok: raise ValueError(message)

def next_up(w):
    m=w&0x7fffffff
    need(0<=w<1<<32 and m<=MAX32,"finite F32")
    if m==0:return 1
    if w&SIGN:return w-1
    need(w<MAX32,"finite successor")
    return w+1

def next_down(w):
    m=w&0x7fffffff
    need(0<=w<1<<32 and m<=MAX32,"finite F32")
    if m==0:return SIGN|1
    if w&SIGN:
        need(m<MAX32,"finite predecessor")
        return w+1
    return w-1

def directed(x,lower,count):
    need(type(x) is F and type(lower) is bool,"exact endpoint")
    need(-F(1<<127)<x<F(1<<127),"original small outer box has finite adjacent values")
    w=rn.round_rational_to_f32(x,zero_sign=0)
    count["domain_RN32_seed_calls"]+=1
    rn.verify_rational_nearest_even(x,w,zero_sign=0)
    count["domain_seed_independent_RN_checks"]+=1
    v=rn.f32_value(w)
    if (lower and v<x) or (not lower and v>x):
        w=next_up(w) if lower else next_down(w)
        count["domain_adjacent_corrections"]+=1
    if rn.f32_value(w)==0:w=0
    v=rn.f32_value(w)
    need(v>=x if lower else v<=x,"inward direction")
    n=next_down(w) if lower else next_up(w)
    nv=rn.f32_value(n)
    need(nv<x if lower else nv>x,"independent adjacent extremality")
    count["domain_directed_endpoint_checks"]+=1
    return w,lift.lift_f32_word_to_f64(w),v

def build(compiled,e6_B49_words,record,check_budget):
    parent=compiled["parent_exact"];half=compiled["halfside"]
    need(len(parent)==196 and all(type(x) is F for x in parent),"exact P196")
    need(type(e6_B49_words) is bytes and len(e6_B49_words)==392,"original B49 bytes")
    need(e6_B49_words==compiled["theta0"][147:].tobytes(),"all49 fixed F64 words unchanged")
    need(type(half) is F and half>0,"original halfside")
    B=tuple(F.from_float(v) for v in struct.unpack("<49d",e6_B49_words))
    count={"fixed_B_squared_terms":0,"domain_coordinates":0,
           "domain_RN32_seed_calls":0,"domain_seed_independent_RN_checks":0,
           "domain_adjacent_corrections":0,"domain_directed_endpoint_checks":0,
           "domain_bound_F64_lifts":0,"candidate_RN32_calls":0}
    B2=F(0)
    for j,v in enumerate(B):
        check_budget();d=v-parent[147+j];B2+=d*d
        count["fixed_B_squared_terms"]+=1
    rho2=F(compiled["report"]["original_Q_radius_squared_exact"])
    need(B2==F(compiled["report"]["fixed_B_norm_squared_exact"]) and 16-B2==rho2,
         "same fixed B radius consumption")
    need(D*half*half<=rho2<D*(half+F(1,1<<128))**2,"same original halfside sufficient R4")
    bounds=[];lwords=[];uwords=[];outer_lo=[];outer_hi=[];lex=[];uex=[]
    for j in range(D):
        check_budget();L=parent[j]-half;U=parent[j]+half
        lw,l64,lq=directed(L,True,count);uw,u64,uq=directed(U,False,count)
        need(lq<=uq,"nonempty finite stored coordinate")
        lf=struct.unpack("<d",struct.pack("<Q",l64))[0]
        uf=struct.unpack("<d",struct.pack("<Q",u64))[0]
        need(F.from_float(lf)==lq and F.from_float(uf)==uq,"exact endpoint lifts")
        count["domain_bound_F64_lifts"]+=2
        bounds.append((lf,uf));lwords.append(lw);uwords.append(uw)
        outer_lo.append(L);outer_hi.append(U);lex.append(lq);uex.append(uq)
        record({"coordinate":j,"parent_exact":str(parent[j]),"outer_lower_exact":str(L),
                "outer_upper_exact":str(U),"lower_F32_word":format(lw,"08x"),
                "upper_F32_word":format(uw,"08x"),"lower_F64_word":format(l64,"016x"),
                "upper_F64_word":format(u64,"016x"),
                "COMMON_reserve_lower_exact":str(compiled["inner_lower_exact"][j]),
                "COMMON_reserve_upper_exact":str(compiled["inner_upper_exact"][j]),
                "COMMON_reserve_bounds_used_for_proposal":False})
        count["domain_coordinates"]+=1
    need(count["domain_directed_endpoint_checks"]==294,"all294 endpoints")
    return {"bounds":tuple(bounds),"lower_F32_words":tuple(lwords),"upper_F32_words":tuple(uwords),
            "lower_exact":tuple(lex),"upper_exact":tuple(uex),"outer_lower_exact":tuple(outer_lo),
            "outer_upper_exact":tuple(outer_hi),"fixed_B49_exact":B,
            "fixed_B_norm_squared_exact":B2,"original_Q_radius_squared_exact":rho2,"counts":count}
