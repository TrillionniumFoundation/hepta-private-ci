import json,sys,os,hashlib,zipfile
from pathlib import Path
data=json.loads(sys.stdin.read())
root=Path("/home/qian-qi/work/ndu-new7-candidate-scoring-93254713-20261227-v2")
sys.path.insert(0,str(root/"frozen_source"))
import new7_s_common as c
from mm4_readback import Session,receipt_matches
from n7_native import verify_saved_native
out=root/"public_export_v1";os.umask(0o077);out.mkdir(mode=0o700,exist_ok=False)
actual=root/"first_scoring_v1";scored=actual/"science/scored";controls=root/"stage_controls_S_v1"
admit_path=root/"final_admission_v1/RESULT.json"
admit=c.parse(c.read(admit_path,16<<20,{"bytes":64499,"sha256":"5cdf3eebddd82480c3995f77bdeac8aefa997483039a0a28f2be85ca0f2844bd"}))
if admit["passed"] is not True:raise ValueError("Complete prior source/env/normal/archive admission")
study=c.parse(c.external(admit["scoring_return"],16<<20));sessions=[]
for i,e in enumerate(c.EPISODES):
 pid="new7s_score_%02d_joint"%i;phase=scored/"phases"/pid;ref=study["phases"][pid]
 index=c.parse(c.read(phase/ref["logical_index"]["name"],16<<20,{k:ref["logical_index"][k] for k in ("bytes","sha256")}))
 entries=[x for x in index["entries"] if x["label"]=="pe7.native_original"]
 receipts=study["native_returns"][e]["joint"]["callback_receipts"]
 if len(entries)!=23 or len(receipts)!=23:raise ValueError("All actual native callbacks")
 session=Session(phase/"records");values=[];saved=[]
 try:
  for entry,receipt in zip(entries,receipts):
   if not receipt_matches(receipt,entry,ref["phase_id"]):raise ValueError("Actual native callback receipt")
   view=session.view(entry)
   try:view.validate();v=view.materialize()
   finally:view.close()
   values.append(v);saved.append({"entry":entry,"receipt":receipt,"value":v})
 finally:session.close()
 proof=verify_saved_native(tuple(values))
 sessions.append({"episode_id":e,"phase":ref,"callbacks":saved,"verification":proof})
native={"schema":"ndu.new7.S.actual-native-callback-export.v1","source_scoring_return":admit["scoring_return"],
 "sessions":sessions,"callbacks":161,"LINEARIZE":28,"wire_request_return_pairs":42,
 "new_native_model_codec_target_source_or_score_calls":0,"existing_closed_records_read_only":True}
c.save(out/"NATIVE_CALLBACKS.json",native)
c.write(out/"EXPORT_SCRIPT.py",data["script"].encode("utf-8"))
files={}
def take(name,path):
 path=Path(path);raw=c.read(path,16<<20);files[name]={"origin":str(path),**c.identity(raw)}
 return raw
items={}
for name,path in {
 "actual/RESULT.json":actual/"science/RESULT.json",
 "actual/SCORING_RETURN.json":scored/"SCORING_RETURN.json",
 "actual/PUBLIC_METRICS.json":scored/"PUBLIC_METRICS.json",
 "actual/PROCESS.json":actual/"science/PROCESS.json",
 "actual/ARTIFACT_RECEIPT.json":actual/"ARTIFACT_RECEIPT.json",
 "actual/SAVED_SCORING_READBACK.json":scored/"SAVED_SCORING_READBACK.json",
 "actual/COHORT_DERIVATION.json":scored/"COHORT_DERIVATION.json",
 "admission/RESULT.json":admit_path,
 "admission/BINDING.json":root/"final_admission_v1/BINDING.json",
 "admission/INPUT_BINDING.json":root/"final_admission_v1/INPUT_BINDING.json",
 "exports/NATIVE_CALLBACKS.json":out/"NATIVE_CALLBACKS.json",
 "exports/EXPORT_SCRIPT.py":out/"EXPORT_SCRIPT.py"}.items():items[name]=take(name,path)
