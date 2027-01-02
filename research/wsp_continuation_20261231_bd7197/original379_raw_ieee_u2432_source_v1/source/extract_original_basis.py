"""Definition-only extraction from the exact saved original Stage A archive.
All original nine members/30 archive members retain their old pins. This is new
saved-data decoding and exact binding work, not a new TRAIN sample or zero work.
The admitted fresh owner must set original bounded_io.WORK_DEADLINE and bind all
module bytes before calling. No score/solver/field-construction function is used.
"""
import struct
from fractions import Fraction
from original import input_adapter as A
from original import bounded_io as B

def hex_q(value):
    B.require(type(value) is Fraction, "EXACT_ORIGINAL_FRACTION")
    B.require(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 32768,
              "ORIGINAL_RATIONAL_SIZE")
    B.count("new_fraction_hex_serializations")
    return {"numerator_hex": format(value.numerator, "x"),
            "denominator_hex": format(value.denominator, "x")}

def extract_original_hcsn_basis(stage_archive_raw, checkpoint):
    B.require(callable(checkpoint), "OWNER_CHECKPOINT")
    B.check_time(); checkpoint()
    saved = A.archive_inputs(stage_archive_raw)
    basis = A.representation_inputs(saved, "hcsn")
    q_raw = B.npy_payload(saved["data"]["POSTERIOR_JOINT.npy"], (384, 24), "<f8")
    fit, old = saved["fit"]["probes"]["hcsn"], saved["old"]["probes"]["hcsn"]
    rms_raw = struct.pack("<48d", *map(float, fit["rms"]))
    B.count("new_RMS_F64_pack_elements", 48)
    raw_rows, metadata = [], []
    for ordinal, item in enumerate(basis["protected_rows"]):
        B.check_time(); checkpoint()
        index = item["original_index"]
        old_raw = struct.pack("<24d", *map(float, saved["train"][index]["features"]["hcsn"]))
        posterior_raw = q_raw[192 * index:192 * (index + 1)]
        margin_raw = struct.pack("<d", float(old["required_margins"][ordinal]))
        B.require(len(old_raw) == len(posterior_raw) == 192 and len(margin_raw) == 8,
                  "ORIGINAL_RAW_F64_RECORD_EXTENT")
        B.count("new_old_feature_F64_pack_elements", 24)
        B.count("new_margin_F64_pack_elements")
        B.count("new_stored_q_words_byte_copied", 24)
        raw_rows.append(old_raw + posterior_raw + margin_raw)
        metadata.append({"row_id":item["row_id"],"original_index":index,"role":item["role"],
                         "sign":item["sign"],"required":hex_q(item["required"]),
                         "features":[hex_q(x) for x in item["features"]]})
        B.count("new_raw_protected_record_transports")
    protected_f64_raw = b"".join(raw_rows)
    B.require(len(protected_f64_raw) == 138768 and len(rms_raw) == 384,
              "ALL354_RAW_PROTECTIONS_AND48_RMS")
    return {
        "current_raw":basis["current_raw"],"parent_raw":basis["parent_raw"],
        "rms_wire":[hex_q(x) for x in basis["rms"]],"rms_raw":rms_raw,
        "protected_meta":metadata,"protected_f64_raw":protected_f64_raw,
        "original_adapter_counts":dict(B.COUNTS),
        "raw_transport_descriptors":{"rms":B.digest(rms_raw),
            "protected_f64":B.digest(protected_f64_raw),
            "current":B.digest(basis["current_raw"]),"parent":B.digest(basis["parent_raw"])},
        "schema":"hepta.original379.raw-hcsn-source-extraction.v1","representation":"hcsn",
        "whole_train_JSON_carrier_parsed":True,"original_train_rows":384,
        "original_protected_rows":354,"new_score_calls":0,"solver_calls":0,
        "candidate_materializations":0,"actual_backend_qualified":False,
        "production_adoption_authorized":False,
    }
