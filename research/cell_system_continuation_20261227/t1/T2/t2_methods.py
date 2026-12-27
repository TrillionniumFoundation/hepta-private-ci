"""Predeclared A-only coverage and B-block stability alternatives."""
from fractions import Fraction
import math
import statistics
from frozen_temporal import check

def predictions(system,seq,model,step):
    matrix,weights=model
    states=system.signal(seq,matrix,step)
    return [[seq[t]+system.trunc(weights[j]*(states[t][j]-seq[t]),system.W)
             for t in range(len(seq)-delay)] for j,delay in enumerate(system.DELAYS)]

def a_descriptions(system,train,candidates,step):
    result={}
    for index,model in sorted(candidates.items()):
        pred=predictions(system,train,model,step)
        errors=[sum((p-train[t+delay])**2 for t,p in enumerate(row))
                for delay,row in zip(system.DELAYS,pred)]
        loss=sum(Fraction(error,4*system.Q*system.Q*len(row)) for error,row in zip(errors,pred))
        result[index]={"predictions":pred,"loss":loss,"signature":tuple(tuple(row) for row in pred)}
    return result

def diverse_shortlist(descriptions,capacity=8):
    threshold=max(descriptions[0]["loss"],descriptions[-1]["loss"])
    selected=[0]
    seen={descriptions[0]["signature"],descriptions[-1]["signature"]}
    eligible=[]
    for index,row in sorted(descriptions.items()):
        if index in (-1,0):
            continue
        if row["loss"]<=threshold and row["signature"] not in seen:
            eligible.append(index)
            seen.add(row["signature"])
    initial_eligible=list(eligible)
    distances={}
    def distance(left,right):
        key=tuple(sorted((left,right)))
        if key not in distances:
            distances[key]=sum(Fraction(sum((a-b)**2 for a,b in zip(x,y)),len(x))
                               for x,y in zip(descriptions[left]["predictions"],
                                              descriptions[right]["predictions"]))/2
        return distances[key]
    while eligible and len(selected)<capacity:
        best=min(eligible,key=lambda index:(-min(distance(index,other) for other in selected),index))
        selected.append(best)
        eligible.remove(best)
    return selected,{"eligible_unique_after_A_quality_filter":initial_eligible,
                     "selected_order":selected,"raw_nonhold_candidates":len(descriptions)-1,
                     "returned_nonhold_count":len(selected),
                     "A_quality_threshold":str(threshold),
                     "distance_pairs_evaluated":len(distances)}

def b_descriptions(system,known,a,candidates,step):
    result={}
    for index,model in sorted(candidates.items()):
        matrix,weights=model
        states=system.signal(known,matrix,step)
        original=system.partitions(known,states,weights,a)
        blocks=[Fraction(0)]*4
        for j,delay in enumerate(system.DELAYS):
            residuals=[system.residual(known,states,weights,j,t)**2
                       for t in range(a,len(known)-delay)]
            n=len(residuals)
            check(n>=4,"four nonempty B blocks")
            for k in range(4):
                block=residuals[k*n//4:(k+1)*n//4]
                blocks[k]+=Fraction(sum(block),4*system.Q*system.Q*len(block))
        floats=list(map(float,blocks))
        stable=statistics.mean(floats)+statistics.stdev(floats)/2
        result[index]={"original":original,"blocks":blocks,"stable_score":stable}
    return result

def logical_gradient_steps(index):
    if 1<=index<=7:
        return index
    if 8<=index<=14:
        return index-7
    return 0

def select_s0(shortlist,statistics_b,selector):
    return selector.choose([(index,statistics_b[index]["original"]) for index in [-1,*shortlist]],0)[0]

def select_s1(shortlist,statistics_b):
    return min([-1,*shortlist],key=lambda index:(statistics_b[index]["stable_score"],
                                                index!=-1,logical_gradient_steps(index),index))

def build_choices(system,cohort,fitted,stats_a,stats_b,selector):
    rule={"E":1,"F":5}[cohort]
    old=system.slots(rule)
    expanded,diagnostic=diverse_shortlist(stats_a)
    chosen={"G0S0":select_s0(old,stats_b,selector),
            "G1S0":select_s0(expanded,stats_b,selector),
            "G0S1":select_s1(old,stats_b),
            "G1S1":select_s1(expanded,stats_b),
            "old_parent":fitted["chosen"][str(0 if cohort=="E" else 1)],
            "reset":fitted["chosen"][str(0 if cohort=="E" else 2)],
            "fixed_rule3":fitted["chosen"]["3"],"original_rule0":fitted["chosen"]["0"],
            "hold":-1,"full_union_s0":select_s0(list(range(22)),stats_b,selector)}
    check(chosen["G0S0"]==fitted["chosen"][str(rule)],"original G0S0 selected model")
    return chosen,{"original_shortlist":old,"coverage_shortlist":expanded,
                   "coverage":diagnostic,
                   "B_scores":{str(index):{"two_parts":[str(x) for x in row["original"]],
                                           "four_blocks":[str(x) for x in row["blocks"]],
                                           "stable_score":row["stable_score"]}
                               for index,row in stats_b.items()}}
