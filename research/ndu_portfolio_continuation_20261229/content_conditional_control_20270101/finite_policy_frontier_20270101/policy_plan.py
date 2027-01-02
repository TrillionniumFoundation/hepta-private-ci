"""Symbolic full policy classes; compatibility precedes every numerical call."""
from dataclasses import dataclass
from itertools import product
import math
import time

from policy_schema import Leaf,Choice,children,admit,problem_record
from policy_accounting import (PolicyBound,MAX_NODE_CANDIDATES,
                               MAX_INSTANCE_COMBINATIONS)


@dataclass(frozen=True)
class Plan:
    identity: str
    node: str
    action: object
    children: tuple
    witness: tuple


@dataclass(frozen=True)
class Compiled:
    root: str
    nodes: dict
    order: tuple
    frontiers: dict
    alphabets: dict
    numerical_candidates: int


def plan_record(plan):
    return {"id":plan.identity,"node":plan.node,
        "action":None if plan.action is None else plan.action.label,
        "children":[{"node":child.node,"candidate":child.identity} for child in plan.children],
        "witness":dict(plan.witness)}


def compile_plan(problem,budget,progress):
    started=time.perf_counter()
    work=budget.work
    try:
        order,alphabets=admit(problem,work)
        progress["problem"]=problem_record(problem)
        upper={};total_upper=0
        for name in order:
            node=problem.nodes[name]
            if type(node) is Leaf:
                upper[name]=1
                continue
            count=sum(math.prod(upper[child] for child in children(action))
                      for action in node.actions)
            if count>MAX_NODE_CANDIDATES:
                raise PolicyBound("per_node_candidate_upper_bound")
            upper[name]=count;total_upper+=count
            if total_upper>MAX_INSTANCE_COMBINATIONS:
                raise PolicyBound("instance_combination_upper_bound")
        planning={"topological_order":order,"unfiltered_candidate_bounds":upper,
            "combination_upper_bound":total_upper,"action_alphabets":alphabets,
            "conflicts":[],"node_plans":{},"completed":False}
        progress["planning"]=planning
        frontier={};count=0
        before=work.raw_combinations
        for name in order:
            node=problem.nodes[name]
            if type(node) is Leaf:
                frontier[name]=(Plan(name+"@0",name,None,(),()),)
                work.leaf_plans+=1
                planning["node_plans"][name]=[plan_record(frontier[name][0])]
                continue
            accepted=[]
            for action in node.actions:
                child_ids=children(action)
                for chosen in product(*(frontier[child] for child in child_ids)):
                    budget.combination()
                    bindings={node.decision_key:action.label}
                    work.witness_assignment_checks+=1
                    conflict=None
                    for child in chosen:
                        for key,label in child.witness:
                            work.witness_assignment_checks+=1
                            if key in bindings and bindings[key]!=label:
                                conflict={"key":key,"retained":bindings[key],"incoming":label}
                                break
                            bindings[key]=label
                        if conflict is not None:
                            break
                    if conflict is not None:
                        work.incompatible_combinations+=1
                        planning["conflicts"].append({"node":name,"action":action.label,
                            "children":[p.identity for p in chosen],"conflict":conflict,
                            "proposal_calls":0,"enclosure_calls":0})
                        continue
                    accepted.append(Plan(name+"@"+str(len(accepted)),name,action,
                        tuple(chosen),tuple(sorted(bindings.items()))))
                    work.compatible_candidate_plans+=1
                    count+=1
            if not accepted:
                raise PolicyBound("no_compatible_policy_extension")
            if len({p.witness for p in accepted})!=len(accepted):
                raise PolicyBound("duplicate_policy_class_not_silently_merged")
            frontier[name]=tuple(accepted)
            planning["node_plans"][name]=[plan_record(p) for p in accepted]
        budget.reserve(count)
        planning.update(completed=True,numerical_candidates=count,
            raw_combinations=work.raw_combinations-before,
            local_value_pruning=False,repeated_marks_share_one_child_candidate=True)
        return Compiled(problem.root,dict(problem.nodes),tuple(order),frontier,alphabets,count)
    finally:
        work.planning_seconds+=time.perf_counter()-started
