"""Conditional single-leaf RN event; never accepts caller-supplied path constants."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import math
import struct
import single_bias_sweep as bias

LOW, HIGH = bias.order_key(-bias.MAX), bias.order_key(bias.MAX)
NONE = HIGH+1


def charge(work,budget,name,n=1):
    bias.count(work,name,n);budget()


def words(values):
    return b"".join(struct.pack("<d",bias.number(x)) for x in values)


@dataclass(frozen=True)
class Coordinate:
    row: tuple
    action: int
    column: int
    low: int
    high: int
    center: int
    norm2: Fraction
    q_sha256: str


@dataclass(frozen=True)
class Path:
    hidden: float
    constants: tuple
    identity: str


def prepare_coordinate(q0,action,column,work,budget=lambda:None):
    bias.need(type(column) is int and 0<=column<49,"one original coefficient column")
    bias.need(type(action) is int and action in (1,2,3),"one original Q action")
    bias.need(len(q0)==3 and all(len(row)==49 for row in q0),"complete original Q147")
    rows=[[bias.number(v) for v in row] for row in q0]
    charge(work,budget,"coordinate_preparations_attempted")
    # Radius only: this permutation preserves the full norm and places w0 at48.
    permuted=[row.copy() for row in rows]
    permuted[action-1][48],permuted[action-1][column]=permuted[action-1][column],permuted[action-1][48]
    low,high,center,norm2=bias.radius_span(permuted,action,work,budget)
    result=Coordinate(tuple(rows[action-1]),action,column,low,high,center,norm2,
        hashlib.sha256(words([v for row in rows for v in row])).hexdigest())
    charge(work,budget,"coordinate_preparations_completed")
    return result


def arithmetic(a,b,kind,phase,work,budget):
    charge(work,budget,phase+"_"+kind+"_attempted")
    result=a*b if kind=="products" else a+b
    # Completed arithmetic is charged even when its result is nonfinite.
    bias.count(work,phase+"_"+kind+"_completed")
    bias.need(math.isfinite(result),phase+" "+kind+" produced nonfinite intermediate")
    budget();return result


def extract_path(coordinate,hidden,work,budget=lambda:None):
    bias.need(isinstance(coordinate,Coordinate),"prepared conditional coordinate")
    bias.need(len(hidden)==49,"complete original hidden49")
    h=[bias.number(v) for v in hidden]
    bias.need(all(abs(v)<=1 for v in h) and bias.word(h[-1])==bias.word(1.),
        "bounded hidden row and exact positive unit bias")
    charge(work,budget,"path_extractions_attempted")
    # A node is (fixed value, variable path). Exactly one path is non-None.
    leaves=[]
    for i,(q,v) in enumerate(zip(coordinate.row,h)):
        leaves.append((None,()) if i==coordinate.column else
            (arithmetic(v,q,"products","fixed",work,budget),None))
    def add(left,right):
        charge(work,budget,"source_tree_add_nodes_visited")
        a,p=left;b,q=right
        bias.need(p is None or q is None,"one occurrence of the variable leaf")
        if p is not None:
            charge(work,budget,"variable_path_additions_recorded")
            return None,p+(("right",b),)
        if q is not None:
            charge(work,budget,"variable_path_additions_recorded")
            return None,q+(("left",a),)
        return arithmetic(a,b,"additions","fixed",work,budget),None
    lanes=leaves[:8]
    for start in (8,16,24,32,40):
        for lane in range(8):lanes[lane]=add(lanes[lane],leaves[start+lane])
    pairs=[add(lanes[i],lanes[i+1]) for i in (0,2,4,6)]
    total=add(add(pairs[0],pairs[1]),add(pairs[2],pairs[3]))
    total=add((0.,None),add(total,leaves[48]))
    bias.need(total[0] is None and 2<=len(total[1])<=10,"original49 single-leaf path")
    raw=words(coordinate.row)+words(h)+bytes([coordinate.column])
    path=Path(h[coordinate.column],total[1],hashlib.sha256(raw).hexdigest())
    charge(work,budget,"path_extractions_completed")
    return path


def score_path(path,parameter,work,budget=lambda:None):
    charge(work,budget,"reduced_score_evaluations_attempted")
    value=arithmetic(path.hidden,bias.number(parameter),"products","dynamic",work,budget)
    for side,constant in path.constants:
        left,right=(constant,value) if side=="left" else (value,constant)
        value=arithmetic(left,right,"additions","dynamic",work,budget)
    charge(work,budget,"reduced_score_evaluations_completed")
    return value


def ceiling(bound,closed,work):
    key=bias.first_represented(bias.exact(bound),closed,work)
    return NONE if key is None else key


def boundary(target,work,budget):
    bias.need(LOW<target<=HIGH,"interior finite upper cut, not ALL/NONE")
    charge(work,budget,"rounding_midpoints_attempted")
    value=bias.from_key(target);previous=math.nextafter(value,-math.inf)
    bias.need(math.isfinite(previous),"finite numerical predecessor")
    result=bias.exact((Fraction(previous)+Fraction(value))/2),bias.word(value)&1==0
    charge(work,budget,"rounding_midpoints_completed")
    return result


def inverse_add(target,constant,work,budget=lambda:None):
    charge(work,budget,"inverse_additions_attempted")
    if target not in (LOW,NONE):
        middle,closed=boundary(target,work,budget)
        target=ceiling(bias.exact(middle-Fraction(constant)),closed,work)
    charge(work,budget,"inverse_additions_completed")
    return target


def inverse_product(target,hidden,work,budget=lambda:None):
    bias.need(hidden!=0 and target not in (LOW,NONE),"nonconstant product inverse")
    charge(work,budget,"inverse_products_attempted")
    middle,closed=boundary(target,work,budget)
    bound=bias.exact(middle/Fraction(hidden))
    if hidden>0:
        key=ceiling(bound,closed,work)
    else:
        reflected=ceiling(-bound,closed,work)
        # floor key; LOW-1 represents an empty winning prefix.
        key=LOW-1 if reflected==NONE else bias.MASK-reflected
    charge(work,budget,"inverse_products_completed")
    return key


def state_event(coordinate,hidden,baseline_scores,mask,work,budget=lambda:None):
    charge(work,budget,"state_events_attempted")
    bias.need(len(mask)==6 and all(type(v) is bool for v in mask),"complete Boolean legal mask")
    scores=[bias.number(v) for v in baseline_scores]
    bias.need(len(scores)==6,"complete original six-score row")
    action=coordinate.action
    choices=[a for a,legal in enumerate(mask) if legal and a!=action]
    bias.need(choices,"one fixed unedited legal rival")
    rival=max(choices,key=lambda a:(scores[a],-a));rival_score=scores[rival]
    path=extract_path(coordinate,hidden,work,budget)
    original=score_path(path,bias.from_key(coordinate.center),work,budget)
    bias.need(bias.word(original)==bias.word(scores[action]),"original score word differs")
    def wins(key):
        value=score_path(path,bias.from_key(key),work,budget)
        return value>rival_score if rival<action else value>=rival_score
    at_low,at_high=wins(coordinate.low),wins(coordinate.high)
    event=None;after=None;direction="constant"
    initial=action if mask[action] and at_low else rival
    if mask[action] and at_low!=at_high:
        h=path.hidden
        bias.need(h!=0 and ((h>0 and not at_low and at_high) or
            (h<0 and at_low and not at_high)),"monotone endpoint order")
        target=ceiling(Fraction(rival_score),action<rival,work)
        for _side,c in reversed(path.constants):
            target=inverse_add(target,c,work,budget)
        bias.need(target not in (LOW,NONE),"constant backward cut contradicts endpoints")
        edge=inverse_product(target,h,work,budget)
        event=edge if h>0 else edge+1
        bias.need(coordinate.low<event<=coordinate.high,"interior represented event")
        before,now=wins(event-1),wins(event)
        bias.need((not before and now) if h>0 else (before and not now),
            "actual adjacent-word event bracket")
        after=action if h>0 else rival
        direction="enter" if h>0 else "exit"
    elif not mask[action]:
        direction="masked"
    elif path.hidden==0:
        bias.need(at_low==at_high,"zero-product numeric policy is constant")
    raw=bytes.fromhex(coordinate.q_sha256)+words(hidden)+words(scores)+bytes(mask)+bytes([action,coordinate.column])
    charge(work,budget,"event_input_bytes_hashed",len(raw))
    identity=hashlib.sha256(raw).hexdigest()
    charge(work,budget,"state_events_completed")
    return dict(schema="hepta-single-leaf-state-event-v1",status="COMPLETE_CONDITIONAL_STATE_EVENT",
        input_sha256=identity,action=action,column=coordinate.column,rival=rival,
        initial_winner=initial,after_winner=after,
        direction=direction,event_f64_le_hex=None if event is None else bias.hex_key(event),
        event_key=event,path_length=len(path.constants),path_sha256=path.identity,
        original_q_sha256=coordinate.q_sha256,original_q_norm2=bias.dag.pair(coordinate.norm2),
        center_f64_le_hex=bias.hex_key(coordinate.center),low_f64_le_hex=bias.hex_key(coordinate.low),
        high_f64_le_hex=bias.hex_key(coordinate.high),source_authenticated=False,
        numeric_profile_authenticated=False,global_q147_optimum_claimed=False,
        parameter_writes=0,new_worlds=0,work=dict(work))
