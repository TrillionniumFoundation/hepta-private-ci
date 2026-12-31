import hashlib,json,os,resource,stat,sys
resource.setrlimit(resource.RLIMIT_CPU,(8,9))
resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
p="/home/qian/hepta-hia-release-e8e4620c-270d-r3/binary-readiness-v1/ordinary-stdio/workspace/c072-native-checkpoint-chain-20261230/tools_list.response.json"
fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
with os.fdopen(fd,"rb") as f:
 st=os.fstat(f.fileno())
 if not stat.S_ISREG(st.st_mode) or st.st_size!=1942180:raise RuntimeError("retained catalogue size/type mismatch")
 b=f.read(1942181)
sha=hashlib.sha256(b).hexdigest()
if sha!="d601fb764781310b752f9dc4b931a9a4842306fffafe573589a220a6bc164731":raise RuntimeError("retained catalogue SHA mismatch")
d=json.loads(b)
if "error" in d or "result" not in d:raise RuntimeError("not a successful catalogue")
ts={t["name"]:t for t in d["result"]["tools"]}
selected={n:ts[n] for n in ["weight_guarded_linear_patch"] if n in ts}
out={"schema":"hepta.retained-native-quality-route-catalogue-audit.v1","path":p,"bytes":len(b),"sha256":sha,"tool_count":len(ts),"weight_tools":sorted(n for n in ts if n.startswith("weight_")),"guarded_linear":selected,"scope":"Read previous source-pinned stdio tools/list bytes only; no Runtime or model execution"}
encoded=json.dumps(out,sort_keys=True)
if len(encoded.encode())>15000:raise RuntimeError("bounded observation exceeded")
print(encoded)
