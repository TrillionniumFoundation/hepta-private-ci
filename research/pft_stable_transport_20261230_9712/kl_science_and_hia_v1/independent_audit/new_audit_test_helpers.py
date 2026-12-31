"""Synthetic fixtures for new admission controls; no scientific path access."""
import copy
import io
import json
from pathlib import Path
import struct
import tempfile
import zipfile
from audit_common import CAPSULE_PIN, BINARY_PIN, TEXT_PIN, identity, new_trace, read_bound, require
from audit_contract import FILES, PROTOCOL_PIN, TOKEN_COUNTS, request_contract, new_inputs_contract
from audit_wire import NPZ_CAPS, read_new_archive, read_arrays
from audit_evidence import record_plan
from audit_runtime import install_readonly_guard


class Checks:
    def __init__(self):
        self.records = []
        self.counts = {"helper_attempted":0,"helper_returned":0,"expected_rejections":0}

    def yes(self,label,function):
        self.counts["helper_attempted"] += 1
        row = {"label":label,"outcome":"entered"}
        self.records.append(row)
        try:
            value = function()
            self.counts["helper_returned"] += 1
            row["outcome"] = "returned"
            return value
        except BaseException as error:
            row.update(outcome="unexpected_exception",type=type(error).__name__,message=str(error)[:512])
            raise

    def no(self,label,function,code=None,kinds=(ValueError,)):
        self.counts["helper_attempted"] += 1
        row = {"label":label,"outcome":"entered"}
        self.records.append(row)
        try:
            function()
        except kinds as error:
            require(code is None or code in str(error),"wrong_rejection_reason_"+label)
            self.counts["expected_rejections"] += 1
            row.update(outcome="expected_rejection",type=type(error).__name__,message=str(error)[:512])
            return
        raise AssertionError("expected_rejection_missing_"+label)


def zbytes(files,compression=zipfile.ZIP_STORED):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=compression,allowZip64=False) as archive:
        for name,raw in files.items():
            info = zipfile.ZipInfo(name,(1980,1,1,0,0,0))
            info.compress_type = compression
            archive.writestr(info,raw)
    return stream.getvalue()


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"))+"\n").encode()


def path_identity(checks,out,details):
    texts = {"prefixes":[{"id":"new"+str(i).zfill(2),"text":"synthetic-"+str(i)} for i in range(1,33)]}
    rows = [{**r,"input_ids":[i+45]} for i,r in enumerate(texts["prefixes"])]
    capsule = {"target_prefixes":[{"input_ids":[i]} for i in range(1,13)],
               "protected_prefixes":[{"input_ids":[i]} for i in range(13,45)]}
    value = {"schema":"pft.pythia-kl-new-retention-inputs.v1","candidate_feedback_used":False,
             "original_prefix_count":44,"eos_id":0,"model_instances_before_freeze":0,"forwards_before_freeze":0,
             "prefixes":rows,"S":32,"exact_forward_position_upper_bound":546,
             "tokenizer_counts":TOKEN_COUNTS,"tokenizer_asset_identities":{"synthetic":"metadata-only"}}
    raw = encoded(value)
    result = {"tokenizer_counts":TOKEN_COUNTS,"new_inputs_before_model":{
        "identity":{"path":"RETENTION_INPUTS.json",**identity(raw)},"S":32,"position_cap":546,
        "tokenizer_asset_before":value["tokenizer_asset_identities"],"tokenizer_asset_after":value["tokenizer_asset_identities"]}}
    require(checks.yes("path_bearing_three_key_identity",lambda:new_inputs_contract(value,result,texts,capsule,raw)) == 32,"synthetic_S")
    for name,mutate in (("missing_path",lambda d:d["identity"].pop("path")),
                        ("wrong_path",lambda d:d["identity"].update(path="OTHER.json")),
                        ("wrong_sha",lambda d:d["identity"].update(sha256="0"*64))):
        bad = copy.deepcopy(result)
        mutate(bad["new_inputs_before_model"])
        checks.no(name,lambda b=bad:new_inputs_contract(value,b,texts,capsule,raw),"new_input_path_bearing_identity")