for name in ("NORMAL_REQUEST.json","NORMAL_START.json","NORMAL_STATUS.json","NORMAL_LOGS.json"):
 items["normal/"+name]=take("normal/"+name,controls/name)
for name in ("PUBLICATION.json","INPUT_BINDING.json","CONTROL_INSTALLATION.json","CONTROL_INSTALLATION_HISTORY.json","TARGET_RELEASE_BINDING.original.json"):
 items["controls/"+name]=take("controls/"+name,controls/name)
for name in ("LIMITS.json","IMPORTED_SOURCES.json","SOURCE_STATE_AFTER.json",
 "ENVIRONMENT_PREFLIGHT_RETURN.json","ENVIRONMENT_BEFORE_RETURN.json","ENVIRONMENT_AFTER_RETURN.json",
 "NATIVE_ORIGIN.original.json","NATIVE_BINDING.json","NATIVE_COPY_RETURN.json",
 "SOURCE_QUALIFICATION_RETURN.json","SOURCE_REVIEW.original"):
 items["control/"+name]=take("control/"+name,actual/"control"/name)
source=root/"frozen_source"
for p in sorted(source.iterdir()):
 if p.is_file():items["frozen_source/"+p.name]=take("frozen_source/"+p.name,p)
scope={"original_scientific_S_job":"1a2b9143004-49c7-e91","original_source_sha":c.identity((source/"SOURCE_MANIFEST.json").read_bytes())["sha256"],
 "full_private_science_archive_retained_on_ROG":admit["complete_normal_source_environment_and_both_archives"]["archives"]["science_archive"],
 "full_private_control_archive_retained_on_ROG":admit["complete_normal_source_environment_and_both_archives"]["archives"]["control_archive"],
 "full_raw_archives_included_in_this_public_bundle":False,"private_raw_targets_or_encoded_modal_payloads_included":False,
 "native_originals_exported_without_native_execution":161,"new_science_calls":0,
 "proofs_not_embedded_here_stay_in_original_archives_and_are_pinned_by_saved_readback":True}
manifest={"schema":"ndu.new7.S.public-members.v1","files":files,"scope":scope}
mraw=(json.dumps(manifest,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
items["MEMBER_MANIFEST.json"]=mraw
archive=out/"public_originals_v1.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for name,raw in items.items():
  info=zipfile.ZipInfo(name,date_time=(2026,12,27,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100600<<16
  z.writestr(info,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
ap=c.record(archive,64<<20)
if ap["bytes"]>2<<20:raise ValueError("Explicit small public bundle exceeds2MiB; preserve original prefix")
with zipfile.ZipFile(archive) as z:
 if z.namelist()!=list(items):raise ValueError("Every unique selected public member")
 for name,raw in items.items():
  if z.read(name)!=raw:raise ValueError("All public complete ZIP member SHA/CRC/EOF")
publication={"schema":"ndu.new7.S.publication-manifest.v1","passed":True,
 "archive":{"path":str(archive),**ap},"member_count":len(items),"uncompressed_bytes":sum(map(len,items.values())),
 "members":{n:c.identity(b) for n,b in items.items()},"origins":files,"scope":scope,
 "admission_result":{ "path":str(admit_path),**c.identity(admit_path.read_bytes())},
 "primary_summary":admit["primary_summary"],"all_public_member_complete_bytes_SHA_CRC_EOF_checked":True}
ppin=c.save(out/"PUBLICATION_MANIFEST.json",publication)
print(json.dumps({"passed":True,"archive":publication["archive"],"manifest":{"path":str(out/"PUBLICATION_MANIFEST.json"),**ppin},
 "member_count":len(items),"uncompressed_bytes":publication["uncompressed_bytes"],
 "NATIVE_CALLBACKS":c.record(out/"NATIVE_CALLBACKS.json",16<<20),"scope":scope}),flush=True)
