"""One-shot unit envelopes include the final scientific phase's retention tail."""
import pathlib
import time
from bindings import require,unit,put_json,MAX_ACTIVE_NS
import runtime_measure as measure

def allocated_budget(gross_ns,shared_ns):
    require(type(gross_ns) is int and gross_ns>=0 and type(shared_ns) is int and shared_ns>=0,
            "known nonnegative original gross and shared durations")
    charge=(shared_ns+55)//56
    return {"unit_gross_ns":gross_ns,"shared_science_ns":shared_ns,"denominator":56,
            "integer_budget_lhs":56*gross_ns+shared_ns,"integer_budget_rhs":56*MAX_ACTIVE_NS,
            "within":56*gross_ns+shared_ns<=56*MAX_ACTIVE_NS,
            "remaining_ns_after_known_shared":max(0,MAX_ACTIVE_NS-gross_ns-charge)}

class EnvelopeBook:
    def __init__(self,root):
        self.root=pathlib.Path(root)
        self.last=measure.snapshot(self.root,exclusive=True)
        self.events=[]
        self.shared=[]
        self.used={}
        self.active=None
        self.unresolved_owner_tail=False
        self.prior_shared=None

    def bind_prior(self,original):
        require(self.prior_shared is None and self.active is None and not self.events
                and type(original["active_ns"]) is int and original["active_ns"]>=0,
                "one original complete shared-cost admission before any unit")
        self.prior_shared=original

    def total_shared_ns(self):
        require(self.prior_shared is not None,"unknown prior shared cost cannot become zero")
        return self.prior_shared["active_ns"]+sum(row["actual_wall_ns"] for row in self.shared)

    def budget_rows(self,additional_shared_ns=0):
        require(type(additional_shared_ns) is int and additional_shared_ns>=0,"known shared prefix")
        total=self.total_shared_ns()+additional_shared_ns
        return {key:allocated_budget(value,total) for key,value in self.used.items()}

    def capture_shared(self,role):
        require(self.active is None and not self.unresolved_owner_tail,
                "no original scientific owner tail can be normalized as shared")
        after=measure.snapshot(self.root,exclusive=True)
        self.shared.append(self._shared(self.last,after,role))
        self.last=after
        return after

    def begin(self,arm,seed,unit_root,label):
        require(self.active is None and not self.unresolved_owner_tail,
                "one active unit and no unresolved original child tail")
        key=unit(arm,seed)
        used=self.used.get(key,0)
        require(type(used) is int and used<MAX_ACTIVE_NS,"original whole-unit gross budget")
        before=measure.snapshot(unit_root,exclusive=True)
        self.shared.append(self._shared(self.last,before,"coordinator_between_units"))
        self.last=before
        shared_ns=self.total_shared_ns()
        charged=(shared_ns+55)//56
        require(all(56*value+shared_ns<=56*MAX_ACTIVE_NS for value in self.used.values()),
                "no new work after any known whole-unit allocated budget violation")
        require(56*used+shared_ns<56*MAX_ACTIVE_NS,"known allocated scientific budget before admission")
        require(used+charged<MAX_ACTIVE_NS,"positive conservative integer remaining budget")
        directory=pathlib.Path(unit_root)/f"envelope.{len(self.events):03d}.{label}"
        directory.mkdir()
        e={"unit":key,"label":label,"root":directory,"before":before,
           "unit_gross_used_ns":used,"original_shared_science_ns":shared_ns,
           "shared_allocated_ceiling_ns":charged,"original_used_ns":used+charged,
           "deadline_ns":before["clock"]["monotonic_ns"]+MAX_ACTIVE_NS-used-charged}
        e["begin"]=put_json(directory/"BEGIN.json",{
            "schema":"hepta.learn.har.a4-unit-envelope-begin.v3","unit":key,"label":label,
            "original_before":before,"previous_gross_active_ns":used,
            "known_shared_science_ns":shared_ns,"shared_allocation_denominator":56,
            "conservative_shared_charge_ns":charged,
            "original_remaining_deadline_ns":e["deadline_ns"],"automatic_retry":0,
            "original_controller":before["owner_binding"]},65536)
        self.active=e
        return e

    def _shared(self,before,after,role):
        difference=measure.difference(before,after)
        return {"role":role,"before":before,"after":after,
                "actual_wall_ns":after["clock"]["monotonic_ns"]-before["clock"]["monotonic_ns"],
                "measured":difference,"allocation_denominator":56,"model_or_native_calls":0,
                "not_inferred_zero_cost":True}

    def close(self,session,label,retention):
        e=self.active
        require(e is not None and e["unit"]==session.identity and session.inflight is None,
                "same original unit and no unsettled admitted phase")
        retention()  # Only already-computed records; no optimizer/model is called here.
        after=measure.snapshot(session.root,exclusive=False)
        complete=after["quiescent"] and all(
            r["counts"][k]["exact"] is not None for r in session.records if r["unit"]==e["unit"]
            for k in ("reader_calls","native_calls"))
        end=put_json(e["root"]/"END.json",{
            "schema":"hepta.learn.har.a4-unit-envelope-end.v3","unit":e["unit"],"label":label,
            "begin":e["begin"],"original_before":e["before"],"after_science_and_retention":after,
            "original_deadline_ns":e["deadline_ns"],"same_idle_set":after["pids"]==e["before"]["pids"],
            "status":"KNOWN_RETURN" if complete else "UNKNOWN",
            "scope":"all science and phase COST writes before this end record"},65536)
        # The actual second sample includes END write/fsync. The final study
        # ledger retains this original returned observation; no cold restart is allowed.
        final=measure.snapshot(session.root,exclusive=False)
        elapsed=final["clock"]["monotonic_ns"]-e["before"]["clock"]["monotonic_ns"]
        measured=measure.difference(e["before"],final)
        used=e["unit_gross_used_ns"]+elapsed
        record={"schema":"hepta.learn.har.a4-unit-envelope-receipt.v3","unit":e["unit"],"label":label,
                "original_begin":e["begin"],"original_end":end,"original_before":e["before"],
                "actual_after_end_write":final,"gross_active_ns":elapsed,
                "whole_unit_gross_active_ns":used,"original_deadline_ns":e["deadline_ns"],
                "counts_reexecuted":0,**measured,
                "status":"KNOWN_RETURN" if complete and final["quiescent"] else "UNKNOWN",
                "budget_status":"WITHIN" if 56*used+self.total_shared_ns()<=56*MAX_ACTIVE_NS
                    and final["retained_unit_output_bytes"]<=measure.LIMIT_OUTPUT else "VIOLATION"}
        self.events.append(record)
        self.used[e["unit"]]=used
        self.last=final
        self.unresolved_owner_tail=not after["quiescent"] or not final["quiescent"]
        self.active=None
        session.stopped=True
        require(record["status"]=="KNOWN_RETURN" and record["budget_status"]=="WITHIN",
                "unknown or over-budget original unit cannot be replaced")
        require(time.monotonic_ns()<e["deadline_ns"],"original deadline at unit return")
        return record

    def fail_active(self,error):
        e=self.active
        require(e is not None,"original active envelope")
        after=measure.snapshot(e["root"].parent,exclusive=False)
        value={"schema":"hepta.learn.har.a4-unit-envelope-failure.v3","unit":e["unit"],
               "begin":e["begin"],"actual_after":after,"error":error,"status":"UNKNOWN",
               "original_deadline_ns":e["deadline_ns"],
               "gross_active_ns_known_lower_bound":after["clock"]["monotonic_ns"]-e["before"]["clock"]["monotonic_ns"],
               "no_normalized_zero_cost":True,"automatic_retry":0}
        put_json(e["root"]/"FAILURE.json",value,65536)
        self.events.append(value)
        # This observed prefix belongs to the failed unit, never to shared work.
        self.used[e["unit"]]=e["unit_gross_used_ns"]+value["gross_active_ns_known_lower_bound"]
        self.last=after
        self.unresolved_owner_tail=not after["quiescent"]
        self.active=None
        return value

    def finish_shared(self,role):
        require(self.active is None and not self.unresolved_owner_tail,
                "no unfinished scientific envelope or unresolved child tail may become shared work")
        self.capture_shared(role)
        total=self.total_shared_ns()
        budget=self.budget_rows()
        return {"unit_envelopes":self.events,"shared_measurement_intervals":self.shared,
                "prior_shared_costs":self.prior_shared,"total_shared_science_ns":total,
                "all_unit_budgets":budget,
                "shared_denominator":56,"whole_unit_limit_ns":MAX_ACTIVE_NS,
                "single_controller":True,"cold_study_restart_supported":False,
                "physical_write_bytes_unknown":True,
                "last_summary_write_is_separate_bounded_measurement_overhead":True}

