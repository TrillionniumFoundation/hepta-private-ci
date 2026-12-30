from pathlib import Path
import base64,hashlib,json,os,sys,zlib
p=json.load(sys.stdin);C=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229");T=C/"shared_capture_joint_transport_source_v1";B=C/"execution/shared_capture_joint_bundle_v1";A=Path(p["cwd"])
assert not A.exists(),"actual directory already exists"
def ident(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def exact(path,pin):
 q=Path(path);assert q.is_file() and not q.is_symlink();b=q.read_bytes()
 assert ident(b)=={k:pin[k] for k in ("bytes","sha256")},str(q);return b
runraw=exact(B/"RUN_FREEZE_V1.json",dict(bytes=17423,sha256="c4bafcafc81a4a678cc109305ebff0b7539a25f776b8f5322b13fbda170eaceb"))
run=json.loads(runraw);entry=exact(B/"source.py",run["source"]);packetraw=exact(B/"PACKET.json",run["packet"]);packet=json.loads(packetraw)
sources={}
for name,row in packet["sources"].items():
 raw=zlib.decompress(base64.b85decode(row["compressed_b85"]))
 assert ident(raw)==row["identity"]==run["packet_members"][name]
 sources[name]=raw
assert len(sources)==56
science=json.loads(sources["metadata/SOURCE_FREEZE_V1.json"])["files"]
assert len(science)==41
for name,row in science.items():assert ident(sources["science_repo/"+name])==row
sub=dict(DRIVER_B64=base64.b64encode(sources["transport/TRANSPORT_DRIVER.py"]).decode(),HELPER_B64=base64.b64encode(sources["transport/transport_io.py"]).decode(),
 PACKET_B85=base64.b85encode(zlib.compress(packetraw,9)).decode(),DRIVER_SHA=ident(sources["transport/TRANSPORT_DRIVER.py"])["sha256"],
 HELPER_SHA=ident(sources["transport/transport_io.py"])["sha256"],PACKET_SHA=ident(packetraw)["sha256"])
render=sources["transport/PUBLIC_ENTRY_TEMPLATE.py"].decode()
for k,v in sub.items():render=render.replace("__"+k+"__",v)
assert render.encode()==entry
inputs=json.loads(sources["transport/INPUT_IDENTITIES_V1.json"])["files"]
for row in inputs:
 exact(row["path"],row);exact(B/"private_inputs"/row["name"],row)
assert len(inputs)==11 and sum(r["bytes"] for r in inputs)==346030
D=T/"runtime_preflight_v1";D.mkdir(mode=0o700,exist_ok=False)
def write(name,value):
 raw=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
 with (D/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return dict(path=str(D/name),**ident(raw))
route_pins=[
 dict(path=str(C/"compute_environment_capability_audit_v1/REVIEW.json"),bytes=7141,sha256="fa4cb5222d059c264fbea3eba115bce25f1236048f077b88b3cb15dd789cb7ca"),
 dict(path=str(C/"execution/initial_state_gradient_cloud_environment_v1/observed_public/INITIAL_ENVIRONMENT.json"),bytes=2819,sha256="8d8c705b701c88f9bebd1c3063b4878a8175c8e2f4a422ace0b8bf23603f5b83")]
for row in route_pins:exact(row["path"],row)
route=write("ROUTE_COMPATIBILITY_V1.json",dict(schema="hepta.shared-capture-route-compatibility.v1",required_torch="2.9.1+cpu",
 prior_official_observation_torch="2.14.1+cpu",prior_observation_is_not_current_readiness=True,
 new_provider_admission_attempts=0,new_environment_observers=0,science_executions=0,
 capability_audit_has_no_generic_version_selector=True,source_bound_owned_profile_not_reused=True,
 fallback_proposed="Existing read-only ROG Torch environment with exact child version gate; fixed science unchanged.",
 aggregate_not_inferred_from_AS_or_H_request=True,evidence=route_pins))
i=write("ROG_INVOCATION_V1.json",p)
r=write("PREFLIGHT_V1.json",dict(all_passed=True,source=run["source"],run_freeze=ident(runraw),packet=run["packet"],
 public_member_count=56,private_input_count=11,private_input_bytes=346030,all_original_and_staged_input_bytes_exact=True,
 actual_directory_absent=True,exact_entry_rendered=True,scientific_invocations=0,model_imports=0,
 cgroup_is_not_observed_by_this_source_only_preflight=True,invocation=i,route=route))
print(json.dumps(dict(all_passed=True,invocation=i,preflight=r)))
