"""Read the complete saved E96 output and its work ledger; do not rerun numerical science."""
import hashlib
import math
from pathlib import Path
import struct
from e96_qual_owner_io import need
from e96_science_gate import encoded,scientific_files

SEEDS = (7103,8207,9301)
COUNTS = dict(fraction_checks=1135929,dyadic_inputs=1489920,dyadic_operations=67875840,
    count_products=15360,anchor_roundings_attempted=15360,anchor_roundings_returned=15360)
ZERO = dict(numerator_hex="0x0",denominator_hex="0x1")


def integer(value,wanted,name):
    need(type(value) is int and value == wanted,"saved_integer:"+name)


class Records:
    def __init__(self,checkpoint):
        self.checkpoint,self.checked,self.maximum = checkpoint,0,0
    def one(self,value,dyadic=False):
        need(self.checked < 20000,"saved_record_parse_cap")
        self.checked += 1
        if self.checked & 255 == 0:
            self.checkpoint()
        fields = {"numerator_hex","denominator_power" if dyadic else "denominator_hex"}
        need(type(value) is dict and set(value) == fields,"saved_exact_record_fields")
        item = value["numerator_hex"]
        need(type(item) is str and len(item) <= 4099,"saved_numerator_string_cap")
        numerator = int(item,16)
        need(hex(numerator) == item,"saved_canonical_numerator")
        if dyadic:
            power = value["denominator_power"]
            need(type(power) is int and 0 <= power < 16384,"saved_dyadic_power")
            denominator = 1 << power
            need(numerator >= 0,"saved_nonnegative_cross_sum")
        else:
            item = value["denominator_hex"]
            need(type(item) is str and len(item) <= 4099,"saved_denominator_string_cap")
            denominator = int(item,16)
            need(hex(denominator) == item and denominator > 0,"saved_canonical_denominator")
        bits = max(abs(numerator).bit_length(),denominator.bit_length())
        self.maximum = max(self.maximum,bits)
        need(bits <= 16384 and math.gcd(numerator,denominator) == 1,"saved_reduced_record_bits")
        return numerator,denominator
    def vector(self,values,size,dyadic=False):
        need(type(values) is list and len(values) == size,"saved_complete_vector")
        return [self.one(v,dyadic) for v in values]
    def matrix(self,values,rows,columns,dyadic=False):
        need(type(values) is list and len(values) == rows,"saved_complete_matrix")
        return [self.vector(v,columns,dyadic) for v in values]
    def report(self):
        return dict(parsed_records=self.checked,record_cap=20000,maximum_integer_bits=self.maximum,
            bit_cap=16384,new_Fraction_operations=0,
            scope="Exact format/size/GCD and signed-slice checks; no projection/contraction recomputation.")


def inputs(result,plan):
    wanted = dict(data=plan["training_data"],**plan["pin_sources"])
    for seed in SEEDS:
        key,spec = str(seed),plan["per_seed"][str(seed)]
        wanted.update({key+"/model/"+name:pin for name,pin in plan["models"][key].items()})
        wanted[key+"/weak"] = spec["weak"]
        for kind in ("cost","reference"):
            wanted.update({key+"/"+kind+"/"+name:pin for name,pin in spec[kind].items()})
    pins = {name:{k:v[k] for k in ("bytes","sha256")} for name,v in wanted.items()}
    need(len(pins) == 33 and result["before"] == result["after"] == pins,"all_33_actual_input_readbacks")
    integer(result["calls"],66,"input_calls")
    integer(result["bytes"],52592354,"input_bytes")
    seen = set()
    for row in result["events"]:
        key = row["role"],row["final"]
        need(type(row["final"]) is bool and key not in seen and row["role"] in pins,
             "one_actual_input_phase")
        seen.add(key)
        need(row["complete"] is row["close_attempted"] is row["close_returned"] is True
             and row["close_failure"] is None
             and {k:row[k] for k in ("bytes","sha256")} == pins[row["role"]],"complete_original_input_event")
    need(seen == {(k,phase) for k in pins for phase in (False,True)},"both_phases_all_33_inputs")
    expected = {}
    for seed in SEEDS:
        for name,count,cap in (("cost/SOURCE_ROWS.jsonl.gz",512,16 << 20),
                ("cost/PROBABILITY_ANCHORS.jsonl.gz",5120,8 << 20),
                ("reference/REFERENCE_TRACE.jsonl.gz",512,32 << 20)):
            expected[str(seed)+"/"+name] = count,cap
    streams = result["saved_streams"]
    need(len(streams) == 9 and {s["role"] for s in streams} == set(expected),"all_nine_saved_streams")
    total = 0
    for row in streams:
        count,cap = expected[row["role"]]
        integer(row["rows"],count,"saved_stream_rows")
        integer(row["expected"],count,"saved_stream_expected")
        integer(row["raw_cap"],cap,"saved_stream_cap")
        integer(row["eof_probe_returned_bytes"],0,"saved_stream_EOF_bytes")
        need(row["eof_probe_attempted"] is row["eof_verified"] is row["closed"] is True
             and row["failure"] is None and type(row["data_returned_decompressed_bytes"]) is int
             and 0 < row["data_returned_decompressed_bytes"] <= cap
             and row["returned_decompressed_bytes"] == row["data_returned_decompressed_bytes"],
             "complete_bounded_gzip_stream")
        total += row["returned_decompressed_bytes"]
    need(total <= 168 << 20 and result["saved_stream_totals"] == dict(streams=9,
        data_returned_decompressed_bytes=total,eof_probe_returned_bytes=0,
        returned_decompressed_bytes=total),"all_actual_decompressed_bytes")
    npz = result["npz_events"]
    roles = {"data"}|{str(s)+"/model/"+r for s in SEEDS for r in ("actor","generator","checkpoint")}
    roles |= {str(s)+"/reference/REFERENCE_VALUES.npz" for s in SEEDS}
    need(len(npz) == 13 and {x["role"] for x in npz} == roles
         and all(x["complete"] is True and type(x["declared_member_bytes"]) is int
                 and 0 < x["payload_bytes"] <= x["declared_member_bytes"] <= 16 << 20 for x in npz)
         and sum(x["declared_member_bytes"] for x in npz) == result["npz_declared_bytes"] <= 64 << 20,
         "all_13_actual_NPZ_admissions")
    return dict(input_events=66,input_bytes=52592354,gzip_streams=9,
        gzip_data_returned_bytes=total,gzip_EOF_returned_bytes=0,npz_admissions=13,
        npz_declared_member_bytes=result["npz_declared_bytes"])


