"""Prepare a concrete, unauthorized phase request from already sealed artifacts."""
from pathlib import Path
import hashlib,json,sys

def need(ok,code):
    if not ok:
        raise ValueError(code)

def load(path):
    raw=Path(path).read_bytes()
    return json.loads(raw),{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def main():
    need(len(sys.argv)==6,"PACKAGE_RUNROOT_PHASE_QUALIFICATION_RESULT_OUTPUT")
    package,runroot=Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()
    phase=sys.argv[3]
    qualification,_=load(sys.argv[4])
    output=Path(sys.argv[5])
    protocol,protocol_pin=load(package/"PROTOCOL.json")
    code,code_pin=load(package/"SOURCE_MANIFEST.json")
    assets,assets_pin=load(package/"ASSETS.json")
    qprotocol,qpin=load(package/"QUALIFICATION_PROTOCOL.json")
    need(qualification["completed"] is True and qualification["protocol"]==qpin
         and protocol["source_manifest"]==code_pin and protocol["assets"]==assets_pin,
         "QUALIFIED_EXACT_CURRENT_PACKAGE")
    need(phase in ("train","fit_direct","fit_adam","selection","test"),"PHASE")
    need(not (runroot/phase).exists(),"NEW_PHASE_ONLY")
    def completed(previous_phase):
        result,result_pin=load(runroot/previous_phase/"RESULT.json")
        receipt,receipt_pin=load(runroot/previous_phase/"ENTRY_RECEIPT.json")
        need(result["completed"] is True and receipt["phase"]==previous_phase
             and receipt["exit_code_before_receipt"]==0
             and receipt["source_request_postcheck_completed"] is True
             and receipt["failure"] is None and receipt["source_manifest"]==code_pin
             and receipt["protocol"]==protocol_pin,"COMPLETE_ENTRY_POSTCHECK")
        prior_receipts[previous_phase]=receipt_pin
        return result,result_pin
    bindings={}
    prior_receipts={}
    if phase!="train":
        tr,_=completed("train")
        need(tr["completed"] is True,"COMPLETE_TRAIN")
        bindings["gram_manifest"]=tr["evidence"]["GRAM"]
        bindings["train_proposals"]=tr["evidence"]["proposal"]
    if phase in ("fit_direct","fit_adam"):
        arm="spectral_lsq159" if phase=="fit_direct" else "adam_lsq159"
        fit,pin=load(runroot/"train"/(arm+".FIT_REQUEST.private.json"))
        need(fit["gram_manifest"]==bindings["gram_manifest"],"FIT_GRAM_IDENTITY")
        bindings["fit_request"]=pin
    if phase=="selection":
        bindings["fit_results"]={}
        for arm,directory in (("spectral_lsq159","fit_direct"),("adam_lsq159","fit_adam")):
            result,pin=completed(directory)
            need(result["completed"] is True and result["arm"]==arm
                 and result["gram"]==bindings["gram_manifest"],"BOTH_MATCHED_COMPLETED_FITS")
            bindings["fit_results"][arm]=pin
    if phase=="test":
        selection,_=completed("selection")
        candidate,pin=load(runroot/"selection/CANDIDATES_FROZEN.json")
        need(selection["completed"] is True and selection["evidence"]["candidate_manifest"]==pin
             and candidate["stage"]=="candidates_frozen" and candidate["TEST_not_acquired"] is True,
             "FINAL_CANDIDATES_BEFORE_TEST")
        bindings["candidate_manifest"]=pin
    request={"schema":"hepta.learned-lsq159.execution-request.v1",
        "reviewed_execution_authorized":False,
        "phase":phase,"run_root":str(runroot),"source_manifest":code_pin,
        "protocol":protocol_pin,"assets":assets_pin,
        "numeric_profile":qualification["numeric_profile"],"bindings":bindings,
        "prior_complete_entry_receipts":prior_receipts,
        "compute_provider_selection_receipt":"must be completed by the controller before approval",
        "control_record_is_not_a_production_permission_or_adoption_token":True}
    raw=(json.dumps(request,sort_keys=True,indent=2)+"\n").encode()
    with output.open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"prepared_request":str(output),"bytes":len(raw),
                      "sha256":hashlib.sha256(raw).hexdigest(),"authorized":False,
                      "worlds":0,"models":0,"fits":0}))
if __name__=="__main__":
    main()
