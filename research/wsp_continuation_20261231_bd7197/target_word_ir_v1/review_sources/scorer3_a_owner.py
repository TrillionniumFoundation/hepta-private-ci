# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Explicit A-factor binding over the unchanged native paged transaction owner.
No opcode, capacity, SQL schema, recovery or publication rule is altered.
The first qualification is negative-only and always restores the complete child.
"""
import json
from owner_metadata_v2 import OwnerRejected, wire
from native_owner_integration import (NativeControlledPagedF32Owner, VerifiedRejection,
                                      LeasedNativeControl, CONTROL_SOURCES, require)
from pocket_scorer3_bytes import (
 FixedPlan,A_NAME,B_NAME,CHILD_SHA,PARENT_SHA,BASE_SHA,SNAPSHOT_SHA,
 PARENT_SCORER3_SHA,canonical,digest,finite_words)

class Scorer3AOwner(NativeControlledPagedF32Owner):
    def __init__(self,database,backend,*,plan,sealed_binding,native_control,
                 quality_issuer,recovery_issuer=None):
        require(type(plan) is FixedPlan,"E_POCKET_PLAN","Frozen saved plan required")
        self.plan=plan
        expected=plan.binding;sealed=json.loads(wire(sealed_binding))
        allowed={"numeric_contract_id","numeric_contract_sha256","independent_admission_sha256"}
        require(set(sealed)==set(expected)|{"independent_admission_sha256"},
                "E_POCKET_BINDING","Only reviewed contract fields may be added")
        for key,value in expected.items():
            if key not in allowed:
                require(sealed[key]==value,"E_POCKET_BINDING","Frozen plan changed")
        for key in allowed:
            require(type(sealed.get(key)) is str and sealed[key],
                    "E_POCKET_ADMISSION","Independent sealed contract absent")
        for key in ("numeric_contract_sha256","independent_admission_sha256"):
            require(len(sealed[key])==64 and all(c in "0123456789abcdef" for c in sealed[key]),
                    "E_POCKET_DIGEST","Exact SHA256 required")
        require(len(wire(sealed))<=16384,"E_POCKET_BINDING_SIZE","Original binding cap retained")
        require(type(quality_issuer) is AlwaysRestoreIssuer and quality_issuer.plan==plan
                and quality_issuer.identity["numeric_contract_sha256"]==sealed["numeric_contract_sha256"],
                "E_POCKET_ISSUER","Exact negative-only issuer and contract")
        require(type(native_control) is TransitionOnlyControl and native_control.backend is backend
                and recovery_issuer is None,
                "E_POCKET_CONTROL","New transition-only scope; no automatic recovery")
        self._factor_binding=wire(sealed)
        super().__init__(database,backend,native_control=native_control,
                         quality_issuer=quality_issuer,recovery_issuer=recovery_issuer)

    def initialize(self,artifact,tensor_binding):
        """Only replaces old matrix=A assumption; retains original initialization CAS."""
        artifact,binding=json.loads(wire([artifact,tensor_binding]))
        require(wire(binding)==self._factor_binding,"E_POCKET_BINDING","Reviewed binding required")
        data=self.read(artifact)
        require(data==self.plan.before_a and len(data)==3072
                and artifact["sha256"]==digest(data)==binding["initial_sha256"],
                "E_POCKET_INITIAL","Starting child A is not parent effective matrix")
        finite_words(data)
        require(binding["schema"]=="hepta.pocket.scorer3.factor-binding.v1"
                and binding["tensor_name"]==A_NAME and binding["dtype"]=="f32le"
                and binding["shape"]==[1,768] and binding["factor_bytes"]==3072
                and binding["inference_representation"]=="nested_factor"
                and binding["inference_equivalence_attested"] is False,
                "E_POCKET_SCOPE","Original nested representation retained")
        require(binding["starting_child_adapter_sha256"]==CHILD_SHA
                and binding["original_parent_adapter_sha256"]==PARENT_SHA
                and binding["base_model_sha256"]==BASE_SHA
                and binding["parent_snapshot_manifest_sha256"]==SNAPSHOT_SHA
                and binding["parent_effective_anchor_sha256"]==PARENT_SCORER3_SHA
                and binding["fixed_factor_name"]==B_NAME,
                "E_POCKET_ANCHORS","Separate original parent and child identities")
        head={"generation":0,"epoch":0,"artifact":artifact,"byte_length":len(data),
              "tensor_binding":binding,"state":"ready","reservation":None,
              "pending_stage":None,"candidate_artifact":None}
        # Original statements and boundary; no temporary false anchor/row rewrite.
        self.db.execute("BEGIN IMMEDIATE")
        try:
            if self.db.execute("SELECT 1 FROM head").fetchone():
                raise OwnerRejected("E_WSP_EXISTS","owner already has an object")
            self.db.execute("INSERT INTO head VALUES(1,?)",(self._json(head),))
            self.db.execute("INSERT INTO versions VALUES(0,?)",(self._json(head),))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return head

    def stage(self,key,expected,lease,edits,*,candidate_sha256,mode):
        expected,lease,edits,candidate_sha256,mode=json.loads(
            wire([expected,lease,edits,candidate_sha256,mode]))
        require(mode=="buffer","E_POCKET_MODE","One original native F32 buffer page")
        require(wire(expected["tensor_binding"])==self._factor_binding
                and expected["byte_length"]==3072
                and expected["artifact"]["sha256"]==digest(self.plan.before_a),
                "E_POCKET_PARENT","Same starting child A for both frozen arms")
        require(edits==[list(x) for x in self.plan.edits]
                and candidate_sha256==digest(self.plan.selected_a),
                "E_POCKET_FIXED_SELECTION","Only already saved selected words")
        return super().stage(key,expected,lease,edits,
                             candidate_sha256=candidate_sha256,mode=mode)

    def _verified_quality(self,reference,binding):
        verified,facts=super()._verified_quality(reference,binding)
        require(type(verified) is VerifiedRejection,
                "E_POCKET_NO_ADOPTION","Qualification permits exact rollback only")
        require(wire(binding["tensor_binding"])==self._factor_binding,
                "E_POCKET_BINDING","Same complete factor contract")
        return verified,facts

    def retain_full_candidate(self,expected):
        require(expected["state"]=="quality_pending"
                and wire(expected["tensor_binding"])==self._factor_binding,
                "E_POCKET_STAGE","Complete private stage required")
        stage,_=self._stage(expected)
        a=self.read(stage["candidate_artifact"])
        raw=self.plan.assemble_native_output(a)
        artifact=self.backend.put(raw,"pocket-native-scorer3-complete-adapter",
          {"native_a_artifact":stage["candidate_artifact"],"child_adapter_sha256":CHILD_SHA,
           "selected_adapter_sha256":self.plan.binding["selected_adapter_sha256"],
           "operation":"ORIGINAL_CONTAINER_WITH_NATIVE_A_BYTES",
           "new_parameter_arithmetic":False,"production_applied":False})
        require(self.read(artifact)==raw,"E_POCKET_CONTAINER","Full adapter readback")
        return artifact

    def retain_full_restoration(self,completed_reply):
        require(completed_reply["status"]=="quality_rejected_rolled_back"
                and completed_reply["complete_parent_restored"] is True,
                "E_POCKET_RESTORE","Completed original native inverse required")
        a=self.read(completed_reply["restored_artifact"])
        raw=self.plan.assemble_native_output(a,restoring=True)
        artifact=self.backend.put(raw,"pocket-native-scorer3-complete-restoration",
          {"native_a_artifact":completed_reply["restored_artifact"],
           "restored_adapter_sha256":CHILD_SHA,"exact_original_bytes":True,
           "subtract_or_float_rollback":False,"production_applied":False})
        require(self.read(artifact)==self.plan.before_adapter,
                "E_POCKET_RESTORE","All 9988 original bytes must match")
        return artifact

class AlwaysRestoreIssuer:
    """Authorizes only the frozen engineering rejection, never quality acceptance.

    Its fact records declare policy, not a numerical model-quality result.
    Original norm verification remains a separately measured trusted operation.
    """
    def __init__(self,plan,contract_sha256):
        require(type(plan) is FixedPlan,"E_POCKET_PLAN","Exact frozen plan")
        self.plan=plan
        self._identity=wire({"schema":"hepta.pocket.scorer3.always-restore-issuer.v1",
                             "numeric_contract_sha256":contract_sha256,
                             "selected_adapter_sha256":plan.binding["selected_adapter_sha256"],
                             "positive_quality_evidence_authorized":False})

    @property
    def identity(self):
        return json.loads(self._identity)

    def policy_bytes(self):
        return canonical({"schema":"hepta.pocket.scorer3.restore-policy.v1",
          "selection":self.plan.name,"selected_adapter_sha256":self.plan.binding["selected_adapter_sha256"],
          "child_adapter_sha256":CHILD_SHA,"reason":"NO_QUALITY_ADOPTION_IN_NATIVE_BYTE_QUALIFICATION",
          "always_restore":True,"quality_pass_asserted":False})

    def verify(self,raw,reference,binding):
        require(raw==self.policy_bytes(),"E_POCKET_POLICY","Exact frozen negative policy")
        require(reference["sha256"]==digest(raw)
                and binding["candidate"]["sha256"]==digest(self.plan.selected_a)
                and binding["parent"]["sha256"]==digest(self.plan.before_a)
                and binding["tensor_binding"]["selected_adapter_sha256"]==self.plan.binding["selected_adapter_sha256"],
                "E_POCKET_POLICY_BINDING","Actual complete original stage required")
        return VerifiedRejection(wire(binding),"NATIVE_BYTE_QUALIFICATION_ALWAYS_RESTORE",
                                  (("completed_rejection",reference),))


class TransitionOnlyControl(LeasedNativeControl):
    """Narrow new adapter: original transition call code, no acceptance authority.

    Reuses the exact inherited _call checks and actual retained service invocation.
    It neither forges an acceptance lease nor claims the old two-lease adapter was
    instantiated. The new identity and one-lease scope require independent review.
    """
    def __init__(self,backend,*,transition_lease,admission_receipt):
        require(type(transition_lease) is dict and "artifact" in transition_lease
                and "generation" in transition_lease,
                "E_WSP_NATIVE_LEASE","Actual retained transition lease required")
        require(type(admission_receipt) is dict and "sha256" in admission_receipt,
                "E_WSP_NATIVE_ADMISSION_MISSING","Actual root qualification receipt")
        self.backend=backend
        self._leases=json.loads(wire({"wsp_transition":transition_lease}))
        self._admission=json.loads(wire({"wsp_transition":admission_receipt}))
        self._identity=wire({
          "schema":"hepta.pocket.scorer3.transition-only-native-binding.v1",
          "sources":{"wsp_transition":CONTROL_SOURCES["wsp_transition"]},
          "leases":self._leases,"root_qualification_receipts":self._admission,
          "positive_acceptance_capability":False,
          "proof_semantics_rechecked_by_this_adapter":False})

    def acceptance(self,arguments):
        raise OwnerRejected("E_POCKET_NO_ADOPTION","No native acceptance call is authorized")
