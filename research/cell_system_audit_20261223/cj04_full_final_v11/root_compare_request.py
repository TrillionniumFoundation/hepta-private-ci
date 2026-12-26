import pathlib,json,hashlib
C=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-cj04-sequence-20261223-v1")
def read(name,sha):
 b=(C/name).read_bytes();assert hashlib.sha256(b).hexdigest()==sha;return json.loads(b)
old=read("EXECUTION_REQUEST_FULL_V9.json","6f706716df9649d86f0f4e9434ad00b612ba951095a4682ac687d14d2962e6a5")
new=read("EXECUTION_REQUEST_FULL_V11.json","ce8844c6839e6448265c887c9b75c5e5fde999fa0930903ac91adee136781c00")
changes=[k for k in sorted(set(old)|set(new)) if old.get(k)!=new.get(k)]
assert set(changes)=={"request_revision","ordinary_stage","runners","retained_static_inputs","last_full_interruption"}
assert all(new["runners"][k]==v for k,v in old["runners"].items())
assert set(new["runners"])-set(old["runners"])=={"run_ordinary_full_final_v11.py"}
assert new["retained_static_inputs"][:len(old["retained_static_inputs"])]==old["retained_static_inputs"]
out={"status":"PASS_STATIC_COMPARE","changed":changes,"old_helpers":len(old["runners"]),"unchanged_static_prefix":len(old["retained_static_inputs"]),"new_driver":new["runners"]["run_ordinary_full_final_v11.py"],"added_static":new["retained_static_inputs"][len(old["retained_static_inputs"]):],"stage":new["ordinary_stage"],"revision":new["request_revision"],"last_full_interruption":new["last_full_interruption"],"models_or_candidate_imports":0}
print(json.dumps(out,indent=2,sort_keys=True))
