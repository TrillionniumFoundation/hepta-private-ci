#!/usr/bin/env python3
"""Create a separate accepted HOST readout proposal from SHA-pinned input files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"source"))
from checked_edit import propose_edit
from checked_scalar_edit import PROFILE, REQUEST_SCHEMA, propose_edit as scalar_propose_edit
from masked_readout import EditRefused, RIDGE


class PublishedCandidateCleanupError(OSError):
    """Complete candidate exists, but its temporary hard-link name remains."""


def read_bounded(path,limit):
    with path.open("rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise EditRefused("REGULAR_INPUT_FILE_REQUIRED")
        data=f.read(limit+1)
    if len(data)>limit:raise EditRefused("INPUT_FILE_LIMIT")
    return data


def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise EditRefused("DUPLICATE_JSON_KEY")
        result[key]=value
    return result


def reject_constant(value):
    raise EditRefused("NONFINITE_JSON_CONSTANT")


def create_candidate(path,data):
    """Publish complete bytes exclusively; pre-existing targets are untouched."""
    fd,temporary=tempfile.mkstemp(prefix=".hepta-readout-",dir=path.parent)
    published=False
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        os.link(temporary,path)
        published=True
    finally:
        try:
            os.unlink(temporary)
        except OSError as exc:
            if published:raise PublishedCandidateCleanupError(temporary) from exc
            raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("request","original","candidate","report"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--request-sha256",required=True)
    a=parser.parse_args()
    inputs=[a.request.resolve(),a.original.resolve()]
    outputs=[a.candidate.resolve(),a.report.resolve()]
    if len(set(inputs+outputs))!=4:
        print("INPUT_AND_OUTPUT_PATHS_MUST_BE_DISTINCT",file=sys.stderr);return 3
    result={"schema":"hepta.phone-stem.frozen-edit-cli.v2","accepted":False,
      "candidate_written":False,"original_written":False,"business_adoption_allowed":False,
      "request_sha256":None,"original_sha256":None,"candidate_sha256":None}
    selected=None;code=2
    try:
        request_bytes=read_bounded(a.request,8*1024*1024)
        result["request_sha256"]=hashlib.sha256(request_bytes).hexdigest()
        if (not re.fullmatch("[0-9a-f]{64}",a.request_sha256)
                or result["request_sha256"]!=a.request_sha256):
            raise EditRefused("FROZEN_REQUEST_SHA256_MISMATCH")
        request=json.loads(request_bytes,object_pairs_hook=unique_object,
                           parse_constant=reject_constant)
        required={"schema","original_sha256","features","targets","mask","protection",
                  "training_episode_ids","validation","max_stored_update_norm"}
        scalar_request=type(request) is dict and request.get("schema")==REQUEST_SCHEMA
        if scalar_request:
            required.add("arithmetic_profile")
        if type(request) is not dict or not required<=request.keys() or request.keys()-required-{"ridge"}:
            raise EditRefused("FROZEN_REQUEST_FIELDS")
        if request["schema"]!="hepta.phone-stem.frozen-edit-request.v2" and not scalar_request:
            raise EditRefused("FROZEN_REQUEST_SCHEMA")
        if scalar_request and request["arithmetic_profile"]!=PROFILE:
            raise EditRefused("FROZEN_ARITHMETIC_PROFILE")
        if scalar_request:
            result["schema"]="hepta.phone-stem.frozen-scalar-f32-edit-cli.v1"
            result["arithmetic_profile"]=PROFILE
        original=read_bounded(a.original,7952)
        result["original_sha256"]=hashlib.sha256(original).hexdigest()
        if result["original_sha256"]!=request["original_sha256"]:
            raise EditRefused("ORIGINAL_SHA256_MISMATCH")
        proposer=scalar_propose_edit if scalar_request else propose_edit
        selected,proposal=proposer(original,request["features"],request["targets"],
          request["mask"],request["protection"],training_episode_ids=request["training_episode_ids"],
          validation=request["validation"],max_stored_update_norm=request["max_stored_update_norm"],
          ridge=request.get("ridge",RIDGE))
        result["proposal"]=proposal
        result["accepted"]=proposal["accepted"]
        result["rejection_code"]=proposal["rejection_code"]
        if read_bounded(a.original,7952)!=original:
            raise EditRefused("ORIGINAL_CHANGED_DURING_PROPOSAL")
        code=0 if proposal["accepted"] else 2
    except (EditRefused,ValueError,TypeError,OverflowError,OSError) as exc:
        result.update(accepted=False,rejection_code=str(exc) if isinstance(exc,EditRefused)
                      else "INPUT_OR_NUMERIC_ERROR",error_type=type(exc).__name__)
    try:
        json.dumps(result,allow_nan=False)
    except (TypeError,ValueError):
        result.pop("proposal",None)
        result.update(accepted=False,rejection_code="NONFINITE_NUMERIC_REPORT")
        code=2
    try:
        # Reserve the report first, so an existing report cannot leave a new
        # candidate without its matching record. Neither output is overwritten.
        with a.report.open("xb") as report:
            if result["accepted"]:
                try:
                    create_candidate(a.candidate,selected)
                    result.update(candidate_written=True,candidate_sha256=hashlib.sha256(selected).hexdigest())
                except PublishedCandidateCleanupError as exc:
                    result.update(accepted=False,candidate_written=True,
                      candidate_sha256=hashlib.sha256(selected).hexdigest(),
                      rejection_code="PUBLISHED_CANDIDATE_CLEANUP_ERROR",
                      temporary_cleanup_known=False,temporary_path=exc.args[0],
                      error_type=type(exc.__cause__).__name__)
                    code=3
                except OSError as exc:
                    result.update(accepted=False,rejection_code="CANDIDATE_OUTPUT_ERROR",
                                  error_type=type(exc).__name__)
                    code=3
            result["exit_code"]=code
            report.write((json.dumps(result,indent=2,allow_nan=False)+"\n").encode())
            report.flush();os.fsync(report.fileno())
    except OSError as exc:
        print("REPORT_OUTPUT_ERROR: "+type(exc).__name__,file=sys.stderr);return 3
    print(json.dumps({key:result[key] for key in
        ("accepted","candidate_written","original_written","rejection_code","exit_code")}))
    return code


if __name__=="__main__":
    raise SystemExit(main())
