"""Independently integrate the transition law forward and audit original decisions."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import itertools
import json
import statistics
import sys

D=200**3
PRICE=F(1,1_000_000)
STARTS=(14,22)

def packet(path):
    return json.loads(gzip.decompress(path.read_bytes()))

def proposed(x,axis,length,sign):
    v=list(divmod(x,5))
    later=v[axis]+sign*length
    v[axis]=later if 0<=later<5 else v[axis]-sign*length
    return 5*v[0]+v[1]

def event_counts(editor,current):
    a,b=divmod(editor,5)
    result=Counter()
    ac=2*a+1
    bc=2*b+1
    for axis,aw in enumerate((ac,10-ac)):
        for length,bw in enumerate((bc,10-bc),1):
            for sign in (-1,1):
                result[proposed(current,axis,length,sign)]+=aw*bw
    assert sum(result.values())==200
    return result

def named_proposal(editor,point,tape):
    aa,bb=divmod(editor,5)
    return proposed(point,0 if tape[0]<(1,3,5,7,9)[aa] else 1,
                    1 if tape[1]<(1,3,5,7,9)[bb] else 2,1 if tape[2] else -1)

def mean(values):
    v=list(values)
    return sum(v,F())/len(v)

def j(pair):
    return pair[0]+PRICE*pair[1]

def average(pairs):
    pairs=list(pairs)
    return tuple(mean(v[i] for v in pairs) for i in (0,1))

def readable(pair):
    return dict(mse=float(pair[0]),mac=float(pair[1]),J=float(j(pair)))

def evaluate(folder,old):
    g=packet(folder/"editor-complete-grid.json.gz")
    b=packet(folder/"editor-expectations.json.gz")
    c=packet(old/"editor-confirmation.json.gz")["measurements"]
    h=packet(old/"editor-development.json.gz")["measurements"]
    assert g["ok"] and b["ok"] and g["cases"]==c["cases"] and b["uniform_paths"]==D
    assert len(g["tables"])==len(b["cases"])==48 and b["solver_start_codes"]==list(STARTS)
    assert len(c["blocks"])==768 and len(h["deployment"]["histories"])==8
    tape_law=[[event_counts(e,x) for x in range(25)] for e in range(25)]
    all_values={};starting={}
    old_endpoint_rows=0
    physical=g["counters"]
    counts=Counter();worst=defaultdict(float);observed_old=defaultdict(list)
    for ci,(raw,integ,oldtab) in enumerate(zip(g["tables"],b["cases"],c["tables"],strict=True)):
        tab=[raw[str(i)] for i in range(25)]
        previous={int(i):v for i,v in oldtab["feedback"].items()}
        full={int(i):v for i,v in oldtab["endpoints"].items()}
        for code,w,m,wm,sha in oldtab["no_edit"]:
            assert full.setdefault(code,[m,wm,sha])==[m,wm,sha]
        old_endpoint_rows+=len(full)
        ids=g["model_identities"][ci]
        for code,values in previous.items():
            counts["old_feedback_points"]+=1
            counts["matching_adapt_feedback_mac"]+=tab[code][:2]==values[:2]
            a,z=tab[code][2],values[2];error=abs(a-z)
            worst["feedback_abs"]=max(worst["feedback_abs"],error)
            counts["equal_feedback"]+=a==z
            counts["feedback_within_tolerance"]+=error<=1e-12+1e-10*abs(z)
        for code,(m,mac,digest) in full.items():
            a=tab[code][3];error=abs(a-m)
            worst["protected_abs"]=max(worst["protected_abs"],error)
            counts["matching_protected_mac"]+=tab[code][4]==mac
            counts["equal_protected_mse"]+=a==m
            counts["equal_protected_prediction_digest"]+=tab[code][5]==digest
            counts["protected_within_tolerance"]+=error<=1e-12+1e-10*abs(m)
        cost=[v[0]+v[1] for v in tab]
        strict=[v[2]+1.e-6*w for v,w in zip(tab,cost)]
        high=[F.from_float(v[2])+PRICE*w for v,w in zip(tab,cost)]
        sign=lambda a,b:int(a>b)-int(a<b)
        for i,k in itertools.combinations(range(25),2):
            counts["all_pairs"]+=1
            fsign=sign(strict[i],strict[k])
            counts["binary64_vs_exact_order_mismatch"]+=fsign!=sign(high[i],high[k])
            tolerance=F(1,10**12)*2+F(1,10**10)*(F.from_float(abs(tab[i][2]))+F.from_float(abs(tab[k][2])))
            if abs(high[i]-high[k])>tolerance:
                counts["order_proved_under_independent_intervals"]+=1
            else:
                counts["intervals_overlap"]+=1
                di=ids["digests"][ids["by_coordinate"][i]][1]
                dk=ids["digests"][ids["by_coordinate"][k]][1]
                if di==dk and cost[i]==cost[k] and fsign==0:
                    counts["overlap_equal_under_shared_vector_perturbation"]+=1
                else:counts["overlap_unresolved_even_with_observed_aliases"]+=1
            if i in previous and k in previous:
                vi,vk=previous[i],previous[k]
                oldsign=sign(vi[2]+1e-6*(vi[0]+vi[1]),vk[2]+1e-6*(vk[0]+vk[1]))
                counts["old_comparable_pairs"]+=1
                counts["old_order_mismatches"]+=oldsign!=fsign
                counts["old_ties"]+=oldsign==0
        scale=integ["mse_scale"]
        mse=[F.from_float(v[3]) for v in tab]
        endpoint_num=[int(x*scale) for x in mse]
        assert all(F(x,scale)==m for x,m in zip(endpoint_num,mse))
        for si,s in enumerate(STARTS):
            starting[ci,si]=(mse[s],F(tab[s][0]))
            for e in range(25):
                mass={s:1};gross=cost[s]
                for depth in range(3):
                    nxt=Counter();new=0
                    for x,weight in mass.items():
                        for y,count in tape_law[e][x].items():
                            n=weight*count
                            nxt[y if strict[y]<strict[x] else x]+=n
                            new+=n*cost[y]
                    gross=200*gross+new
                    mass=nxt
                    assert sum(mass.values())==200**(depth+1)
                end=sum(weight*endpoint_num[x] for x,weight in mass.items())
                assert integ["by_editor"][e][si]==[end,gross]
                all_values[ci,si,e]=(F(end,scale*D),F(gross,D))
    assert old_endpoint_rows==153 and counts["old_feedback_points"]==638 and counts["all_pairs"]==14400
    assert physical["adapt_fits"]==physical["new_protected_evaluations"]==1200
    E={e:average(v for (ci,si,ee),v in all_values.items() if ee==e) for e in range(25)}
    best=min(range(25),key=lambda e:(j(E[e]),e))
    mse_best=min(range(25),key=lambda e:(E[e][0],e))
    no=average(starting.values())
    oldno=average((F.from_float(x[2]),F(x[1])) for t in c["tables"] for x in t["no_edit"])
    estarts={si:{e:average(all_values[ci,si,e] for ci in range(48)) for e in range(25)} for si in range(2)}
    best_by_start={s:min(range(25),key=lambda e:(j(tab[e]),e)) for s,tab in estarts.items()}
    all_rows=sorted(starting)
    clairvoyant=average(min((all_values[ci,si,e] for e in range(25)),key=j) for ci,si in all_rows)
    offered={(l,gen,arm):v for l,gen,arms in h["selection_log"] for arm,v in arms.items()}
    actual=defaultdict(list);role=("seed","recursive_g1","recursive_g2","recursive_g3","frozen_g3","ordinary_g3")
    original_trajectories=0
    for ci,li,si,tapes,refs,uniques in c["blocks"]:
        hst=h["deployment"]["histories"][li]
        edits=[12,*hst["recursive"],hst["frozen"][-1],hst["ordinary"][-1]]
        tab=g["tables"][ci]
        for name,e,ref in zip(role,edits,refs,strict=True):
            codes,selected=uniques[ref]
            oldtab=c["tables"][ci]
            q=STARTS[si];oldq=q;oldwinner=0
            old_paid=0;paid=0;newcodes=[q];newwinner=0
            for step,archived_code in enumerate(codes):
                if step:
                    assert named_proposal(e,oldq,tapes[step-1])==archived_code
                    target=named_proposal(e,q,tapes[step-1]);newcodes.append(target)
                else:
                    assert archived_code==q
                    target=q
                ov=oldtab["feedback"][str(archived_code)]
                ow=ov[0]+ov[1];old_paid+=ow
                val=tab[str(target)];w=val[0]+val[1];paid+=w
                if step:
                    prev=oldtab["feedback"][str(oldq)]
                    if ov[2]+1e-6*ow<prev[2]+1e-6*(prev[0]+prev[1]):
                        oldq=archived_code;oldwinner=step
                    prev=tab[str(q)]
                    if val[2]+1e-6*w<prev[2]+1e-6*(prev[0]+prev[1]):
                        q=target;newwinner=step
            assert oldwinner==selected and oldq==codes[selected]
            counts["cross_device_same_proposals"]+=newcodes==codes
            counts["cross_device_same_terminal_and_winner"]+=(q,newwinner)==(oldq,selected)
            oldend=oldtab["endpoints"][str(oldq)]
            observed_old[li,name].append((F.from_float(oldend[0]),F(old_paid)))
            actual[li,name].append((F.from_float(tab[str(q)][3]),F(paid)))
            original_trajectories+=1
    assert original_trajectories==4608
    lines=[];summaries={}
    for name in role:
        sel_records=[];actual_records=[];old_records=[];decomps=defaultdict(list)
        for li,hst in enumerate(h["deployment"]["histories"]):
            if name=="seed":
                opts=[12];chosen=12
            else:
                arm,gn=name.split("_");gen=int(gn[-1]);item=offered[li,gen,arm]
                opts=item["options"];chosen=opts[item["selected"]]
                assert chosen==hst[arm][gen-1]
            offered_best=min(opts,key=lambda e:(j(E[e]),e))
            sampled=average(actual[li,name]);old_sampled=average(observed_old[li,name]);old_records.append(old_sampled)
            ex=E[chosen];sel_records.append(ex);actual_records.append(sampled)
            terms={"best_edited_minus_no_edit":j(E[best])-j(no),
                   "offered_gap":j(E[offered_best])-j(E[best]),
                   "selected_gap":j(ex)-j(E[offered_best]),"tape_delta":j(sampled)-j(ex),
                   "device_residual":(j(old_sampled)-j(oldno))-(j(sampled)-j(no))}
            assert terms["offered_gap"]>=0 and terms["selected_gap"]>=0
            assert sum(terms.values(),F())==j(old_sampled)-j(oldno)
            lines.append(dict(lineage=li,role=name,offered=opts,chosen=chosen,best_offered=offered_best,
                              exact=readable(ex),sampled=readable(sampled),old_sampled=readable(old_sampled),components={k:float(v) for k,v in terms.items()}))
            for k,v in terms.items():decomps[k].append(v)
        summaries[name]=dict(exact=readable(average(sel_records)),sampled=readable(average(actual_records)),old_sampled=readable(average(old_records)),
               components={k:float(mean(v)) for k,v in decomps.items()})
    ranks=sorted(E,key=lambda e:(j(E[e]),e))
    delta_mse=E[best][0]-no[0];delta_work=E[best][1]-no[1]
    return dict(passed=True,checked_exact_integer_expectations=len(all_values),replayed_old_role_trajectories=original_trajectories,
        joint_law_seeds=len({row[1] for row in c["cases"]}),training_lineages=8,cases=48,
        old_endpoint_coordinates=old_endpoint_rows,physical_completion_cost=physical,
        old_no_edit=readable(oldno),device_no_edit=readable(no),device_comparison=dict(counts=counts,worst_errors=worst),all_editor_ranking=[dict(code=e,**readable(E[e])) for e in ranks],
        hindsight_best_fixed=dict(code=best,**readable(E[best])),hindsight_lowest_mse=dict(code=mse_best,**readable(E[mse_best])),
        best_fixed_vs_no=dict(delta_mse=float(delta_mse),delta_mac=float(delta_work),
                              price_times_delta_mac=float(PRICE*delta_work),delta_J=float(j(E[best])-j(no))),
        best_fixed_per_start={str(s):dict(code=e,**readable(estarts[s][e])) for s,e in best_by_start.items()},
        clairvoyant_case_start=readable(clairvoyant),
        role_averages=summaries,per_lineage=lines,
        physical_fit_calls_in_this_independent_reduction=0)

if __name__=="__main__":
    result=evaluate(Path(sys.argv[1]),Path(sys.argv[2]))
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
