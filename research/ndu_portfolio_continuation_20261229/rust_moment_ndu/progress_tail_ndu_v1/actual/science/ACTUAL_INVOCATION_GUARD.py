import hashlib,json,os,pathlib,runpy,sys,time
C=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229");B=C/"rust_progress_tail_ndu_candidate_v1";D=B/"science_driver_v1";R=B/"science_route_v1"
def ident(p):
 b=p.read_bytes();return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
pins={"SCIENCE_PIPELINE.py":(7410,"2344cd8b3dcaeb70dff2fdca2a8a22904ce5d12355677d3ba480a2fc8b6cdf58"),"RUN_STAGE.py":(5206,"3e49355845d2e130dc45da21dd9dfff465563331cd5f565cb9cd60f3a4109cdb"),"RUN_PAYLOAD.json":(14541,"88ddd26a73bbada56fcf2369da7619030f4f8f36701e504fe08415e640047628"),"RUNNER_FREEZE.json":(4896,"b68d3039458b1e3633ee8db38bfbbdf2a5444935034dcacbb603e1f88813030b"),"ROOT_SCIENCE_RUNNER_REVIEW_V1.json":(2137,"7ee7b258d34ed3ee3c0a47ace1932035cdaf53cf35bc17f99f1e3521dd5490f0")}
for n,(size,sha) in pins.items():assert ident(D/n)=={"bytes":size,"sha256":sha},n
assert ident(R/"PROFILE_COMPATIBILITY.json")=={"bytes":1745,"sha256":"5954355e5c15ca5fb73cdf897f6d8657681376eddfc5abc5ec333d3cc13dc421"}
assert ident(R/"EVALUATE_STDOUT.json")=={"bytes":926,"sha256":"a88c822060d892321a9152381e406e2b00e02f9b2202b2fed41a2029bceb752c"}
ev=json.loads((R/"EVALUATE_STDOUT.json").read_bytes());assert ev["ok"]
candidates=ev["result"]["candidates"];assert len(candidates)==3 and all(x["provider"]=="kaggle" and x["ready"] is False for x in candidates)
available=sorted(os.sched_getaffinity(0));load=os.getloadavg();mem=int(next(x.split()[1] for x in pathlib.Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024
assert available and mem>=1073741824 and load[0]<len(available),"current ROG resources not admitted"
route={"schema":"hepta.progress-tail-native-route-conclusion.v1","selected":"isolated_rog","binary_bytes":23773000,"binary_sha256":"cd732feaf4d8dc832e2da074b73c6af3ab1149eabea8a23882e2dfc8e47768c4","colab":"installed formal private input file/total caps do not admit the exact ELF; no submitted/denied plan claimed","kaggle_evaluation":{"path":str(R/"EVALUATE_STDOUT.json"),**ident(R/"EVALUATE_STDOUT.json"),"candidates":candidates},"root_scientific_approval":{"path":str(D/"ROOT_SCIENCE_RUNNER_REVIEW_V1.json"),**ident(D/"ROOT_SCIENCE_RUNNER_REVIEW_V1.json")},"resource_admission":{"affinity_available_count":len(available),"loadavg":list(load),"memory_available_bytes":mem},"declared_science":{"whole_tree_seconds":240,"cpu_affinity_count":1,"per_process_as_bytes":536870912},"observed_at_unix":time.time()}
with (R/"ROUTE_CONCLUSION.json").open("x") as f:json.dump(route,f,indent=2);f.write("\n")
with (D/"ACTUAL_INVOCATION_V1.json").open("x") as f:json.dump({"entry":str(D/"SCIENCE_PIPELINE.py"),"stdin_payload":str(D/"RUN_PAYLOAD.json"),"pins":{n:{"bytes":v[0],"sha256":v[1]} for n,v in pins.items()},"h_process":{"cpu_quota_percent":100,"memory_max_bytes":536870912,"timeout_seconds":330},"one_scientific_attempt":True,"cargo_or_tests":False},f,indent=2);f.write("\n")
with (D/"RUN_PAYLOAD.json").open() as stream:
 sys.stdin=stream
 runpy.run_path(str(D/"SCIENCE_PIPELINE.py"),run_name="__main__")
