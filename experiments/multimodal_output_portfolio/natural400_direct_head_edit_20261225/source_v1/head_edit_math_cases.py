"""Fixed small exact qualification; no real inputs or full400 model calls."""
from dataclasses import replace
from fractions import Fraction as Q
import struct
from head_edit_contracts import FeatureRow,QP,SparseRow,BOX,sparse
from head_quantization import numeric_cell
from head_constraint_builder import numeric_qp,text_qp
from head_edit_certificates import (Budget,Solution,Farkas,problem_sha,
                                    verify_solution,verify_farkas)
from head_single_projection import numeric_single,text_zero_anchor
from dyadic_intervals import Engine,SCALE

CELLS=((1,0),(1,1),(1,128),(1,255),(2,-32767),(2,-2),(2,1),(2,32767))
GUARD=MARGIN=Q(1,1024)
ROW_WORDS=struct.pack("<16d",.5,-.25,*([0.0]*14))
ROW=FeatureRow("synthetic-fixed-feature-0",ROW_WORDS)
DIAGONAL=(Q(1),)*17
ZERO=bytes(17*8)


def _inverse_check(store,reference,name,qp):
    for k,cert in enumerate(qp.certificates):
        x,lo,hi=cert["argument"],cert["lower"],cert["upper"]
        ratio=(1+x)/(1-x)
        low=store.call(name+"_exp_low_"+str(k),lambda:reference.exp(2*lo))
        high=store.call(name+"_exp_high_"+str(k),lambda:reference.exp(2*hi))
        store.event("atanh_containment_before_assert",{
            "case":name,"certificate":cert,"ratio":ratio,
            "exp_lower_endpoint":low,"exp_upper_endpoint":high})
        if Q(low.hi,SCALE)>ratio or Q(high.lo,SCALE)<ratio:
            raise AssertionError("Independent exp enclosure does not certify inverse bounds")


