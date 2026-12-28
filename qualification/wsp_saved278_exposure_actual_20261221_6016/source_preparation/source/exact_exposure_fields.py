"""Four exact scalar fields per frozen law; source only until admitted once."""
from fractions import Fraction as F

N=278
B=(11,14,17,20)
TERMINAL=(0,4,5)
FIELDS=("G","p","Hplus","Hold")

def need(ok,message):
    if not ok:raise ValueError(message)

def bounded(q):
    need(type(q) is F and abs(q.numerator).bit_length()<=8192
         and q.denominator.bit_length()<=8192,"8192-bit normalized Fraction")
    return q

def inc(counts,name,amount=1):
    counts[name]=counts.get(name,0)+amount

def compute(old,plus,ticks,old_actions,plus_actions,b,delta,counts,phase,progress,emit):
    """One fused reverse traversal, four independently counted scalar recurrences.
    emit receives each fully computed state in descending order. On a failure,
    already written states and the worker's current scalar cursor remain visible.
    """
    need(len(old)==len(plus)==len(ticks)==len(old_actions)==len(plus_actions)
         ==len(b)==len(delta)==N,"fixed all278 extent")
    values={field:[None]*N for field in FIELDS}
    for field in FIELDS:
        phase(field,"START",counts.copy());inc(counts,"scalar_passes_started")
    failures=[]
    for i in range(N-1,-1,-1):
        for field in FIELDS:
            inc(counts,"state_updates_started")
            inc(counts,field+"_state_updates_started")
            a=old_actions[i] if field in ("p","Hold") else plus_actions[i]
            if field=="p" and i in B:
                q=F(1);edges=();inc(counts,"first_hit_boundary_assignments")
            elif a in TERMINAL:
                q=F(0);edges=()
                need(b[i]==0,"terminal unchanged forcing is zero")
                inc(counts,"terminal_zero_assignments")
            else:
                edges=old[i] if field in ("p","Hold") else plus[i]
                if field=="G":
                    q=b[i];inc(counts,"G_forcing_assignments")
                elif field in ("Hplus","Hold"):
                    q=F(1);inc(counts,"nonterminal_step_assignments")
                else:q=F(0)
            for probability,child in edges:
                need(type(child) is int and i<child<N
                     and values[field][child] is not None,"resolved strict-DAG successor")
                inc(counts,"DP_edge_products_started")
                term=bounded(probability*values[field][child])
                inc(counts,"DP_edge_products_completed")
                inc(counts,field+"_edge_products_completed")
                inc(counts,"DP_edge_accumulations_started")
                q=bounded(q+term)
                inc(counts,"DP_edge_accumulations_completed")
                inc(counts,field+"_edge_accumulations_completed")
            values[field][i]=bounded(q)
            inc(counts,"state_updates_completed")
            inc(counts,field+"_state_updates_completed")
            progress(field,i,str(q))
        G,p,Hp,Ho=(values[k][i] for k in FIELDS)
        lower=-delta[i];inc(counts,"saved_delta_negations")
        checks={
            "b_nonnegative":b[i]>=0,
            "G_nonnegative":G>=0,
            "G_at_least_saved_b":G>=b[i],
            "G_at_least_minus_saved_delta":G>=lower,
            "p_nonnegative":p>=0,
            "p_at_most_one":p<=1,
            "Hplus_nonnegative":Hp>=0,
            "Hplus_clock_bound":Hp<=6-ticks[i],
            "Hold_nonnegative":Ho>=0,
            "Hold_clock_bound":Ho<=6-ticks[i],
            "p_B_boundary":i not in B or p==1,
            "p_old_terminal_zero":i in B or old_actions[i] not in TERMINAL or p==0,
            "G_plus_terminal_zero":plus_actions[i] not in TERMINAL or G==0,
            "Hplus_terminal_zero":plus_actions[i] not in TERMINAL or Hp==0,
            "Hold_terminal_zero":old_actions[i] not in TERMINAL or Ho==0}
        inc(counts,"saved_bound_or_range_checks",len(checks))
        row={"state":i,"tick":ticks[i],"old_action":old_actions[i],
             "plus_action":plus_actions[i],"in_B":i in B,
             "fields":{k:str(values[k][i]) for k in FIELDS},"checks":checks}
        need(all(len(t)<=5000 for t in row["fields"].values()),"complete output scalar text cap")
        emit(row);inc(counts,"complete_four_field_rows_written")
        if not all(checks.values()):
            failures.append({"state":i,"failed_checks":[k for k,v in checks.items() if not v]})
    for field in FIELDS:
        inc(counts,"scalar_passes_completed")
        phase(field,"COMPLETE",counts.copy())
    return {k:tuple(v) for k,v in values.items()},failures

