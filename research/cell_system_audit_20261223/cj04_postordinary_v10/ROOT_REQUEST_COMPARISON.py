import pathlib,json,hashlib
C=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-cj04-sequence-20261223-v1")
def read(n,sha):
 b=(C/n).read_bytes();assert hashlib.sha256(b).hexdigest()==sha;return json.loads(b)
old=read("EXECUTION_REQUEST_POSTORDINARY_V8.json","fbb8bb3c1d7fdd8d9c94244ba01287a5f2e26249b6f724266285f2dc29ede113")
new=read("EXECUTION_REQUEST_POSTORDINARY_V10.json","a97ebac2eb4d59090cda007dd6ef09ec8b98bb15475a9def1ab9b0ccaebc941a")
delta={}
for k in sorted(set(old)|set(new)):
 if old.get(k)==new.get(k):continue
 if k=="runners":delta[k]={"old_count":len(old[k]),"old_changes":{a:[b,new[k].get(a)] for a,b in old[k].items() if b!=new[k].get(a)},"added":{a:b for a,b in new[k].items() if a not in old[k]}}
 elif k=="retained_static_inputs":delta[k]={"old_count":len(old[k]),"new_count":len(new[k]),"original_prefix_equal":new[k][:len(old[k])]==old[k],"added":new[k][len(old[k]):]}
 else:delta[k]={"old":old.get(k),"new":new.get(k)}
print(json.dumps({"all_changed_fields":delta,"new_cargo_native_tests":0},sort_keys=True,indent=2))
