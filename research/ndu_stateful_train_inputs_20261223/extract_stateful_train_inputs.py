"""Fixed head8 and train-only raw input preparation; stdlib, no ML imports."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import stat
import struct
import sys
import traceback
import zipfile

ARCHIVE = {"bytes":47396463,"sha256":"e59ad0d05752501e9519f7cc1b23d8dc2a38e290ae55384a6bc1372bca22100f"}
BANK = {"bytes":2803293,"sha256":"173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5"}
HEAD8 = {"bytes":3308588,"sha256":"90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654"}
LAYOUT = {"bytes":5415,"sha256":"4fc62b34f96f6ebe23bb8e516ec91fd0d2e81177e056a0c987ed1a3e63a3e3d0"}
BANK_MANIFEST_SHA = "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
CODEC = {"bytes":7793,"sha256":"434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f"}
CONTEXTS = tuple(range(8,16))
MODES = ("text","image","audio","video")
EXT = ("utf8","png","wav","avi")
MAX_RAW = 1545639
MAX_ZIP = MAX_RAW + 37*(76+2*128) + 22

def need(ok, message):
    if not ok:
        raise ValueError(message)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def parse(raw):
    def unique(pairs):
        out = {}
        for key,value in pairs:
            need(key not in out,"Duplicate JSON key")
            out[key] = value
        return out
    def invalid(_):
        raise ValueError("Nonfinite JSON")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)

def no_ml():
    need(not any(name==p or name.startswith(p+".") for name in sys.modules
                 for p in ("torch","numpy","scipy","mpmath")),"No ML/dependency modules")
    return True

def stamp(s):
    return {k:getattr(s,k) for k in
            ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")}

def read(path, cap):
    need(path.is_absolute() and path.parent.resolve()==path.parent,"Canonical original path")
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1
             and 0 < before.st_size <= cap,"Single-link bounded regular original")
        raw = f.read(cap+1)
        after = os.fstat(f.fileno())
    need(stamp(before)==stamp(after) and len(raw)==before.st_size,"Original changed during read")
    return raw,stamp(after)

def put(path, raw):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with path.open("xb") as f:
        os.fchmod(f.fileno(),0o600); f.write(raw); f.flush(); os.fsync(f.fileno())
    need(path.read_bytes()==raw,"New output exact readback")

def member(z, name, cap, access, kind):
    rel = PurePosixPath(name)
    need(type(name) is str and not rel.is_absolute() and ".." not in rel.parts
         and "\\" not in name and "\0" not in name and str(rel)==name,"Safe archive name")
    info = z.getinfo(name)
    need(not info.is_dir() and not info.flag_bits&1 and 0 <= info.file_size <= cap
         and stat.S_IFMT(info.external_attr>>16) in (0,stat.S_IFREG),"Regular bounded ZIP member")
    raw = z.read(name)
    need(len(raw)==info.file_size,"ZIP member extent")
    access.append({"member":name,"kind":kind,**identity(raw)})
    return raw

def descriptor(value, cap):
    need(type(value) is dict and set(value)=={"name","bytes","sha256"}
         and type(value["bytes"]) is int and 0 < value["bytes"] <= cap
         and type(value["name"]) is str and type(value["sha256"]) is str
         and len(value["sha256"])==64
         and all(c in "0123456789abcdef" for c in value["sha256"]),"Exact original descriptor")
    return {k:value[k] for k in ("bytes","sha256")}

def layout_check(raw):
    need(identity(raw)==LAYOUT,"Exact original head8 layout")
    value = parse(raw)
    need(value["sha256"]==HEAD8["sha256"] and value["arm"]=="phase_trainable"
         and value["parameters"]==value["active_parameters"]==827147
         and value["phase"]["steps"]==4 and value["phase"]["train_body"] is True,
         "Original full phase flags")
    rows = value["layout"]
    need(type(rows) is list and len(rows)==19 and len({r["name"] for r in rows})==19,
         "All original unique parameter blocks")
    offset = 0
    for row in rows:
        need(type(row["offset"]) is int and row["offset"]==offset
             and type(row["bytes"]) is int and row["bytes"]>0
             and type(row["shape"]) is list and all(type(x) is int and x>0 for x in row["shape"])
             and row["bytes"]==4*math.prod(row["shape"])
             and row["requires_grad"] is True,"Original contiguous complete layout")
        offset += row["bytes"]
    need(offset==HEAD8["bytes"],"All head8 checkpoint bytes accounted")
    return value

def prepare(args, report, out):
    inputs = (("science",Path(args.science),ARCHIVE["bytes"],ARCHIVE),
              ("bank",Path(args.bank),BANK["bytes"],BANK),
              ("codec",Path(args.codec),CODEC["bytes"],CODEC),
              ("protocol",Path(args.protocol),65536,None),
              ("extractor",Path(__file__).resolve(),65536,None))
    raw = {}
    for key,path,cap,pin in inputs:
        words, st = read(path,cap)
        report["before"][key] = {"path":str(path),"stat":st,**identity(words)}
        need(pin is None or identity(words)==pin,"Exact original "+key)
        raw[key] = words
    need(identity(raw["protocol"])["sha256"]==args.protocol_sha256
         and identity(raw["extractor"])["sha256"]==args.extractor_sha256,
         "Externally frozen preparation sources")
    protocol = parse(raw["protocol"])
    need(protocol["schema"]=="stateful-fixed-head8-train-input-protocol-v1"
         and protocol["contexts"]==list(CONTEXTS) and protocol["originals"]==
         {"science":ARCHIVE,"bank":BANK,"head8":HEAD8,"head8_layout":LAYOUT,"codec":CODEC},
         "Exact preparation protocol bindings")
    for key in ("codec","protocol","extractor"):
        put(out/"source_originals"/(key+".original"),raw[key])
    no_ml()
    codec = {"__name__":"frozen_stdlib_media_codec","__file__":"frozen_neural_media_codecs.py"}
    exec(compile(raw["codec"],"frozen_neural_media_codecs.py","exec"),codec)
    no_ml()
    files, packets, embeddings, masks = {},[],[],[]
    with zipfile.ZipFile(io.BytesIO(raw["science"])) as z:
        need(len(z.namelist())==len(set(z.namelist())),"Unique original science members")
        checkpoint = member(z,"checkpoints/supervised_08.f32le",HEAD8["bytes"],
                            report["access_log"],"fixed_checkpoint_bytes")
        layout = member(z,"checkpoints/supervised_08.layout.json",LAYOUT["bytes"],
                        report["access_log"],"fixed_checkpoint_layout")
        need(identity(checkpoint)==HEAD8,"Complete original head8 checkpoint")
        layout_check(layout)
        put(out/"inputs"/"head8.f32le",checkpoint)
        report["output_files"]["head8.f32le"] = identity(checkpoint)
        files["original/head8.layout.json"] = layout
    with zipfile.ZipFile(io.BytesIO(raw["bank"])) as z:
        names = z.namelist()
        need(len(names)==len(set(names)),"Unique original bank members")
        matches = [n for n in names if PurePosixPath(n).name=="BANK_MANIFEST.json"]
        need(len(matches)==1,"One original bank manifest")
        manifest_name = matches[0]; prefix = PurePosixPath(manifest_name).parent
        bm = member(z,manifest_name,262144,report["access_log"],"bank_metadata")
        need(identity(bm)["sha256"]==BANK_MANIFEST_SHA,"Original bank metadata identity")
        b = parse(bm)
        need(b["schema"]=="epic16-neural-media-bank-v1" and b["actual_forward_count"]==64
             and b["first12_synthetic_rows_used"]==0 and b["model_parameters_changed"] is False
             and len(b["packets"])==16,"Existing frozen E64 bank")
        selected = [(i,p) for i,p in enumerate(b["packets"]) if p["split"]=="train"]
        need(tuple(i for i,p in selected)==CONTEXTS,"Train8..15 selected before any payload read")
        files["original/BANK_MANIFEST.json"] = bm
        for index,p in selected:
            need(p["mask"]==[1,1,1,1] and all(type(v) is int for v in p["mask"])
                 and all(len(p[k])==4 for k in ("targets","inputs","encoder_rows")),
                 "Four original modalities and explicit present mask")
            ed = p["embedding"]; expected = descriptor(ed,12288)
            need(ed["bytes"]==12288,"Four original F32 embeddings")
            epath = (prefix/PurePosixPath(ed["name"])).as_posix()
            ew = member(z,epath,12288,report["access_log"],"train_embedding")
            need(identity(ew)==expected,"Original embedding identity")
            values = struct.unpack("<3072f",ew)
            need(all(math.isfinite(v) for v in values),"Finite original embeddings")
            for mode,row in enumerate(p["encoder_rows"]):
                need(row["modality"]==MODES[mode]
                     and row["unit_f32_sha256"]==identity(ew[3072*mode:3072*(mode+1)])["sha256"]
                     and row["input_sha256"]==p["inputs"][mode]["sha256"]
                     and abs(math.fsum(v*v for v in values[768*mode:768*(mode+1)])-1)<=1e-4,
                     "Frozen encoder row / corrupted-input descriptor / unit-vector linkage")
            embeddings.append(ew); mw=struct.pack("<4f",*p["mask"]); masks.append(mw)
            entry = {"context_index":index,"split":"train","batch_position":index-8,
                "embedding":{"bundle_member":"embeddings.f32le","offset":12288*(index-8),
                             "original_member":epath,"original_descriptor":ed,**identity(ew)},
                "mask":{"bundle_member":"masks.f32le","offset":16*(index-8),
                        "from_original_integer_metadata":True,"words_hex":mw.hex()},
                "targets":[]}
            for mode,desc in enumerate(p["targets"]):
                expected = descriptor(desc,32768)
                target_member = (prefix/PurePosixPath(desc["name"])).as_posix()
                target = member(z,target_member,32768,report["access_log"],"train_target")
                need(identity(target)==expected,"Original target identity")
                valid,values,reason = codec["decode"](mode,target)
                expected_count = (len(target),3072,16000,12288)[mode]
                need(valid is True and reason=="ok" and len(values)==expected_count
                     and all(type(v) is int for v in values),"Existing fixed-format target decoder")
                decoded_words = struct.pack("<16000h",*values) if mode==2 else bytes(values)
                name = "targets/context_%02d/%s.%s"%(index,MODES[mode],EXT[mode])
                files[name] = target
                entry["targets"].append({"mode":mode,"modality":MODES[mode],"bundle_member":name,
                    "original_member":target_member,"original_descriptor":desc,**identity(target),
                    "decoded_valid":True,"decoded_length":len(values),
                    "decoded_words":{"dtype":"i16le" if mode==2 else "u8",**identity(decoded_words)}})
            packets.append(entry)
    files["embeddings.f32le"]=b"".join(embeddings); files["masks.f32le"]=b"".join(masks)
    manifest = {"schema":"stateful-fixed-head8-train-inputs-v1","contexts":list(CONTEXTS),
        "modalities":list(MODES),"original_science_archive":ARCHIVE,"original_bank_archive":BANK,
        "bank_manifest_sha256":BANK_MANIFEST_SHA,"head8_checkpoint":HEAD8,"head8_layout":LAYOUT,
        "checkpoint_original_member":"checkpoints/supervised_08.f32le",
        "layout_original_member":"checkpoints/supervised_08.layout.json",
        "checkpoint_external_native_name":"head8.f32le","encoder_rerun":False,
        "embeddings_shape":[8,4,768],"masks_shape":[8,4],"storage_dtype":"F32LE",
        "codec_source":CODEC,"preparation_protocol":identity(raw["protocol"]),
        "extractor_source":identity(raw["extractor"]),"packets":packets,
        "files":{k:identity(v) for k,v in files.items()},
        "scope":{"evaluation_payloads_read":0,"original_input_media_payloads_read":0,
                 "target_payloads_read":32,"embedding_payloads_read":8,"ML_imports":0,
                 "checkpoint_numeric_words_decoded":0,"model_encoder_optimizer_calls":0,
                 "quality_or_loss_or_reward_calls":0,"checkpoint_selection":0,
                 "original_manifest_all_split_metadata_parsed":True,
                 "original_archive_opaque_bytes_hashed":True,"full_295_file_revalidation_claimed":False}}
    files["INPUT_MANIFEST.json"]=canonical(manifest)
    need(len(files)==37 and len(files["INPUT_MANIFEST.json"])<=131072
         and sum(map(len,files.values()))<=MAX_RAW,"Prospective complete input member bound")
    for name,words in files.items():
        need(len(name.encode())<=128 and len(words)<=262144,"Bounded private bundle member")
        put(out/"selected_originals"/name,words)
    bundle = out/"inputs"/"stateful_train_inputs.private.zip"
    with bundle.open("xb") as f:
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
            for name in sorted(files):
                info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3
                info.external_attr=(stat.S_IFREG|0o600)<<16;info.compress_type=zipfile.ZIP_STORED
                z.writestr(info,files[name])
        f.flush();os.fsync(f.fileno())
    bw=bundle.read_bytes()
    need(len(bw)<=MAX_ZIP and len(bw)<4<<20 and len(bw)+HEAD8["bytes"]<8<<20,
         "Two actual declared private inputs satisfy installed caps")
    with zipfile.ZipFile(io.BytesIO(bw)) as z:
        need(z.testzip() is None and sorted(z.namelist())==sorted(files),"Full bundle namespace/CRC")
        for name,words in files.items():
            need(z.read(name)==words,"Exact retained member bytes")
    report["output_files"]["stateful_train_inputs.private.zip"]=identity(bw)
    report.update(completed=True,scope=manifest["scope"],bundle_members=37,
        bundle_member_raw_bytes=sum(map(len,files.values())),input_manifest=identity(files["INPUT_MANIFEST.json"]),
        private_declared_files=2,private_declared_bytes=len(bw)+HEAD8["bytes"],
        full_original_head8_and_layout_retained=True,model_or_science_executed=False)
    no_ml()

def main():
    ap=argparse.ArgumentParser()
    for key in ("science","bank","codec","protocol","protocol-sha256","extractor-sha256","output"):
        ap.add_argument("--"+key,required=True)
    args=ap.parse_args();os.umask(0o077);no_ml()
    out=Path(args.output); sources=[Path(args.science),Path(args.bank),Path(args.codec),
                                  Path(args.protocol),Path(__file__).resolve()]
    need(out.is_absolute() and out.parent.resolve()==out.parent
         and not out.exists() and not out.is_symlink(),"Fresh canonical output")
    for path in sources:
        need(path.is_absolute() and path.parent.resolve()==path.parent
             and out!=path and out not in path.parents and path.parent not in out.parents
             and out!=path.parent,"Output isolated from input/source parents")
    out.mkdir(mode=0o700)
    report={"schema":"stateful-fixed-head8-train-input-preparation-v1","completed":False,
            "before":{},"after":{},"access_log":[],"output_files":{},"failures":[]}
    try:
        prepare(args,report,out)
    except BaseException as exc:
        report["failures"].append({"type":type(exc).__name__,"message":str(exc),
                                   "traceback":traceback.format_exc()})
    finally:
        for key,before in report["before"].items():
            try:
                words,st=read(Path(before["path"]),before["bytes"])
                report["after"][key]={"path":before["path"],"stat":st,**identity(words)}
                need(report["after"][key]==before,"Original/source before-after identity changed")
            except BaseException as exc:
                report["failures"].append({"postcheck":key,"type":type(exc).__name__,
                    "message":str(exc),"traceback":traceback.format_exc()})
        report["completed"]=report["completed"] and not report["failures"]
        report["atime_excluded_from_file_identity"]=True
        report["source_and_input_after_checks_passed"]=not report["failures"]
        put(out/"EXTRACTION_RECEIPT.private.json",canonical(report))
    print(json.dumps({"completed":report["completed"],"output_files":report["output_files"],
                      "failure_count":len(report["failures"]),"ML_or_provider_executed":False},sort_keys=True))
    raise SystemExit(0 if report["completed"] else 1)

if __name__=="__main__":
    main()
