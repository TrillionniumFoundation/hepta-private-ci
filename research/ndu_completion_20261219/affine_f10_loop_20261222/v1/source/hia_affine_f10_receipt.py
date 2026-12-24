"""Custody checks for the bounded full f10 Python-model result; no admission authority."""
from hashlib import sha256

from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS
from .hia_affine_f10_binding import PROFILE, SCHEMA, LIMITS, START, END, TEXT_SHA
from .hia_affine_f10_proof import OBLIGATIONS


def check_f10_receipt(report, read_query):
    require(type(report) is dict and report.get("schema") == SCHEMA
            and report.get("profile") == PROFILE, "f10 receipt scope")
    for key in ("whole_affine_lowering_refinement","hardware_ISA_proved",
                "production_adopted","serialized_receipt_authorizes_execution"):
        require(report.get(key) is False, "f10 receipt must not promote:"+key)
    require(report["limits"] == LIMITS, "f10 receipt fixed limits")
    require("The full fixed text is IMMUTABLE and DISJOINT from writable result and stack."
            in report["assumptions"], "f10 immutable/disjoint code premise")
    subject = report["subject"]
    require(subject["function"] == "f10" and subject["range"] == [START,END]
            and subject["local_text_sha256"] == TEXT_SHA
            and subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_image_sha256"] == PINS["image"][1], "f10 fixed complete subject")
    rows = report["obligations"]
    require(type(rows) is list and len(rows) <= len(OBLIGATIONS), "f10 query prefix")
    for i,(row,(name,expected)) in enumerate(zip(rows,OBLIGATIONS)):
        filename = "f10-"+str(i).zfill(2)+"-"+name+".smt2"
        require(row["function"] == "f10" and row["name"] == name
                and row["expected"] == expected and row["query_file"] == filename,
                "f10 ordered obligation identity")
        raw = read_query(filename)
        require(type(raw) is bytes and len(raw) == row["query_bytes"] <= 1048576
                and sha256(raw).hexdigest() == row["query_sha256"], "f10 query bytes")
    if report.get("complete") is True:
        require(report["status"] == "smt_validated_full_f10_model"
                and report["full_function_in_python_models"] is True
                and report["first_error"] is None and len(rows) == 7,
                "f10 complete seven-query evidence")
        require(all(r.get("started") is True and r.get("returned") is True
                    and r.get("result") == r["expected"] for r in rows),
                "f10 complete query outcomes")
        require(report["decode"]["complete"] is True
                and report["decode"]["backedge"] == [400,114]
                and report["decode"]["terminal_pcs"] == [308,427]
                and report["counts"]["core"]["complete"] is True,
                "f10 decoded CFG and Core completion")
    else:
        require(report.get("full_function_in_python_models") is False, "f10 incomplete cannot pass")
    return {"custody_checked":True,"scope":"complete fixed f10 under explicit Python-model premises",
            "whole_affine_proved":False,"execution_or_adoption_authorized":False}
