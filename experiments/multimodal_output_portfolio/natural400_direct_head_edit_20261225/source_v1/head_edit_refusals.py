"""Twenty fixed interface/certificate refusals; no extra model forward."""
from dataclasses import replace
from fractions import Fraction as Q
import struct
from head_edit_contracts import FeatureRow
from head_quantization import numeric_cell,text_alignment
from head_atanh_enclosure import enclose_atanh
from head_constraint_builder import numeric_qp,text_qp
from head_edit_certificates import Budget,verify_solution
from head_edit_materialize import apply_single_feature_edits
from head_edit_math_cases import ROW,DIAGONAL,ZERO,GUARD

REFUSAL_NAMES=("pcm_minus32768","bool_mode","float_target","inner_zero_guard",
 "negative_metric","nonfinite_feature","short_feature","duplicate_row_id",
 "ascii32","ascii127","text_extent","visible_text_changed","atanh_plus_one",
 "atanh_minus_one","atanh_endpoint_bits","forged_solution","negative_dual",
 "arithmetic_budget","materializer_changed_request","materializer_visible_offset")


def run_refusals(store,bank,hard):
    work=[Budget(maximum=1 if i==17 else 250000) for i in range(20)]
    qp=bank[(1,255)]["qp"];good=bank[(1,255)]["solution"]
    bad_words=replace(good,words=(good.words[0]+Q(1,1000),)+good.words[1:])
    bad_dual=replace(good,inequality_duals=(-Q(1),)+good.inequality_duals[1:])
    def nbuild(rows=(ROW,),diagonal=DIAGONAL,guard=GUARD):
        return numeric_qp(1,792,rows,(255,)*len(rows),ZERO,diagonal,guard=guard)
    def tbuild(target):
        return text_qp(1,(ROW,),(target,),bytes(94*17*8),(Q(1),)*(94*17))
    changed=dict(hard["numeric"][0]);changed["target"]=254
    visible=dict(hard["numeric"][0]);visible["offset"]=0
    functions=(
      lambda:numeric_cell(2,-32768),
      lambda:numeric_cell(True,0),
      lambda:numeric_cell(1,1.0),
      lambda:nbuild(guard=Q(0)),
      lambda:nbuild(diagonal=(-Q(1),)+DIAGONAL[1:]),
      lambda:nbuild(rows=(FeatureRow("nonfinite",struct.pack("<16d",float("nan"),*([0.]*15))),)),
      lambda:nbuild(rows=(FeatureRow("short",bytes(127)),)),
      lambda:nbuild(rows=(ROW,ROW)),
      lambda:tbuild(32),lambda:tbuild(127),
      lambda:text_alignment(b"A_",(1,),b"ABC"),
      lambda:text_alignment(b"A_",(1,),b"ZB"),
      lambda:enclose_atanh(Q(1)),lambda:enclose_atanh(Q(-1)),
      lambda:enclose_atanh(Q(1,(1<<129)+1)),
      lambda:verify_solution(qp,bad_words,work[15]),
      lambda:verify_solution(qp,bad_dual,work[16]),
      lambda:verify_solution(qp,good,work[17]),
      lambda:apply_single_feature_edits(hard["owner"],ROW,hard["packet"],
                                       (changed,),(),work[18]),
      lambda:apply_single_feature_edits(hard["owner"],ROW,hard["packet"],
                                       (visible,),(),work[19]))
    for i,(name,fn) in enumerate(zip(REFUSAL_NAMES,functions)):
        expected=(RuntimeError,) if name=="arithmetic_budget" else (ValueError,TypeError)
        store.refusal(name,fn,expected,work[i].record)
    return {"passed":20,"names":REFUSAL_NAMES,"new_head_forward_calls":0,
            "explicit_arithmetic_prefixes":[x.record() for x in work]}
