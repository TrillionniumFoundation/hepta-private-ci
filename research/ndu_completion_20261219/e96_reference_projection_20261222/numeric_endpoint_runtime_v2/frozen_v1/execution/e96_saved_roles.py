"""Independent two-bias saved-byte/role sequence join; no model or law evaluation."""
import hashlib
import math
import struct
from baseline_io import Reads

PARAMETERS=("theta.image_refiner__2__bias","theta.image_refiner__0__bias")
WIDTHS=(64,32)
MEMBERS=("image_refiner_2_bias.npy","image_refiner_0_bias.npy")
CAPS=dict(input_file_read_attempts=24,input_file_read_returned=24,input_bytes_read=24*8193,
    NPZ_open_attempts=24,NPZ_open_returned=24,NPY_member_read_attempts=48,
    NPY_member_read_returned=48,NPY_uncompressed_bytes_read=24*(768+2*2061))


def words(need,values,width):
    need(type(values) is list and len(values)==width,"complete_saved_bias_words")
    floats=[float.fromhex(v) for v in values]
    need(all(math.isfinite(v) for v in floats) and [v.hex() for v in floats]==values,
         "canonical_finite_saved_bias_words")
    return struct.pack("<"+str(width)+"d",*floats)


class Checker:
    def __init__(self,boot,inner,files,model_bindings):
        self.boot,self.inner,self.files,self.models=boot,inner,files,model_bindings
        self.reads=Reads(boot.checkpoint,CAPS)
        self.records=[];self.complete=False
        self.role_calls=self.parameter_copies=0

    def check(self,seed,k,proposed,roles,wanted_roles):
        from margin_certificate import identical
        need=self.boot.need
        note=dict(seed=seed,k=k,complete=False)
        self.records.append(note)
        try:
            need(len(self.records)<=24 and proposed["schema"]=="hepta.e96.robust-vertex.word-slot.v1"
                 and proposed["seed"]==seed and proposed["k"]==k and proposed["qualified"] is True,
                 "same_admitted_96_slot")
            original=self.models[str(seed)]["identity"]
            expected=dict(original);wanted_arrays={}
            for name,width,member,prefix in zip(PARAMETERS,WIDTHS,MEMBERS,("old","new"),strict=True):
                raw=words(need,proposed[prefix+"_original_bias_hex"],width)
                need(original["parameter::"+name]==dict(shape=[width],dtype="torch.float64",
                    sha256=hashlib.sha256(raw).hexdigest()),"same_original_two_bias_payload")
                target=words(need,proposed[prefix+"_proposed_bias_hex"],width)
                identity=dict(shape=[width],dtype="torch.float64",sha256=hashlib.sha256(target).hexdigest())
                need(identity["sha256"]==proposed[prefix+"_candidate_bias_sha256"],
                     "same_two_candidate_word_hashes")
                expected["parameter::"+name]=identity;wanted_arrays[member]=target
            events=[];phase="baseline"
            for i,role in enumerate(wanted_roles):
                need(role in ("baseline","candidate"),"physical_role_label")
                events.append(dict(index=i,role=role,phase_before=phase,
                    copies=[dict(parameter=n,attempted=True,returned=True,validated=True) for n in PARAMETERS],
                    validated=True))
                phase=role
            count=len(events)
            wanted=dict(assignments=count,role_calls_attempted=count,assignment_events=events,
                parameter_copy_attempts=2*count,parameter_copy_returns=2*count,
                original_identity=original,candidate_identity=expected,
                planned_candidate_identity=expected,current_identity=original,
                candidate_parameters=list(PARAMETERS),candidate_observed=True,phase="baseline",
                poisoned=False,optimizer_steps=0,analytic_proposals=1,
                restoration_of_owned_blocks_after_copy_failure_is_allowed=True,
                further_candidates_after_failure_allowed=False,atomic_transaction_claimed=False)
            need(len(original)==21 and count in (1045,2069) and phase=="baseline"
                 and identical(roles,wanted),"complete_ordered_two_bias_copies_and_all_21_roles")
            name=str(seed)+"/k"+str(k)+"/CANDIDATE_BIAS.npz"
            raw,pin=self.reads.read(self.inner/name,self.files[name],8192)
            layouts={n:("<f8",(w,)) for n,w in zip(MEMBERS,WIDTHS,strict=True)}
            actual,evidence=self.reads.selected(raw,set(MEMBERS),layouts,self.boot.checkpoint)
            need(set(actual)==set(wanted_arrays) and all(actual[n]==wanted_arrays[n] for n in MEMBERS),
                 "exact_two_member_candidate_archive")
            self.reads.require_closed()
            self.role_calls+=count;self.parameter_copies+=2*count
            note.update(complete=True,archive=pin,members=evidence,role_calls=count,parameter_copies=2*count,
                        candidate_identity={n:expected["parameter::"+p] for n,p in zip(MEMBERS,PARAMETERS)})
            return note["candidate_identity"]
        except BaseException as error:
            note["failure"]=dict(type=type(error).__name__,message=str(error))
            raise

    def finish(self,trials):
        need=self.boot.need;self.reads.require_closed()
        need(len(self.records)==len(trials) and all(v["complete"] for v in self.records)
             and [(v["seed"],v["k"]) for v in self.records]==[(v["seed"],v["k"]) for v in trials],
             "all_actual_trial_double_parameter_records")
        expected=sum(1045 if t["baseline_reuse_kind"]=="hit" else 2069 for t in trials)
        need(self.role_calls==expected and self.parameter_copies==2*expected,
             "actual_role_call_and_parameter_copy_totals")
        self.complete=True
        return self.report()

    def report(self):
        return dict(schema="hepta.e96.saved-two-role-check.v1",complete=self.complete,records=self.records,
            IO=self.reads.report(),role_calls=self.role_calls,parameter_copies=self.parameter_copies,
            parameter_copy_payload_bytes=768*self.role_calls,
            new_model_calls=0,new_exp_log_calls=0,
            scope="Two original bias word sets, exact two-member NPZ bytes, all21 roles and per-copy saved order.")
