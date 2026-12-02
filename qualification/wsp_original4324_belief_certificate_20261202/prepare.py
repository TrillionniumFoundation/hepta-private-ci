"""Bind the separate certificate scope to the closed original LP and runtime."""
from pathlib import Path
import hashlib
import json
import os
import sys


def read(path,pin):
    raw=path.read_bytes()
    assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"]
    return raw


def main():
    root,original,job_directory=map(Path,sys.argv[1:4])
    design=json.loads((root/"PROTOCOL.design.json").read_bytes())
    paths={"original_result":original/"proposal_v1/RESULT.json",
        "original_manifest":original/"proposal_v1/MANIFEST.json",
        "original_protocol":original/"PROTOCOL.json","original_source_seal":original/"SOURCE_SEAL.json",
        "supplied_matrix":original/"proposal_v1/LP_SUPPLIED.private.npz",
        "threshold_enclosures":original/"proposal_v1/THRESHOLD_ENCLOSURES.private.json"}
    pins={}
    for key,path in paths.items():
        read(path,design[key])
        pins[key]=dict(design[key],path=str(path))
    result=json.loads(paths["original_result"].read_bytes())
    assert result["status"]=="NUMERICAL_NO_ENDPOINT_UNPROVEN" and result["solver_calls"]==1
    assert result["candidate"] is None and result["model_calls"]==result["owner_calls"]==0
    exit_path=job_directory/"exit.json"
    raw=read(exit_path,{"bytes":497,"sha256":"a9b382afa626bc28c1dbf22eebdde4107937435155674340d92d7f317f8cac4f"})
    closure=json.loads(raw)
    assert closure["exit_code"]==0 and closure["output_complete"] and closure["output_durable"]
    assert closure["job_id"]=="1a2373dbf35-e37d-61d"
    pins["original_terminal_closure"]={"path":str(exit_path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    audit_path=original/"independent_matrix_audit_v2/AUDIT.json"
    raw=audit_path.read_bytes()
    audit=json.loads(raw)
    assert audit["status"]=="COMPLETE_NUMERICAL_NEGATIVE_PRESERVED_AS_UNPROVEN"
    assert audit["states_rebound_to_original_trace_words_and_actions"]==59256
    assert audit["LP_rows_independently_checked"]==72503 and audit["exact_256_bit_threshold_crosschecks"]==18644
    assert audit["result_sha256"]==design["original_result"]["sha256"]
    pins["independent_original_audit"]={"path":str(audit_path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    protocol={"schema":"hepta.b49.exact-certificate.execution.v1","design":design,"inputs":pins,
        "original_scientific_job":"1a2373dbf35-e37d-61d","original_job_terminal":True,
        "single_additional_certificate_solver":True,"model_calls":0,"native_calls":0,
        "new_worlds":0,"production_adoption":False}
    path=root/"PROTOCOL.json"
    with path.open("x") as handle:
        json.dump(protocol,handle,indent=2);handle.write("\n");handle.flush();os.fsync(handle.fileno())
    print(json.dumps({"protocol_bytes":path.stat().st_size,"protocol_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"model_calls":0,"solver_calls":0}))


if __name__=="__main__":
    main()
