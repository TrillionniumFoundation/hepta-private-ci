"""Data-only adapter: inherited current Epoch, exact old receipts and four-array writer."""
import hashlib
import io as memoryio
import json
import math
import stat
import struct
import sys
import zipfile
from rescore_runtime import need
from recovered_runtime import actual_H
from rescore_arrays import decode

LAYOUTS = {"x.npy": ("<f8", (512, 128)), "target.npy": ("<f8", (512, 64)),
           "labels.npy": ("<i8", (512,)), "ids.npy": ("<i8", (512,))}
INDEX_FREEZE = "dd76c524941a3ab3e9ae987211f0e347a99bde0755268dae4923430a5e250ff8"


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def admit_history(raw, plan):
    need(set(raw) == set(plan["inputs"]) and len(raw) == 8, "eight_fixed_data_inputs")
    history = plan["historical_H"]
    for name in ("acquisition_H", "exposure_H", "cohort_H"):
        actual_H(history[name])
    index = json.loads(raw["known_index"])
    old = json.loads(raw["known_result"])
    manifest = json.loads(raw["known_manifest"])
    need(old["complete"] is True and old["first_error"] is None and old["errors"] == []
         and old["source_before_equal"] is old["source_after_equal"] is True
         and old["source_freeze_identity"]["sha256"] == INDEX_FREEZE
         and old["output_files"]["KNOWN_EXPOSURE_INDEX.json"] == pin(raw["known_index"])
         and manifest["schema"] == "ndu.known-exposure-index.output-manifest.v1"
         and manifest["files"]["KNOWN_EXPOSURE_INDEX.json"] == pin(raw["known_index"])
         and manifest["files"]["RESULT.json"] == pin(raw["known_result"]),
         "accepted_complete_exposure_index")
    prior = json.loads(raw["old_cohort_result"])
    prior_manifest = json.loads(raw["old_cohort_manifest"])
    receipt = json.loads(raw["old_cohort_receipt"])
    files = {"COHORT.npz": pin(raw["old_cohort"]),
             "COHORT_RECEIPT.json": pin(raw["old_cohort_receipt"])}
    need(prior["schema"] == "ndu.usps-train.cohort-preparation-result.v1"
         and prior["complete"] is True and prior["first_error"] is None and prior["errors"] == []
         and prior["source_before_equal"] is prior["source_after_equal"] is True
         and prior["runtime_before"] == prior["runtime_after"]
         and prior["raw_archive"] == pin(raw["raw"])
         and prior["exposure_index"] == pin(raw["known_index"])
         and prior["outputs"] == files
         and prior["model_calls"] == prior["AD_calls"] == prior["new_noise_draws"] == 0
         and prior["first512_only"] is True and prior["real_holdout_qualified"] is False
         and prior_manifest == dict(schema="ndu.usps-train.cohort-output-manifest.v1",
                                    files=files | {"RESULT.json": pin(raw["old_cohort_result"])}),
         "accepted_original_first512_cohort_and_manifest")
    need(prior["conversion_work"]["complete"] is True
         and prior["conversion_work"]["rows_parsed"] == 7291
         and prior["conversion_work"]["fraction_pixels"] == 1866496
         and prior["conversion_work"]["f64_target_values"] == 466624
         and prior["dedup_work"]["complete"] is True and prior["dedup_work"]["conflicts"] == [],
         "original_complete_raw_conversion_and_selection")
    return index, receipt, dict(complete=True, actual_H=history, input_pins={n: pin(b) for n, b in raw.items()},
        prior_full_decode=True, prior_model_rows_scope=[0, 512],
        exact_duplicate_screen_only=True, private_history_complete=False,
        semantic_independence_certified=False, real_holdout_qualified=False)


def close_preserving(value, errors, label):
    if value is None:
        return None
    try:
        value.close()
    except BaseException as error:
        errors.append(dict(stage=label, type=type(error).__name__, message=str(error)))
        return error
    return None


def archive(cohort,work,close):
    work.update(NPY_attempts=0,NPY_returns=0,payload_bytes=0,NPZ_complete=False,cleanup_errors=[])
    memory,output,primary,raw=memoryio.BytesIO(),None,None,None
    try:
        output=zipfile.ZipFile(memory,"w",compression=zipfile.ZIP_STORED,allowZip64=False)
        for member,(dtype,shape) in LAYOUTS.items():
            work["NPY_attempts"]+=1
            value=cohort[member[:-4]]
            need(value.shape==shape and value.dtype.str==dtype,"same_explicit_cohort_array_layout")
            payload=value.tobytes(order="C")
            need(len(payload)==8*math.prod(shape),"full_cohort_array_extent")
            header=repr(dict(descr=dtype,fortran_order=False,shape=shape)).encode("ascii")
            header+=b" "*((-10-len(header)-1)%64)+b"\n"
            need(len(header)<=256,"finite_NPY_header")
            body=b"\x93NUMPY\x01\x00"+struct.pack("<H",len(header))+header+payload
            entry=zipfile.ZipInfo(member,date_time=(1980,1,1,0,0,0))
            entry.create_system=3
            entry.external_attr=(stat.S_IFREG|0o600)<<16
            output.writestr(entry,body)
            work["NPY_returns"]+=1
            work["payload_bytes"]+=len(payload)
        current,output=output,None
        error=close(current,work["cleanup_errors"],"NPZ_write_close")
        if error is not None:raise error
        raw=memory.getvalue()
        need(work["NPY_returns"]==4 and work["payload_bytes"]==794624 and len(raw)<=2<<20,
             "complete_four_array_cohort_archive")
    except BaseException as error:
        primary=error
    finally:
        for obj,label in ((output,"partial_NPZ_close"),(memory,"memory_close")):
            error=close(obj,work["cleanup_errors"],label)
            if primary is None and error is not None:primary=error
    if primary is not None:raise primary
    work["NPZ_complete"]=True
    return raw



def decoded_cohort(raw, name, ledger):
    values = decode(raw, name, ledger)
    need(set(values) == {n[:-4] for n in LAYOUTS}, "exact_four_cohort_members")
    for member, (dtype, shape) in LAYOUTS.items():
        value = values[member[:-4]]
        need(value.dtype.str == dtype and value.shape == shape and value.flags.c_contiguous,
             "exact_cohort_layout:" + member)
    return values