def request_pins(checks,out,details):
    value = {"schema":"pft.kl-independent-array-audit-request.v1","run_id":"synthetic-only",
             "audit_source_freeze_sha256":"1"*64,"approved_actual_source":{"bytes":1,"sha256":"2"*64},
             "approved_source_archive":{"bytes":1,"sha256":"3"*64},
             "files":{k:{"path":"/synthetic-never-opened/"+k,"identity":{"bytes":1,"sha256":"4"*64}} for k in FILES}}
    for k,p in {"capsule_json":CAPSULE_PIN,"capsule_data":BINARY_PIN,"new_texts":TEXT_PIN,"science_protocol":PROTOCOL_PIN}.items():
        value["files"][k]["identity"] = p
    checks.yes("fixed_request_metadata",lambda:request_contract(value))
    bad = copy.deepcopy(value)
    bad["files"]["new_archive"]["identity"]["sha256"] = "d229f2aef6c4417fc213a426ccbe70aeae3494fc6c5068fb02470dc0e34f7484"
    checks.no("old_archive_forbidden",lambda:request_contract(bad),"old_original_npz_archive_forbidden")
    bad = copy.deepcopy(value)
    bad["files"]["capsule_json"]["identity"]["sha256"] = "0"*64
    checks.no("capsule_pin_mismatch",lambda:request_contract(bad),"fixed_input_identities")
    bad = copy.deepcopy(value)
    bad["files"]["producer_receipt"]["path"] = bad["files"]["new_archive"]["path"]
    checks.no("aliased_paths",lambda:request_contract(bad),"request_no_input_aliases")
    bad = copy.deepcopy(value)
    bad["approved_actual_source"]["bytes"] = True
    checks.no("boolean_byte_count",lambda:request_contract(bad),"bounded_identity_contract")


def outer_shell(checks,out,details):
    checks.yes("real_guard_before_first_zip",lambda:install_readonly_guard([],out,qualification=True))
    details["real_guard_before_first_zip"] = True
    files = {n:b"synthetic opaque shell payload, not an NPZ" for n in NPZ_CAPS}
    roster = [{"name":n,"observed_bytes":len(b),"included":True,"identity":identity(b)} for n,b in files.items()]
    manifest = encoded({"schema":"pft.kl-archive-contents.v1","files":roster,"complete_evidence_archive":True,"artifact_errors":[]})
    files["ARCHIVE_CONTENTS.json"] = manifest
    raw = zbytes(files)
    receipt = {"results_archive":identity(raw),"artifact_inventory":roster,"complete_evidence_archive":True,
               "artifact_errors":[],"artifact_npz_bytes":sum(len(b) for n,b in files.items() if n in NPZ_CAPS),
               "artifact_metadata_bytes_with_inventory":len(manifest)}
    trace = new_trace()
    details["outer_shell_trace"] = trace
    require(set(checks.yes("seven_shell_roster",lambda:read_new_archive(raw,receipt,trace))) == set(files),"shell_result")
    bad = copy.deepcopy(receipt)
    bad["artifact_inventory"][0]["identity"]["sha256"] = "0"*64
    checks.no("member_hash_mismatch",lambda:read_new_archive(raw,bad,trace),"outer_member_identity")
    trunc = raw[:-1]
    bad = {**receipt,"results_archive":identity(trunc)}
    checks.no("outer_truncation",lambda:read_new_archive(trunc,bad,trace),kinds=(ValueError,zipfile.BadZipFile))
    compressed = zbytes(files,zipfile.ZIP_DEFLATED)
    bad = {**receipt,"results_archive":identity(compressed)}
    checks.no("outer_compression",lambda:read_new_archive(compressed,bad,trace),"zip_stored_regular_contiguous_contract")
    bad = copy.deepcopy(receipt)
    bad["artifact_inventory"].pop(0)
    checks.no("missing_capture",lambda:read_new_archive(raw,bad,trace),"all_seven_new_npz_present")
    require(trace["npz_archives_attempted"] == trace["npy_members_attempted"] == 0,"shell_zero_npz_decode")


