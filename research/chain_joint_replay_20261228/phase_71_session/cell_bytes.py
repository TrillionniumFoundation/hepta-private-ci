"""Read-only byte projection for the one frozen 0.1B v2 run. Standard library only."""
from pathlib import Path, PurePosixPath
import ast, hashlib, io, json, math, os, stat, struct, zipfile

ARCHIVE="a8ec3bace296aa295f6224a7ecc475c86e040947c40f4e14da981f15833925a7"
MANIFEST="c66770794b9e197677d8e43bf996466c7853e254d4507988b661f2087361b55c"
EXECUTION="1ffc1ae837f5de8e94928f2c8ae818a0c2b9117033019ab78bf49917311a167e"
COMMIT="2182140cc7345f7901e5e6541736449bcb6163ce"
RUN="results_0p1b_v2/"
EVIDENCE="evidence_v2_2182140c.zip"

def need(ok,label):
    if not ok:
        raise ValueError(label)

def enc(x):
    return json.dumps(x,allow_nan=False,separators=(",",":"),sort_keys=True).encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def signature(path):
    st=path.lstat()
    need(stat.S_ISREG(st.st_mode),"regular files only")
    return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns

def checked(path,size):
    sig=signature(path)
    need(sig[2]==size and 0<size<=8388608,"declared file length")
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"rb") as f:
        st=os.fstat(f.fileno())
        need((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==sig,"stable open")
        b=f.read(size+1)
    need(len(b)==size and signature(path)==sig,"stable read")
    return b

def header(numel):
    # This run has a 128-byte NPY 1.0 header for each one-dimensional chunk.
    raw=("{'descr': '<f4', 'fortran_order': False, 'shape': ("+str(numel)+",), }").encode("ascii")
    need(len(raw)<118,"file header bound")
    return b"\x93NUMPY\x01\x00"+struct.pack("<H",118)+raw.ljust(117,b" ")+b"\n"

def npy(raw,desc,shape):
    need(raw[:8]==b"\x93NUMPY\x01\x00","NPY version")
    size=int.from_bytes(raw[8:10],"little")
    need(size<=512 and len(raw)>10+size,"NPY bounds")
    spec=ast.literal_eval(raw[10:10+size].decode("ascii").strip())
    need(set(spec)=={"descr","fortran_order","shape"} and spec["descr"]==desc and
         spec["fortran_order"] is False and type(spec["shape"]) is tuple and
         all(type(n) is int and n>0 for n in spec["shape"]),"C-order array layout")
    need(spec["shape"]==shape if shape is not None else len(spec["shape"])==1,"array shape")
    value=memoryview(raw)[10+size:]
    need(len(value)==math.prod(spec["shape"])*{"<f4":4,"|u1":1}[desc],"array length")
    return value

def arrays(blob,spec):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        need(sorted(z.namelist())==sorted(k+".npy" for k in spec) and
             sum(x.file_size for x in z.infolist())<=2000000,"NPZ members")
        return {k:npy(z.read(k+".npy"),desc,shape) for k,(desc,shape) in spec.items()}

def words(raw):
    return [v[0] for v in struct.iter_unpack("<I",raw)]

def numbers(v):
    need(all((word & 0x7f800000)!=0x7f800000 for word in v),"finite float32 representation")
    return sum(int((word & 0x7fffffff)!=0) for word in v)

def inline_npy(payload):
    # Reframe just one contiguous patch array as a 1-D NPY. No source tensor
    # bytes and no header from an original chunk enter this function.
    need(0<len(payload)<=16384 and len(payload)%4==0,"one complete ACT tensor")
    count=len(payload)//4
    value=header(count)+payload.tobytes()
    need(npy(value,"<f4",(count,))==payload,"in-memory NPY round trip")
    return value

def check(root):
    need(root.name=="hepta-hcsn-ce49-v2-2182140c-run01" and not root.is_symlink(),"fixed test root")
    archive=checked(root/EVIDENCE,2537667)
    need(sha(archive)==ARCHIVE,"pinned raw archive")
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        need(len(z.namelist())==103,"original archive members")
        launch=json.loads(z.read("proof/launch.json"))
        plan=json.loads(z.read("proof/v2_plan.json"))
        need(plan["commit"]==COMMIT and plan["original_manifest_sha256"]==MANIFEST,"release and model")
        need(launch["host"]=="pocket4" and launch["args"][:3]==["-m",plan["entry"],"--model"] and
             Path(launch["cwd"])==root,"original invocation")
        folder=Path(launch["args"][3])
        need(folder.name=="0.1B" and folder.parent.name=="models" and folder.is_absolute()
             and folder.is_dir() and not folder.is_symlink(),"designated checkpoint only")
        need(sha(z.read(RUN+"EXECUTION.json"))==EXECUTION,"v2 record")
        executed=json.loads(z.read(RUN+"EXECUTION.json"))
        need(executed["runtime_version"]==2 and executed["status"]=="passed" and executed["source_unchanged"],"v2 success")
        adopt=json.loads(z.read(RUN+"adopt/REPORT.json"))
        resume=json.loads(z.read(RUN+"resume/REPORT.json"))
        winner=PurePosixPath(adopt["adopted_directory"]).name
        need(winner=="race_1" and adopt["pid"]!=resume["pid"],"recorded winner and cold process")
        prefix=RUN+"adopt/"+winner+"/"
        material={k:z.read(prefix+k) for k in ("ADOPTED.json","transition.json","state.npz","head_edit.npz","head_edit.json")}
        for k in ("head_edit.npz","head_edit.json"):
            need(material[k]==z.read(RUN+"baseline/patch/"+k),"original prepared edit")
        need(material["ADOPTED.json"]==z.read(prefix+"READY.json"),"same marker bytes")
        need(z.read(RUN+"adopt/SUFFIX.npz")==z.read(RUN+"resume/SUFFIX.npz"),"continuous and resumed suffix")
    marker=json.loads(material["ADOPTED.json"])
    trans=json.loads(material["transition.json"])
    need(adopt["status"]==resume["status"]=="passed" and
         all(r["runtime_version"]==2 and all(v["passed"] for v in r["checks"]) for r in (adopt,resume)) and
         [len(r["checks"]) for r in (adopt,resume)]==[37,17],"validated adoption and resume")
    need(sha(material["ADOPTED.json"])==adopt["marker_sha256"] and marker=={"schema":trans["schema"],
         "transition_sha256":sha(material["transition.json"])},"adopted transition binding")
    prior,updated=trans["before_binding"],trans["after_binding"]
    need(trans["head"]=="ACT" and trans["next_event_index"]==3 and trans["source"]==adopt["source"]==resume["source"]
         and prior["base_manifest_sha256"]==MANIFEST and prior["head_edit"] is None and prior["generation"]==7,
         "historical origin")
    patch={"manifest_sha256":sha(material["head_edit.json"]),"arrays_sha256":sha(material["head_edit.npz"])}
    need(updated==dict(prior,generation=8,head_edit=patch) and updated==adopt["binding"],"unchanged base and one generation")
    edit=json.loads(material["head_edit.json"])
    need(edit["parent_manifest_sha256"]==MANIFEST and edit["arrays_sha256"]==patch["arrays_sha256"],"material proof")
    state=arrays(material["state.npz"],{"b":("<f4",(24,1,1024)),"ready":("<f4",(24,1,1024)),"metadata":("|u1",None)})
    meta=json.loads(bytes(state["metadata"]))
    need(meta["binding"]==updated and meta["next_event_index"]==3 and
         sha(material["state.npz"])==trans["state_sha256"] and
         all(sha(state[k])==meta[k+"_sha256"] for k in ("b","ready")),"v2 saved state")
    need(sha(enc([prior,3,trans["before_identity"],sha(state["b"]),sha(state["ready"])]))==trans["prior_token"],
         "same session prefix")
    mats=arrays(material["head_edit.npz"],{p+n:("<f4",shape) for p in ("old_","")
                for n,shape in (("weight",(4,1024)),("bias",(4,)))})
    manifest=checked(folder/"manifest.json",157826)
    need(sha(manifest)==MANIFEST,"original manifest")
    doc=json.loads(manifest)
    rows=doc["tensors"]
    need(len(rows)==len({r["name"] for r in rows})==208 and doc["format"]=="npy-v1-f32le" and
         doc["schema"]=="hepta.hcsn.foundation.chunked-parameters.v2","source format")
    inventory={}
    for i,row in enumerate(rows):
        need(row["dtype"]=="<f4" and row["category"]=="parameter" and len(row["chunks"])==1,"tensor layout")
        c=row["chunks"][0]
        need(c["file"]==f"chunk_{i:08d}.npy" and c["offset"]==0 and c["count"]==row["numel"]==math.prod(row["shape"])
             and c["file_bytes"]==128+4*c["count"],"physical layout")
        inventory[row["name"]]=(i,row,c)
    paths=[folder/"manifest.json"]+[folder/value[2]["file"] for value in inventory.values()]
    signatures=[signature(p) for p in paths]
    body=hashlib.sha256(enc(doc["metadata"]["config"]))
    base_heads,after_heads,reversed_heads={},{},{}
    chunks=[]
    source_payload=0
    kept_physical=0
    for key,(i,row,c) in sorted(inventory.items()):
        raw=checked(folder/c["file"],c["file_bytes"])
        need(sha(raw)==c["sha256"] and raw[:128]==header(c["count"]),"original framed chunk")
        payload=memoryview(raw)[128:]
        source_payload+=len(payload)
        digest=sha(payload)
        need(digest==row["payload_sha256"],"original payload")
        if not key.startswith("heads."):
            body.update(enc([key,row["shape"]]))
            body.update(payload)
        else:
            base_heads[key]=after_heads[key]=reversed_heads[key]=digest
        if key not in ("heads.ACT.bias","heads.ACT.weight"):
            kept_physical+=len(raw)
            continue
        role=key.split(".")[-1]
        before=mats["old_"+role]
        current=mats[role]
        count=c["count"]
        prior_npy=inline_npy(before)
        next_npy=inline_npy(current)
        need(prior_npy==raw and sha(prior_npy)==c["sha256"] and len(next_npy)==len(raw),"recreated exact old file")
        need(next_npy[:128]==prior_npy[:128] and next_npy!=prior_npy,"same layout and changed content")
        old,now=words(before),words(current)
        old_nonzero,new_nonzero=numbers(old),numbers(now)
        need(old_nonzero==row["nonzero"]==c["nonzero"] and len(old)==len(now)==count,"previous head")
        width=math.prod(row["shape"][1:])
        need(before[4*width:]==current[4*width:] and before[:4*width]!=current[:4*width],"only first output coordinate")
        changed_words=sum(a!=b for a,b in zip(old,now))
        changed_bytes=sum(a!=b for a,b in zip(before,current))
        after_heads[key]=sha(memoryview(next_npy)[128:])
        reversed_heads[key]=sha(memoryview(prior_npy)[128:])
        chunks.append(dict(index=i,name=key,file=c["file"],shape=row["shape"],npy_bytes=len(raw),payload_bytes=len(current),
             old_nonzero=old_nonzero,new_nonzero=new_nonzero,changed_float32_words=changed_words,changed_byte_positions=changed_bytes,
             before_payload_sha256=digest,after_payload_sha256=sha(current),before_npy_sha256=c["sha256"],
             projected_after_npy_sha256=sha(next_npy),recover_prior_file_using_old_array=True))
    chunks.sort(key=lambda r:r["index"])
    reference={"body":body.hexdigest(),"heads":base_heads}
    target={"body":body.hexdigest(),"heads":after_heads}
    reverse={"body":body.hexdigest(),"heads":reversed_heads}
    need(len(base_heads)==14 and len(chunks)==2 and [c["index"] for c in chunks]==[204,205],"two physical files")
    need(reference==trans["before_identity"] and target==trans["after_identity"] and reverse==reference,
         "exact complete identity before, overlay and reverse")
    need([signature(p) for p in paths]==signatures and sha(checked(folder/"manifest.json",157826))==MANIFEST,
         "original stable during check")
    patch_bytes=len(material["head_edit.json"])+len(material["head_edit.npz"])
    session_bytes=sum(map(len,material.values()))
    after_2=sum(c["npy_bytes"] for c in chunks)
    flow=kept_physical+after_2
    need(source_payload==403296368 and flow==403322992,"checkpoint byte inventory")
    full=flow+len(manifest)
    return dict(commit=COMMIT,archive_sha256=ARCHIVE,execution_sha256=EXECUTION,original_manifest_sha256=MANIFEST,
        historical_nonzero_scalars=doc["counts"]["nonzero_parameter_scalars"],
        projected_nonzero_scalars=doc["counts"]["nonzero_parameter_scalars"]+sum(c["new_nonzero"]-c["old_nonzero"] for c in chunks),
        projected_chunk_hashes_are_authoritative=False,old_npy_reframed_exactly=True,
        new_npy_payload_reparsed=True,selected_bytes_written=0,additional_sidecar_data_excluded=True,
        verified_unchanged_original_files=209,unchanged_base_tensor_files=206,unchanged_physical_bytes=kept_physical,
        file_count=208,chunk_payload_bytes=source_payload,chunk_physical_bytes=flow,manifest_bytes=len(manifest),
        full_base_bytes=full,full_base_plus_prepared_edit_bytes=full+patch_bytes,
        full_base_plus_cold_session_bytes=full+session_bytes,projected_two_flat_npy_bytes=after_2,
        projected_two_payload_bytes=sum(c["payload_bytes"] for c in chunks),
        changed_float32_word_bytes=4*sum(c["changed_float32_words"] for c in chunks),
        changed_byte_positions=sum(c["changed_byte_positions"] for c in chunks),
        prepared_edit_bytes=patch_bytes,cold_session_increment_bytes=session_bytes,
        cold_session_additional_to_edit_bytes=session_bytes-patch_bytes,
        cold_session_file_bytes={k:len(v) for k,v in material.items()},hot_edit_included_in_cold_total=True,
        kept_206_plus_patch_only_bytes=full-after_2+patch_bytes,
        kept_206_plus_cold_session_only_bytes=full-after_2+session_bytes,
        after_identity_exact=True,before_identity_exact=True,reverse_identity_exact=True,
        before_identity_sha256=sha(enc(reference)),after_identity_sha256=sha(enc(target)),
        body_unchanged=True,unchanged_head_tensors=12,generations=[7,8],cursor=3,changed_chunks=chunks,
        prior_binding_must_be_retained=True,production_authorized=False,executed_model=False,applied_update=False,
        generated_checkpoint=False,network_experiment=False,rollback_executed=False,additional_evaluation_tasks=0)

if __name__=="__main__":
    print(enc(check(Path(__file__).resolve().parents[1])).decode())
