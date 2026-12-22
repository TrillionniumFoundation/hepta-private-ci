"""Verify and retain one normal H3 export; byte work only, no quality recomputation."""
from pathlib import Path
import argparse,hashlib,io,json,os,resource,stat,time,zipfile

KEY="wsp601614-capital-known160-excluded32-e3-c82-20261220-h3"
CONFIG_SHA="5f668971b4a0e21426bac1748728fdcff2b9d01cf87e49d23d61c3a2b8100b83"
CLOUD_SHA="6938bae423f878505f8f592291fd34e3b2260205d24ad857d2e2e48fb5829023"
INTENT_SHA="ac9f19a4de3025ceadea9336bdddaf641402af2dbaae5e97c55f727363cfbd82"
MIB=1048576

def need(ok,why):
    if not ok: raise ValueError(why)

def pin(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def canonical(x):
    return (json.dumps(x,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":"))+"\n").encode()

def parse(b):
    def pairs(items):
        d={}
        for k,v in items:
            need(k not in d,"duplicate JSON key")
            d[k]=v
        return d
    def constant(x): raise ValueError("nonfinite JSON")
    return json.loads(b,object_pairs_hook=pairs,parse_constant=constant)

def read_regular(path,cap):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"bounded regular input")
        with os.fdopen(fd,"rb",closefd=False) as f: raw=f.read(cap+1)
        b=os.fstat(fd)
        need(len(raw)==a.st_size and (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
             (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),"stable exact input")
        return raw
    finally: os.close(fd)

def write_new(root,name,b):
    p=root/name
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return pin(b)

def main():
    wall,cpu=time.monotonic(),time.process_time()
    parser=argparse.ArgumentParser()
    for n in ("archive","archive-bytes","archive-sha256","router-record-sha256","config","output"):
        parser.add_argument("--"+n,required=True)
    a=parser.parse_args()
    size=int(a.archive_bytes)
    for digest in (a.archive_sha256,a.router_record_sha256):
        need(len(digest)==64 and all(c in "0123456789abcdef" for c in digest),"actual digest syntax")
    need(0<size<=64*MIB,"outer archive cap")
    resource.setrlimit(resource.RLIMIT_CPU,(15,16))
    resource.setrlimit(resource.RLIMIT_AS,(256*MIB,256*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32*MIB,32*MIB))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    cfg_raw=read_regular(a.config,512*1024)
    need(pin(cfg_raw)=={"bytes":399151,"sha256":CONFIG_SHA},"fixed H3 CONFIG")
    cfg=parse(cfg_raw);names=cfg["artifacts"]
    need(cfg["key"]==KEY and len(names)==len(set(names))==30 and
         all(type(n) is str and n.isascii() and Path(n).name==n for n in names),"thirty frozen names")
    raw=read_regular(a.archive,64*MIB)
    need(pin(raw)=={"bytes":size,"sha256":a.archive_sha256},"complete original export")
    outer_names={"artifacts/00_COMPLETE_H3.zip","logs/stdout.log","logs/stderr.log",
                 "COLLECTED_ROUTER_RECORD_CANONICAL.json","EXPORT_MANIFEST.json"}
    with zipfile.ZipFile(io.BytesIO(raw)) as outer:
        info=outer.infolist()
        need(len(info)==len({i.filename for i in info})==5 and {i.filename for i in info}==outer_names,
             "five exact normal export members")
        for i in info:
            cap=32*MIB if i.filename=="artifacts/00_COMPLETE_H3.zip" else 8*MIB if i.filename.startswith("logs/") else 128*1024
            need(not i.is_dir() and i.compress_type==zipfile.ZIP_DEFLATED and not(i.flag_bits&1) and
                 (i.external_attr>>16)==0o100600 and 0<=i.file_size<=cap,"bounded regular outer member")
        need(sum(i.file_size for i in info)<=48*MIB+256*1024,"outer expanded total")
        record_raw=outer.read("COLLECTED_ROUTER_RECORD_CANONICAL.json")
        need(hashlib.sha256(record_raw).hexdigest()==a.router_record_sha256,"actual normal record exact pin")
        record=parse(record_raw);export=parse(outer.read("EXPORT_MANIFEST.json"))
        need(record["request_id"]==KEY and record["state"]=="COLLECTED" and record["digest"]==INTENT_SHA and
             record["intent"]["source_sha256"]==CLOUD_SHA and
             hashlib.sha256(json.dumps(record["intent"],sort_keys=True,separators=(",",":")).encode()).hexdigest()==INTENT_SHA,
             "actual normal source and complete intent")
        need(record["receipts"]["release"]["phase"]=="released" and record["effects"]["release"]["status"]=="confirmed" and
             not record["outputs"]["missing_expected_artifacts"],"normal complete collection and release")
        rows=record["outputs"]["files"];logs=record["outputs"]["logs"]
        need(len(rows)==1 and rows[0]["name"]==KEY+"/00_COMPLETE_H3.zip" and
             record["intent"]["artifacts"]==[KEY+"/00_COMPLETE_H3.zip"],"router retained one original archive")
        need(set(logs)=={"stdout","stderr"} and all(v["complete"] is True for v in logs.values()),"two complete normal streams")
        originals=export["original_files"]
        need(export["schema"]=="wsp-H3-collected-archive-export-v1" and export["request_id"]==KEY and
             len(originals)==len({x["member"] for x in originals})==3 and
             {x["member"] for x in originals}==outer_names-{"COLLECTED_ROUTER_RECORD_CANONICAL.json","EXPORT_MANIFEST.json"},
             "three original transport identities")
        actual_rows={"artifacts/00_COMPLETE_H3.zip":rows[0],**{"logs/"+k+".log":v for k,v in logs.items()}}
        for x in originals:
            old=actual_rows[x["member"]]
            need(x["source_path"]==old["path"] and all(x[k]==old[k] for k in ("bytes","sha256")),"export/normal record join")
        inner_raw=outer.read("artifacts/00_COMPLETE_H3.zip")
        need(pin(inner_raw)=={k:rows[0][k] for k in ("bytes","sha256")},"normal original archive identity")
        with zipfile.ZipFile(io.BytesIO(inner_raw)) as inner:
            items=inner.infolist();manifest_name="COMPLETE_ARCHIVE_MANIFEST.json"
            expected_order=sorted(names)+[manifest_name]
            need(inner.namelist()==expected_order and len(items)==len({i.filename for i in items})==31,
                 "exact original thirty plus manifest")
            for i in items:
                cap=16384 if i.filename==manifest_name else 4*MIB
                need(not i.is_dir() and i.compress_type==zipfile.ZIP_STORED and not(i.flag_bits&1) and
                     i.create_system==3 and (i.external_attr>>16)==0o100600 and 0<=i.file_size<=cap and
                     i.compress_size==i.file_size,"bounded stored inner member")
            manifest_raw=inner.read(manifest_name);manifest=parse(manifest_raw)
            mr=manifest["originals"]
            need(manifest["schema"]=="wsp-H3-complete-original-artifact-archive-v1" and manifest["scientific_key"]==KEY and
                 manifest["phase"]=="H" and manifest["original_artifact_count"]==30 and
                 manifest["missing_markers_remain_not_produced"] is True and manifest["compression"]=="ZIP_STORED" and
                 manifest["archive_cost_receipt_is_in_normal_stdout"] is True,"original archive manifest contract")
            need(len(mr)==len({x["name"] for x in mr})==30 and [x["name"] for x in mr]==sorted(names) and
                 all(type(x["not_produced"]) is bool and type(x["bytes"]) is int and 0<=x["bytes"]<=4*MIB for x in mr),
                 "complete original metadata and truthful missing flags")
            by_name={x["name"]:x for x in mr}
            exact_size=sum(x["bytes"] for x in mr)+len(manifest_raw)+22+sum(76+2*len(n.encode("ascii")) for n in expected_order)
            need(exact_size==len(inner_raw)<=32*MIB,"exact encoded original archive length")
            output=Path(a.output);output.mkdir(mode=0o700,parents=False,exist_ok=False)
            for d in ("artifacts","logs","transport"):(output/d).mkdir(mode=0o700)
            identities={}
            for i in info:
                b=inner_raw if i.filename=="artifacts/00_COMPLETE_H3.zip" else outer.read(i)
                if i.filename in actual_rows:
                    need(pin(b)=={k:actual_rows[i.filename][k] for k in ("bytes","sha256")},"all original transport byte identities")
                dest="transport/00_COMPLETE_H3.zip" if i.filename=="artifacts/00_COMPLETE_H3.zip" else i.filename
                identities[dest]=write_new(output,dest,b)
            identities["transport/"+manifest_name]=write_new(output,"transport/"+manifest_name,manifest_raw)
            for i in items:
                if i.filename==manifest_name:continue
                b=inner.read(i)
                need(pin(b)=={k:by_name[i.filename][k] for k in ("bytes","sha256")},"every original archived member and CRC")
                identities["artifacts/"+i.filename]=write_new(output,"artifacts/"+i.filename,b)
            receipt={"schema":"H3-normal-export-byte-acceptance-v1","complete_byte_verification":True,"outer_archive":pin(raw),
                     "normal_original_archive":pin(inner_raw),"actual_router_record":pin(record_raw),"config":pin(cfg_raw),
                     "inner_manifest":pin(manifest_raw),"all_retained_files":identities,
                     "not_produced_markers":[x["name"] for x in mr if x["not_produced"]],
                     "quality_recomputed":False,"model_or_tokenizer_loads":0,"scientific_calls":0,"source_bytes_changed":False,
                     "own_cpu_seconds_before_receipt":time.process_time()-cpu,"wall_seconds_before_receipt":time.monotonic()-wall,
                     "peak_rss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                     "original_raw_bytes_do_not_mean_scientific_success":True}
            receipt_pin=write_new(output,"ARCHIVE_BYTE_ACCEPTANCE.json",canonical(receipt))
            for d in (output/"artifacts",output/"logs",output/"transport",output):
                fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
            print(json.dumps({"complete":True,"outer_archive":pin(raw),"normal_archive":pin(inner_raw),"original_members":30,
                              "not_produced":len(receipt["not_produced_markers"]),"receipt":receipt_pin,"model_calls":0},sort_keys=True),flush=True)

if __name__=="__main__":main()

