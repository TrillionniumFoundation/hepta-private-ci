"""Immediate complete returns and independent fixed-case assertions."""
import math
from contextlib import AbstractContextManager
import numpy as np
from n4_meter import Meter as BaseMeter
from nobj_matrix import H,ATOL,RTOL

class InjectedRetentionStop(RuntimeError):pass
class UnexpectedTargetRead(RuntimeError):pass

class Meter(BaseMeter):
    def __init__(self,store):
        super().__init__(store)
        self.rows={"A":[],"B":[],"C":[]}
        self.c0_records=[]
        self.major=[]
        self.target_read_enabled=False
        self.embeddings={}
        self.bank_events=[]
        self.measured={"c0_scalar_forwards_returned":0,"c0_scalar_reverses_returned":0,
            "qvi_step_examples_returned":0,"complete_head_examples_returned":0,
            "complete_tree_examples_returned":0,"conditional_exp_terms_returned":0,
            "actual_objective_exp_terms_returned":0}
    def call(self,label,function,*args,**kwargs):
        value=super().call(label,function,*args,**kwargs)
        if label=="c0_forward":self.measured["c0_scalar_forwards_returned"]+=len(value.steps)
        elif label=="c0_reverse":self.measured["c0_scalar_reverses_returned"]+=len(value.children)
        elif label=="q_step":self.measured["qvi_step_examples_returned"]+=len(value.state.boundary)
        elif label=="composed_forward":self.measured["complete_head_examples_returned"]+=len(value.head_tape.features)
        elif label=="tree_forward":self.measured["complete_tree_examples_returned"]+=len(value.packets)
        elif label=="conditional_actual":self.measured["conditional_exp_terms_returned"]+=len(value["exponential_terms_f64"])
        elif label=="objective_actual":self.measured["actual_objective_exp_terms_returned"]+=value.metrics["additional_exp_terms_from_retained_actual_scores"]
        return value
    def record(self):
        row=super().record()
        row["measured_after_complete_retention"]=dict(self.measured)
        row["measured_prefix_may_lag_returned_counts_if_retention_failed"]=True
        return row
    def keep(self,label,value):
        name=self.snapshot(label,value);self.major.append(name);return name
    def finish_case(self,group,name,evidence,passed):
        self.case=name
        capture=self.snapshot("case_"+name,evidence)
        row={"case":name,"passed":bool(passed),"evidence_capture":capture}
        self.store.event("case_result",row)
        self.rows[group].append(row)
        if not passed:raise AssertionError("Fixed case failed: "+name)
        return row
    def refuse(self,group,name,fn,*,expected=ValueError,phrase=None,after=None):
        self.case=name;failure=None
        try:fn()
        except expected as error:failure={"type":type(error).__name__,"message":str(error)}
        evidence={"returned_refusal":failure,"expected_exception":expected.__name__}
        if after is not None:evidence["after"]=after()
        passed=failure is not None and (phrase is None or phrase in failure["message"])
        self.finish_case(group,name,evidence,passed)
    def fd(self,name,plus,minus,analytic,*,h=H):
        self.arithmetic("central_difference_attempted")
        actual=(float(plus)-float(minus))/(2*h)
        bound=ATOL+RTOL*max(abs(actual),abs(float(analytic)))
        row={"name":name,"plus":float(plus),"minus":float(minus),"h":h,
             "finite_difference":actual,"analytic":float(analytic),
             "absolute_error":abs(actual-float(analytic)),"bound":bound}
        self.snapshot("fd_"+name,row)
        self.arithmetic("central_difference_returned")
        return row,all(math.isfinite(x) for x in (actual,float(analytic),bound)) and row["absolute_error"]<=bound
    def c0_retainer(self,*,fail=None):
        stopped=False
        def retain(row):
            nonlocal stopped
            self.snapshot("c0_callback",row)
            self.c0_records.append({"operation":row["operation"],"phase":row["phase"],
                "path":row.get("path"),"action":row.get("action")})
            if not stopped and fail==row["phase"]:
                stopped=True
                raise InjectedRetentionStop("fixed durable C0 "+fail+" callback fixture")
        return retain
    def bank_retainer(self):
        def retain(row):
            self.snapshot("bank_callback",row)
            public={key:value for key,value in row.items() if key in ("operation","phase","kind","index","mode","name","descriptor","identity","indices","split","packet_identities","new_foundation_forwards","historical_bank_forward_count","eval_is_already_exposed")}
            self.bank_events.append(public)
            if row["operation"]=="bank_read" and row["phase"]=="request" and row["kind"]=="reward-target":
                if not self.target_read_enabled:
                    raise UnexpectedTargetRead("Reward target read before both actual complete returns and admission")
            if row["operation"]=="bank_read" and row["phase"]=="returned" and row["kind"]=="embedding":
                self.embeddings[row["index"]]=row["raw"]
        return retain

