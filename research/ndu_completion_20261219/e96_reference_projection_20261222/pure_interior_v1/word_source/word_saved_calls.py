"""Original saved-word Calls plus three pure-interior independent reference checks."""
import json
from vertex_saved_calls import Calls
from vertex_lp_work import need


class WordCalls(Calls):
    def __init__(self,book,output,checkpoint,state):
        super().__init__(book,output,checkpoint,state,57)
        state["word_API_observations"] = {}

    def save(self,name,value):
        raw = (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(raw)<=1 << 20,"word_API_saved_JSON_cap")
        return super().save(name,value)

    def invoke(self,label,role,callback):
        need(role in ("matrix_prepare","interior_reference_check","word_form","word_check","word_boundary"),"fixed_word_API_role")
        def called(observation):
            self.reserve(dict(phase="word_role_bound",role=role,
                registered_scalar_upper=0 if role=="matrix_prepare" else 1000000,
                canonical_input_records_upper=196704 if role in ("matrix_prepare","interior_reference_check") else 96,
                exact_word_operations_separately_observed=True,
                normal_path_bound_not_an_extra_charge=True))
            try:
                answer = callback(observation)
                if role!="matrix_prepare":
                    need(observation["arithmetic"]["registered_scalar_attempted"]<1000000,
                         "proved_normal_word_API_scalar_bound")
                need(type(answer) is dict and answer.get("observation") is observation,
                     "full_observation_saved_with_each_returned_word_API")
                return answer
            finally:
                self.state["word_API_observations"][label] = observation
        try:
            return super().invoke(label,role,called)
        finally:
            self.state["call_accounting"] = self.report()

    def report(self):
        result = super().report()
        calls = self.state["api_calls"]
        roles = ("matrix_prepare","interior_reference_check","word_form","word_check","word_boundary")
        result["attempted_by_role"] = {r:sum(c["attempted"] and c["role"]==r for c in calls) for r in roles}
        result["returned_by_role"] = {r:sum(c["returned"] and c["role"]==r for c in calls) for r in roles}
        values = list(self.state["word_API_observations"].values())
        result["word_calls"] = {k:sum(v.get("word_calls",{}).get(k,0) for v in values) for k in
            ("round_attempted","round_returned","nearest_attempted","nearest_returned",
             "inward_attempted","inward_returned")}
        result["lcm_calls"] = {k:sum(v.get(k,0) for v in values)
                               for k in ("lcm_attempted","lcm_returned")}
        result["directed_integer_work"] = {k:sum(v.get("arithmetic",{}).get(k,0) for v in values)
            for k in ("term_products","integer_shifts_attempted","floor_divisions_attempted")}
        result["maximum_checked_directed_integer_bits"] = max(
            (v.get("arithmetic",{}).get("maximum_checked_integer_bits",0) for v in values),default=0)
        result["scope"] = ("Each normal full-matrix form/check scans 2048 rows: 983040 registered scalar operations, "
            "plus the exact uniform objective and word operations. Matrix preparations parse all "
            "196704 coefficients each; parsing is separate from registered scalar operations. "
            "Each pure-interior check adds one 2049-row objective/constraint scan and a zero-dual bound. "
            "Every complete or failed observation is retained, not a CPU/GCD/serialization count.")
        return result
