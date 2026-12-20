"""Local transport snapshot, not a remote/scientific invocation or original T pack."""
import hashlib,json,lzma,shutil,zipfile
from pathlib import Path
B=Path("/workspace/scratch/722d298732ac/.audit_tmp/p50_tree_controller_adapter_v1/full_reception")
O=B/"transport_snapshot_00741"
O.mkdir(exist_ok=False)
files=sorted((B/"normal_reads").glob("*.json"))
assert len(files)==741
files+=sorted((B/"progress").glob("*.json"))
files+=[B/n for n in ["DIRECT_RECEPTION_PLAN.json","MATERIALIZATION_PROGRESS.json","NORMAL_RESUME_HEALTH_1.json","GIT_FALLBACK_19_20_21.json"]]
files+=sorted(B.glob("PUBLISHED_GRAPHS_*.json"))
rows=[]
for p in files:
 assert p.is_file() and not p.is_symlink() and p.stat().st_size<=2097152
 b=p.read_bytes()
 rows.append({"name":str(p.relative_to(B)),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()})
assert len({r["name"] for r in rows})==len(rows)
assert sum(r["bytes"] for r in rows)<134217728
index={"schema":"hepta.p50.direct-read.transport-snapshot.v1","complete_scientific_originals":False,"normal_records":741,"validated_graph_chunks":655,"expected_graph_chunks":704,"complete_graphs":19,"expected_graphs":22,"missing_chunks":49,"local_derived_archive":True,"not_the_historical_unknown_remote_pack":True,"entries":rows}
ib=(json.dumps(index,sort_keys=True,indent=2)+"\n").encode()
zp=O/"transport_evidence.zip"
with zipfile.ZipFile(zp,"x",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
 for p,row in zip(files,rows):
  b=p.read_bytes();assert len(b)==row["bytes"] and hashlib.sha256(b).hexdigest()==row["sha256"]
  zi=zipfile.ZipInfo(row["name"],(1980,1,1,0,0,0));zi.compress_type=zipfile.ZIP_STORED;zi.create_system=3;zi.external_attr=0o100600<<16;z.writestr(zi,b)
 zi=zipfile.ZipInfo("SNAPSHOT_INDEX.json",(1980,1,1,0,0,0));zi.compress_type=zipfile.ZIP_STORED;zi.create_system=3;zi.external_attr=0o100600<<16;z.writestr(zi,ib)
with zipfile.ZipFile(zp) as z:
 assert z.testzip() is None and len(z.infolist())==len(rows)+1
 for row in rows:
  b=z.read(row["name"]);assert len(b)==row["bytes"] and hashlib.sha256(b).hexdigest()==row["sha256"]
def identity(p):
 h=hashlib.sha256();g=hashlib.sha1();n=p.stat().st_size;g.update(b"blob "+str(n).encode()+b"\0")
 with p.open("rb") as f:
  while b:=f.read(65536):h.update(b);g.update(b)
 return {"path":str(p),"bytes":n,"sha256":h.hexdigest(),"git_blob":g.hexdigest()}
raw=identity(zp);xp=O/"transport_evidence.zip.xz"
with zp.open("rb") as src,lzma.open(xp,"xb",format=lzma.FORMAT_XZ,check=lzma.CHECK_CRC64,filters=[{"id":lzma.FILTER_LZMA2,"dict_size":16777216,"preset":6}]) as dst:shutil.copyfileobj(src,dst,65536)
d=lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=67108864);h=hashlib.sha256();n=0
with xp.open("rb") as f:
 while not d.eof:
  data=f.read(65536) if d.needs_input else b""
  if not data and d.needs_input:raise ValueError("truncated local XZ")
  b=d.decompress(data,max_length=65536);n+=len(b);h.update(b);assert n<=raw["bytes"]
 assert not d.unused_data and not f.read(1)
assert n==raw["bytes"] and h.hexdigest()==raw["sha256"]
report={"schema":"hepta.p50.direct-read.transport-snapshot-receipt.v1","complete":True,"remote_or_scientific_process_invocations":0,"raw_zip":raw,"xz":identity(xp),"members":len(rows)+1,"preserved_normal_records":741,"complete_scientific_originals":False,"whole_graphs_received":19,"graph_chunks_received":655,"graph_chunks_remaining":49,"historical_pack_reinterpreted":False}
(O/"SNAPSHOT_RECEIPT.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
print(json.dumps(report))
