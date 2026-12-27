"""Retain returned operations before assertions; no old producer gate widened."""
from contextlib import AbstractContextManager
from types import SimpleNamespace
from n4_meter import Meter as GroupMeter

EXPECTED = {"pure_case":4,"pure_alignment":2,"reference_admission":1,"training_text_release":1,
    "text_alignment":2,"lp_solve":2,"separator_certificate":2,"build_text_owner":2,
    "head_endpoint_generate":3,"retained_head_forward":23,
    "compose":46,"serialize":184,"decode":368,
    "generation_seal":1,"scoring_target_release":1,"score_endpoint":3,
    "score_leaf":46,"exact_reward":46,"conditional_actual":46,
    "terminal_exp":46,"terminal_log":46,"terminal_fsum":92,
    "actual_objective":5,"fresh_c0_forward":20,"action_ce":45,"path_ce":5,
    "context_ce":10,"moment_log":5,"path_mass":5,"acceptance_summary":1}

class Meter(GroupMeter):
    def __init__(self,store):
        super().__init__(store,pure_operations=tuple(EXPECTED)+("forbidden",))
        self.phase="missing_text"; self.callbacks={}; self.major=[]; self.native_rows=[]
    def keep(self,label,value):
        name=self.snapshot(label,value); self.major.append(name); return name
    def callback(self,label):
        def retain(row):
            name=self.snapshot(label,row)
            self.callbacks.setdefault(label,[]).append(name)
            if label=="native_original": self.native_rows.append(row)
        return retain

class Patch(AbstractContextManager):
    def __init__(self,meter): self.meter=meter; self.saved=[]
    def bind(self,module,name,role):
        original=getattr(module,name)
        def wrapped(*args,**kwargs): return self.meter.call(role,original,*args,**kwargs)
        self.saved.append((module,name,original)); setattr(module,name,wrapped)
    def __enter__(self):
        import natural400_media as media
        import natural400_terminal as terminal
        import memory_codec as memory
        import neural_media_codecs as codec
        for row in ((media,"compose","compose"),(memory,"serialize_integers","serialize"),
            (codec,"decode","decode"),(terminal,"score_leaf","score_leaf"),
            (media,"exact_reward","exact_reward"),(terminal,"conditional_actual","conditional_actual")):
            self.bind(*row)
        original_math=terminal.math
        def primitive(name):
            f=getattr(original_math,name)
            return lambda *args:self.meter.call("terminal_"+name,f,*args)
        terminal.math=SimpleNamespace(exp=primitive("exp"),log=primitive("log"),
            fsum=primitive("fsum"),isfinite=original_math.isfinite)
        self.saved.append((terminal,"math",original_math))
        import natural400_adaptive_actor_core as core
        import qvi_batch as q
        import natural400_heads as heads
        import natural400_input as inp
        import initial_walsh_field as initial
        import learned_mass_readout as readout
        for module,name in ((core,"forward"),(q,"rollout"),(q,"step"),(q,"pullback"),
            (q,"initial_pullback"),(inp,"forward"),(inp,"pullback"),(initial,"forward"),
            (initial,"pullback"),(readout,"forward"),(readout,"pullback"),
            (heads,"forward"),(heads,"pullback"),(memory,"admit")):
            old=getattr(module,name); label=module.__name__+"."+name
            def denied(*a,_label=label,**k):
                def fail(*a,**k): raise RuntimeError("Outside cached hard-head profile: "+_label)
                return self.meter.call("forbidden",fail,*a,**k)
            self.saved.append((module,name,old)); setattr(module,name,denied)
        return self
    def __exit__(self,*unused):
        for module,name,old in reversed(self.saved): setattr(module,name,old)
        self.saved.clear(); return False

def counts(meter):
    meter.store.flush("before_complete_actual_counts")
    r=meter.record(); actual={k.split(":",1)[1]:v for k,v in r["calls"].items()}
    if set(actual)!=set(EXPECTED): raise ValueError("Exact fixed operation set")
    for k,n in EXPECTED.items():
        if actual[k]!={"requested":n,"attempted":n,"returned":n,"failed":0,"refused_before_call":0}:
            raise ValueError("Fixed actual operation count: "+k)
    total=sum(EXPECTED.values())
    if (any(r[k]!=total for k in ("actual_returned_calls","recorded_return_calls","durable_return_calls"))
            or r["logging_errors"] or r["pending_return_ids"]):
        raise ValueError("Every returned operation is recorded and durable")
    numeric=[x for x in meter.native_rows if x.get("operation")=="native_numeric"]
    commands=[x["command"] for x in numeric if x["phase"]=="request"]
    if commands != ["HELLO"]+["LINEARIZE"]*40+["QUIT"]:
        raise ValueError("One fresh session,40 primal laws,0VJP,complete quit")
    terminal=[x for x in meter.native_rows if x.get("operation")=="native_worker_terminal"]
    if len(terminal)!=1 or terminal[0]["exit_code"]!=0 or terminal[0]["failed"]:
        raise ValueError("Complete original native exit")
    return r
