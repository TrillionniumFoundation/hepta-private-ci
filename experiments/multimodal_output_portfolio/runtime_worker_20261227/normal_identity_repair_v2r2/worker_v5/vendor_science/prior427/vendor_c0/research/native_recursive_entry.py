"""Opt-in entry for existing retained natural400 trees and proposal generation.

No RunStart, bank reader, training commit, deployment selector or default switch.
The caller supplies the original live Patch/Meter and approved tree/targets.
"""
import qvi_batch as q
import ndu_weighted_driver as driver
import nobj_support
import natural400_objective_native as objective
import ntrain_proposals_native as proposals
from native_c0_client import NativeClient
from native_weighted_adapter import NativeWeightedAdapter, PROFILE

class NativeRecursiveScope:
    def __init__(self,meter,patch,build_binding,*,before_compute):
        if type(patch) is not nobj_support.Patch or patch.meter is not meter or not patch.originals:
            raise TypeError("Already active original physical/codec recording Patch required")
        if not callable(before_compute):
            raise TypeError("Outer admission and cooperative budget callback required")
        self.meter,self.patch=meter,patch
        self.start=len(patch.originals)
        self.client=self.adapter=None
        meter.snapshot("native_research_entry_request",{
            "profile":PROFILE,"build_binding":build_binding,
            "authority":"DENY_ALL","default_training_consumer_changed":False,
            "foundation_encoder_updated":False,"external_ce_gradient_supported":False})
        try:
            self.client=NativeClient(build_binding,
                retain=lambda row:meter.snapshot("native_numeric_original",row),
                before_compute=before_compute)
            # Explicit constructor input binding above, never capture Popen/Path.
            self.adapter=NativeWeightedAdapter(q,driver,self.client)
            meter.snapshot("native_research_adapter_returned",{
                "profile":PROFILE,"native_binding":self.adapter.native_binding})
            for name,label in (("evaluate_independent_inputs","native_objective_independent"),
                ("evaluate_actual","native_objective_actual"),
                ("evaluate_proposal","native_objective_proposal"),
                ("cotangents","native_objective_cotangents")):
                patch.bind(objective,name,label)
            patch.bind(self.adapter,"forward","c0_forward")
            patch.bind(self.adapter,"pullback","c0_reverse")
        except BaseException:
            self._restore()
            if self.client is not None:self.client.abort()
            raise

    def _restore(self):
        while len(self.patch.originals)>self.start:
            owner,name,original=self.patch.originals.pop()
            setattr(owner,name,original)

    def actual_from_retained_scores(self,tree,scored_tree):
        return objective.evaluate_actual(tree,scored_tree,self.adapter,
            retain_c0=self.meter.c0_retainer(),native_profile=True)

    def proposal_from_retained_samples(self,tree,samples):
        return objective.evaluate_proposal(tree,samples,self.adapter,
            retain_c0=self.meter.c0_retainer(),native_profile=True)

    def recursive_cotangents(self,tree,obj):
        return objective.cotangents(tree,obj,which="recursive_ndu",
                                   retain_c0=self.meter.c0_retainer())

    def propose_from_generated(self,generated,observations,targets,*,which):
        if which!="recursive_ndu":
            raise ValueError("Use the unchanged original path for CE restoration")
        return proposals.run(self.meter,generated,observations,targets,self.adapter,which)

    def __enter__(self):
        return self

    def __exit__(self,kind,value,tb):
        self._restore()
        if kind is None:self.client.close()
        else:self.client.abort()
        return False
