import ast,hashlib,json,os,resource,signal,stat,struct,time,zipfile
from pathlib import Path
os.umask(0o077);signal.alarm(25)
resource.setrlimit(resource.RLIMIT_CPU,(20,20));resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
root=Path("/home/qq/.local/share/hepta-research/wsp-library-source-cd3d-20261129-attempt4")
out=root/"laya_metadata_recovery_v1"
manifest_bytes=(out/"Laya_Feature_Manifest.json").read_bytes()
assert len(manifest_bytes)==229798 and hashlib.sha256(manifest_bytes).hexdigest()=="12b62bed64b33afc5138f788c7aa8685924cbdae81753346880e5cce5711c2e1"
manifest=json.loads(manifest_bytes)
protocol_bytes=(out/"Laya_Experiment_Protocol.json").read_bytes()
assert hashlib.sha256(protocol_bytes).hexdigest()=="7a88ba443c14348024ef7d1e814a3579bb7be4f8b1af6fa809235274a9c19729"
protocol=json.loads(protocol_bytes)
assert manifest["parent_sha256"]==protocol["parent_sha256"]=="52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73"
assert manifest["dataset_sha256"]==protocol["dataset_sha256"]=="3d433188692b36ae93cef13192a79397f64e256a6788e0adc401b188e47452e9"
assert manifest["protocol_sha256"]==protocol["protocol_sha256"]
assert manifest["manifest_digest"]=="11061fc869b7ac7c72ab5153766b75be51661d5661313be3edfaeaf6fda969bc"
chunks=manifest["chunks"];assert len(chunks)==16
assert sorted(c["start"] for c in chunks)==list(range(0,512,32))
indices=[];row_ids=[];records=[];began=time.monotonic();total=0
fd=os.open(root/"Hepta_WSP_Actual_Checkpoint_20261128.zip",os.O_RDONLY|os.O_NOFOLLOW)
a=os.fstat(fd);assert stat.S_ISREG(a.st_mode) and a.st_size==214990834
with os.fdopen(fd,"rb") as f:
 with zipfile.ZipFile(f) as z:
  infos=z.infolist();assert len(infos)==3499 and len({i.filename for i in infos})==3499
  amendment_member="pocket4_audit/Laya_Pretest_Temporal_Amendment.json"
  info=z.getinfo(amendment_member);assert info.file_size==27276
  amendment_bytes=z.read(info);amendment=json.loads(amendment_bytes)
  assert amendment["original_protocol_sha256"]==protocol["protocol_sha256"]
  amended_ids=amendment["amended_test_row_ids"]
  for chunk in sorted(chunks,key=lambda x:x["start"]):
   assert chunk["rows"]==chunk["encoder_forwards"]==32 and len(chunk["row_records"])==32
   filename=chunk["file"];assert filename==f'features-{chunk["start"]:04d}.safetensors'
   member="pocket4_audit/feature_chunks/"+filename
   info=z.getinfo(member);assert 0<info.file_size<4*1024**2 and not info.is_dir() and not(info.flag_bits&1)
   hasher=hashlib.sha256();count=0
   with z.open(info) as stream:
    prefix=stream.read(8);hasher.update(prefix);count+=len(prefix);assert len(prefix)==8
    n=struct.unpack("<Q",prefix)[0];assert 0<n<=16384
    header_bytes=stream.read(n);hasher.update(header_bytes);count+=len(header_bytes);assert len(header_bytes)==n
    header=json.loads(header_bytes)
    while True:
     block=stream.read(1024**2)
     if not block:break
     count+=len(block);hasher.update(block)
   assert count==info.file_size and hasher.hexdigest()==chunk["sha256"]
   total+=count;assert total<=64*1024**2
   tensors={k:v for k,v in header.items() if k!="__metadata__"}
   assert set(tensors)=={"features","last_input","marker_mask","parent_logits","parent_action_logits"}
   for name in ("features","last_input"):
    assert tensors[name]["dtype"]=="F32" and tensors[name]["shape"]==[32,7,768]
   assert tensors["marker_mask"]["shape"]==[32,7] and tensors["parent_logits"]["shape"]==[32,7]
   for value in tensors.values():
    begin,end=value["data_offsets"];assert 0<=begin<=end<=count-8-n
   receipt_member=member.removesuffix(".safetensors")+".json"
   receipt_info=z.getinfo(receipt_member);assert receipt_info.file_size<65536
   receipt_bytes=z.read(receipt_info);receipt=json.loads(receipt_bytes)
   assert receipt==chunk
   for local,row in enumerate(chunk["row_records"]):
    assert row["index"]==chunk["start"]+local and not row["truncation"]["truncated"]
    assert isinstance(row["input_digest"],str) and len(row["input_digest"])==64
    indices.append(row["index"]);row_ids.append(row["row_id"])
   records.append({"start":chunk["start"],"rows":32,"member":member,"bytes":count,"sha256":hasher.hexdigest(),"header_bytes":n,"tensors":tensors,"receipt_member":receipt_member,"receipt_bytes":len(receipt_bytes),"receipt_sha256":hashlib.sha256(receipt_bytes).hexdigest(),"receipt_equals_manifest_embedded_record":True})
  b=os.fstat(f.fileno());assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns)