def run_math(store,budget):
    reference=Engine(lambda tag,value:store.event("independent_"+tag,value))
    bank={}
    for case,(mode,target) in enumerate(CELLS):
        name="cell_%02d"%case
        original=store.call(name+"_original",lambda:numeric_cell(mode,target,Q(0)))
        inner=store.call(name+"_guarded",lambda:numeric_cell(mode,target,GUARD))
        qps=[]
        for kind,guard in (("inner",GUARD),("outer",Q(0))):
            qp=store.call(name+"_"+kind,lambda:numeric_qp(
                mode,792 if mode==1 else 4000,(ROW,),(target,),ZERO,DIAGONAL,
                kind=kind,guard=guard))
            qps.append(qp)
            _inverse_check(store,reference,name+"_"+kind,qp)
        result=store.call(name+"_solve",lambda:numeric_single(qps[0],ROW,budget))
        check=store.call(name+"_certificate",lambda:verify_solution(qps[0],result,budget))
        expected_closed=(target%2==0)
        store.event("cell_before_assert",{"original":original,"guarded":inner,
                    "expected_interior_closed":expected_closed,"certificate":check})
        if (original.y_lower>-1 and original.lower_closed!=expected_closed
                or original.y_upper<1 and original.upper_closed!=expected_closed
                or not inner.lower_closed or not inner.upper_closed):
            raise AssertionError("Ties-to-even or positive guard boundary differs")
        bank[(mode,target)]={"qp":qps[0],"solution":result}
        store.passed(name)
    video=store.call("video_qp",lambda:numeric_qp(
        3,3072,(ROW,),(127,),ZERO,DIAGONAL,guard=GUARD))
    vs=store.call("video_solve",lambda:numeric_single(video,ROW,budget))
    store.call("video_certificate",lambda:verify_solution(video,vs,budget))
    _inverse_check(store,reference,"video",video)
    bank[(3,127)]={"qp":video,"solution":vs}
    store.passed("extra_video_coordinate")
    tq=store.call("text_qp",lambda:text_qp(
        1,(ROW,),(66,),bytes(94*17*8),(Q(1),)*(94*17),margin=MARGIN))
    ts=store.call("text_zero_anchor_solve",lambda:text_zero_anchor(tq,ROW,budget))
    store.call("text_certificate",lambda:verify_solution(tq,ts,budget))
    bank["text"]={"qp":tq,"solution":ts}
    store.passed("text_positive_margin")
    outer=store.call("text_outer",lambda:text_qp(
        1,(ROW,),(66,),bytes(94*17*8),(Q(1),)*(94*17),kind="outer",margin=Q(0)))
    os=Solution(problem_sha(outer),(Q(0),)*(94*17),(Q(0),)*93,
                (Q(0),)*(94*17),(Q(0),)*(94*17),"outer_zero_tie")
    store.call("text_outer_certificate",lambda:verify_solution(outer,os,budget))
    store.passed("outer_tie_is_only_necessary")
    zrow=FeatureRow("zero-feature-inner-limit",bytes(128))
    strong=store.call("strong_inner_qp",lambda:text_qp(
        1,(zrow,),(33,),bytes(94*17*8),(Q(1),)*(94*17),margin=Q(9)))
    dual=[Q(0)]*93;dual[0]=Q(1)
    ld=[Q(0)]*(94*17);ud=ld.copy()
    ld[17+16]=Q(1);ud[16]=Q(1)
    fc=Farkas(problem_sha(strong),tuple(dual),tuple(ld),tuple(ud))
    store.call("strong_inner_farkas",lambda:verify_farkas(strong,fc,budget))
    store.passed("inner_infeasible_does_not_exclude_original_tie")
    row2=FeatureRow("same-feature-second-row",ROW.words)
    conflict=store.call("shared_feature_conflict",lambda:text_qp(
        1,(ROW,row2),(66,67),bytes(94*17*8),(Q(1),)*(94*17),margin=MARGIN))
    ids=(next(i for i,r in enumerate(conflict.constraints)
              if r.label==ROW.identifier+":beats:67"),
         next(i for i,r in enumerate(conflict.constraints)
              if r.label==row2.identifier+":beats:66"))
    dual=tuple(Q(1) if i in ids else Q(0) for i in range(186))
    cf=Farkas(problem_sha(conflict),dual,(Q(0),)*(94*17),(Q(0),)*(94*17))
    store.call("shared_feature_farkas",lambda:verify_farkas(conflict,cf,budget))
    store.passed("same_feature_conflicting_targets")
    # Independent known optimum: x+y>=7, anchor (4,0), box [-4,4]^2 -> (4,3).
    cr=FeatureRow("clipped-two-active-words",struct.pack("<16d",1.,*([0.]*15)))
    a=cr.exact();anchor=(Q(4),)+(Q(0),)*16
    clip=QP("single_slab",tuple("w"+str(j) for j in range(17)),anchor,DIAGONAL,
            (-BOX,)*17,(BOX,)*17,(SparseRow(sparse(tuple(-x for x in a)),Q(-7),"lower"),),
            (cr.binding(),),()).validate()
    cs=store.call("clipped_projection",lambda:numeric_single(clip,cr,budget))
    ck=store.call("clipped_projection_certificate",lambda:verify_solution(clip,cs,budget))
    store.event("clipped_projection_before_assert",{"words":cs.words,"certificate":ck})
    if cs.words!=(Q(4),)+(Q(0),)*15+(Q(3),) or ck["objective"]!=Q(9,2):
        raise AssertionError("Independent known clipped optimum")
    store.passed("clipped_numeric_projection")
    feasible=replace(clip,anchor=cs.words)
    fs=store.call("already_feasible",lambda:numeric_single(feasible,cr,budget))
    store.call("already_feasible_certificate",lambda:verify_solution(feasible,fs,budget))
    if fs.words!=feasible.anchor: raise AssertionError("Zero-change feasible optimum")
    store.passed("already_feasible_zero_change")
    impossible=replace(clip,constraints=(replace(clip.constraints[0],rhs=Q(-9)),))
    fi=store.call("outside_box",lambda:numeric_single(impossible,cr,budget))
    store.call("outside_box_farkas",lambda:verify_farkas(impossible,fi,budget))
    store.passed("outside_box_exact_farkas")
    store.event("math_counts_before_assert",{"reference":reference.counts,
                                           "arithmetic":budget.record()})
    if reference.counts["exp_requests"]!=52:
        raise AssertionError("Fixed independent exp request count differs")
    return bank,{"math_groups":16,"numeric_projection_calls":12,"text_closed_form_calls":1,
                 "solution_certificates":13,"farkas_certificates":3,
                 "independent_reference":reference.counts,"arithmetic":budget.record()}
