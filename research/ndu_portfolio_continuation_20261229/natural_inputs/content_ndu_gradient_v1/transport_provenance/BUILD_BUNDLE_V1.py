"""Source/identity packing only: no candidate imports, Torch, media decoding or execution."""
import argparse,ast,base64,hashlib,json,os,zlib
from pathlib import Path
C=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
S1=C/"content_ndu_gradient_qualification_source_v1"
S2=C/"content_ndu_gradient_qualification_source_v2"
T=C/"content_ndu_gradient_transport_source_v1"
I=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/content-ndu-batch4-20261229-v1")
META={
 "SOURCE_FREEZE_V2.json":(3391,"c1f49eea407b7da4b44d3ce1bf57f8ca247a9c938f3b00a1762178b73ae86761"),
 "SOURCE_LOCATIONS_V2.json":(6002,"b4658a78caeee84d69304a8f56195f12ae3edb7bb111a5e545aa986c1dc42fce"),
 "QUALIFICATION_CANDIDATE_V2.json":(9041,"7e7fa51be8cdf76386dfae2289c37ed9606638cc4c3f3d699f3ad7d984dcce85")}
PINS={
 "TRANSPORT_DRIVER.py":(14518,"1574133d0c51d423cd1676022608c9c24f7f95d0f2ddd0a49241418012d55c7b"),
 "transport_io.py":(7396,"b84e4e48d3d98eeaafe97d1476e01bc11d037e21f627dd38353d2756a4ecec50"),
 "PUBLIC_ENTRY_TEMPLATE.py":(948,"2db8deacfe1fe4730447832d4016d8ef0454ea205b4162e579ac7106e773b58a"),
 "TRANSPORT_PROTOCOL_V1_ZH.md":(5155,"09e82e7156345d22c0205fbd8e72095191862660ff41f123db203bdf5be9198f"),
 "completion_control_supervisor_v1.py":(7348,"ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403")}
