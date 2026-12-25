import pathlib,json,hashlib
C=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-cj04-sequence-20261223-v1")
def read(n,sha):
 b=(C/n).read_bytes();assert hashlib.sha256(b).hexdigest()==sha;return json.loads(b)
old=read("EXECUTION_REQUEST_V7.json","97a14617b79faca085fdc977b9b8f3ae8e5adb4ed510858631ece57ab2de14fd")
new=read("EXECUTION_REQUEST_FULL_V9.json","6f706716df9649d86f0f4e9434ad00b612ba951095a4682ac687d14d2962e6a5")
changed=[k for k in sorted(set(old)|set(new)) if old.get(k)!=new.get(k)]
out={"old_request_keys":sorted(old),"changed":changed,"old_static_count":len(old["retained_static_inputs"]),"new_static_count":len(new["retained_static_inputs"]),"original_static_prefix_equal":new["retained_static_inputs"][:len(old["retained_static_inputs"])]==old["retained_static_inputs"],"original_runner_count":len(old["runners"]),"old_runner_changes":{k:[v,new["runners"].get(k)] for k,v in old["runners"].items() if new["runners"].get(k)!=v},"added_runners":{k:v for k,v in new["runners"].items() if k not in old["runners"]},"added_static":new["retained_static_inputs"][len(old["retained_static_inputs"]):],"full_continuation":new["full_continuation"],"changed_other":{k:[old.get(k),new.get(k)] for k in changed if k not in ("runners","retained_static_inputs","full_continuation")},"new_test_or_import":0}
print(json.dumps(out,sort_keys=True,indent=2))
