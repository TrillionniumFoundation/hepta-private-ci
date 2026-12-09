import array, collections, hashlib, json, math, sys, wave
from pathlib import Path
root=Path(sys.argv[1]); manifest=root/"DATA.json"; raw=manifest.read_bytes()
assert hashlib.sha256(raw).hexdigest()=="bb1d44244adc7e8001ef5357630f096d3faa7b84fd4c873ca62f08777d554c73"
m=json.loads(raw); assert m["source_commit"]=="26eb9aaf76e81b692f806f9140c2d2777410d7a1"
rows=m["items"]; assert len(rows)==420
formats=collections.Counter(); speakers=collections.Counter(); digits=collections.Counter(); durations=[]; absolute_peak=[]; failures=[]; blobs=set(); audio_hashes=set(); groups=set()
for r in rows:
 try:
  p=root/r["path"]; b=p.read_bytes(); assert p.resolve().is_relative_to(root.resolve())
  assert len(b)==r["bytes"] and hashlib.sha256(b).hexdigest()==r["sha256"]
  git=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest(); assert git==r["git_blob"] and git not in blobs; blobs.add(git)
  with wave.open(str(p),"rb") as inp:
   fmt=(inp.getcomptype(),inp.getframerate(),inp.getnchannels(),inp.getsampwidth()); formats[str(fmt)]+=1
   n=inp.getnframes(); payload=inp.readframes(n+1); assert fmt==("NONE",8000,1,2)
   assert n>0 and len(payload)==2*n
  h=hashlib.sha256(payload).hexdigest(); assert h not in audio_hashes; audio_hashes.add(h)
  vals=array.array("h",payload)
  if sys.byteorder!="little": vals.byteswap()
  assert max(vals)>min(vals) and len(vals)==n
  durations.append(n); absolute_peak.append(max(abs(x) for x in vals))
  speakers[r["split"]+"_"+r["speaker"]]+=1; digits[(r["split"],r["digit"])]+=1
  groups.add((r["speaker"],r["rep"]))
 except Exception as e: failures.append({"path":r["path"],"type":type(e).__name__,"error":str(e)})
expected={("train",d):32 for d in range(10)}|{("evaluation",d):10 for d in range(10)}
assert dict(digits)==expected if not failures else True
seeds=[int.from_bytes(hashlib.sha256(f"hepta-fsdd-420-v1|{s}-{n}|{role}".encode()).digest()[:8],"big")%2**63
       for s,n in sorted(groups) for role in ("core-0","core-1","emission")]
report={"manifest_sha256":hashlib.sha256(raw).hexdigest(),"git_data_commit":m["source_commit"],"cases_seen":len(rows),
 "whole_file_git_blob_sha1_and_sha256_verified":len(blobs),"distinct_decoded_pcm_sha256":len(audio_hashes),
 "headers":dict(formats),"complete_pcm_frame_length_verified":len(durations),"nonconstant_pcm":len(absolute_peak),
 "frame_count_range":[min(durations),max(durations)] if durations else None,
 "peak_absolute_sample_range":[min(absolute_peak),max(absolute_peak)] if absolute_peak else None,
 "speaker_counts":dict(sorted(speakers.items())),"per_digit_counts":{"train":32,"evaluation":10} if dict(digits)==expected else None,
 "declared_trial_plus_role_seed_count":len(seeds),"distinct_seed_count":len(set(seeds)),
 "failures":failures,"new_neural_calls":0,"new_provider_calls":0}
assert len(seeds)==len(set(seeds)) if not failures else True
print(json.dumps(report,sort_keys=True));sys.exit(int(bool(failures)))