assert indices==list(range(512)) and len(set(row_ids))==512
splits={k:protocol[k]["row_ids"] for k in ("training","development","test")}
for name,ids in splits.items():assert len(ids)==len(set(ids)) and set(ids)<=set(row_ids)
assert len(amended_ids)==343 and len(set(amended_ids))==343 and set(amended_ids)<=set(splits["test"])
result={"schema":"hepta.laya.actual671-feature-custody-metadata.v1","status":"PASS_BYTE_AND_ROW_METADATA_ONLY","manifest_file":{"bytes":len(manifest_bytes),"sha256":hashlib.sha256(manifest_bytes).hexdigest(),"manifest_digest":manifest["manifest_digest"]},"protocol_file_sha256":hashlib.sha256(protocol_bytes).hexdigest(),"parent_sha256":manifest["parent_sha256"],"dataset_sha256":manifest["dataset_sha256"],"base_id":manifest["base_id"],"parent_candidate_id":manifest["parent_candidate_id"],"protocol_sha256":manifest["protocol_sha256"],"extraction_script_sha256":manifest["script_sha256"],"first_attempt_script_sha256":manifest.get("first_attempt_source_sha256"),"numerical_backend":manifest["numerical_backend"],"persisted_feature_rows":512,"persisted_chunk_count":16,"original_encoder_attempt_bounds":manifest["encoder_forward_attempt_bounds"],"original_split_counts":{k:len(v) for k,v in splits.items()},"amended_test_rows":len(amended_ids),"amendment_file_sha256":hashlib.sha256(amendment_bytes).hexdigest(),"amendment_digest":amendment["amendment_digest"],"all_amended_test_rows_have_cached_true_last_input":True,"ordered_row_id_digest_sha256_json":hashlib.sha256(json.dumps(row_ids,separators=(",",":")).encode()).hexdigest(),"chunks":records,"payload_bytes_hashed_without_numeric_decode":total,"model_forward_calls":0,"training_steps":0,"numeric_arrays_decoded":0,"row_target_labels_decoded":0,"metadata_row_id_input_digest_and_schema_only":True,"new_suffix_numeric_equivalence_verified":False,"new_quality_evaluation_executed":False,"scope":"Actual original cached scorer.input and scorer.3.input exist for all512 parent PRICE rows, including343 historically amended test rows. This custody audit does not execute split-F32 suffix or extend PRICE caches to ACT/current live deployment.","seconds":time.monotonic()-began}
body=(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
with (out/"FEATURE_CUSTODY_METADATA_V1.json").open("xb") as stream:stream.write(body);stream.flush();os.fsync(stream.fileno())
print(json.dumps({"status":result["status"],"result_bytes":len(body),"result_sha256":hashlib.sha256(body).hexdigest(),"chunks":len(records),"rows":512,"amended_test_rows":len(amended_ids),"payload_bytes_hashed_without_numeric_decode":total,"seconds":result["seconds"],"numeric_arrays_decoded":0,"row_target_labels_decoded":0,"model_forward_calls":0},sort_keys=True))