def ident(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def fid(path):return dict(path=str(path),**ident(path.read_bytes()))
def exact(path,pin):
 if path.is_symlink() or not path.is_file() or path.stat().st_size!=pin[0]:raise ValueError("regular exact file")
 raw=path.read_bytes()
 if ident(raw)!=dict(bytes=pin[0],sha256=pin[1]):raise ValueError("identity: "+str(path))
 return raw
def write(path,raw):
 with path.open("xb") as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
 return fid(path)
def js(path,obj):return write(path,(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def build(destination):
 destination=Path(destination).resolve()
 if destination.exists() or destination.parent!=C/"execution":raise ValueError("new isolated bundle")
 sources={}
 for name,pin in META.items():
  exact(S2/name,pin);sources["metadata/"+name]=S2/name
 freeze=json.loads((S2/"SOURCE_FREEZE_V2.json").read_bytes())
 locations=json.loads((S2/"SOURCE_LOCATIONS_V2.json").read_bytes())["files"]
 expected={r["relative_path"]:dict(bytes=r["bytes"],sha256=r["sha256"]) for r in freeze["files"]}
 if len(expected)!=14 or len(locations)!=14:raise ValueError("fourteen scientific sources")
 for row in locations:
  relative=row["relative_path"]
  if Path(relative).is_absolute() or ".." in Path(relative).parts or relative not in expected:raise ValueError("canonical source")
  pin=expected[relative];raw=exact(Path(row["source_path"]),(pin["bytes"],pin["sha256"]))
  if relative.endswith(".py"):ast.parse(raw)
  sources["science_repo/"+relative]=Path(row["source_path"])
 for name,pin in PINS.items():
  raw=exact(T/name,pin)
  if name.endswith(".py"):ast.parse(raw)
  sources["transport/"+name]=T/name
 original=S1/"ACTUAL_DEPENDENCIES_V1.json"
 declaration=json.loads(exact(original,(1936,"2dd342d1af1f69d319b0c69cc6d2c296afe29096e1b59cbb922141e59bf0c8a9")))
 if set(declaration)!={"schema","files"} or len(declaration["files"])!=6:raise ValueError("six actual roles")
 sources["metadata/ACTUAL_DEPENDENCIES_V1.json"]=original;dependencies={}
 for role,row in sorted(declaration["files"].items()):
  path=Path(row["path"]);exact(path,(row["bytes"],row["sha256"]))
  relative="prerequisites/"+role+".json";sources[relative]=path;dependencies[role]=relative
 input_pin=(4665,"3e555ab3b57b123e918a5c1f2b06b1c407fbe97aec383adddc525f208dc08b6b")
 raw=exact(I/"INPUT_MANIFEST.json",input_pin);manifest=json.loads(raw)
 prepared=json.loads(exact(I/"PREPARE_RECEIPT.json",(5893,"aeab261bc4b402006dda818979a2b8191bccf1533b6a5378938355eb544ad9b4")))
 if prepared["status"]!="PREPARED" or prepared["original_inputs_unchanged"] is not True:raise ValueError("actual prepare")
 if any(prepared[k]!=0 for k in ("model_calls","native_calls","training_updates")):raise ValueError("stdlib only")
 if any(prepared[k] is not False for k in ("torch_imported","checkpoint_deserialized","validation_or_test_content_decoded")):raise ValueError("training-only data prepare")
 private=dict(manifest["files"]);private["INPUT_MANIFEST.json"]=ident(raw)
 if private!=prepared["files"] or len(private)!=8:raise ValueError("eight actual inputs")
 for name,pin in private.items():
  if Path(name).name!=name or pin["bytes"]>4*1024*1024:raise ValueError("inbound per-file limit")
  exact(I/name,(pin["bytes"],pin["sha256"]))
 total=sum(r["bytes"] for r in private.values())
 if total>8*1024*1024:raise ValueError("inbound total limit")
 destination.mkdir(mode=0o700)
 prepared_id=js(destination/"PREPARED_INPUT_IDENTITIES.json",dict(schema="hepta.content-gradient-prepared-identities.v1",
  prepared_manifest=fid(I/"INPUT_MANIFEST.json"),prepare_receipt=fid(I/"PREPARE_RECEIPT.json"),files=private,
  private_file_contents_in_public_packet=False,fixed_training_rows=dict(image=[0,1,2,3],speech=[0,64,128,192]),
  source_only_packing_model_calls=0))
 sources["metadata/PREPARED_INPUT_IDENTITIES.json"]=destination/"PREPARED_INPUT_IDENTITIES.json"
 groups=["initial","directions","ad_gradients","chain_gradients","restored_state","forward_first7","forward_last7","inputs"]
 artifacts=["content_gradient_work/artifacts/content_gradient_public_results.zip"]
 artifacts+=["content_gradient_work/artifacts/content_gradient_private_"+g+".zip" for g in groups]
 artifacts+=["content_gradient_work/artifacts/content_gradient_artifact_manifest.json"]
 counts=dict(model_forwards=28,neural_root_entries=56,implicit_forward_calls=28,implicit_backward_calls=2,
  scalar_iterations=2240,native_calls=0,training_updates=0,counts_match=True,quality_advantage_claim=False,
  learned_input_to_initial_state_claim=False,actual_forward_counts=dict(full_forward_entries=28,
  full_forward_completed=28,stem_entries=28,decoder_entries=28,completed_block_events=10304,
  completed_dense_macs=69357568,completed_output_tensor_bytes=2186240))
 run=dict(schema="hepta.content-gradient-run-freeze.v1",status="FROZEN_PENDING_ROOT_TRANSPORT_REVIEW_AND_OPERATOR_ADMISSION",
  scientific_source_freeze=fid(S2/"SOURCE_FREEZE_V2.json"),scientific_locations=fid(S2/"SOURCE_LOCATIONS_V2.json"),
  scientific_candidate=fid(S2/"QUALIFICATION_CANDIDATE_V2.json"),prior_actual_dependency_manifest=fid(original),
  actual_dependencies=declaration["files"],prepared_inputs=prepared_id,private_inputs=private,
  original_private_input_directory=str(I),original_preparation_receipt=fid(I/"PREPARE_RECEIPT.json"),
  expected_report_counts=counts,expected_private_tensor_files=38,expected_torch_version="2.9.1+cpu",
  resources=dict(cpu_affinity=1,torch_threads=1,interop_threads=1,per_process_as_bytes=16*1024**3,
   internal_seconds=180,scientific_tree_seconds=240,external_H_seconds=600,
   requested_H_memory_max_bytes=2147483648,aggregate_cap_required=False,
   aggregate_enforcement_not_inferred_from_request=True),
  transport_sources={name:fid(T/name) for name in PINS},source_only_builder=fid(Path(__file__)),artifacts=artifacts,
  artifact_single_cap=4*1024*1024,artifact_total_cap=96*1024*1024,
  route="Fresh official private admission first; exact environment/resource checks; authorized ROG fallback preserves reasons",
  native_elf_required=False,scientific_execution_attempts_allowed=1,original_models_or_scientific_sources_modified=False,
  private_tensor_bytes_in_public_source=False,automatic_retry=False)
 run_id=js(destination/"RUN_FREEZE_V1.json",run);sources["metadata/RUN_FREEZE_V1.json"]=destination/"RUN_FREEZE_V1.json"
 packet=dict(schema="hepta.content-gradient-transport-packet.v1",sources={},
  scientific_freeze_path="metadata/SOURCE_FREEZE_V2.json",
  scientific_freeze_identity=dict(bytes=META["SOURCE_FREEZE_V2.json"][0],sha256=META["SOURCE_FREEZE_V2.json"][1]),
  original_dependency_manifest="metadata/ACTUAL_DEPENDENCIES_V1.json",dependency_paths=dependencies,
  private_inputs=private,private_input_names=sorted(private),input_manifest_sha256=input_pin[1],
  rog_private_input_directory=str(I),expected_report_counts=counts)
 for name,path in sorted(sources.items()):
  raw=path.read_bytes()
  if len(raw)>256*1024:raise ValueError("packet member bound")
  packet["sources"][name]=dict(identity=ident(raw),compressed_b85=base64.b85encode(zlib.compress(raw,9)).decode())
 packet_raw=(json.dumps(packet,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 if len(packet_raw)>2*1024*1024 or len(sources)>40:raise ValueError("packet bound")
 packet_id=write(destination/"PACKET.json",packet_raw)
 driver=(T/"TRANSPORT_DRIVER.py").read_bytes();helper=(T/"transport_io.py").read_bytes()
 source=(T/"PUBLIC_ENTRY_TEMPLATE.py").read_text()
 replacements=dict(__DRIVER_B64__=base64.b64encode(driver).decode(),
  __HELPER_B64__=base64.b64encode(helper).decode(),__PACKET_B85__=base64.b85encode(zlib.compress(packet_raw,9)).decode(),
  __DRIVER_SHA__=ident(driver)["sha256"],__HELPER_SHA__=ident(helper)["sha256"],__PACKET_SHA__=ident(packet_raw)["sha256"])
 for key,value in replacements.items():source=source.replace(key,value)
 raw=source.encode();ast.parse(raw)
 if len(raw)>256*1024 or any(key in source for key in replacements):raise ValueError("entry bound/substitution")
 source_id=write(destination/"source.py",raw)
 request="ndu-content-gradient-ca8ebade3ce1-v1"
 private_id=js(destination/"PRIVATE_INPUT_MANIFEST.json",dict(schema="hepta-private-input-manifest-v1",
  owning_task=request,is_private=True,license_name="MIT-Fashion-MNIST_CC-BY-SA-4.0-FSDD_private-trained-checkpoints",
  total_bytes=total,files=[dict(name=name,path=str(I/name),**row) for name,row in sorted(private.items())]))
 prior_run=json.loads(Path(declaration["files"]["implicit_run"]["path"]).read_bytes())
 interpreter=prior_run["command"][0]
 if not Path(interpreter).is_absolute():raise ValueError("original observed absolute interpreter")
 actual=C/"execution/content_ndu_gradient_actual_rog_v1"
 if actual.exists():raise ValueError("science directory must not exist before approved unique execution")
 invocation=js(destination/"ROG_INVOCATION_CANDIDATE_V1.json",dict(host="rog",executable=interpreter,
  args=["-B",str(destination/"source.py")],cwd=str(actual),
  env=dict(PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",HEPTA_PRIVATE_INPUT_ROOT=str(I)),
  cpu_quota_percent=100,memory_max_bytes=2147483648,timeout_seconds=600,nice=10,
  idempotency_key="ndu-content-gradient-actual-rog-ca8ebade3ce1-v1"))
 freeze_id=js(destination/"SOURCE_FREEZE.json",dict(schema="hepta.content-gradient-bundle-freeze.v1",
  source=source_id,packet=packet_id,run=run_id,private_route_manifest=private_id,rog_invocation=invocation,
  source_files={name:dict(original_path=str(path),**ident(path.read_bytes())) for name,path in sorted(sources.items())},
  scientific_source_count=14,packet_source_count=len(sources),private_input_count=8,private_input_bytes=total,
  scientific_executions=0,candidate_imports=0,checkpoint_deserializations=0))
 result=dict(schema="hepta.content-gradient-transport-candidate.v1",status="SOURCE_ONLY_PENDING_ROOT_REVIEW",
  source_directory=str(T),bundle_directory=str(destination),source=source_id,packet=packet_id,run=run_id,
  freeze=freeze_id,private_manifest=private_id,invocation=invocation,source_files=len(sources),
  science_source_files=14,private_input_files=8,private_input_bytes=total,artifacts=artifacts,
  actual_directory_created=False,candidate_imports=0,model_calls=0,native_calls=0)
 candidate=js(T/"TRANSPORT_CANDIDATE_V1.json",result)
 for name,row in packet["sources"].items():
  raw=zlib.decompress(base64.b85decode(row["compressed_b85"]))
  if ident(raw)!=row["identity"] or raw!=sources[name].read_bytes():raise ValueError("packet exact roundtrip")
 result["transport_candidate"]=candidate
 js(T/"MATERIALIZATION_RECEIPT_V1.json",result);print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
 parser=argparse.ArgumentParser();parser.add_argument("--destination",required=True)
 build(parser.parse_args().destination)
