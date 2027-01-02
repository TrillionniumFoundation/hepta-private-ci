"""New flat 2x48 fixed-field adapter over the original native parameter owner.
All parameter effects remain the original page/transition HIA calls.
This adapter can only issue the predeclared engineering rejection.
"""
import json
import struct
from hashlib import sha256
from owner_metadata_v2 import wire,OwnerRejected
from native_owner_integration import (LeasedNativeControl,CONTROL_SOURCES,
                                     VerifiedRejection,require)
from f32_page import finite
from real_fields import NAMES,FIELDS

class FixedFieldPlan:
    def __init__(self,name,current,candidate,source_freeze_sha256):
        require(name in NAMES and type(current) is type(candidate) is bytes and
                len(current)==len(candidate)==384,"E_REAL_FIELD","Exact flat field extent")
        require(sha256(candidate).hexdigest()==FIELDS[name],"E_REAL_FIELD_SHA","Fixed candidate")
        a=struct.unpack("<96I",current);z=struct.unpack("<96I",candidate)
        require(all(finite(w) for w in a+z),"E_REAL_FIELD_FINITE","All words finite")
        old=tuple(48*r+j for r in range(2) for j in range(24))
        require(all(a[i]==z[i] for i in old),"E_REAL_OLD48","Current old48 unchanged")
        edits=[[i,x,y] for i,(x,y) in enumerate(zip(a,z)) if x!=y]
        require(1<=len(edits)<=48 and all(i not in old for i,_,_ in edits),
                "E_REAL_FIXED_EDITS","Only fixed posterior words; no zero-edit extra call")
        self.name=name;self.current=current;self.candidate=candidate;self.edits=edits
        self.binding={"schema":"hepta.original379-real3.flat-field-plan.v1",
          "name":name,"current_sha256":sha256(current).hexdigest(),
          "candidate_sha256":FIELDS[name],"source_freeze_sha256":source_freeze_sha256,
          "old48_bit_equal":True,"edited_word_indices":[x[0] for x in edits],
          "new_RNE_or_lowering":False,"backend_inference_equivalence_attested":False}
    def tensor_binding(self):
        return {"dtype":"f32le","shape":[2,48],"initial_sha256":self.binding["current_sha256"],
          "tensor_name":"HCSN.FROZEN48."+self.name,"inference_representation":"flat_f32_words",
          "inference_equivalence_attested":False,"plan":self.binding}

class AlwaysRestoreIssuer:
    def __init__(self,plan):
        require(type(plan) is FixedFieldPlan,"E_REAL_PLAN","Fixed reviewed plan")
        self.plan=plan
        self._identity=wire({"schema":"hepta.original379-real3.negative-policy-issuer.v1",
                             "plan":plan.binding,"positive_quality_capability":False})
    @property
    def identity(self):return json.loads(self._identity)
    def policy_bytes(self):
        return wire({"schema":"hepta.original379-real3.always-restore.v1",
          "plan":self.plan.binding,"always_restore":True,
          "reason":"ENGINEERING_QUALIFICATION_NO_QUALITY_OR_PRODUCTION_ADOPTION",
          "guard_pass_is_quality_acceptance":False})
    def verify(self,raw,reference,binding):
        require(raw==self.policy_bytes() and reference["sha256"]==sha256(raw).hexdigest(),
                "E_REAL_NEGATIVE_POLICY","Exact frozen rejection policy")
        require(binding["candidate"]["sha256"]==self.plan.binding["candidate_sha256"] and
                binding["parent"]["sha256"]==self.plan.binding["current_sha256"] and
                binding["tensor_binding"]["plan"]==self.plan.binding,
                "E_REAL_POLICY_BINDING","Same complete original stage")
        return VerifiedRejection(wire(binding),"FIXED_ENGINEERING_QUALIFICATION_ALWAYS_RESTORE",
                                  (("completed_rejection",reference),))

class TransitionOnlyControl(LeasedNativeControl):
    def __init__(self,backend,transition_lease,admission_receipt):
        require(type(transition_lease) is dict and "artifact" in transition_lease and
                "generation" in transition_lease,"E_REAL_LEASE","Actual transition lease")
        require(type(admission_receipt) is dict and "sha256" in admission_receipt,
                "E_REAL_QUALIFICATION","Original retained qualification receipt")
        self.backend=backend
        self._leases=json.loads(wire({"wsp_transition":transition_lease}))
        self._admission=json.loads(wire({"wsp_transition":admission_receipt}))
        self._identity=wire({"schema":"hepta.original379-real3.transition-only-binding.v1",
          "sources":{"wsp_transition":CONTROL_SOURCES["wsp_transition"]},
          "leases":self._leases,"root_qualification_receipts":self._admission,
          "positive_acceptance_capability":False})
    def acceptance(self,arguments):
        raise OwnerRejected("E_REAL_NO_ADOPTION","No native positive acceptance is authorized")
