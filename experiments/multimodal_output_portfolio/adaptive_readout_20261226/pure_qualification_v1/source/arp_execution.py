"""Forty-nine original snapshots around the unchanged small pure8 callable."""
import time
from n4_return_pack import PURE_PROFILE
from n4_retention import Store
from n4_return_reader import read_captures
import arp_typed as typed
import readout_pure_cases as cases

LABELS=(
    "common_state_request","common_state_returned","zero_owner_request","zero_owner_returned",
    "old_zero_request","old_zero_returned","new_zero_request","new_zero_returned",
    "old_zero_vjp_request","old_zero_vjp_returned","new_zero_vjp_request","new_zero_vjp_returned",
    "R01_zero_endpoint_report_before_assert",
    "null_state_request","null_state_returned","null_owner_request","null_owner_returned",
    "old_null_request","old_null_returned","learned_null_request","learned_null_returned",
    "R02_old_moment_null_report_before_assert",
    "mixed_owner_request","mixed_owner_returned","mixed_forward_request","mixed_forward_returned",
    "mixed_vjp_request","mixed_vjp_returned","fraction_reference_request","fraction_reference_returned",
    "R03_fraction_forward_vjp_report_before_assert",
    "signed_state_request","signed_state_returned","signed_forward_request","signed_forward_returned",
    "R04_signed_mass_words_report_before_assert",
    "reject_mix_request","reject_mix_exception","R05_mixture_reject_report_before_assert",
    "reject_phi_request","reject_phi_exception","R06_potential_reject_report_before_assert",
    "reject_l1_request","reject_l1_exception","R07_l1_helper_reject_report_before_assert",
    "reject_tape_request","reject_tape_exception","R08_tape_reject_report_before_assert",
    "complete_result")
NAMES=tuple("readout_%06d_%s"%(i,label) for i,label in enumerate(LABELS,1))
EXPECTED_COUNTS={"attempted":20,"returned":16,"expected_rejections":4}

class Execution:
    def __init__(self,root,deadline,raw_cap):
        remaining=deadline-time.monotonic()
        if remaining<=0:raise TimeoutError("No pure work budget remains")
        self.deadline=deadline
        self.store=Store(root,pure_profile=PURE_PROFILE,seconds=remaining,raw_cap=raw_cap)
        self.expected=[];self.observed=[];self.reports=[];self.pending_callback=None
        self.before_compute_entered=self.before_compute_returned=0
        self.callback_returned=0;self.readback_returned=0;self.case_flush_returned=0
        self.readback_rows=[];self.kernel_result=None;self.close_result=None

    def before_compute(self):
        self.before_compute_entered+=1
        if time.monotonic()>=self.deadline:raise TimeoutError("Before-next-pure-call boundary")
        self.store.gate();self.before_compute_returned+=1

    def retain(self,name,value):
        # The callback entry itself observes a request or a returned value. Do
        # not inspect fields, normalize a dataclass, or check the clock first.
        sequence=len(self.observed)+1
        self.pending_callback=name
        self.observed.append({"name":name,"sequence":sequence,"capture_returned":False,
                              "fingerprint_returned":False,"callback_returned":False})
        row=self.observed[-1]
        self.store.capture(name,value,completed_call={"callback_sequence":sequence,
            "name":name,"normal_return_observed":name.endswith("_returned"),
            "exception_return_observed":name.endswith("_exception")})
        row["capture_returned"]=True
        # A case report and the final return are durable before the unchanged
        # qualifier can inspect/assert them. Intermediate pure calls may belong
        # to one bounded pending group; this is not per-call durable semantics.
        if name.endswith("_report_before_assert") or name.endswith("_complete_result"):
            self.store.flush("pure8_case_or_final_return")
            self.case_flush_returned+=1
        fingerprint=typed.snapshot(value)
        self.expected.append({"name":name,"fingerprint":fingerprint})
        row["fingerprint_returned"]=True
        if sequence>len(NAMES) or name!=NAMES[sequence-1]:
            raise ValueError("Fixed original capture sequence differs")
        if name.endswith("_report_before_assert"):
            self.reports.append(typed.json_projection(value))
        if name.endswith("_request"):
            # No computation has started yet: qualify increments attempted only
            # after this callback returns. A refusal here preserves the intent.
            if time.monotonic()>=self.deadline:raise TimeoutError("Request retained; new computation refused")
            self.store.gate()
        row["callback_returned"]=True;self.callback_returned+=1;self.pending_callback=None

    def run(self):
        self.kernel_result=cases.qualify(self.retain,self.before_compute)
        return self.kernel_result

    def close(self):
        # Store refuses retry after a failed close; callers invoke this only once.
        self.close_result=self.store.close()
        return self.close_result

    def verify_all_returns(self):
        if self.close_result is None:raise ValueError("Close must precede complete typed readback")
        expected={row["name"]:row["fingerprint"] for row in self.expected}
        if tuple(expected)!=NAMES:raise ValueError("All 49 original fingerprints required")
        for name,capture in read_captures(self.store.root,NAMES):
            actual=typed.decoded(capture)
            row={"name":name,"actual_fingerprint":actual,
                 "expected_fingerprint":expected[name],
                 "capture_sequence":capture["manifest"]["capture_sequence"],
                 "frame_sequence":capture["manifest"]["frame_sequence"],
                 "durability_checkpoint":capture["manifest"]["durability_checkpoint"],
                 "passed":actual==expected[name]}
            self.readback_rows.append(row);self.readback_returned+=1
            if not row["passed"]:raise ValueError("Original typed graph/array words differ: "+name)
        return {"schema":"natural400.readout-complete-typed-readback.v1","passed":True,
                "records":self.readback_rows,"record_count":self.readback_returned,
                "constructors_or_tape_validation_replayed":0,"model_calls":0,
                "single_whole_file_scan":True,"all_referenced_array_words_read":True}

    def counts(self):
        observed=self.observed
        requests=[x for x in observed if x["name"].endswith("_request")]
        normal=[x for x in observed if x["name"].endswith("_returned")]
        failed=[x for x in observed if x["name"].endswith("_exception")]
        label=lambda name:name.split("_",2)[-1]
        outcomes={label(x["name"]).rsplit("_",1)[0] for x in normal+failed}
        unknown=[x["name"] for x in requests if x["callback_returned"] and label(x["name"])[:-8] not in outcomes]
        refused=[x["name"] for x in requests if not x["callback_returned"]]
        timing=self.store.timing_report()
        return {"before_compute_entered":self.before_compute_entered,
            "before_compute_returned":self.before_compute_returned,
            "request_callbacks_observed":len(requests),"normal_return_callbacks_observed":len(normal),
            "exception_callbacks_observed":len(failed),"confirmed_call_outcomes":len(normal)+len(failed),
            "request_callback_refused_before_call":refused,
            "request_returned_but_computation_outcome_unknown":unknown,
            "pending_callback":self.pending_callback,"capture_callbacks_entered":len(observed),
            "capture_callbacks_returned":self.callback_returned,
            "captures_recorded":timing["captures_recorded"],"captures_durable":timing["captures_retained"],
            "events_recorded":timing["events_recorded"],"events_durable":timing["events_durable"],
            "case_or_final_flushes_returned":self.case_flush_returned,
            "typed_readbacks_returned":self.readback_returned,
            "complete_qualifier_counts":None if self.kernel_result is None else self.kernel_result["counts"],
            "observed_callbacks":list(observed),"frontier":timing["group_frontier"],
            "null_or_unknown_is_not_zero":True}
