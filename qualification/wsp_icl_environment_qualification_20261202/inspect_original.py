"""Read original configuration; no submission, model or ledger mutation."""
import hashlib, importlib.util, json, os, sys, time
from pathlib import Path
RID = "wsp3fa-icl-qwen05-public-delta-v1"
ROOT = Path("/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-icl-kaggle-reconstruction-20261202-v1")
BASE = Path("/home/qian-qi/.local/share/hepta-kaggle/releases/batch-0.1.14-reservation-retirement-6462")
LP = Path("/home/qian-qi/.local/share/hepta-kaggle/multiaccount-reservation-retirement-6462/account_launcher.py")
PINS = json.loads("{\"hepta_kaggle.py\":{\"bytes\":8456,\"sha256\":\"e6cb8a000dba3a238b08a43e760bb691d6211a98e5b6842f97f5d02b764fd301\"},\"kaggle_create_only.py\":{\"bytes\":18998,\"sha256\":\"463931838db02a55f1619312e38a1b7822c280f8ccef4c6bb5c4483fcfff2e3f\"},\"kaggle_transport.py\":{\"bytes\":23691,\"sha256\":\"99e44c8054eab22534399de3eef9088fcbb98406f64726ab99241d6b5054566c\"},\"tool_contract.py\":{\"bytes\":6177,\"sha256\":\"5b6a7fe714fdd32506707651ee3a98d9e81846e3eaaab4db83bda13d5895f309\"},\"kaggle_jobs.py\":{\"bytes\":66760,\"sha256\":\"5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef\"}}")

def sha(b): return hashlib.sha256(b).hexdigest()
def read(p, cap=1048576):
    assert not p.is_symlink() and p.is_file() and p.stat().st_size <= cap
    b=p.read_bytes()
    assert len(b)<=cap
    return b
def save(p,x):
    b=(json.dumps(x,indent=2,sort_keys=True)+"\n").encode()
    with p.open("xb") as f:
        f.write(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b
    return {"bytes":len(b),"sha256":sha(b)}
def main():
    assert sys.flags.isolated==1 and sys.dont_write_bytecode and sys.pycache_prefix=="/dev/null"
    wall,cpu=time.monotonic(),time.process_time()
    os.umask(0o077);out=ROOT/"provider_configuration_v1";out.mkdir(mode=0o700)
    r={"schema":"hepta.icl.original-provider-configuration.v1","request_id":RID,
       "provider_submit_calls":0,"new_model_calls":0,"ledger_writes":0}
    try:
        for n,p in PINS.items():
            b=read(BASE/n);assert len(b)==p["bytes"] and sha(b)==p["sha256"]
        assert sha(read(LP))=="0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70"
        spec=importlib.util.spec_from_file_location("official_account_launcher",LP)
        launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)
        entry,guarded_argv=launcher.invocation("tomas","batch",[],json.loads(read(launcher.CONFIG)))
        assert entry["username"]=="braynttomas" and launcher.RELEASES["batch"]==BASE
        for k in ["KAGGLE_API_TOKEN","KAGGLE_USERNAME","KAGGLE_KEY","KAGGLE_CONFIG_DIR"]:os.environ.pop(k,None)
        sys.path.insert(0,str(BASE))
        import kaggle_transport as t
        import kaggle_jobs as j
        assert Path(t.__file__).resolve()==BASE/"kaggle_transport.py" and Path(j.__file__).resolve()==BASE/"kaggle_jobs.py"
        t.KaggleTransport._load_credentials=launcher.isolated_oauth_load
        transport=t.KaggleTransport(timeout=45,credentials_file=entry["credentials_file"],expected_username=entry["username"])
        state=Path(entry["batch_state_dir"]);assert state==Path("/home/qian-qi/.local/state/hepta-kaggle")
        d=state/"requests"/RID;rb=read(d/"request.json");record=json.loads(rb)
        assert record["request_id"]==RID and record["kernel_id"]==149100434 and record["notebook_version"]==1
        assert record["submission_state"]=="ACCEPTED" and record["input_digest"]=="aa8191236adf5a9637c5a9fcd7c19b3c5e17768419f5544c0bbe4a0476f10648"
        source=read(d/"source.txt");assert sha(source)=="e90a52264d4a15ae47a7bc1833ab6a9f1f9fe9138cf7ec52571c2fbd9c636998"
        event=json.loads(read(d/"events"/"000003.json"));i=record["intent"]
        original_ref=record["canonical_title_binding"]["original_requested_reference"]
        values={"new_title":original_ref.split("/")[1],"text":source.decode(),"language":"python",
                "kernel_type":i["kernel_type"],"is_private":True,"enable_gpu":True,"enable_tpu":False,
                "enable_internet":i["internet"],"session_timeout_seconds":i["timeout_seconds"],
                "kernel_execution_type":"SAVE_AND_RUN_ALL","dataset_data_sources":i["dataset_sources"],
                "kernel_data_sources":i["kernel_sources"],"model_data_sources":i["model_sources"],
                "competition_data_sources":i["competition_sources"],"machine_shape":i["accelerator"],
                "docker_image":i["docker_image"],"docker_image_pinning_type":i["docker_image_pinning_type"]}
        assert j.digest(values)==event["payload"]["payload_sha256"]
        wire=t.sdk_payload("submit",values)
        r.update(original_values_sha256=j.digest(values),current_sdk_wire_sha256=j.digest(wire),
                 current_sdk_wire_without_source={k:v for k,v in wire.items() if k!="text"},
                 sdk_wire_source_sha256=sha(wire["text"].encode()),
                 current_SDK_reconstruction_not_retained_network_body=True,dependency_versions=t.dependency_versions())
        adapter=j.KaggleAdapter(transport,state);account=adapter._account_for(record)
        assert account.get("authenticated") is True and account.get("user_id")==37790778
        r["account"]=account
        params=adapter.ref_params(record);assert params["version_label"]=="v1"
        response=transport.call("get",params);adapter._check_source_identity(record,response)
        r.update(fresh_original_version_params=params,fresh_response_sha256=j.digest(response),
                 fresh_metadata=response.get("metadata"),fresh_top_level_keys=sorted(response),
                 fresh_original_source_verified=True)
        assert read(d/"request.json")==rb
        r["status"]="READ_ONLY_CONFIGURATION_COMPLETE"
    except Exception as e:
        r["status"]="INCOMPLETE";r["error"]=e.as_dict() if hasattr(e,"as_dict") else {"type":type(e).__name__}
    r["cost"]={"wall_seconds":time.monotonic()-wall,"CPU_seconds":time.process_time()-cpu}
    pin=save(out/"RESULT.json",r)
    print(json.dumps({"result":r,"output":str(out/"RESULT.json"),**pin}),flush=True)
    return 0 if r["status"]=="READ_ONLY_CONFIGURATION_COMPLETE" else 2
if __name__=="__main__":raise SystemExit(main())
