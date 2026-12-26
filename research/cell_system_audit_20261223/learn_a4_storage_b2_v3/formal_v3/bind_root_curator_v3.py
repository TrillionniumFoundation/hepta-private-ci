"""Bind one actual root curator GO; never execute curator or the study."""
import copy,hashlib,json,os,pathlib,stat,sys,time
ROOT=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-learn-a4-b2-formal-preparation-20261223-v3")
CORE=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-learn-a4-storage-b2-static-20261223-v3")
SOURCE={"path":str(CORE/"SOURCE_MANIFEST_B2_V3.json"),"bytes":23290,"sha256":"c9f9a9203ca03f52167c224987823992b84d4d281ab29a4bc1ff22332433a5c6"}
def need(ok,why):
    if not ok: raise ValueError(why)
def raw(path,limit=4*1048576):
    path=pathlib.Path(path);s=path.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=limit,"bounded original regular file")
    b=path.read_bytes();need(len(b)==s.st_size,"complete original bytes");return b
def pin(path,b=None):
    b=raw(path) if b is None else b
    return {"path":str(path),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def fixed(name,n,h):
    path=ROOT/name;b=raw(path);need(len(b)==n and hashlib.sha256(b).hexdigest()==h,"fixed "+name)
    return json.loads(b)
def put(name,value):
    path=ROOT/name;b=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return pin(path,b)
def source_guard():
    b=raw(SOURCE["path"]);need(pin(SOURCE["path"],b)==SOURCE,"exact88-source manifest")
    m=json.loads(b);need(len(m["files"])==88,"exact source members")
    seen=set()
    for row in m["files"]:
        p=pathlib.PurePosixPath(row["path"])
        need(not p.is_absolute() and ".." not in p.parts and row["path"] not in seen,"unique contained source")
        seen.add(row["path"]);b=raw(CORE.joinpath(*p.parts))
        need(len(b)==row["bytes"] and hashlib.sha256(b).hexdigest()==row["sha256"],"frozen source unchanged")

def main():
    started=time.monotonic_ns()
    need(__debug__ and len(sys.argv)==3 and sys.argv[1]=="--curator-go-sha256","only fixed metadata binding mode")
    actual_sha=sys.argv[2]
    need(len(actual_sha)==64 and all(c in "0123456789abcdef" for c in actual_sha),"actual GO SHA256")
    source_guard()
    recipe=fixed("FORMAL_INPUT_RECIPE_B2_V3.json",9815,"dc66c2bd514b743bea0ac02bb99f0c1c6bca67b7562d3da844c17b049ab68924")
    plan=fixed("FORMAL_PLAN_B2_V3.json",5342,"850593ed68be49ea391bde03277d8ec79514ee087389cf8fe9ca89207d60468d")
    study_template=fixed("ROOT_STUDY_GO_TEMPLATE_B2_V3.json",5590,"c26ff2e394c0223d42516f047682c20ecb74ab2342ddd43daa6936b2028137be")
    fixed("FROZEN_ASSETS_B2_V3.json",21366,"5c9c3c1479cb61c982c070f1bee20e255b2bf269e7312821ebad80cc610f57e6")
    fixed("HISTORICAL_COST_INVENTORY_B2_V3.json",6809,"c7410ade876d81d6c61d5354e37395fc036a1f87cd1953a096cb1a1b3d9e955b")
    original=recipe["config"]
    need(recipe["status"]=="EXACT_METADATA_AWAITING_ROOT_CURATOR_GO"
         and original["curator_catalog_request"]["go"] is None
         and original["source_manifest"]==SOURCE,"same frozen null-go recipe")
    need(original["owner_valid_from_ms"]==1798079398968 and original["owner_expires_ms"]==1798338598968
         and original["owner_valid_from_ms"]<=time.time_ns()//1000000<original["owner_expires_ms"],
         "same unrenewed original lease remains live")
    for directory in (original["output_directory"],original["transport_root"]):
        need(not pathlib.Path(directory).exists(),"fresh independent output, never old resume")
    go_path=ROOT/"ROOT_CURATOR_GO_B2_V3.json";b=raw(go_path,65536);go=json.loads(b);go_pin=pin(go_path,b)
    need(go_pin["sha256"]==actual_sha and go["schema"]=="hepta.learn.har.a4-curator-catalog.go.v1"
         and go["status"]=="GO" and go["source_manifest_sha256"]==SOURCE["sha256"]
         and go["curator_result_sha256"]==original["curator_result"]["sha256"]
         and go["output"]==original["curator_catalog_request"]["output"]
         and go["maximum_active_ns"]==60_000_000_000 and go["role"]=="independent_curator"
         and go["label_identity_export_authorized"] is True
         and go["model_calls"]==go["training_updates"]==0,"actual separately root-written curator GO")
    config=copy.deepcopy(original);config["curator_catalog_request"]["go"]=go_pin
    back=copy.deepcopy(config);back["curator_catalog_request"]["go"]=None
    need(back==original,"the entire config differs only at the single curator GO field")
    inputs=put("EXECUTION_INPUTS_B2_V3.json",config)
    bound=copy.deepcopy(plan)
    args=bound["command"]["args"]
    need(args.count("ROOT_FINAL_EXECUTION_INPUTS_SHA256")==1,"one original input-hash placeholder")
    args[args.index("ROOT_FINAL_EXECUTION_INPUTS_SHA256")]=inputs["sha256"]
    bound.update(actual_execution_inputs=inputs,actual_curator_go=go_pin,state="ROOT_STUDY_GO_STILL_REQUIRED")
    bound_pin=put("FORMAL_PLAN_BOUND_B2_V3.json",bound)
    ready=copy.deepcopy(study_template)
    need(ready["status"]=="TEMPLATE_REQUIRES_ROOT_WRITE","template cannot confer execution GO")
    ready["execution_inputs_sha256"]=inputs["sha256"];ready["curator_catalog_go"]=go_pin
    ready["bound_execution_plan"]=bound_pin
    ready_pin=put("ROOT_STUDY_GO_READY_TEMPLATE_B2_V3.json",ready)
    source_guard()
    receipt=put("CURATOR_BINDING_RESULT_V3.json",{"schema":"hepta.research.b2-v3-curator-go-binding.v1",
      "status":"ONE_FIELD_ONLY_ROOT_STUDY_GO_REQUIRED","inputs":inputs,"bound_plan":bound_pin,
      "ready_template":ready_pin,"actual_curator_go":go_pin,"original_recipe":pin(ROOT/"FORMAL_INPUT_RECIPE_B2_V3.json"),
      "source_manifest":SOURCE,"config_other_fields_and_array_order_unchanged":True,
      "source88_unchanged":True,"new_curator_model_Reader_native_or_formal_payload_reads":0,
      "engineering_observed_ns_before_receipt_write":time.monotonic_ns()-started,
      "full_historical_active_ns":None,"bootstrap_and_last_instrumentation_write_unknown":True})
    print(json.dumps({"receipt":receipt,"actual_inputs":inputs,"formal_execution":False},sort_keys=True))
if __name__=="__main__":
    try:main()
    except BaseException:
        import traceback
        put("CURATOR_BINDING_FAILURE_V3.json",{"status":"FAILED_METADATA_ONLY","traceback":traceback.format_exc(),
          "formal_study_started":False,"new_model_or_payload_calls":0})
        raise
