"""Observe the expanded initial-law chain using the complete framed Meter."""
import numpy as np
from n4_meter import Patch as BasePatch

# These names denote only the local adapters below that raise before any
# external action. Their failing callbacks remain paid/recorded pure calls.
FORBIDDEN_LABELS=("forbidden_neural_media_codecs_decode","forbidden_memory_codec_admit",
    "forbidden_memory_codec_serialize_integers","forbidden_natural400_media_compose",
    "forbidden_natural400_media_exact_reward","forbidden_initial_field_core_emit",
    "forbidden_initial_field_core_emit_all","forbidden_natural400_core_forward",
    "forbidden_natural400_core_emit","forbidden_natural400_core_emit_all",
    "forbidden_qvi_batch_initial_state","forbidden_qvi_batch_initial_pullback")

class Patch(BasePatch):
    def __init__(self,meter):
        super().__init__(meter);self.chain_parts={}

    def bind(self,owner,name,label):
        original=getattr(owner,name)
        def wrapped(*args,**kwargs):
            value=self.meter.call(label,original,*args,**kwargs)
            # Complete actual return was recorded before these copies. Group
            # durability is a separate frontier in this pure research profile.
            if label in ("initial_pullback","input_pullback"):
                parts=self.chain_parts.setdefault(self.meter.case,{})
                if label in parts:raise ValueError("Multiple root reverse calls in one case")
                parts[label]={k:value[k].copy() for k in ("embedding","missing")}
            return value
        self.originals.append((owner,name,original));setattr(owner,name,wrapped)

    def __enter__(self):
        import qvi_batch as q
        import natural400_input as inp
        import natural400_readout as readout
        import natural400_heads as heads
        import natural400_composed as composed
        import initial_field as initial
        import initial_field_core as core
        import initial_field_adjoint as adjoint
        import natural400_core as old_core
        import natural400_media as media
        import memory_codec as memory
        import neural_media_codecs as codec
        from natural400_kernel import FrozenInnovationKernel
        rows=((inp,"weights","input_owner"),(heads,"make_owner","head_owner"),
            (initial,"make_owner","initial_owner"),(core,"make_owner","core_owner"),
            (old_core,"make_owner","original_core_owner"),
            (core,"forward","tree_forward"),(inp,"forward","input_forward"),
            (inp,"pullback","input_pullback"),(initial,"forward","initial_forward"),
            (initial,"pullback","initial_pullback"),
            (q,"rollout","q_rollout"),(q,"step","q_step"),(q,"pullback","q_pullback"),
            (readout,"forward","readout_forward"),(readout,"pullback","readout_pullback"),
            (composed,"forward","composed_forward"),(heads,"pullback","head_pullback"),
            (core,"actor","actor"),(FrozenInnovationKernel,"evaluate","kernel_forward"),
            (FrozenInnovationKernel,"pullback","kernel_pullback"),
            (adjoint,"proposal_pullback","tree_pullback"))
        for row in rows:self.bind(*row)
        for obj,name in ((codec,"decode"),(memory,"admit"),(memory,"serialize_integers"),
            (media,"compose"),(media,"exact_reward"),(core,"emit"),(core,"emit_all"),
            (old_core,"forward"),(old_core,"emit"),(old_core,"emit_all"),
            (q,"initial_state"),(q,"initial_pullback")):
            original=getattr(obj,name);label="forbidden_"+obj.__name__+"_"+name
            def denied(*args,_label=label,**kwargs):
                def fail(*a,**k):raise RuntimeError("Outside expanded fulltree role: "+_label)
                return self.meter.call(_label,fail,*args,**kwargs)
            self.originals.append((obj,name,original));setattr(obj,name,denied)
        return self

def capture_for(meter,operation,case):
    rows=[v for v in meter.returned_snapshots.values()
          if v["operation"]==operation and v["case"]==case]
    if len(rows)!=1:raise ValueError("One completely recorded invocation: "+operation+" / "+case)
    return rows[0]["capture"]

def chain_parts(patch,case,upstream):
    if set(patch.chain_parts.get(case,{}))!={"initial_pullback","input_pullback"}:
        raise ValueError("Exactly one initial reverse and one input reverse")
    parts=patch.chain_parts[case];out={}
    for name in ("embedding","missing"):
        direct=parts["initial_pullback"][name];bridge=parts["input_pullback"][name]
        merged=bridge+direct
        out[name]={"bridge":bridge,"direct":direct,"merged":merged,"actual":upstream[name],
            "word_equal":merged.dtype==upstream[name].dtype and merged.shape==upstream[name].shape
                and merged.tobytes()==upstream[name].tobytes(),
            "direct_nonzero":bool(np.any(direct!=0)),"bridge_nonzero":bool(np.any(bridge!=0))}
    return out
