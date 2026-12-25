"""Saved full ray/word observations, including failed work and one bounded proof stream."""
import json
import os
from vertex_saved_calls import Calls
from vertex_lp_work import need


class RayCalls(Calls):
    def __init__(self,book,output,checkpoint,state):
        super().__init__(book,output,checkpoint,state,63)
        state["word_API_observations"] = {}
        self.saved_JSON_reserved_bytes = 0

    def save(self,name,value):
        raw = (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(raw)<=8 << 20,"word_API_saved_JSON_cap")
        need(self.saved_JSON_reserved_bytes+len(raw)<=96 << 20,"all_API_JSON_reservations_96MiB")
        self.saved_JSON_reserved_bytes += len(raw)
        return super().save(name,value)

    def invoke(self,label,role,callback):
        need(role in ("matrix_prepare","interior_reference_check","ray_construct","ray_check","word_form","word_check"),"fixed_word_API_role")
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

    def proof(self, label, value):
        from vertex_lp_output import PRODUCTS
        need(self.active is not None and self.active["label"] == label, "proof_belongs_to_active_ray")
        self.output.append(PRODUCTS, dict(api=label, **value))
        self.product_records += 1

    def seal_proof(self, start):
        from vertex_lp_output import PRODUCTS
        need(self.product_records-start == 2561, "complete_ray_proof_2049_plus_512")
        sink, unused = self.output.streams[PRODUCTS]
        os.fsync(sink.file.fileno())
        return dict(file=PRODUCTS,start_record=start,end_record=self.product_records,
            groups=dict(z0_reference=2049,nominal_pixel=512),
            final_complete_gzip_SHA_in_final_MANIFEST=True,
            partial_stream_is_not_a_complete_delivery=True)

    def report(self):
        result = super().report()
        result["API_JSON_reserved_bytes"] = self.saved_JSON_reserved_bytes
        result["API_JSON_reserved_byte_cap"] = 96 << 20
        calls = self.state["api_calls"]
        roles = ("matrix_prepare","interior_reference_check","ray_construct","ray_check","word_form","word_check")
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
        result["scope"] = ("Original lineage, matrix preparations and pure-interior checks are separate "
            "from the new shared ray Account. All six role observations, including failures, are "
            "retained. Ray proof streams contain full 2049 reference bounds and 512 exact l/q "
            "pairs for both construction and independent reconstruction. No model/AD/LP.")
        return result