class Patch(AbstractContextManager):
    def __init__(self,meter,adapter):
        self.meter=meter;self.adapter=adapter;self.originals=[]
    def bind(self,owner,name,label):
        original=getattr(owner,name)
        def wrapped(*args,**kwargs):return self.meter.call(label,original,*args,**kwargs)
        self.originals.append((owner,name,original));setattr(owner,name,wrapped)
    def bind_bank(self,bank):
        for name,label in (("observations","bank_observations"),("reward_targets","bank_targets"),
                           ("postcheck","bank_postcheck")):self.bind(bank,name,label)
    def __enter__(self):
        import qvi_batch as q
        import natural400_input as inp
        import natural400_readout as readout
        import natural400_heads as heads
        import natural400_composed as composed
        import natural400_core as core
        import natural400_adjoint as adjoint
        import natural400_media as media
        import natural400_terminal as terminal
        import natural400_objective as objective
        import memory_codec as memory
        import neural_media_codecs as codec
        from natural400_kernel import FrozenInnovationKernel
        rows=((inp,"weights","input_owner"),(heads,"make_owner","head_owner"),
          (core,"make_owner","core_owner"),(core,"forward","tree_forward"),
          (inp,"forward","input_forward"),(inp,"pullback","input_pullback"),
          (q,"initial_state","q_initial"),(q,"initial_pullback","q_initial_pullback"),
          (q,"rollout","q_rollout"),(q,"step","q_step"),(q,"pullback","q_pullback"),
          (readout,"forward","readout_forward"),(readout,"pullback","readout_pullback"),
          (composed,"forward","composed_forward"),(heads,"pullback","head_pullback"),
          (core,"actor","actor"),(FrozenInnovationKernel,"evaluate","kernel_forward"),
          (FrozenInnovationKernel,"pullback","kernel_pullback"),
          (adjoint,"proposal_pullback","tree_pullback"),
          (media,"compose","compose"),(core,"emit_all","emit_all"),
          (memory,"admit","memory_admit"),(memory,"serialize_integers","serialize"),
          (codec,"decode","decode"),(terminal,"score_leaf","score_leaf"),
          (terminal,"score_tree","score_tree"),(terminal,"conditional_actual","conditional_actual"),
          (terminal,"make_proposal_pair","proposal_pair"),
          (terminal,"compose_proposal","proposal_compose"),
          (terminal,"proposal_output_bars","proposal_output_bars"),
          (objective,"evaluate_independent_inputs","objective_independent"),
          (objective,"evaluate_actual","objective_actual"),
          (objective,"evaluate_proposal","objective_proposal"),
          (objective,"cotangents","objective_cotangents"))
        for row in rows:self.bind(*row)
        self.bind(self.adapter,"forward","c0_forward")
        self.bind(self.adapter,"pullback","c0_reverse")
        return self
    def __exit__(self,kind,value,tb):
        for owner,name,original in reversed(self.originals):setattr(owner,name,original)
        self.originals.clear();return False

def words_equal(a,b):
    return a.shape==b.shape and a.dtype==b.dtype and np.array_equal(a.view(np.uint64),b.view(np.uint64))

def dot_maps(bars,direction):
    return math.fsum(float(np.sum(bars[path]*direction[path])) for path in direction)

def physical(tree,bars):
    import natural400_adjoint as adjoint
    return adjoint.proposal_pullback(tree,bars["head_bars"],bars["actor_logit_bars"],
        bars["signal_probability_bars"],bars["state_bars"])
