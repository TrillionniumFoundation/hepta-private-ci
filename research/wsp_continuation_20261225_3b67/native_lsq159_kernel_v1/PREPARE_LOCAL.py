import ast,hashlib,json,os,sys,types
from pathlib import Path
root=Path(__file__).resolve().parent
def pin(raw): return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
expected={"BASE_GENERATOR.py":{"bytes":16108,"sha256":"5cc8fa85cc17da8da8d2fc459f600e6376d1df13b970bf063c6d4c8165e251b5"},"DIVISION_GENERATOR.py":{"bytes":6523,"sha256":"30ac98a8556e854afba928ddc29a1aa057a548a5ee9f3e924c001546779557ba"}}
before={}
for name in ["BASE_GENERATOR.py","DIVISION_GENERATOR.py","BUILD_LDL159.py"]:
 raw=(root/name).read_bytes();before[name]=pin(raw);ast.parse(raw,filename=name)
 if name in expected: assert before[name]==expected[name]
module=types.ModuleType("local_ldl159_emitter");module.__file__=str(root/"BUILD_LDL159.py")
exec(compile((root/"BUILD_LDL159.py").read_bytes(),module.__file__,"exec"),module.__dict__)
hia=module.build().encode()
with (root/"LDL159.hia").open("xb") as f:f.write(hia);f.flush();os.fsync(f.fileno())
assert (root/"LDL159.hia").read_bytes()==hia
for name,ident in before.items(): assert pin((root/name).read_bytes())==ident
result={"schema":"hepta.ldl159.local-emission.v1","source_files":before,"HIA":pin(hia),"functions":hia.count(b"\nfn "),"lines":hia.count(b"\n"),"source_emissions":1,"Hepta_compile_or_verify":0,"RN":0,"Core":0,"native":0,"matrices":0,"models":0,"Rog_preparation_attempt":"unconfirmed after transport error; no inference about remote execution","source_before_after_equal":True}
raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
with (root/"EMISSION_RECEIPT.local.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps(result,sort_keys=True))