def npy_bytes(shape,dtype,payload):
    text = repr({"descr":dtype,"fortran_order":False,"shape":shape}).encode("ascii")
    header = text+b" "*((64-(10+len(text)+1)%64)%64)+b"\n"
    return b"\x93NUMPY\x01\x00"+struct.pack("<H",len(header))+header+payload


def new_npz_layout(checks,out,details):
    data = {"call_ids":((1,),"<i8",struct.pack("<q",7)),
            "hidden":((1,1),"<f4",struct.pack("<I",0x3f800000)),
            "logits":((1,2),"<f4",struct.pack("<II",0,0x3f800000))}
    expected = {n:{"shape":list(s),"dtype":"int64" if d == "<i8" else "float32",**identity(b)} for n,(s,d,b) in data.items()}
    files = {n+".npy":npy_bytes(s,d,b) for n,(s,d,b) in data.items()}
    raw = zbytes(files)
    trace = new_trace()
    details["tiny_new_npz_trace"] = trace
    values = checks.yes("new_shell_qualified_decoder",lambda:read_arrays(raw,expected,trace))
    require(values["call_ids"].int64() == [7] and bytes(values["hidden"].payload) == struct.pack("<I",0x3f800000),"tiny_payload")
    bad = zbytes(files,zipfile.ZIP_DEFLATED)
    checks.no("inner_compression",lambda:read_arrays(bad,expected,trace),"zip_stored_regular_contiguous_contract")
    mutant = dict(files)
    mutant["hidden.npy"] = mutant["hidden.npy"][:6]+b"\x02\x00"+mutant["hidden.npy"][8:]
    checks.no("wrong_npy_version",lambda:read_arrays(zbytes(mutant),expected,trace),"new_npy_v1_only")
    checks.no("inner_truncation",lambda:read_arrays(raw[:-1],expected,trace),kinds=(ValueError,zipfile.BadZipFile))
    require(trace["npz_archives_attempted"] == trace["npz_archives_completed"] == 1
            and trace["npy_members_attempted"] == trace["npy_members_completed"] == 3,"one_tiny_three_npy_decode")


def partial_record_counter(checks,out,details):
    row = {"call_id":1,"stage":"parent_new32","label":"s","input_ids":[1],"input_length":1,
           "returned":True,"invocation_attempted":True,"validated":True,"finite":True,
           "nonnull_cache_fields":{"past_key_values":False,"cache":False},"hidden_sha256":"1"*64,"logits_sha256":"2"*64}
    records = [copy.deepcopy(row) for _ in range(144)]
    records[1]["call_id"] = 999
    original = encoded(records)
    trace = new_trace()
    checks.no("late_record_partial_count",lambda:record_plan({"forward_records":records},{},{},trace),"ordered_global_call_id")
    require(trace["native_records_inspected"] == 2 and encoded(records) == original,"partial_count_input_immutable")
    details["partial_record_trace"] = trace
    with tempfile.TemporaryDirectory(prefix="new-audit-control-",dir=out) as directory:
        p = Path(directory)/"tiny"
        p.write_bytes(b"five!")
        details["bounded_io_trace"] = t = new_trace()
        require(checks.yes("bounded_five_byte_read",lambda:read_bound(p,identity(b"five!"),t,5)) == b"five!","tiny_read")
        checks.no("size_rejected_before_read",lambda:read_bound(p,identity(b"four"),t,5),"input_regular_file_size")
        require(t["file_reads_attempted"] == 2 and t["file_reads_returned"] == t["file_reads_validated"] == 1
                and t["file_bytes_returned"] == 5,"partial_io_counts")
