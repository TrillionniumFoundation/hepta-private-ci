"""Actual prefix/reference roles; old full-tree execution is reference-only."""
from contextlib import AbstractContextManager
from n4_meter import Meter as BaseMeter

class Meter(BaseMeter):
    def __init__(self,store):
        super().__init__(store);self.major=[]
        self.actor_modes={"nontrivial":0,"forced_metadata":0}
    def record(self):
        return {**super().record(),"actor_modes_after_complete_retention":dict(self.actor_modes)}
    def keep(self,label,value):
        name=self.snapshot(label,value);self.major.append(name);return name

class Patch(AbstractContextManager):
    def __init__(self,meter):self.meter=meter;self.old=[]
    def bind(self,obj,name,label,reference_only=False,forbidden=False):
        original=getattr(obj,name)
        def call(*args,**kwargs):
            def checked(*a,**k):
                if forbidden or (reference_only and self.meter.phase!="reference"):
                    raise RuntimeError("Original tree/cache API forbidden in online inference")
                return original(*a,**k)
            value=self.meter.call(label,checked,*args,**kwargs)
            if label=="actor":
                depth=kwargs.get("depth",args[3] if len(args)>3 else None)
                static=kwargs.get("static",args[4] if len(args)>4 else None)
                encoded=kwargs.get("encoded",args[2] if len(args)>2 else None)
                mode="forced_metadata" if static or depth==2 else "nontrivial"
                self.meter.actor_modes[mode]+=len(encoded)
            return value
        self.old.append((obj,name,original));setattr(obj,name,call)
    def __enter__(self):
        import natural400_input as inp
        import natural400_readout as readout
        import natural400_composed as composed
        import natural400_core as core
        import natural400_heads as heads
        import natural400_bank as bank
        import natural400_adjoint as adjoint
        import natural400_media as media
        import memory_codec as memory
        import neural_media_codecs as codec
        import qvi_batch as q
        from natural400_kernel import FrozenInnovationKernel
        for row in ((inp,"forward","input_forward"),(q,"initial_state","q_initial"),
            (readout,"forward","readout_forward"),(composed,"forward","composed_forward"),
            (core,"actor","actor"),(FrozenInnovationKernel,"evaluate","kernel_forward"),
            (q,"rollout","q_rollout"),(q,"step","q_step"),(media,"compose","compose"),
            (memory,"serialize_integers","serialize"),(codec,"decode","decode")):
            self.bind(*row)
        self.bind(core,"forward","tree_forward",reference_only=True)
        self.bind(core,"emit_all","emit_all",reference_only=True)
        self.bind(core,"emit","forbidden_emit",forbidden=True)
        self.bind(media,"exact_reward","forbidden_score",forbidden=True)
        self.bind(memory,"admit","forbidden_new_memory_admission",forbidden=True)
        for obj,name in ((inp,"pullback"),(q,"pullback"),(q,"initial_pullback"),
                (readout,"pullback"),(composed,"pullback"),(heads,"pullback"),
                (FrozenInnovationKernel,"pullback"),(adjoint,"proposal_pullback"),
                (bank.Bank,"__init__"),(bank.Bank,"observations"),(bank.Bank,"reward_targets"),
                (codec,"quality"),(codec,"joint_quality")):
            self.bind(obj,name,"forbidden_"+name,forbidden=True)
        return self
    def __exit__(self,kind,value,tb):
        for obj,name,original in reversed(self.old):setattr(obj,name,original)
        self.old.clear();return False
