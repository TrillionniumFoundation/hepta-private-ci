"""Bind one already reviewed actual curator GO; no formal execution or source import."""
import argparse,copy,hashlib,json,os,pathlib,time
ROOT=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-learn-a4-b2-formal-preparation-20261223-v1")
def pin(p):
    p=pathlib.Path(p);b=p.read_bytes()
    return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def put(name,v):
    p=ROOT/name;b=(json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return pin(p)
def main():
    start=time.monotonic_ns();parser=argparse.ArgumentParser()
    parser.add_argument("--curator-go-sha256",required=True);args=parser.parse_args()
    recipe_pin=pin(ROOT/"FORMAL_INPUT_RECIPE_B2.json")
    assert recipe_pin["sha256"]=="c3829c08d8211dcd2410531e88627d218142d485e8a6d683c8b669aa458e8d12"
    recipe=read(recipe_pin["path"]);config=copy.deepcopy(recipe["config"])
    assert config["curator_catalog_request"]["go"] is None
    go_pin=pin(ROOT/"ROOT_CURATOR_GO_B2.json");assert go_pin["sha256"]==args.curator_go_sha256
    go=read(go_pin["path"])
    assert go["schema"]=="hepta.learn.har.a4-curator-catalog.go.v1" and go["status"]=="GO"
    assert go["role"]=="independent_curator" and go["label_identity_export_authorized"] is True
    assert go["source_manifest_sha256"]==config["source_manifest"]["sha256"]
    assert go["curator_result_sha256"]==config["curator_result"]["sha256"]
    assert go["output"]==config["curator_catalog_request"]["output"]
    assert go["maximum_active_ns"]==60000000000 and go["model_calls"]==go["training_updates"]==0
    config["curator_catalog_request"]["go"]=go_pin
    restored=copy.deepcopy(config);restored["curator_catalog_request"]["go"]=None
    assert restored==recipe["config"]
    input_pin=put("EXECUTION_INPUTS_B2.json",config)
    plan=read(ROOT/"FORMAL_PLAN_B2.json")
    assert plan["command"]["args"][6]=="ROOT_FINAL_EXECUTION_INPUTS_SHA256"
    plan["command"]["args"][6]=input_pin["sha256"]
    plan.update(state="EXACT_INPUTS_AWAITING_ROOT_STUDY_GO",actual_execution_inputs=input_pin,actual_curator_go=go_pin)
    plan_pin=put("FORMAL_PLAN_BOUND_B2.json",plan)
    template=read(ROOT/"ROOT_STUDY_GO_TEMPLATE_B2.json")
    template["execution_inputs_sha256"]=input_pin["sha256"];template["curator_catalog_go"]=go_pin
    template["bound_execution_plan"]=plan_pin
    assert template["status"]=="TEMPLATE_REQUIRES_ROOT_WRITE"
    template_pin=put("ROOT_STUDY_GO_BOUND_TEMPLATE_B2.json",template)
    receipt={"schema":"hepta.research.a4.b2-exact-input-binding.v1","original_recipe":recipe_pin,
      "actual_curator_go":go_pin,"actual_execution_inputs":input_pin,"bound_plan":plan_pin,
      "pending_study_GO_template":template_pin,"only_change":"curator_catalog_request.go",
      "all_other_config_values_and_array_order_identical":True,"formal_study_started":False,
      "Reader_native_model_data_payload_reads":0,"historical_total_active_ns":None,
      "engineering_observed_ns_before_receipt_write":time.monotonic_ns()-start,
      "bootstrap_and_final_receipt_write_included":False}
    result=put("FINAL_INPUT_BINDING_RECEIPT_B2.json",receipt)
    print(json.dumps({"status":"EXACT_ONE_FIELD_BOUND","receipt":result,"input":input_pin,"plan":plan_pin}))
if __name__=="__main__":main()
