import pathlib,json,hashlib,zipfile,io,collections
root=pathlib.Path("/dev/shm/hepta-ndu-repo-audit-publication/first12_v2_actual_1a28af3f5d1")
def identity(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
raw=b"".join((root/("zip_chunk_%06d.bin"%n)).read_bytes() for n in [0,65536,131072,196608])
assert len(raw)==211272 and hashlib.sha256(raw).hexdigest()=="dd872a5759bff4989e279e5ed537f09f3323d175596ce77f19b34bbd90ed9e3a"
assert identity(raw)["git_blob"]=="29ecf6db2b8c8c01e9f05fc378d555dab30cadc0"
(root/"encoder_bundle.zip").write_bytes(raw)
members={}
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 assert len(z.infolist())<=64 and len(set(i.filename for i in z.infolist()))==len(z.infolist())
 for i in z.infolist():
  assert not i.is_dir() and pathlib.PurePosixPath(i.filename).name==i.filename and not i.filename.startswith(".")
  assert i.file_size<=262144
  b=z.read(i); assert len(b)==i.file_size
  members[i.filename]=b
 assert z.testzip() is None
assert sum(map(len,members.values()))<=1572864
out=root/"originals";out.mkdir(exist_ok=True)
for name,b in members.items():
 p=out/name;p.write_bytes(b);assert p.read_bytes()==b
manifest=json.loads(members["artifact_manifest.json"])
assert set(manifest)==set(members)-{"artifact_manifest.json"}
for name,pin in manifest.items():
 ident=identity(members[name]);assert ident["bytes"]==pin["bytes"] and ident["sha256"]==pin["sha256"] and ident["git_blob"]==pin["git"],(name,pin,ident)
receipt=json.loads((root/"encoder_receipt.json").read_bytes())
assert receipt["bundle"]=={"bytes":len(raw),"sha256":identity(raw)["sha256"],"git":identity(raw)["git_blob"]}
assert members["result.json"]==(root/"result.original.json").read_bytes()
result=json.loads(members["result.json"]);progress=json.loads(members["progress.json"])
rows=[json.loads(x) for x in members["forwards.jsonl"].splitlines()]
vectors=members["vectors.f32le"]
assert len(rows)==12 and len(vectors)==12*6144
for i,r in enumerate(rows):
 assert r["index"]==i and r["vector_offset"]==i*6144 and r["vector_bytes"]==6144
 assert hashlib.sha256(vectors[i*6144:(i+1)*6144]).hexdigest()==r["vector_sha256"]
 mode=r["modality"];assert r["tower_calls"]=={"vision":int(mode in ("image","video")),"audio":int(mode=="audio"),"language":1}
assert collections.Counter(r["modality"] for r in rows)=={"text":3,"image":3,"audio":3,"video":3}
assert collections.Counter(r["case"] for r in rows)=={"base":4,"repeat":4,"control":4}
assert result["forwards"]==progress["forwards"]==receipt["forwards"]==12
assert result["encoder_numerical_gate_passed"] is True and receipt["encoder_numerical_gate_passed"] is True and receipt["exit_code"]==0
assert result["assets_before"]==result["assets_after"]
assert all(result[k] is False and receipt[k] is False for k in ["generation_accepted","semantic_quality_accepted","portfolio_policy_accepted"])
pairs={}
for mode in ["text","image","audio","video"]:
 group={r["case"]:r for r in rows if r["modality"]==mode}
 a,b,c=[group[k] for k in ["base","repeat","control"]]
 assert a["media"]==b["media"] and a["inputs"]==b["inputs"]
 assert a["media"]["sha256"]!=c["media"]["sha256"] and a["inputs"]!=c["inputs"]
 x=vectors[a["vector_offset"]:a["vector_offset"]+6144];y=vectors[b["vector_offset"]:b["vector_offset"]+6144]
 pairs[mode]={"base_repeat_complete_6144_bytes_equal":x==y,"stored_comparisons":result["comparisons"][mode]}
report={"schema":"hepta.first12-v2.original-bytes-reception.v1","passed":True,"science_or_candidate_receiver_executed":False,"model_or_decoder_called":False,"job_id":"1a28af3f5d1-774e-6582","zip":identity(raw),"file_count":len(members),"uncompressed_bytes":sum(map(len,members.values())),"all_crc_verified":True,"manifest_entries":len(manifest),"members":{k:identity(v) for k,v in sorted(members.items())},"records":rows,"per_vector_identity_checks":12,"modalities":{"text":3,"image":3,"audio":3,"video":3},"original_reported_comparisons_and_byte_equalities":pairs,"result_identity":identity(members["result.json"]),"receipt_identity":identity((root/"encoder_receipt.json").read_bytes()),"reported_resources":{k:result[k] for k in ["cpu_seconds","elapsed_seconds","maxrss_bytes_linux"]},"numerical_statistics_recomputed":False,"generation_semantic_portfolio_accepted":False,"transport_tail_first_attempt_error_preserved":True}
(root/"RECEPTION.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({k:report[k] for k in ["passed","zip","file_count","uncompressed_bytes","manifest_entries","modalities","original_reported_comparisons_and_byte_equalities","reported_resources"]}))
