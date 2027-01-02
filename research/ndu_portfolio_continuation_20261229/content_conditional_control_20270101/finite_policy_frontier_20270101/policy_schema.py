"""Finite acyclic information graph with exact rational affine terminal values."""
from dataclasses import dataclass, asdict
from fractions import Fraction as F
import re
import time

from exact_law import Profile, Direction, number, fraction_json
from policy_accounting import (MAX_NODES,MAX_ACTIONS,MAX_MARKS,MAX_RATIONAL_BITS)


@dataclass(frozen=True)
class Leaf:
    value: F
    tangent: F


@dataclass(frozen=True)
class Mark:
    child: str
    rate: float
    rate_jvp: float = 0.0
    fee: float = 0.0
    fee_jvp: float = 0.0


@dataclass(frozen=True)
class Action:
    label: str
    profile: Profile
    direction: Direction
    source_child: str
    marks: tuple


@dataclass(frozen=True)
class Choice:
    decision_key: str
    actions: tuple


@dataclass(frozen=True)
class Problem:
    root: str
    nodes: dict
    right_radius: F = F(1,16)


def identifier(value):
    if type(value) is not str or re.fullmatch(r"[A-Za-z0-9_]{1,48}",value) is None:
        raise ValueError("bounded semantic identifier")
    return value


def rational(value,name):
    if type(value) is not F:
        raise ValueError(name+": exact Fraction required")
    if max(abs(value.numerator).bit_length(),value.denominator.bit_length())>MAX_RATIONAL_BITS:
        raise ValueError(name+": rational bit budget")
    return value


def input_word(value,name,work):
    result=F.from_float(number(value,name))
    work.admission_word_conversions+=1
    return result


def children(action):
    return tuple(dict.fromkeys((action.source_child,*(mark.child for mark in action.marks))))


def affine_range(value,tangent,radius):
    end=value+radius*tangent
    return min(value,end),max(value,end)


def admit(problem,work):
    started=time.perf_counter()
    work.admission_attempts+=1
    try:
        if type(problem) is not Problem or type(problem.nodes) is not dict:
            raise ValueError("nominal finite Problem and node dictionary")
        if not 1<=len(problem.nodes)<=MAX_NODES:
            raise ValueError("node count bound")
        radius=rational(problem.right_radius,"right_radius")
        if not 0<radius<=1:
            raise ValueError("right neighborhood in (0,1]")
        identifier(problem.root)
        if problem.root not in problem.nodes:
            raise ValueError("declared root must exist")
        alphabets={}
        for name,node in problem.nodes.items():
            identifier(name)
            work.structural_nodes+=1
            if type(node) is Leaf:
                u=rational(node.value,"leaf value")
                z=rational(node.tangent,"leaf tangent")
                work.rational_leaf_checks+=2
                if affine_range(u,z,radius)[1]>0:
                    raise ValueError("leaf affine value must remain nonpositive")
                continue
            if type(node) is not Choice:
                raise ValueError("only nominal Leaf or Choice nodes")
            key=identifier(node.decision_key)
            if type(node.actions) is not tuple or not 1<=len(node.actions)<=MAX_ACTIONS:
                raise ValueError("bounded ordered action tuple")
            labels=[]
            for action in node.actions:
                if type(action) is not Action:
                    raise ValueError("nominal Action")
                labels.append(identifier(action.label))
                work.structural_actions+=1
                if type(action.profile) is not Profile or type(action.direction) is not Direction:
                    raise ValueError("frozen nominal Profile and Direction")
                p={k:input_word(v,k,work) for k,v in asdict(action.profile).items()}
                d={k:input_word(v,"d"+k,work) for k,v in asdict(action.direction).items()}
                ranges={k:affine_range(p[k],d[k],radius) for k in p}
                if (ranges["h"][0]<=0 or any(ranges[k][0]<0 for k in ("lam","beta","c"))
                    or affine_range(p["rho"]-p["lam"],d["rho"]-d["lam"],radius)[0]<0):
                    raise ValueError("profile violates the declared right neighborhood")
                if type(action.marks) is not tuple or not 1<=len(action.marks)<=MAX_MARKS:
                    raise ValueError("one to four ordered marks")
                identifier(action.source_child)
                total_rate_upper=F(0)
                for mark in action.marks:
                    if type(mark) is not Mark:
                        raise ValueError("nominal Mark")
                    identifier(mark.child)
                    q=input_word(mark.rate,"rate",work)
                    dq=input_word(mark.rate_jvp,"rate_jvp",work)
                    fee=input_word(mark.fee,"fee",work)
                    dfee=input_word(mark.fee_jvp,"fee_jvp",work)
                    qlo,qhi=affine_range(q,dq,radius)
                    if qlo<0 or affine_range(fee,dfee,radius)[0]<0:
                        raise ValueError("rate or fee violates the right neighborhood")
                    total_rate_upper+=qhi
                if ranges["h"][1]*total_rate_upper>1:
                    raise ValueError("conservative Euler neighborhood mass bound")
                if any(child not in problem.nodes for child in children(action)):
                    raise ValueError("all observation-child identities must exist")
            if len(set(labels))!=len(labels):
                raise ValueError("unique action identifiers within each node")
            alphabet=tuple(sorted(labels))
            if key in alphabets and alphabets[key]!=alphabet:
                raise ValueError("shared decision key requires the same action alphabet")
            alphabets[key]=alphabet
        order=[];active=set();done=set()
        def visit(name):
            if name in active:
                raise ValueError("acyclic information graph required")
            if name in done:
                return
            active.add(name)
            node=problem.nodes[name]
            if type(node) is Choice:
                for action in node.actions:
                    for child in children(action):
                        visit(child)
            active.remove(name);done.add(name);order.append(name)
        visit(problem.root)
        if done!=set(problem.nodes):
            raise ValueError("undeclared unreachable nodes are not accepted")
        work.admitted_instances+=1
        return order,alphabets
    finally:
        work.admission_seconds+=time.perf_counter()-started


def problem_record(problem):
    nodes={}
    for name,node in problem.nodes.items():
        if type(node) is Leaf:
            nodes[name]={"kind":"exact_rational_affine_leaf",
                "value":fraction_json(node.value),"tangent":fraction_json(node.tangent)}
        else:
            nodes[name]={"kind":"choice","decision_key":node.decision_key,
                "actions":[{"label":a.label,"profile":asdict(a.profile),
                    "direction":asdict(a.direction),"source_child":a.source_child,
                    "marks":[asdict(m) for m in a.marks]} for a in node.actions]}
    return {"root":problem.root,"nodes":nodes,"right_radius":fraction_json(problem.right_radius),
        "leaf_semantics":"exact_rational_affine_in_one_common_right_direction",
        "profile_rate_fee_semantics":"exact_reals_of_admitted_binary64_words",
        "observation_identity":"child_node_id",
        "shared_policy_constraint":"equal_decision_keys_use_equal_action_ids"}
