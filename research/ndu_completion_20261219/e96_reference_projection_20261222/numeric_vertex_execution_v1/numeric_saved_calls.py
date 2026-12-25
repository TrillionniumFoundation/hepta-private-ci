"""Thin saved bounds adapter; reuse the original fsync/readback and first-error handling."""
import os
from vertex_saved_calls import Calls
from vertex_lp_work import need
from vertex_lp_output import PRODUCTS
from numeric_vertex_work import FLOAT_UPPER_CAP, PIVOT_CAP, ROUND_CAP


class NumericCalls(Calls):
    def __init__(self,book,output,checkpoint,state,cap):
        super().__init__(book,output,checkpoint,state,cap)
        state["numeric_fees"],state["directed_integer_fees"] = {},{}

    def invoke(self,label,role,callback):
        def called(observation):
            try:
                if role=="proposal":
                    self.reserve(dict(phase="numeric_full_API_allowance",
                        float_element_upper=FLOAT_UPPER_CAP,pivot_cap=PIVOT_CAP,
                        round_cap=ROUND_CAP,
                        scope="Numeric allowances separate from original exact scalar cap."))
                return callback(observation)
            finally:
                if "float_work" in observation:
                    value = observation["float_work"]
                    self.state["numeric_fees"][label] = dict(
                        exact_conversion=observation["exact_conversion_work"],
                        floating={k:v for k,v in value.items() if k!="reservations"},
                        internal_reservations=len(value["reservations"]),
                        completed_internal_reservations=sum(r["returned"] for r in value["reservations"]),
                        full_events_saved_in_API_artifact=True)
                if "arithmetic" in observation and "term_products" in observation["arithmetic"]:
                    value=observation["arithmetic"]
                    self.state["directed_integer_fees"][label] = {k:value[k] for k in
                        ("term_products","integer_shifts_attempted","floor_divisions_attempted",
                         "maximum_checked_integer_bits","precision_bits")}
        return super().invoke(label,role,called)

    def save_check(self,label,value):
        groups = (("chosen_hard_bounds",1536),("chosen_root_bounds",512),
                  ("original_dual_residual_bounds",96))
        start,counts = self.product_records,{}
        for name,count in groups:
            values=value[name]
            if values is None:
                need(value["positive_direction_verified"] is False
                     and name!="original_dual_residual_bounds","explicit_absent_witness_bounds")
                continue
            need(type(values) is list and len(values)==count,"complete_saved_interval_groups")
            counts[name]=count
            for index,item in enumerate(values):
                self.checkpoint()
                self.output.append(PRODUCTS,dict(api=label,group=name,index=index,value=item))
                self.product_records += 1
        sink,unused=self.output.streams[PRODUCTS]
        os.fsync(sink.file.fileno())
        header={k:v for k,v in value.items() if k not in dict(groups)}
        header["saved_products"]=dict(file=PRODUCTS,start_record=start,end_record=self.product_records,
            groups=counts,final_complete_gzip_SHA_in_final_MANIFEST=True,
            partial_stream_is_not_a_complete_delivery=True,
            values_are_exact_rational_containment_bounds=True)
        return self.save(label+".json",header)

    def report(self):
        result=super().report()
        floating=list(self.state["numeric_fees"].values())
        exact=[v["exact_conversion"] for v in floating]
        directed=list(self.state["directed_integer_fees"].values())
        result["numeric_conversion_exact_work"]={k:sum(v.get(k,0) for v in exact) for k in
            ("registered_scalar_attempted","registered_scalar_returned","checked_values","parsed_records")}
        result["numeric_conversion_maximum_checked_bits"]=max(
            (v.get("maximum_fraction_bits",0) for v in exact),default=0)
        result["numerical_work"]={k:sum(v["floating"].get(k,0) for v in floating) for k in
            ("reserved_float_element_upper","completed_pivots","dictionary_initializations",
             "full_scans","coefficient_conversions","underflowed_coefficients",
             "small_negative_rhs_clips","dual_conversions_attempted","dual_conversions_returned")}
        result["directed_integer_work"]={k:sum(v.get(k,0) for v in directed) for k in
            ("term_products","integer_shifts_attempted","floor_divisions_attempted")}
        result["maximum_checked_directed_integer_bits"]=max(
            (v.get("maximum_checked_integer_bits",0) for v in directed),default=0)
        result["scope"]="Independent Bounds arithmetic plus separately listed numeric source conversion. "
        result["scope"]+="Each directed full scan has 196704 interval coordinate products including g, "
        result["scope"]+="five registered scalars each; all are inside its original API allowance."
        result["fee_scope"]="Original actual_recorded_work contains directed-check Arithmetic; "
        result["fee_scope"]+="numeric_conversion_exact_work is separately added, not double counted. "
        result["fee_scope"]+="Float element upper reservations are not actual hardware FLOPs."
        return result
