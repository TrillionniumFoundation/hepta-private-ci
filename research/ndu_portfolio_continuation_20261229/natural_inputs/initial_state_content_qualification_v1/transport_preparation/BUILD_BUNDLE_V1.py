"""Bound source-only packing; does not import scientific modules or deserialize tensors."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import runpy
import zlib

C=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
S=C/"initial_state_content_qualification_source_v1"
T=C/"initial_state_gradient_transport_source_v1"
I=C.parent/"private-inputs/content-ndu-batch4-20261229-v1"
D=C/"execution/initial_state_gradient_cloud_environment_v1/observed_public"
ACTUAL=C/"execution/initial_state_gradient_actual_rog_v1"
PINS={'TRANSPORT_DRIVER.py': (18310, '6f0902ce539d0f34322dfd94b40f7a13c1e479c7777d3d2899fb0b9988e0b24a'), 'transport_io.py': (10904, '2bf47dedebd1878c5175ed9f1184728f3dd807d68cc7846b4e72ee5046450602'), 'PUBLIC_ENTRY_TEMPLATE.py': (948, 'd31629ff730d2dc2a632db34546f4429dfc3e660e09cd396f3fee36661284851'), 'completion_control_supervisor_v1.py': (7348, 'ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403'), 'TRANSPORT_PROTOCOL_V1_ZH.md': (4712, '5e8dc780c224f2e4b66faa0f830b34f7b514945f047aab4ab2b2215bcc24e2f2')}
METADATA={
 "SOURCE_FREEZE_V1.json":(6124,"aed7c763ffbbbb589bd2f47b21e57e364820daacc30a810ed628b611b2e9dcbb"),
 "SOURCE_LOCATIONS_V1.json":(10260,"00227ef1ff15be8e9875aea5847127b479bdbb44e5879ded5e59c7e99fb5f1e0"),
 "QUALIFICATION_CANDIDATE_V1.json":(5395,"0dd762c2017bdfe281a78679eba0f9558fdd9865f8f7a28e354c54a0acf900e6"),
 "ACTUAL_DEPENDENCIES_V1.json":(1584,"0ed4941568edf99639dafaf68200aee9430bd53dbe8681d71a1e6cff4cc67215"),
 "INPUT_BINDINGS_V1.json":(2476,"0c1c93c378337ca0e916e5164a2663bde7f1e82168dd92718b15208f68a76209")}
ROUTE={
 "INITIAL_ENVIRONMENT.json":(2819,"8d8c705b701c88f9bebd1c3063b4878a8175c8e2f4a422ace0b8bf23603f5b83"),
 "ENVIRONMENT_COMPATIBILITY_V1.json":(1145,"04d1b40f976da5d39d8025fce659faaeeaa29d369f25974a914727fc42078b8d"),
 "PUBLIC_LIFECYCLE_V1.json":(7200,"1de959ea025afccc833cb807d4d56feef3f47d60b22dd0e72be20d2217124213")}

def ident(raw):
 return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def fid(path):
 return dict(path=str(path),**ident(path.read_bytes()))
def exact(path,pin):
 if path.is_symlink() or not path.is_file() or path.stat().st_size!=pin[0]:
  raise ValueError("exact regular file: "+str(path))
 raw=path.read_bytes()
 if ident(raw)!=dict(bytes=pin[0],sha256=pin[1]):raise ValueError("identity: "+str(path))
 return raw
def write(path,raw):
 path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return fid(path)
def js(path,obj):
 return write(path,(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())

def build(destination):
 destination=Path(destination).resolve()
 if destination.exists() or destination.parent!=C/"execution" or ACTUAL.exists():
  raise ValueError("new isolated bundle and untouched actual directory required")
 sources={}
 for name,pin in METADATA.items():
  exact(S/name,pin);sources["metadata/"+name]=S/name
 freeze=json.loads((S/"SOURCE_FREEZE_V1.json").read_bytes())
 locations=json.loads((S/"SOURCE_LOCATIONS_V1.json").read_bytes())["files"]
 expected={r["relative_path"]:dict(bytes=r["bytes"],sha256=r["sha256"]) for r in freeze["files"]}
 if len(expected)!=24 or len(locations)!=24:raise ValueError("twenty-four sources")
 for row in locations:
  rel=row["relative_path"];p=Path(rel)
  if p.is_absolute() or ".." in p.parts or rel not in expected:raise ValueError("canonical source")
  pin=expected[rel];raw=exact(Path(row["source_path"]),(pin["bytes"],pin["sha256"]))
  if rel.endswith(".py"):ast.parse(raw)
  sources["science_repo/"+rel]=Path(row["source_path"])
 for name,pin in PINS.items():
  raw=exact(T/name,pin)
  if name.endswith(".py"):ast.parse(raw)
  sources["transport/"+name]=T/name
 for name,pin in ROUTE.items():
  exact(D/name,pin);sources["routing/"+name]=D/name
 original=json.loads((S/"ACTUAL_DEPENDENCIES_V1.json").read_bytes())
 scalar=original["scalar_manifest"]
 scalar_path=Path(scalar["path"])
 scalar_data=json.loads(exact(scalar_path,(scalar["bytes"],scalar["sha256"])))
 if set(scalar_data)!={"schema","files"} or len(scalar_data["files"])!=6:raise ValueError("six scalar originals")
 sources["metadata/SCALAR_DEPENDENCIES_ORIGINAL.json"]=scalar_path
 scalar_paths={}
 for role,row in sorted(scalar_data["files"].items()):
  path=Path(row["path"]);exact(path,(row["bytes"],row["sha256"]))
  name="prerequisites/scalar/"+role+".json";sources[name]=path;scalar_paths[role]=name
 binding=json.loads((S/"INPUT_BINDINGS_V1.json").read_bytes())
 if len(binding["files"])!=8 or binding["total_bytes"]!=1473682:raise ValueError("eight original input identities")
 model_inputs={};origin_paths={}
 for row in binding["files"]:
  name=row["name"]
  if Path(name).name!=name or Path(row["path"]).parent!=I:raise ValueError("fixed original input basename")
  exact(Path(row["path"]),(row["bytes"],row["sha256"]))
  model_inputs[name]=dict(bytes=row["bytes"],sha256=row["sha256"]);origin_paths[name]=Path(row["path"])
 private=dict(model_inputs);content_names={}
 for role,row in sorted(original["content_files"].items()):
  name=role+".json";path=Path(row["path"]);exact(path,(row["bytes"],row["sha256"]))
  if name in private:raise ValueError("input basename collision")
  private[name]=dict(bytes=row["bytes"],sha256=row["sha256"])
  origin_paths[name]=path;content_names[role]=name
 if len(private)!=12 or any(v["bytes"]>4*1024*1024 for v in private.values()):raise ValueError("inbound per-file cap")
 total=sum(v["bytes"] for v in private.values())
 if total>8*1024*1024:raise ValueError("inbound sum cap")
 destination.mkdir(mode=0o700)
 flat=destination/"private_inputs";flat.mkdir(mode=0o700)
 for name,row in private.items():
  write(flat/name,exact(origin_paths[name],(row["bytes"],row["sha256"])))
  exact(flat/name,(row["bytes"],row["sha256"]))
 originals_id=js(destination/"ORIGINAL_INPUT_IDENTITIES.json",
  dict(schema="hepta.initial-content-original-input-identities.v1",
   original_model_inputs=binding,original_actual_dependencies=original,
   original_scalar_manifest=scalar_data,flat_copies={n:fid(flat/n) for n in sorted(private)},
   original_file_contents_modified=False,model_input_count=8,prior_public_evidence_input_count=4,
   source_only_model_calls=0,tensor_deserializations=0))
 sources["metadata/ORIGINAL_INPUT_IDENTITIES.json"]=destination/"ORIGINAL_INPUT_IDENTITIES.json"
 # Only this pure-stdlib transport inventory module is evaluated; no scientific import.
 inventory=runpy.run_path(str(T/"transport_io.py"))
 public=list(inventory["PUBLIC_NAMES"]);private_names=list(inventory["PRIVATE_NAMES"])
 if len(public)!=24 or len(private_names)!=104:raise ValueError("source-derived artifact inventory")
 counts=dict(model_forwards=54,autograd_grad_calls=14,implicit_forward_calls=54,implicit_backward_calls=4,
  scalar_iterations=4320,local_direction_checks=16,terminal_direction_checks=16,negative_interface_checks=35,
  initializer_parameter_perturbations=32,original_model_parameter_perturbations=0,
  native_calls=0,training_updates=0,initial_head_training_updates=0,counts_match=True,
  actual_forward_counts=json.loads((S/"QUALIFICATION_CANDIDATE_V1.json").read_bytes())["expected_counts"])
 run=dict(schema="hepta.initial-content-run-freeze.v1",status="FROZEN_PENDING_ROOT_TRANSPORT_REVIEW",
  scientific_freeze=fid(S/"SOURCE_FREEZE_V1.json"),source_locations=fid(S/"SOURCE_LOCATIONS_V1.json"),
  scientific_candidate=fid(S/"QUALIFICATION_CANDIDATE_V1.json"),
  original_actual_dependencies=fid(S/"ACTUAL_DEPENDENCIES_V1.json"),original_scalar_manifest=fid(scalar_path),
  scalar_originals=scalar_data["files"],content_originals=original["content_files"],
  original_input_binding=fid(S/"INPUT_BINDINGS_V1.json"),input_copy_receipt=originals_id,
  original_model_input_directory=str(I),formal_input_count=12,model_input_count=8,
  extra_inputs_are_four_previously_public_JSON_not_new_samples=True,inputs=private,
  resources=dict(cpu_affinity=1,torch_threads=1,interop_threads=1,
   per_process_as_bytes=17179869184,internal_seconds=180,scientific_tree_seconds=240,
   H_timeout_seconds=600,H_requested_memory_bytes=2147483648,aggregate_cap_required=False,
   aggregate_cap_needs_actual_independent_observation=True),
  expected_torch_version="2.9.1+cpu",expected_cuda_version=None,expected_counts=counts,
  two_level_execution_manifests_change_paths_only=True,expected_public_results=public,
  optional_public_results=list(inventory["OPTIONAL_PUBLIC_NAMES"]),
  expected_private_tensor_names=private_names,private_groups=inventory["PRIVATE_GROUPS"],
  private_tensor_count=104,old_38_tensor_inventory_not_reused=True,
  archive_original_group_count=19,delivery_manifest="initial_gradient_work/artifacts/initial_gradient_artifact_manifest.json",
  single_delivery_cap_bytes=4*1024*1024,total_delivery_cap_bytes=96*1024*1024,byte_part_size=2*1024*1024,
  original_ZIPs_retained_outside_delivery_directory=True,
  part_count_determined_from_actual_byte_sizes_not_additional_scientific_jobs=True,
  weak_signal_exit1_preserves_full_results_and_scientific_passed_false=True,
  partial_failure_outputs_retained=True,artifact_io_only_after_supervisor_ECHILD=True,
  transport_sources={n:fid(T/n) for n in PINS},source_only_builder=fid(Path(__file__)),
  fresh_official_environment_evidence={n:fid(D/n) for n in ROUTE},
  selected_route="ROG after owned official observer completed and released with incompatible Torch2.14.1+cpu",
  cloud_scientific_execution_count=0,scientific_execution_attempts_allowed=1,
  original_scientific_sources_or_models_modified=False,automatic_scientific_retry=False)
 run_id=js(destination/"RUN_FREEZE_V1.json",run)
 sources["metadata/RUN_FREEZE_V1.json"]=destination/"RUN_FREEZE_V1.json"
 packet=dict(schema="hepta.initial-content-transport-packet.v1",sources={},source_count=len(sources),
  scientific_freeze_path="metadata/SOURCE_FREEZE_V1.json",
  scientific_freeze_identity=dict(bytes=METADATA["SOURCE_FREEZE_V1.json"][0],sha256=METADATA["SOURCE_FREEZE_V1.json"][1]),
  original_dependency_manifest="metadata/ACTUAL_DEPENDENCIES_V1.json",
  original_scalar_manifest="metadata/SCALAR_DEPENDENCIES_ORIGINAL.json",
  scalar_dependency_paths=scalar_paths,content_dependency_input_names=content_names,
  private_inputs=private,model_input_names=sorted(model_inputs),
  input_manifest_sha256=binding["input_manifest_sha256"],
  rog_private_input_directory=str(flat),expected_report_counts=counts)
 for name,path in sorted(sources.items()):
  raw=path.read_bytes()
  if len(raw)>256*1024:raise ValueError("packet member cap")
  packet["sources"][name]=dict(identity=ident(raw),compressed_b85=base64.b85encode(zlib.compress(raw,9)).decode())
 packet_raw=(json.dumps(packet,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 if len(packet_raw)>2*1024*1024 or len(sources)>64:raise ValueError("packet cap")
 packet_id=write(destination/"PACKET.json",packet_raw)
 driver=(T/"TRANSPORT_DRIVER.py").read_bytes();helper=(T/"transport_io.py").read_bytes()
 source=(T/"PUBLIC_ENTRY_TEMPLATE.py").read_text()
 replacements=dict(__DRIVER_B64__=base64.b64encode(driver).decode(),
  __HELPER_B64__=base64.b64encode(helper).decode(),
  __PACKET_B85__=base64.b85encode(zlib.compress(packet_raw,9)).decode(),
  __DRIVER_SHA__=ident(driver)["sha256"],__HELPER_SHA__=ident(helper)["sha256"],__PACKET_SHA__=ident(packet_raw)["sha256"])
 for key,value in replacements.items():source=source.replace(key,value)
 raw=source.encode();ast.parse(raw)
 if len(raw)>512*1024 or any(key in source for key in replacements):raise ValueError("ROG source cap or substitution")
 source_id=write(destination/"source.py",raw)
 route_id=js(destination/"PRIVATE_INPUT_MANIFEST.json",
  dict(schema="hepta-private-input-manifest-v1",owning_task="ndu-initial-gradient-ca8ebade3ce1-v1",
   is_private=True,license_name="MIT-Fashion-MNIST_CC-BY-SA-4.0-FSDD_private-checkpoints_public-reviews",
   total_bytes=total,files=[dict(name=n,path=str(flat/n),**row) for n,row in sorted(private.items())]))
 compatibility=js(destination/"BUNDLE_ROUTE_COMPATIBILITY.json",dict(
  schema="hepta.initial-content-bundle-route-review.v1",actual_serialized_source=source_id,
  official_source_cap_bytes=262144,within_official_source_cap=len(raw)<=262144,
  actual_input_count=len(private),official_input_count_cap=16,actual_input_bytes=total,
  official_input_total_cap_bytes=8388608,all_inputs_within_per_file_cap=True,
  scientific_cloud_route_rejected_by_observed_version=True,official_environment_observation=fid(D/"INITIAL_ENVIRONMENT.json"),
  safe_owned_lifecycle=fid(D/"PUBLIC_LIFECYCLE_V1.json"),scientific_allocation_performed=False,
  actual_output_sizes_and_count_not_yet_observed=True,no_cloud_artifact_count_claim=True,
  selected_route="authorized_ROG",models_executed=0))
 prior_run=json.loads(Path(scalar_data["files"]["implicit_run"]["path"]).read_bytes())
 interpreter=prior_run["command"][0]
 if not Path(interpreter).is_absolute():raise ValueError("pinned original interpreter")
 invocation=js(destination/"ROG_INVOCATION_CANDIDATE_V1.json",dict(host="rog",executable=interpreter,
  args=["-B",str(destination/"source.py")],cwd=str(ACTUAL),
  env=dict(PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",
   OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="",HEPTA_PRIVATE_INPUT_ROOT=str(flat)),
  cpu_quota_percent=100,memory_max_bytes=2147483648,timeout_seconds=600,nice=10,
  idempotency_key="ndu-initial-gradient-actual-rog-ca8ebade3ce1-v1"))
 freeze_id=js(destination/"SOURCE_FREEZE.json",dict(schema="hepta.initial-content-bundle-freeze.v1",
  source=source_id,packet=packet_id,run=run_id,input_manifest=route_id,invocation=invocation,
  bundle_route=compatibility,source_files={n:dict(original_path=str(p),**ident(p.read_bytes())) for n,p in sorted(sources.items())},
  science_sources=24,packet_sources=len(sources),input_count=12,input_bytes=total,
  scientific_imports=0,model_calls=0,tensor_deserializations=0,actual_directory_created=False))
 result=dict(schema="hepta.initial-content-transport-candidate.v1",status="SOURCE_ONLY_PENDING_ROOT_FINAL_REVIEW",
  transport_directory=str(T),bundle_directory=str(destination),source=source_id,packet=packet_id,run=run_id,
  source_freeze=freeze_id,private_manifest=route_id,invocation=invocation,route=compatibility,
  scientific_source_count=24,packet_source_count=len(sources),input_file_count=12,input_bytes=total,
  expected_private_tensors=104,expected_public_results=24,model_calls=0,native_calls=0,training_updates=0,
  scientific_imports=0,transport_stdlib_inventory_only_evaluated=True,actual_directory_created=False)
 candidate_id=js(T/"TRANSPORT_CANDIDATE_V1.json",result)
 for name,row in packet["sources"].items():
  unpacked=zlib.decompress(base64.b85decode(row["compressed_b85"]))
  if ident(unpacked)!=row["identity"] or unpacked!=sources[name].read_bytes():raise ValueError("packet exact roundtrip")
 for name,pin in private.items():exact(flat/name,(pin["bytes"],pin["sha256"]))
 result["candidate"]=candidate_id
 js(T/"MATERIALIZATION_RECEIPT_V1.json",result)
 print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
 parser=argparse.ArgumentParser();parser.add_argument("--destination",required=True)
 build(parser.parse_args().destination)
