"""Metadata/source preparation only. No probe import, request, or scientific call."""
import ast, base64, hashlib, json
from pathlib import Path
HERE=Path(__file__).resolve().parent
THETA=HERE.parent
def pin(b): return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def write(name,obj):
    b=(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode()
    with (HERE/name).open("xb") as f:f.write(b)
    return b
source=(HERE/"inspect_index.DRAFT.py").read_bytes()
ast.parse(source)
lape_path=THETA/"official_source/src/theta/lape.py"
joint_path=THETA.parent/"stop_decoder_geometry/source/joint_deploy.py"
lape=lape_path.read_bytes();joint=joint_path.read_bytes()
assert pin(lape)==dict(bytes=3595,sha256="46190bc89de48f5652969455ed5576fb031ead733664bc0e9166223e9c2a51d0")
assert pin(joint)==dict(bytes=4445,sha256="c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26")
event="wsp0b80-theta-lape-index-membership-v1"
queries=[
 dict(key="w1",shape=[48,85],lookup="name: w1, shape: (48, 85)"),
 dict(key="b1",shape=[48],lookup="name: b1, shape: (48,)"),
 dict(key="w2",shape=[4,48],lookup="name: w2, shape: (4, 48)"),
 dict(key="b2",shape=[4],lookup="name: b2, shape: (4,)")]
binding=dict(schema="hepta.theta.lape-index-input-binding.v1",
 public_index=dict(repository="weightspacelabs/theta-200M",
 revision="f7e7f518f777035b8cb0dedf835603145c3caedf",path="preprocessing/lape_index.json",
 url="https://huggingface.co/weightspacelabs/theta-200M/resolve/f7e7f518f777035b8cb0dedf835603145c3caedf/preprocessing/lape_index.json",
 bytes=117610114,sha256="b654ac413a57ae8324119bc1677ed066efb83c6dc8bc9f43325d25a91784d535"),
 queries=queries,source_binding=dict(
 official_theta_git_commit="e389fc60f3961e72bec04a58a647c07d8971f879",
 official_lape=dict(path=str(lape_path),**pin(lape),
 observations=["exact key and tuple shape","decoded JSON-array strings; dict last-row-wins","missing rejects; no zero/random fallback"]),
 original_neuron=dict(path=str(joint_path),**pin(joint),
 observations=["head_dimensions [85,48,4]","predict keys lowercase w1,b1,w2,b2","no checkpoint values read"]),
 scope="Only the four existing network keys; no aliases or full renewal-policy coverage claimed"),
 evidence={name:pin((HERE/"evidence"/name).read_bytes()) for name in
 ["theta_core_lookup_3.json","theta_hf_tree.json","theta_hf_files.json"]},
 prior_full_index_download=False,
 expected_SHA_origin="Official LFS pointer observed with fixed repository-head identity; full bytes not yet verified")
binding_raw=write("INPUT_BINDING.json",binding)
limits=dict(cpu_soft_seconds=12,cpu_hard_seconds=13,python_wall_seconds=90,
 address_space_bytes=134217728,file_bytes=32768,output_bytes=131072,nofile=32,
 block_bytes=65536,pending_string_characters=8192,index_entries=2000000,
 redirect_requests=4,redirect_location_characters=8192,socket_timeout_seconds=15)
protocol=dict(schema="hepta.theta.lape-index-protocol.v1",status="DRAFT_NOT_EXECUTED",
 event=event,source=pin(source),input=pin(binding_raw),limits=limits,
 execution_authorized=False,purpose="Full fixed official LAPE-index exact four-key membership",
 route=dict(host="rog",executable="/usr/bin/python3",argv_prefix=["-I","-S","-B","-c"],
 uid=1000,cwd="/home/qian-qi",nice=19,cpu_quota_percent=25,memory_max_bytes=201326592,
 timeout_seconds=100,
 scope="H cgroup requested; Python independently enforces one CPU affinity and RLIMIT CPU/AS/FSIZE/NOFILE",
 scheduling="ROOT review before dispatch; defer behind the already frozen fresh512 event"),
 once=dict(root="/home/qian-qi/"+event,create_only=True,explicit_GETs=1,
 maximum_redirect_GETs=4,application_retries=0,new_keys_after_failure=False,
 UNKNOWN="Reconcile only exact original H identity; no re-launch, other revision, or alternate query"),
 acceptance=["actual -c source and control hashes",
 "HTTP200 identity encoding; exact Content-Length if present",
 "117610114 body bytes, EOF, complete SHA",
 "complete UTF8 JSON string-array within fixed caps",
 "only then final membership and missing keys; duplicates follow official last row",
 "six files fsync plus output and parent directories; original durable0 and postflush CPU/wall"],
 retained=dict(files=["SOURCE.py","PROTOCOL.json","INPUT_BINDING.json","START.json","RESULT.json","OUTPUT_MANIFEST.json"],
 file_limit=32768,total_prewrite_limit=131072,index_body_saved=False,
 failed_prefix_counts_and_matches=True,failed_missing_keys=None,signed_redirect_URLs_omitted=True,
 hard_termination_can_leave_partial_metadata=True),
 zero_scope=dict(weights=0,LAPE_vectors=0,HF_token_reads=0,embedding_API=0,target_payload_reads=0,
 Torch_imports=0,model_calls=0,candidate_changes=0,scientific_qualification=False,neural_roundtrip=False),
 measurements=dict(CPU="whole-process snapshots before RESULT and after fsync; postflush gate and durable0 required",
 wall="Python main guard; H supervisor separately covers whole event",
 network="body only; HTTP/TLS/DNS/transport overhead excluded",
 identity="only complete successful event permits absence claim"))
protocol_raw=write("PROTOCOL_DRAFT.json",protocol)
request=dict(host="rog",executable="/usr/bin/python3",
 args=["-I","-S","-B","-c",source.decode(),base64.b64encode(protocol_raw).decode(),
 base64.b64encode(binding_raw).decode(),hashlib.sha256(protocol_raw).hexdigest()],
 idempotency_key=event,cwd="/home/qian-qi",cpu_quota_percent=25,memory_max_bytes=201326592,
 nice=19,timeout_seconds=100)
request_raw=write("H_REQUEST_DRAFT.json",request)
index=dict(preparation_only=True,target_imports=0,network_requests=0,model_calls=0,
 source=pin(source),input=pin(binding_raw),protocol=pin(protocol_raw),draft_request=pin(request_raw),
 files=[dict(path=name,**pin((HERE/name).read_bytes())) for name in
 ["inspect_index.DRAFT.py","INPUT_BINDING.json","PROTOCOL_DRAFT.json","H_REQUEST_DRAFT.json","prepare_metadata.py"]])
write("REVIEW_INDEX.json",index)
print(json.dumps(index,sort_keys=True))

