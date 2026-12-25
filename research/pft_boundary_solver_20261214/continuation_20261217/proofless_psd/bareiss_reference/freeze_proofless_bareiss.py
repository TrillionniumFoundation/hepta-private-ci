import datetime,hashlib,json,pathlib,platform,subprocess,sys,time
root=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from proofless_psd import verify_psd_fraction_free
def file_record(path):
    data=path.read_bytes()
    return {"path":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
sources_before={name:file_record(root/name) for name in ("proofless_psd.py","test_proofless_psd.py")}
started=datetime.datetime.now(datetime.timezone.utc).isoformat()
test_start=time.perf_counter_ns()
run=subprocess.run([sys.executable,"-m","unittest","-v","test_proofless_psd.py"],cwd=root,text=True,capture_output=True)
test_ns=time.perf_counter_ns()-test_start
if run.returncode:
    raise RuntimeError(run.stdout+run.stderr)
measurements=[]
for width in (1,4,16,32,64):
    path=pathlib.Path("/dev/shm/pft_codeaudit_native_inputs_v2_66c09050769a")/f"pythia_width_{width}.reconstructed_diagnosis.json"
    item=json.loads(path.read_text())
    matrix=[[int(x) for x in row] for row in item["gram_q48"]]
    begin=time.perf_counter_ns()
    result=verify_psd_fraction_free(matrix)
    elapsed=time.perf_counter_ns()-begin
    assert result["status"]=="psd" and result["rank"]==width+1
    measurements.append({"feature_width":width,"input":file_record(path),"single_call_elapsed_ns":elapsed,"result":result})
sources_after={name:file_record(root/name) for name in sources_before}
assert sources_before==sources_after
receipt={
 "schema":"hepta.pft.proofless-fraction-free-psd.independent-freeze-receipt.v1",
 "started_utc":started,"finished_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "python_version":platform.python_version(),"sources":sources_before,"sources_unchanged":True,
 "test_command":[sys.executable,"-m","unittest","-v","test_proofless_psd.py"],"test_exit_code":run.returncode,
 "test_stdout":run.stdout,"test_stderr":run.stderr,"test_elapsed_ns":test_ns,
 "real_archived_gram_measurements":measurements,
 "all_passed":True,
 "scope":{"native_ingress_modified":False,"native_execution":False,"model_forward_executed":False,
          "source_rows_authenticated":False,"speedup_claim":False,
          "timing_note":"One timed Python call per archived Gram under shared load; no cross-system or native latency conclusion.",
          "memory_note":"Counters report mathematical value widths and live magnitude limbs; Python object allocations and interpreter RSS are not measured.",
          "certificate_note":"PSD decision consumes only original Gram, no external C/D; original moments and protocol IDs remain required."}
}
(root/"PROOFLESS_BAREISS_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps({"all_passed":True,"test_exit_code":run.returncode,"source_hashes":{k:v["sha256"] for k,v in sources_before.items()},"gram_timings_ns":{x["feature_width"]:x["single_call_elapsed_ns"] for x in measurements},"receipt":str(root/"PROOFLESS_BAREISS_RECEIPT.json")}))
