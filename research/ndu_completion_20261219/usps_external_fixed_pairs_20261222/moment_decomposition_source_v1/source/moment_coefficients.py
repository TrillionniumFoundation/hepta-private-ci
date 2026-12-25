"""Integer reward-key identities before interval contraction; no exp/log in this module."""
from exact_cost import need

D=1<<208
S=1<<160
RAW_POWER=369
NAMES=("reward","law","moment_delta")


def fixed_law(n0,n1,w):
    need(len(n0)==len(n1)==320
         and all(type(n) is int and 0<=n<=D for n in (*n0,*n1)),
         "complete_320_nonnegative_integer_laws")
    need(w.total(n0)==w.total(n1)==D,"two_exact_unit_mass_laws")
    need(n0[:210]==n1[:210],"unchanged_STOP_T_TI_leaf_masses")
    common=[]
    for i in range(10):
        positions=(210+i,*range(220+10*i,230+10*i))
        before=w.total(n0[j] for j in positions)
        after=w.total(n1[j] for j in positions)
        need(before==after,"unchanged_each_11_leaf_I_IT_group_mass")
        common.append(before)
    return common


def coefficients(n0,n1,keys0,keys1,w):
    common=fixed_law(n0,n1,w)
    need(len(keys0)==len(keys1)==320,"complete_two_reward_key_vectors")
    table={}
    for key in (*keys0,*keys1):
        if key not in table:table[key]=[0,0,0,0]
    for position in range(320):
        a,b=keys0[position],keys1[position]
        table[a][0]=w.add(table[a][0],n0[position])
        table[b][1]=w.add(table[b][1],n1[position])
        mass=w.add(n0[position],n1[position])
        change=w.sub(n1[position],n0[position])
        table[b][2]=w.add(table[b][2],mass)
        table[a][2]=w.sub(table[a][2],mass)
        table[a][3]=w.add(table[a][3],change)
        table[b][3]=w.add(table[b][3],change)
    for values in table.values():identity(values,w)
    return table,common


def identity(values,w):
    need(len(values)==4,"four_integer_coefficients")
    delta=w.mul(2,w.sub(values[1],values[0]))
    need(w.add(values[2],values[3])==delta,"exact_reward_law_coefficient_identity")
    return delta


def signed_term(coefficient,interval,w):
    lo,hi=interval
    need(type(lo) is type(hi) is int and 0<lo<=hi<1<<170,
         "fixed_positive_exp_integer_enclosure")
    a=w.mul(coefficient,lo);b=w.mul(coefficient,hi)
    return (a,b) if coefficient>=0 else (b,a)


def contract(table,cache,w):
    total={name:[0,0] for name in NAMES}
    endpoints={name:[0,0] for name in ("baseline","candidate")}
    terms={}
    need(set(table)==set(cache),"complete_fresh_pair_reward_key_coverage")
    for key,values in table.items():
        delta=identity(values,w)
        piece={}
        for name,c in zip(NAMES,(values[2],values[3],delta)):
            bounds=signed_term(c,cache[key],w);piece[name]=bounds
            total[name]=[w.add(total[name][j],bounds[j]) for j in (0,1)]
        terms[key]=piece
        for name,c in zip(("baseline","candidate"),values[:2]):
            bounds=signed_term(c,cache[key],w)
            endpoints[name]=[w.add(endpoints[name][j],bounds[j]) for j in (0,1)]
    return total,endpoints,terms


def combine_global(target,cache_target,table,cache,w):
    for key,values in table.items():
        if key not in target:
            target[key]=[0,0,0,0];cache_target[key]=cache[key]
        need(cache_target[key]==cache[key],"same_exact_key_same_unchanged_exp_enclosure")
        for j,value in enumerate(values):target[key][j]=w.add(target[key][j],value)


def vertex(global_table,cache,global_total,global_terms,row_table,w):
    total={name:[w.mul(511,b) for b in global_total[name]] for name in NAMES}
    for key,values in row_table.items():
        before=global_table[key]
        after=[w.add(w.mul(511,before[j]),w.mul(512,values[j])) for j in range(4)]
        delta=identity(after,w)
        for name,c in zip(NAMES,(after[2],after[3],delta)):
            replacement=signed_term(c,cache[key],w)
            old=global_terms[key][name]
            total[name]=[w.add(w.sub(total[name][j],w.mul(511,old[j])),replacement[j])
                         for j in (0,1)]
    return total


def classify(lo,hi):
    need(lo<=hi,"ordered_moment_component")
    return ("exact_zero" if lo==hi==0 else "strict_positive" if lo>0
            else "strict_negative" if hi<0 else "nonnegative" if lo==0
            else "nonpositive" if hi==0 else "unresolved")


def record(bounds,power,w):
    lo,hi=bounds
    need(type(power) is int and 160<=power<=400 and lo<=hi,"bounded_common_dyadic_scale")
    divisor=1<<(power-160)
    return dict(raw=dict(lo=str(lo),hi=str(hi),denominator_power=power),
        grid160=dict(lo=str(w.floor(lo,divisor)),hi=str(w.ceil(hi,divisor)),denominator_power=160),
        sign=classify(lo,hi))


def records(total,power,w):
    need(set(total)==set(NAMES),"all_three_same_weight_components")
    return {name:record(total[name],power,w) for name in NAMES}


def original_moment(bounds,w):
    return dict(lo=str(w.floor(bounds[0],D)),hi=str(w.ceil(bounds[1],D)),denominator_power=160)


def grid_pair(value,w):
    need(type(value) is dict and set(value)=={"lo","hi","denominator_power"}
         and value["denominator_power"]==160
         and all(type(value[key]) is str and len(value[key])<=128 for key in ("lo","hi")),
         "original_complete_160_grid_moment")
    out=tuple(w.integer(int(value[key])) for key in ("lo","hi"))
    need(tuple(str(v) for v in out)==(value["lo"],value["hi"])
         and 0<out[0]<=out[1]<1<<170,"original_canonical_positive_moment")
    return out
