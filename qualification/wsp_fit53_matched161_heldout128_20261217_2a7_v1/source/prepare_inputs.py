"""Copy and bind existing private inputs; no Actor, graph, optimizer or entropy."""
from pathlib import Path
import argparse,gzip,hashlib,json,os,stat,struct,time
OLD_INPUT_SHA="fb92528fe27ec8c0ef0c050f82f3dfbf0d4e5e74ac298479402936963389e876"
HISTORY_SHA="bcc0afab09b142642dda3e06bf5fbb7432a920f42ec6162e5fb0c91e3b9baa3a"
PRIOR_HISTORY_SHA="f433b8a98a4823459d541348c913f35d53cb593012071e63ef848f26af652bac"
APPENDIX_SHA="efe5f5f8341cc6b8f9c3f1f52f1c9b4c985bb6c1250764f89e08b555de280250"
BP_OUTPUT_MANIFEST_SHA="08dfa55d7572556e87145fb3a93a826c857a2729eb6174f171f9b43a6f88c585"
MODEL_SOURCES={
"parent":("inputs/models/parent.safetensors","f4ffb8bb33d261299accdef21610ab4b09f7e090848664e719a0dc91cad83bfa"),
"robust_f32":("inputs/models/robust_f32.safetensors","4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429"),
"direct_a3_f32":("inputs/eval_only/directA3.safetensors","932b1783c795956621097a09a788be905522062d5b2371586381810e034eeac2"),
"matched_bp4_f32":("output/candidate_04/CANDIDATE_FROZEN.safetensors","1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134")}
TENSORS=(("w1",(48,85)),("b1",(48,)),("w2",(4,48)),("b2",(4,)))
LEDGER=[]
def need(ok,label):
    if not ok:raise ValueError(label)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def raw_read(root,rel,pin,role,expected_bytes=None):
    path=Path(rel);need(not path.is_absolute() and ".." not in path.parts,"relative read")
    p=root/path;need(p.is_file() and p.resolve().is_relative_to(root),"contained original")
    info=p.stat();raw=p.read_bytes();after=p.stat()
    need((info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"stable source read")
    need(sha(raw)==pin and (expected_bytes is None or len(raw)==expected_bytes),"original byte identity "+str(p))
    LEDGER.append({"root":str(root),"path":str(path),"bytes":len(raw),"sha256":pin,"role":role})
    return raw
def write(out,rel,raw):
    p=out/rel;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {"path":rel,"bytes":len(raw),"sha256":sha(raw)}
def obj(out,rel,value):
    return write(out,rel,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def no_duplicates(pairs):
    out={}
    for key,value in pairs:
        need(key not in out,"duplicate JSON field");out[key]=value
    return out
def inspect_f32(raw):
    need(len(raw)==17592,"complete frozen file extent")
    n=struct.unpack("<Q",raw[:8])[0]
    need(0<n<=4096 and 8+n<=len(raw),"safetensors header")
    header=json.loads(raw[8:8+n],object_pairs_hook=no_duplicates)
    need(set(header)=={"network."+k for k,_ in TENSORS},"four exact tensor names")
    offset=0;words=0
    for key,shape in TENSORS:
        count=1
        for x in shape:count*=x
        row=header["network."+key]
        need(set(row)=={"dtype","shape","data_offsets"} and row["dtype"]=="F32" and row["shape"]==list(shape)
             and row["data_offsets"]==[offset,offset+4*count],"complete contiguous F32 mapping")
        part=raw[8+n+offset:8+n+offset+4*count]
        need(len(part)==4*count,"complete tensor data")
        need(all((u[0]&0x7f800000)!=0x7f800000 for u in struct.iter_unpack("<I",part)),"all finite F32 words")
        offset+=4*count;words+=count
    need(8+n+offset==len(raw) and words==4324,"no trailing bytes/gaps")
    return {"tensors":4,"words":words,"finite":True,"storage":"F32","new_casts":0}
def strings(raw,count,label):
    rows=[json.loads(x) for x in raw.splitlines()]
    need(len(rows)==count and all(type(x) is str for x in rows) and len(set(rows))==count,label)
    return rows

def main(a):
    prior=Path(a.previous_root).resolve(strict=True)
    matched=Path(a.matched_root).resolve(strict=True)
    out=Path(a.output_root).resolve()
    need(prior!=matched and out not in (prior,matched),"independent preparation roots")
    need(not out.is_relative_to(prior) and not out.is_relative_to(matched),"never write restored originals")
    out.mkdir(parents=True,exist_ok=True)
    need(not (out/"inputs").exists(),"new input tree only")
    need(not any((out/x).exists() for x in ("run","PROTOCOL_FROZEN.json","INPUT_PREPARATION_INTENT.json","LAUNCH_INTENT.private.json","SCIENTIFIC_RUN_CLAIM.private.json")),"no science or earlier preparation")
    obj(out,"INPUT_PREPARATION_INTENT.json",{"status":"INPUT_PREPARATION_ONLY","Actor":0,"worlds":0,"entropy":0,"time_unix":time.time()})
    old_raw=raw_read(prior,"INPUT_MANIFEST.json",OLD_INPUT_SHA,"prior complete input identity")
    old=json.loads(old_raw);rows=old["files"];need(len(rows)==27,"previous complete input extent")
    index={x["path"]:x for x in rows};need(len(index)==len(rows),"unique previous paths")
    history=raw_read(prior,"reporting/NEXT_KNOWN_SIGNATURES.private.jsonl",HISTORY_SHA,"existing complete next history")
    history_rows=strings(history,3824,"complete3824 unique semantic signatures")
    earlier=raw_read(prior,"inputs/known_signatures.jsonl",PRIOR_HISTORY_SHA,"prior3696 history")
    earlier_rows=strings(earlier,3696,"prior history extent")
    appendix_raw=raw_read(prior,"run/NEW_EXPOSURE_APPENDIX.private.json.gz",APPENDIX_SHA,"latest128 exposed identities")
    appendix=json.loads(gzip.decompress(appendix_raw))
    need(type(appendix) is list and len(appendix)==128,"latest exposed slots")
    new=[x["signature"] for x in appendix]
    need(all(type(x) is str for x in new) and len(set(new))==128 and not set(new)&set(earlier_rows),"actual previous challenge unique/disjoint identities")
    need(set(history_rows)==set(earlier_rows)|set(new),"exact historical union")
    records=[];copied=[]
    for item in rows:
        rel=item["path"]
        if not rel.startswith("inputs/") or rel.startswith("inputs/models/") or rel in ("inputs/known_signatures.jsonl","inputs/known_sha256.bin"):continue
        need(rel.startswith("inputs/original_sources/") or rel.startswith("inputs/vendor/") or rel=="inputs/parent_template.private.json.gz","only fixed original physics/source dependencies")
        b=raw_read(prior,rel,item["sha256"],"unchanged source/physics",item["bytes"])
        records.append(write(out,rel,b));copied.append(rel)
    need(len(copied)==18,"all original dependency files")
    records.append(write(out,"inputs/known_signatures.jsonl",history))
    binary=b"".join(hashlib.sha256(x.encode()).digest() for x in history_rows)
    need(len(binary)==3824*32 and len({binary[i:i+32] for i in range(0,len(binary),32)})==3824,"full SHA256 bijection")
    records.append(write(out,"inputs/known_sha256.bin",binary))
    manifest_path=Path(a.matched_output_manifest).resolve(strict=True)
    manifest_raw=raw_read(manifest_path.parent,manifest_path.name,BP_OUTPUT_MANIFEST_SHA,"sealed matched161 science manifest")
    m=json.loads(manifest_raw);science=m["files"] if isinstance(m,dict) else m
    science_index={x["path"]:x for x in science};need(len(science_index)==len(science) and len(science)==2490,"sealed matched161 extent")
    identities={}
    for name,(rel,pin) in MODEL_SOURCES.items():
        need(rel in science_index and science_index[rel]["sha256"]==pin and science_index[rel]["bytes"]==17592,"endpoint in complete sealed science manifest")
        b=raw_read(matched,rel,pin,"existing complete frozen endpoint",17592)
        identity=inspect_f32(b);records.append(write(out,"inputs/models/"+name+".safetensors",b))
        identities[name]={"source_relative_path":rel,"sha256":pin,"bytes":len(b),**identity}
    need(len(records)==24,"24 complete scientific input files")
    identity={"schema":"matched161-heldout128-input-preparation-v1","status":"PREPARED_NOT_EXECUTED",
        "previous_root":str(prior),"matched_root":str(matched),"output_root":str(out),
        "previous_input_manifest_sha256":OLD_INPUT_SHA,"matched_output_manifest_sha256":BP_OUTPUT_MANIFEST_SHA,
        "complete_history_sha256":HISTORY_SHA,"history_count":3824,"union_check":True,
        "full_binary_SHA_mirror_bytes":len(binary),"models":identities,
        "files":records,"source_license_files_in_prior_input_manifest":[x["path"] for x in rows if Path(x["path"]).name.lower().startswith(("license","copying"))],
        "old_original_files_copied_unchanged":copied,"new_casts":0,"Actor":0,"graphs":0,"DP":0,"solver":0,"training":0,"entropy":0}
    obj(out,"INPUT_PREPARATION.private.json",identity)
    obj(out,"INPUT_READ_LEDGER.private.json",{"reads":LEDGER,"new_science":False})
    print(json.dumps({"status":"PREPARED_NOT_EXECUTED","files":len(records),"bytes":sum(x["bytes"] for x in records),"history":3824,"models":4,"Actor":0,"entropy":0}))
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for key in ("previous-root","matched-root","matched-output-manifest","output-root"):ap.add_argument("--"+key,required=True)
    main(ap.parse_args())
