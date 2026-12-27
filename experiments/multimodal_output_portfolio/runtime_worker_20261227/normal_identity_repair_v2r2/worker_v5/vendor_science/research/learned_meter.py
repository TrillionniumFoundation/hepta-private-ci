"""Original Patch ABI, new qualified grouped journal, explicit return frontiers."""
import numpy as np
from natural400_common import owned
from n4_meter import Meter as GroupMeter
from nobj_support import Patch
from learned_contract import COUNTS

class Meter(GroupMeter):
    def __init__(self, store):
        super().__init__(store, pure_operations=tuple(COUNTS) + ("forbidden_route",))
        self.native_rows = []; self.c0_rows = []; self.major = []
        self.first_bar = None; self.bridge_bar = None; self.input_seed = None
        self.measured = {name: 0 for name in (
            "c0_scalar_forwards_returned", "c0_scalar_reverses_returned",
            "qvi_step_examples_returned", "complete_head_examples_returned",
            "complete_tree_examples_returned")}
        self.tree_work = []; self.tree_names = []

    def snapshot(self, label, value, completed_call=None):
        name = super().snapshot(label, value, completed_call)
        if label == "native_numeric_original": self.native_rows.append(value)
        return name

    def keep(self, label, value):
        name = self.snapshot(label, value); self.major.append(name); return name

    def call(self, label, function, *args, **kwargs):
        value = super().call(label, function, *args, **kwargs)
        # These measured counters follow complete capture append, not durable
        # ACK. They may lag actual returned on a capture failure; finalization
        # retains the three independent frontiers in the original group Meter.
        if label == "c0_forward": self.measured["c0_scalar_forwards_returned"] += len(value.steps)
        elif label == "c0_reverse": self.measured["c0_scalar_reverses_returned"] += len(value.children)
        elif label == "q_step": self.measured["qvi_step_examples_returned"] += len(value.state.boundary)
        elif label == "composed_forward": self.measured["complete_head_examples_returned"] += len(value.head_tape.features)
        elif label == "tree_forward":
            self.measured["complete_tree_examples_returned"] += len(value.packets)
            self.tree_work.append(dict(value.ledger))
            self.tree_names.append({"identity": value.identity, "static": value.static,
                                    "nodes": len(value.nodes)})
        elif label == "walsh_initial_pullback":
            if self.first_bar is not None: raise ValueError("Exactly one aggregate root pullback")
            self.first_bar = {k: owned(value[k]) for k in ("embedding", "missing", "encoded")}
        elif label == "input_pullback":
            if self.bridge_bar is not None: raise ValueError("Exactly one old input bridge")
            self.input_seed = owned(args[1])
            self.bridge_bar = {k: owned(value[k]) for k in ("embedding", "missing")}
        return value

    def record(self):
        row = super().record()
        row["measured_after_complete_append"] = dict(self.measured)
        row["measured_may_lag_actual_return_on_capture_failure"] = True
        return row

    def c0_retainer(self):
        def retain(row):
            self.snapshot("c0_callback", row)
            self.c0_rows.append({k: row[k] for k in ("operation", "phase")})
        return retain

def bind(patch):
    import natural400_walsh_readout_core as core
    import natural400_walsh_readout_adjoint as adjoint
    import natural400_learned_composed as composed
    import learned_mass_readout as readout
    import initial_walsh_field as initial
    rows = ((core,"make_owner","learned_core_owner"),(core,"forward","tree_forward"),
        (core,"actor","actor"),(adjoint,"proposal_pullback","tree_pullback"),
        (composed,"forward","composed_forward"),(readout,"make_owner","readout_owner"),
        (readout,"forward","learned_readout_forward"),(readout,"pullback","learned_readout_pullback"),
        (readout,"work","learned_readout_work"),(initial,"make_owner","walsh_initial_owner"),
        (initial,"forward","walsh_initial_forward"),(initial,"project","walsh_project"),
        (initial,"work","walsh_work"),(initial,"pullback","walsh_initial_pullback"),
        (initial,"project_pullback","walsh_project_pullback"))
    for row in rows: patch.bind(*row)
    import natural400_core as old_core
    import natural400_walsh_core as old_walsh
    import natural400_bank as bank
    import natural400_media as media
    import natural400_terminal as terminal
    import memory_codec as memory
    import neural_media_codecs as codec
    forbidden = ((old_core,"forward"),(old_walsh,"forward"),(core,"emit"),(core,"emit_all"),
        (old_core,"emit"),(old_core,"emit_all"),(old_walsh,"emit"),(old_walsh,"emit_all"),
        (codec,"decode"),(memory,"admit"),(memory,"serialize_integers"),(media,"compose"),
        (media,"exact_reward"),(terminal,"score_leaf"),(terminal,"score_tree"),
        (terminal,"make_proposal_pair"),(terminal,"compose_proposal"),
        (bank.Bank,"observations"),(bank.Bank,"reward_targets"))
    for owner, name in forbidden:
        original = getattr(owner, name)
        label = owner.__name__ + "." + name
        def denied(*args, _label=label, **kwargs):
            def fail(*a, **k): raise RuntimeError("Outside frozen pure-NDU profile: " + _label)
            return patch.meter.call("forbidden_route", fail, *args, **kwargs)
        patch.originals.append((owner, name, original)); setattr(owner, name, denied)
