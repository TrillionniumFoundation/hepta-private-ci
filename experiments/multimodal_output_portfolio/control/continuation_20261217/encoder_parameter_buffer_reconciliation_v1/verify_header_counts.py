from pathlib import Path
import json,hashlib,re
p=Path("/tmp/hepta_ndu_20261217/encoder_parameter_count_header.original.json")
b=p.read_bytes()
assert len(b)==171296 and hashlib.sha256(b).hexdigest()=="e946873673d8849bb96c1c32e0ef01b6608cc2d5c4af56c487b26a4676c34294"
def unique(pairs):
 d={}
 for k,v in pairs:
  assert k not in d,k
  d[k]=v
 return d
h=json.loads(b,object_pairs_hook=unique)
rows=[]
for name,v in h.items():
 if name=="__metadata__":continue
 n=1
 for x in v["shape"]:
  assert isinstance(x,int) and not isinstance(x,bool) and x>=0
  n*=x
 assert v["dtype"]=="BF16"
 lo,hi=v["data_offsets"]
 assert hi-lo==2*n
 rows.append(dict(name=name,shape=v["shape"],numel=n,start=lo,end=hi))
ordered=sorted(rows,key=lambda r:r["start"])
position=0
for r in ordered:
 assert r["start"]==position
 position=r["end"]
assert len(rows)==1376 and 8+len(b)+position==1488915288
scalar=[r for r in rows if re.fullmatch(r"language_model\.layers\.(\d+)\.layer_scalar",r["name"])]
clips=[r for r in rows if r["name"].startswith("audio_tower.") and r["name"].rsplit(".",1)[-1] in ("input_min","input_max","output_min","output_max")]
assert len(scalar)==24 and sorted(int(r["name"].split(".")[2]) for r in scalar)==list(range(24)) and all(r["numel"]==1 for r in scalar)
assert len(clips)==480 and all(r["numel"]==1 for r in clips)
groups={}
for r in clips:
 prefix,suffix=r["name"].rsplit(".",1)
 groups.setdefault(prefix,set()).add(suffix)
assert len(groups)==120 and all(v=={"input_min","input_max","output_min","output_max"} for v in groups.values())
total=sum(r["numel"] for r in rows)
assert total==744371992 and total-480-24==744371488 and total-480==744371512
out={"schema":"hepta.encoder.parameter-buffer-reconciliation.v1","header_bytes":len(b),"header_sha256":hashlib.sha256(b).hexdigest(),"file_bytes_from_header":8+len(b)+position,"indexed_tensors":len(rows),"indexed_bf16_elements":total,"clip_scalar_buffers":480,"layer_scalar_buffers":24,"indexed_elements_after_excluding_named_buffers":total-504,"historical_runtime_parameters":744371488,"historical_api_reported_elements":744371512,"api_minus_actual_parameters":24,"api_plus_clip_buffers_equals_indexed_total":True,"upstream_api_counting_algorithm_verified":False,"new_model_load_or_forward":False,"all_tensor_ranges_contiguous_and_nonoverlapping":True,"classified_buffer_rows":scalar+clips}
outpath=p.parent/"ENCODER_PARAMETER_BUFFER_RECONCILIATION.json"
assert not outpath.exists()
outpath.write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps({k:v for k,v in out.items() if k!="classified_buffer_rows"}))
