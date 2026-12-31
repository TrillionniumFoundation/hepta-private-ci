import hashlib,io,json,tarfile,time
from pathlib import Path
cpu=time.process_time();sha=lambda b:hashlib.sha256(b).hexdigest()
d=Path("/tmp/hia-fullgram-restore-r1/full_gram_candidate")
p=Path("/tmp/hia-fullgram-bundle-r1/PFT_HIA_Full_Gram_ROG_actual_20261231.private.tar.gz")
raw=p.read_bytes();assert len(raw)==69910 and sha(raw)=="e417e8626c84d6e28034afae4d3ebaea7f0675cd557b6288c3b5786dee7c260b"
pr=(d/"reference_payload.private.json").read_bytes()
assert len(pr)==111267 and sha(pr)=="7850c3846593ea1512b0412c5e928be88abe64a156dbab521df105a2fd276e3b"
payload=json.loads(pr)
with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as t:
 ms=t.getmembers();assert all(x.isfile() for x in ms) and len({x.name for x in ms})==len(ms)
 files={x.name:t.extractfile(x).read() for x in ms}
manifest=json.loads(files["PHASE_MEMBERS.private.json"])
assert set(files)=={"PHASE_MEMBERS.private.json"}|{x["path"] for x in manifest["members"]}
for x in manifest["members"]:assert len(files[x["path"]])==x["bytes"] and sha(files[x["path"]])==x["sha256"]
b="full_gram_candidate/";a=b+"run/actual/"
r=json.loads(files[a+"result.private.json"]);term=json.loads(files[a+"terminal.private.json"])
cost=json.loads(files[b+"observers/rog_actual_r1/COST.private.json"])
protocol=json.loads(files[b+"protocol.private.json"]);ph=sha(files[b+"protocol.private.json"])
assert all(x["protocol_sha256"]==ph for x in (r,term,cost))
assert r["status"]=="HIA_FULL_GRAM_EXISTING_LIFTED_RECORDS_MATCHED" and len(r["cases"])==4
assert term["terminal_confirmed"] and not term["timed_out"] and term["remaining_live_owned_members"]==[]
assert term["exit_code"]==term["unique_reap_returncode"]==cost["exit_code"]==0
assert term["result_identity"]=={"bytes":len(files[a+"result.private.json"]),"sha256":sha(files[a+"result.private.json"])}
checks=[];prefixes={}
for case in r["cases"]:
 parent=payload["parents"][case["parent"]];entries=parent["upper_triangle"]
 assert [(x[0],x[1]) for x in entries]==[(i,j) for i in range(33) for j in range(i,33)]
 signs=[];digits=[]
 for _,_,s,ds in entries:
  assert s in (-1,0,1) and len(ds)==6 and all(type(v) is int and 0<=v<(1<<31) for v in ds)
  assert (s==0)==all(v==0 for v in ds)
  signs.append(s.to_bytes(8,"little",signed=True));digits.extend(v.to_bytes(8,"little") for v in ds)
 expected=b"".join(signs+digits);assert len(expected)==31416
 workspace=files[a+case["workspace_artifact"]["path"]]
 assert len(workspace)==33680 and sha(workspace)==case["workspace_artifact"]["sha256"]
 assert workspace[:31416]==expected and sha(expected)==case["canonical_prefix_sha256"]
 assert case["pass"] and case["returned_u64_hex"]=="0000000000000000" and case["ABI_status"]==case["Core_status"]==0
 m=case["rows"];assert m in (28,32) and case["zero_padding_rows"]==m-28
 weights=[int(x) for x in parent["integer_weights"]]+[0]*(m-28)
 rows=[[int(x) for x in row] for row in parent["signed_augmented_rows"]]+[[0]*33 for _ in range(m-28)]
 words=[m,33]+weights+[x&((1<<64)-1) for row in rows for x in row]
 source=b"".join(v.to_bytes(8,"little") for v in words)
 incoming=bytearray(b"\xd3"*16+b"\xcc"*33696+b"\xe7"*16)
 incoming[16:16+len(source)]=source
 outgoing=b"\xd3"*16+workspace+b"\xa5"*16+b"\xe7"*16
 assert sha(incoming)==case["input_allocation_sha256"] and sha(outgoing)==case["output_allocation_sha256"]
 prefixes[(case["parent"],m)]=expected
 checks.append({"name":case["name"],"canonical_entries_compared":561,"canonical_bytes_compared":31416,
 "prefix_sha256":sha(expected),"workspace_sha256":sha(workspace),"allocation_hashes_reconstructed":True})
for parent in payload["parents"]:assert prefixes[(parent,28)]==prefixes[(parent,32)]
sources=[]
for name in ("run_full_gram.py","make_full_fixtures.py","observe_full_phase.py"):
 data=(d/name).read_bytes();pin=next(x for x in protocol["inputs"] if x["path"]==b+name)
 assert len(data)==pin["bytes"] and sha(data)==pin["sha256"];sources.append(pin)
result={"schema":"pft.hia-full-gram-independent-artifact-peer.v1","status":"FOUR_CANONICAL_PREFIXES_EXACTLY_MATCH",
 "archive_parser_uses_verified_bytes":True,"previous_peer_result_sha256":"a18b24c5ccd5eb83b33a93a4809ffc488796e6986515c0b074563fa295735ec5","archive_sha256":sha(raw),"payload_sha256":sha(pr),"archive_members_verified":len(manifest["members"]),
 "result_sha256":sha(files[a+"result.private.json"]),"protocol_sha256":ph,
 "source_identities_read":sources,"cases":checks,"padding_invariance_canonical_only":True,
 "independent_native_calls":0,"independent_Gram_recomputations":0,"independent_model_forwards":0,
 "review_cpu_seconds":time.process_time()-cpu,"observed_outer_actual_cpu_seconds":cost["children_cpu_seconds"]["total_delta"],
 "scope":["Read-only comparison against old payload; no new Gram products",
 "Only 31416 canonical bytes; 2264 scratch bytes excluded",
 "Raw full allocations not separately retained; reconstructed expected hashes agree with saved observations",
 "This peer read actual archive only; it did not reread all 48 synthetic raw artifacts",
 "Address-wrap and partial-overlap remain explicitly untested",
 "No backend-refinement proof, Typed admission replacement, or physical multiworker claim"]}
data=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
out=d/"ACTUAL_ARTIFACT_PEER_v2.json"
with out.open("xb") as f:f.write(data)
print(json.dumps({"path":str(out),"bytes":len(data),"sha256":sha(data),"result":result}))