def check(book,root,result,child,plan,files,observation):
    observation.update(complete=False,seeds_verified=0)
    need(result["schema"] == "hepta.e96.reference-projection-experiment.v1"
         and result["passed"] is True and result["failure"] is None
         and result["finalization_failure"] is None and result["failed_reference_summary"] is None
         and "return_deadline_failure" not in result and child["passed"] is True
         and child["science_called"] is True and child["failure"] is None
         and child["source_before"] == child["source_after"] and child["startup_path_restored"] is True,
         "complete_saved_E96_execution")
    need(set(files) == scientific_files()|{"CHILD_RESULT.json"},"complete_child_manifest_members")
    observation["inputs"] = inputs(result["inputs"],plan)
    for name,wanted in COUNTS.items():
        integer(result["arithmetic"]["counts"][name],wanted,name)
        integer(result["exact_complete_arithmetic_counts"][name],wanted,"declared_"+name)
    for key in ("maximum_fraction_bits","maximum_dyadic_bits"):
        need(type(result["arithmetic"][key]) is int and 0 <= result["arithmetic"][key] <= 16384,
             "completed_arithmetic_bit_cap")
    work = result["actual_work"]
    for name,value in dict(graphs_reserved=1536,graphs_observed=1536,
            reserved_forward_MAC_upper=992919552,old_upstream_reverse_API_calls=4608).items():
        integer(work[name],value,name)
    counts = dict(graphs_returned=1536,rows_qualified=1536,dense_calls_attempted=23040,
        dense_calls_returned=23040,dense_calls_validated=23040,forward_MAC_attempted=992919552,
        forward_MAC_returned=992919552,reverse_API_attempted=4608,reverse_API_returned=4608,
        reverse_API_validated=4608)
    for name,value in counts.items():
        integer(work["counts"][name],value,name)
    for name in ("reverse_wall_ns","reverse_cpu_ns"):
        need(type(work["counts"][name]) is int and work["counts"][name] >= 0,"actual_reverse_timing")
    need(work["backward_MAC"] is None and result["arrays_before"] == result["arrays_after"]
         and type(result["RNG_before_sha256"]) is str
         and result["RNG_before_sha256"] == result["RNG_after_sha256"],"restored_arrays_RNG_unknown_backward_MAC")
    for name in ("new_LP_calls","formed_candidates","driver_extra_Fraction_operations"):
        integer(result[name],0,name)
    for name in ("endpoint_gates_evaluated","qplus_gradient_claimed","positive_global_NDU_gain_proved",
                 "positive_reference_gain_proved","unexposed_holdout_evaluated","production_adopted"):
        need(result[name] is False,"unchanged_science_claim_scope:"+name)
    order,order_pin = book.json(root/"INPUT_ORDER.json",files["INPUT_ORDER.json"])
    ids = order["ids"]
    need(type(ids) is list and len(ids) == len(set(ids)) == 512 and order["indices"] == list(range(512))
         and all(type(v) is int and -(1 << 63) <= v < 1 << 63 for v in ids)
         and order["training_pin"] == plan["training_data"] and order["unexposed_holdout"] is False,
         "same_512_saved_input_order")
    need(hashlib.sha256(struct.pack("<512q",*ids)).hexdigest() == result["arrays_before"]["ids"]["sha256"],
         "saved_ID_words_same_loaded_input")
    traces = {str(s)+"/E96_REFERENCE_TRACE.jsonl.gz" for s in SEEDS}
    writer = child["writer_after_result"]
    need(writer["errors"] == [] and set(writer["streams_closed"]) == traces
         and writer["records_written"] == {n:512 for n in traces}
         and set(writer["raw_reserved_bytes"]) == traces
         and all(type(v) is int and 0 < v <= 32 << 20 for v in writer["raw_reserved_bytes"].values())
         and writer["compressed_written_bytes"] == sum(files[n]["bytes"] for n in scientific_files())
         <= 184 << 20,"complete_saved_writer_and_trace_counts")
    records = Records(book.checkpoint)
    observation["records"] = records.report()
    try:
        need(set(result["reference_summaries"]) == set(result["projection_summaries"])
             == set(result["model_cleanup"]) == {str(s) for s in SEEDS},"all_three_completed_seeds")
        for seed in SEEDS:
            key = str(seed)
            summary,cleanup = result["reference_summaries"][key],result["model_cleanup"][key]
            need(summary["complete"] is summary["flag_restoration"] is summary["model_restoration"]
                 is summary["observer_restored"] is True and summary["cleanup_failures"] == []
                 and cleanup["model_words_unchanged"] is cleanup["flags_clean"] is cleanup["observer_restored"] is True,
                 "same_model_and_observer_restored")
            for name in ("returned_rows","completed_rows","old_64_replayed_rows"):
                integer(summary[name],512,name)
            projection,_ = book.json(root/key/"E96_PROJECTION.json",files[key+"/E96_PROJECTION.json"],8 << 20)
            cost,_ = book.json(root/key/"E96_COST_EXTENSION.json",files[key+"/E96_COST_EXTENSION.json"],8 << 20)
            need(projection["schema"] == "hepta.e96.new-block-reference-projection.v1"
                 and cost["schema"] == "hepta.e96.anchored-cost-extension.v1"
                 and projection["complete"] is cost["completed"] is True
                 and projection["old_64_exact"] is projection["old_MAC_slice_exact"] is cost["old_slice_exact"] is True,
                 "complete_projection_and_anchored_cost")
            integer(projection["seed"],seed,"projection_seed")
            integer(cost["seed"],seed,"cost_seed")
            integer(projection["rows"],512,"projection_rows")
            integer(cost["rows"],512,"cost_rows")
            integer(cost["prefixes"],5120,"cost_prefixes")
            need(projection["baseline"] == "original_STEP600" and projection["coordinate_order"]
                 == ["theta.image_refiner__2__bias[64]","theta.image_refiner__0__bias[32]"],
                 "saved_fixed_parameter_blocks")
            old,new = records.matrix(projection["old_rows"],4,64),records.matrix(projection["new_rows"],4,32)
            old_c,new_c = records.vector(cost["old_cost_gradient"],64),records.vector(cost["new_cost_gradient"],32)
            need(old[3] == [(-n,d) for n,d in old_c] and new[3] == [(-n,d) for n,d in new_c],
                 "saved_minus_MAC_row_sign")
            records.vector(projection["old_dual"],3)
            records.vector(projection["new_dual_projection"],32)
            records.vector(projection["projection_identity_residuals"],32)
            records.one(projection["old_value"])
            records.one(projection["new_projection_L1"])
            records.vector(cost["coefficients"],64)
            records.matrix(cost["output_weight"],64,32)
            records.matrix(cost["cross_dyadic"],64,32,True)
            need(projection["projection_identity_residuals"] == [ZERO]*32,"producer_saved_zero_residuals")
            need(encoded(result["projection_summaries"][key]) == encoded({n:projection[n]
                 for n in result["projection_summaries"][key]}),"same_saved_projection_summary")
            for name in ("all_old_optimal_duals_tested","positive_reference_gain_proved","endpoint_gates_evaluated",
                         "real_holdout_qualified","production_adopted"):
                need(projection[name] is False,"projection_scope:"+name)
            need(cost["physical_qplus_derivative_claimed"] is False,"anchored_cost_scope")
            for value in (projection["new_LPs"],projection["formed_candidates"],cost["new_models_here"],cost["new_AD_here"]):
                integer(value,0,"no_extra_scientific_work")
            binding = cost["actual_fixed_weight_binding"]
            full = summary["final_model_identity"]
            need(len(full) == 21 and binding == summary["fixed_weight_binding"]
                 and binding["full_model_identity"] == full
                 and binding["STEP600"] == {k:plan["models"][key]["checkpoint"][k] for k in ("bytes","sha256")}
                 and binding["parameter"] == "theta.image_refiner__2__weight"
                 and binding["identity"]["shape"] == [64,32]
                 and binding["identity"]["dtype"] == "<f8"
                 and binding["identity"]["sha256"] == full["parameter::theta.image_refiner__2__weight"]["sha256"],
                 "same_actual_fixed_W_and_all_21_roles")
            observation["seeds_verified"] += 1
        book.checkpoint()
        observation["complete"] = True
    finally:
        observation["records"] = records.report()
    return dict(passed=True,**observation,scope="Saved producer, input-read and cleanup records plus complete file hashes. "
        "Output NPZ/gzip is not decoded again; no independent AD or cross-matrix accumulation is claimed.")
