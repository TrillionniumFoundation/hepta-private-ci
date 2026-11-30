"""Whole original archives to one previously completed world; never regenerate."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile
import zlib

ARMS=("KEEP","SEALED_DIRECT","SEALED_BP_RAW_DESCRIPTIVE")


def digest(raw): return hashlib.sha256(raw).hexdigest()
def canonical(obj): return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def unique(pairs):
    out={}
    for key,value in pairs:
        if key in out: raise ValueError("duplicate JSON key")
        out[key]=value
    return out


def parsed(raw):
    def invalid(value): raise ValueError("nonfinite JSON constant")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)


def pin(raw): return dict(bytes=len(raw),sha256=digest(raw))


def checked(raw,expected):
    if (type(expected.get("bytes")) is not int or expected["bytes"]<0
            or pin(raw)!={k:expected[k] for k in ("bytes","sha256")}):
        raise ValueError("whole immutable byte identity differs")
    return raw


def read(path,expected,work,budget,verified,label):
    work["file_reads_attempted"]=work.get("file_reads_attempted",0)+1;budget()
    path=Path(path)
    if path.is_symlink() or not path.is_file(): raise ValueError("owned regular input file required")
    with path.open("rb") as stream: raw=stream.read(expected["bytes"]+1)
    work["file_bytes_read"]=work.get("file_bytes_read",0)+len(raw)
    checked(raw,expected)
    verified[label]=pin(raw)
    work["file_reads_completed"]=work.get("file_reads_completed",0)+1
    budget()
    return raw


def archive(path,expected,work,budget,verified,label):
    raw=read(path,expected,work,budget,verified,label)
    files={}
    with zipfile.ZipFile(io.BytesIO(raw)) as source:
        entries=source.infolist()
        if not 1<=len(entries)<=128 or sum(e.file_size for e in entries)>64<<20:
            raise ValueError("complete bounded original archive")
        for item in entries:
            name=item.filename; parts=PurePosixPath(name).parts
            if (not parts or name.startswith("/") or "\\" in name or
                    any(p in ("",".","..") for p in name.split("/")) or
                    name in files or item.is_dir() or stat.S_ISLNK(item.external_attr>>16) or
                    not 0<=item.file_size<=32<<20 or item.compress_type not in (0,8)):
                raise ValueError("unique complete regular member required")
            work["archive_members_attempted"]=work.get("archive_members_attempted",0)+1;budget()
            value=source.read(item)
            if len(value)!=item.file_size: raise ValueError("complete original member")
            files[name]=value
            work["archive_member_bytes_read"]=work.get("archive_member_bytes_read",0)+len(value)
            work["archive_members_completed"]=work.get("archive_members_completed",0)+1
    manifest=parsed(files["ARTIFACT_MEMBERS.json"])
    rows=manifest["members"]
    expected_names=[r["path"] for r in rows]
    if (len(set(expected_names))!=len(rows) or set(expected_names)!=set(files)-{"ARTIFACT_MEMBERS.json"}
            or manifest.get("unconfirmed_directories_excluded")!=[]):
        raise ValueError("original complete artifact-manifest coverage")
    for row in rows:
        checked(files[row["path"]],row)
        work["archive_members_hash_verified"]=work.get("archive_members_hash_verified",0)+1
        verified[label+"/"+row["path"]]=pin(files[row["path"]]);budget()
    verified[label+"/ARTIFACT_MEMBERS.json"]=pin(files["ARTIFACT_MEMBERS.json"])
    return files


def member(files,basename):
    names=[name for name in files if PurePosixPath(name).name==basename]
    if len(names)!=1: raise ValueError("unique original basename required: "+basename)
    return names[0],files[names[0]]


def recover(capacity,cohort,expected,np,J,G,work,budget):
    cap=parsed(capacity["CAPACITY.json"]);seal=parsed(cohort["COHORT_SEAL.json"])
    if (cap["completed"] is not True or cap["states"]!=expected["states"]
            or cap["actual_new_worlds"]!=0 or seal["entropy_draws"]!=0):
        raise ValueError("original completed seen case only")
    group_name,group=member(capacity,"GROUP_00.frames")
    _,manifest_raw=member(capacity,"MANIFEST.json");manifest=parsed(manifest_raw)
    if manifest["schema"]!="hepta-append-world-groups-v1" or len(manifest["worlds"])!=1:
        raise ValueError("original one-world group manifest")
    row=manifest["worlds"][0]
    group_record=next(g for g in manifest["groups"] if g["name"]=="GROUP_00.frames")
    verified=G.inspect_group(group,group_record,[row],work,budget)
    if verified["tail_status"]!="EMPTY": raise ValueError("uncommitted original group tail")
    index,current=G.decode(group[row["start"]:row["end"]],work,budget)
    checked(current,dict(bytes=cap["current_bytes"],sha256=cap["current_sha256"]))
    if (index!=0 or len(group)!=cap["full_group_bytes"] or
            digest(group[row["start"]:row["end"]])!=cap["full_frame_sha256"]):
        raise ValueError("original complete frame identity")
    recovered=J.recover(current,work,budget)
    point=recovered["checkpoint"]
    if (recovered["tail"]!="COMPLETE" or recovered["verified_bytes"]!=len(current)
            or point["stage"]!="WORLD_COMPLETED" or point["index"]!=0):
        raise ValueError("original complete final checkpoint")
    built=point["construction"];old=point["prefix"];graph,H,X=built["graph"],built["hidden"],built["features"]
    schedule=built["schedule"]
    if (schedule["fit"]!=11 or schedule["original_world"]!=62 or
            schedule["original_gen_index"]!=0 or len(graph["states"])!=expected["states"]):
        raise ValueError("the exact old fit11/world62 identity")
    if digest(canonical(graph))!=old["result"]["graph_canonical_sha256"]:
        raise ValueError("retained original graph identity")
    for value,shape in ((H,(expected["states"],49)),(X,(expected["states"],85))):
        if value.dtype!=np.dtype("<f8") or value.shape!=shape or not np.isfinite(value).all():
            raise ValueError("complete original F64 feature/cache shape")
    if digest(H.tobytes())!=old["result"]["hidden_f64_sha256"]:
        raise ValueError("retained hidden identity")
    heads_raw=checked(cohort["HEADS.f64"],seal["complete_heads"])
    layout=seal["head_layout"];heads={};head_pins={};offset=0
    if len(layout)!=6: raise ValueError("all six original cohort heads")
    for item in layout:
        if item["offset"]!=offset or item["bytes"]!=1568: raise ValueError("whole ordered head layout")
        raw=checked(heads_raw[offset:offset+1568],item);offset+=1568
        if item["fit"]==11:
            if item["arm"] in heads: raise ValueError("duplicate original arm")
            heads[item["arm"]]=np.frombuffer(raw,dtype="<f8").reshape(4,49)
            head_pins[item["arm"]]=item["sha256"]
    if offset!=len(heads_raw) or set(heads)!=set(ARMS): raise ValueError("complete sealed three-arm case")
    if old["head_sha256"]!=head_pins or old["result"]["head_sha256"]!=head_pins:
        raise ValueError("old numerical result/head byte linkage")
    for arm in ARMS:
        arrays=old["raw"][arm]
        if set(arrays)!={"scores","actions","values","occupancy","raw_gap"}:
            raise ValueError("original complete five-array schema")
        for name,value in arrays.items():
            dtype=np.dtype("<i8" if name=="actions" else "<f8")
            shape=(expected["states"],6) if name=="scores" else (expected["states"],)
            if value.dtype!=dtype or value.shape!=shape or not np.isfinite(value).all():
                raise ValueError("old array dtype/shape/finite contract")
            if digest(value.tobytes())!=old["result"]["raw_array_pins"][arm][name]:
                raise ValueError("original array-to-result linkage")
    gz=cohort["PARENT_11.model.json.gz"]
    work["old_model_decodes_attempted"]=work.get("old_model_decodes_attempted",0)+1;budget()
    decoder=zlib.decompressobj(31);model_raw=decoder.decompress(gz,16<<20)
    if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError("one bounded original model gzip stream")
    base=parsed(model_raw)
    work["old_model_decodes_completed"]=work.get("old_model_decodes_completed",0)+1
    budget()
    return dict(graph=graph,cached_hidden=H,cached_features=X,old=old,base=base,
        heads=heads,head_pins=head_pins,original_build_return=built["original_build_return"],
        selected_original_members=dict(group=group_name,heads="HEADS.f64",parent="PARENT_11.model.json.gz"),
        original_current=pin(current),original_capacity=cap,original_cohort_seal=pin(cohort["COHORT_SEAL.json"]))
