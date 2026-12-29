"""One supervised local safetensors roundtrip of a fixed, already reconstructed checkpoint."""
from pathlib import Path
import base64, collections, hashlib, importlib.metadata, io, json, math, os, re, stat, subprocess, sys, tempfile
import numpy as np
import safetensors
import safetensors.numpy as st
import safetensors._safetensors_rust as rust

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/"hepta-hcsn-ce49-shards-2182140c-68"/"first"/"reconstructed"
PINS=("92c988289b8c225a92f25e487ad5d7a1eb7e326eec0fedfc6b75e6f04d85e32f",
      "3bebdf309762a423a4a0b3b134b7a0b5ad65e8c871d9c7f3c9070975affa75d0",
      "e6f17a9e9846bc2bc4ad94cc5431746b59785de3d2681ef2666e8890ae192dfb")
MANIFEST="c66770794b9e197677d8e43bf996466c7853e254d4507988b661f2087361b55c"
TRANSFER="d096d0ebed4a021e4419afdfffee81dcc8ccc5f63de5578fa370443c484b1473"
COMPARISON="82322cf80b9ee55f4e47b71b01bc90440a1ef9ca59d557ff7ca292673f207969"
def enc(obj):
    return json.dumps(obj,separators=(",",":"),sort_keys=True,allow_nan=False).encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def need(ok,why):
    if not ok:
        raise ValueError(why)

def signature(p):
    q=p.lstat()
    need(stat.S_ISREG(q.st_mode),"regular source")
    return q.st_dev,q.st_ino,q.st_size,q.st_mtime_ns,q.st_ctime_ns

def read(p,size=None,digest=None):
    sig=signature(p)
    need(0<sig[2]<35_000_000 and (size is None or sig[2]==size),"bounded length")
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),"rb") as f:
        data=f.read(sig[2]+1)
    need(len(data)==sig[2] and signature(p)==sig and (not digest or sha(data)==digest),"stable bytes")
    return data

def versions():
    need(HERE.name=="hepta-hcsn-ce49-format-2182140c-74" and HERE==Path.cwd() and
         sys.flags.isolated and sys.flags.dont_write_bytecode,"isolated project runtime")
    d=importlib.metadata.distribution("safetensors")
    need(d.version==safetensors.__version__=="0.8.0" and np.__version__=="2.4.1" and
         sys.version_info[:3]==(3,14,4) and sys.byteorder=="little","frozen runtime")
    need(any("huggingface/safetensors" in url for url in d.metadata.get_all("Project-URL",[])),"package source")
    for mod,pin in zip((safetensors,st,rust),PINS):
        p=Path(mod.__file__)
        leaf,=[e for e in d.files if d.locate_file(e)==p]
        b=read(p,leaf.size,pin)
        need(leaf.hash.mode=="sha256" and leaf.hash.value==base64.urlsafe_b64encode(
             hashlib.sha256(b).digest()).decode().rstrip("="),"installed RECORD")

def layout(raw):
    need(len(raw)==157826 and sha(raw)==MANIFEST,"immutable manifest")
    doc=json.loads(raw)
    need(doc["schema"]=="hepta.hcsn.foundation.chunked-parameters.v2" and doc["format"]=="npy-v1-f32le","checkpoint type")
    rows=doc["tensors"]
    big,small,spec=[],[],[]
    need(len(rows)==len(set(row["name"] for row in rows))==208,"all unique")
    for i,row in enumerate(rows):
        c,=row["chunks"]
        need(c["file"]==f"chunk_{i:08d}.npy" and c["offset"]==0 and c["count"]==row["numel"]==math.prod(row["shape"])
             and c["file_bytes"]==128+4*c["count"] and row["dtype"]=="<f4" and row["category"]=="parameter","layout")
        need(type(row["name"]) is str and row["name"] and row["name"]!="__metadata__","tensor key")
        spec.append([i,row["name"],row["shape"],row["dtype"],c["file"],c["count"],row["payload_sha256"]])
        (big if c["count"]*4==4*1024**2 else small).append(i)
    need(len(big)==96 and len(small)==112,"96 large and 112 small")
    groups=[big[i:i+8] for i in range(0,len(big),8)]
    groups[-1].extend(small)
    need(sha(enc(spec))=="8b11a6152c7102671c1d911f01132ea2fc391a8433093b5c889f51e16b8c458a"
         and sha(enc(groups))=="04515556a688f918669051fc03e115570fc5a424008229ba4b45887b96fe4075","preflight")
    return rows,groups,sha(enc(spec))

def name(i):
    return f"pack_{i:02d}.safetensors"

def original(row):
    c,=row["chunks"]
    return read(BASE/c["file"],c["file_bytes"],c["sha256"])

def save_pack(path,rows,group):
    arrays={}
    for i in group:
        r=rows[i]
        b=original(r)
        flat=np.load(io.BytesIO(b),allow_pickle=False)
        need(flat.shape==(r["numel"],) and flat.dtype.str==r["dtype"] and flat.flags.c_contiguous,"original vector")
        arr=flat.reshape(tuple(r["shape"]),order="C")
        need(arr.flags.c_contiguous and arr.tobytes(order="C")==b[128:] and
             sha(memoryview(arr).cast("B"))==r["payload_sha256"],"forward bytes")
        arrays[r["name"]]=arr
    need(not path.exists(),"new output")
    st.save_file(arrays,path)
    path.chmod(0o400)
    return sha(read(path))

def unique(pairs):
    d=dict(pairs)
    need(len(d)==len(pairs),"unique keys")
    return d

def receive_pack(path,rows,group,index,sink):
    # Index twice, once from the wire bytes and once via the official Rust-backed reader.
    b=read(path)
    n=int.from_bytes(b[:8],"little")
    need(0<n<100000 and n%8==0,"bounded padded header")
    header=b[8:8+n]
    meta=json.loads(header,object_pairs_hook=unique)
    payload=memoryview(b)[8+n:]
    arrays=st.load_file(path)
    keys={rows[i]["name"]:i for i in group}
    need(set(meta)==set(arrays)==set(keys),"same exact keys")
    with safetensors.safe_open(path,framework="np") as f:
        need(set(f.keys())==set(keys) and f.metadata() is None,"same key set, no metadata")
    offset=0
    order=[]
    description=[]
    pairs=[]
    reverse_bytes=0
    for k,v in sorted(meta.items(),key=lambda p:p[1]["data_offsets"][0]):
        i=keys[k]
        row=rows[i]
        c,=row["chunks"]
        start,end=v["data_offsets"]
        need(set(v)=={"data_offsets","shape","dtype"} and v["shape"]==row["shape"] and v["dtype"]=="F32"
             and start==offset and end-start==4*row["numel"] and end<=len(payload),"range and axis mapping")
        a=arrays[k]
        need(a.shape==tuple(row["shape"]) and a.dtype.str=="<f4" and a.flags.c_contiguous,"official typed read")
        piece=payload[start:end]
        need(sha(piece)==row["payload_sha256"] and piece==memoryview(a).cast("B"),"typed C-order payload")
        rebuilt=io.BytesIO()
        np.lib.format.write_array(rebuilt,a.reshape(-1,order="C"),version=(1,0),allow_pickle=False)
        data=rebuilt.getvalue()
        need(len(data)==c["file_bytes"] and sha(data)==c["sha256"],"original NPY digest")
        # Dedicated private pipe to this process's parent only. No weight data on stdout.
        sink.write(i.to_bytes(2,"little"))
        sink.write(data)
        reverse_bytes+=len(data)
        offset=end
        order.append(i)
        description.append([i,k,v["shape"],v["dtype"],start,end])
        pairs.append([i,c["sha256"],row["payload_sha256"]])
    need(offset==len(payload) and sorted(order)==sorted(group),"complete data area")
    return dict(index=index,count=len(order),manifest_indices_in_data_order=order,header_bytes=n,
        header_prefix_bytes=8,overhead_bytes=n+8,payload_bytes=len(payload),container_bytes=len(b),
        file_sha256=sha(b),header_sha256=sha(header),data_sha256=sha(payload),
        name_axes_dtype_offsets_sha256=sha(enc(description)),reverse_pairs_sha256=sha(enc(pairs)),
        ordered_header_reencoded=(json.dumps({rows[i]["name"]:{"dtype":"F32","shape":meta[rows[i]["name"]]["shape"],"data_offsets":meta[rows[i]["name"]]["data_offsets"]} for i in order},separators=(",",":")).encode().ljust(n,b" ")==header),
        verified_keys=len(keys),verified_shapes=len(keys),verified_f32=len(keys),reversed_npy_bytes=reverse_bytes)

def receiver(fd):
    # Here the original directory is never opened. Only the private containers,
    # fixed release manifest and the data pipe are needed for a lossless return.
    need(fd>2 and stat.S_ISFIFO(os.fstat(fd).st_mode),"private pipe")
    token=sys.stdin.buffer.readline(100).decode("ascii").rstrip("\n")
    need(re.fullmatch(r"packs-[a-z0-9_]{8}",token),"temporary directory")
    folder=HERE/token
    need(folder.resolve()==folder and folder.is_dir() and stat.S_IMODE(folder.stat().st_mode)==0o700,"private root")
    rows,groups,_=layout(sys.stdin.buffer.read(157827))
    need(set(p.name for p in folder.iterdir())=={name(i) for i in range(12)},"only 12 packs")
    with os.fdopen(fd,"wb") as pipe:
        reports=[receive_pack(folder/name(i),rows,g,i,pipe) for i,g in enumerate(groups)]
    print(enc({"packs":reports,"reader_only_original_manifest":True}).decode())

def reverse(folder,raw,rows):
    r,w=os.pipe()
    child=subprocess.Popen([sys.executable,"-IB",str(Path(__file__).resolve()),"--private-receive",str(w)],
            cwd=HERE,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,pass_fds=(w,))
    os.close(w)
    seen=set()
    count=0
    try:
        child.stdin.write(folder.name.encode()+b"\n"+raw)
        child.stdin.close()
        child.stdin=None
        with os.fdopen(r,"rb") as stream:
            while True:
                frame=stream.read(2)
                if not frame:
                    break
                i=int.from_bytes(frame,"little")
                need(len(frame)==2 and i<len(rows) and i not in seen,"return index")
                seen.add(i)
                source=original(rows[i])
                need(stream.read(len(source))==source,"full original bytes, including header")
                count+=len(source)
        out,errors=child.communicate(timeout=30)
        need(child.returncode==0 and not errors,"worker_exit_"+str(child.returncode))
        need(count==403322992 and seen==set(range(208)),"all original NPY files")
        body=json.loads(out)
        need(body["reader_only_original_manifest"] and len(body["packs"])==12,"child evidence")
        return body["packs"]
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()

def run():
    need(BASE.is_dir() and BASE.resolve()==BASE,"fixed original directory")
    read(BASE.parent/"transfer.json",digest=TRANSFER)
    read(BASE.parent.parent/"replay/compare.json",digest=COMPARISON)
    raw=read(BASE/"manifest.json",157826,MANIFEST)
    rows,groups,spec=layout(raw)
    paths=[BASE/"manifest.json"]+[BASE/r["chunks"][0]["file"] for r in rows]
    need(set(BASE.iterdir())==set(paths),"source inventory")
    before=[signature(p) for p in paths]
    with tempfile.TemporaryDirectory(prefix="packs-",dir=HERE) as scratch:
        folder=Path(scratch)
        writer_hashes=[save_pack(folder/name(i),rows,g) for i,g in enumerate(groups)]
        packs=reverse(folder,raw,rows)
        need(writer_hashes==[r["file_sha256"] for r in packs],"writer/reader binding")
    need(not folder.exists() and before==[signature(p) for p in paths] and
         read(BASE/"manifest.json",157826,MANIFEST)==raw and set(BASE.iterdir())==set(paths),"cleanup and input stability")
    total=sum(v["container_bytes"] for v in packs)
    overhead=sum(v["overhead_bytes"] for v in packs)
    need(total==403296368+overhead and sum(v["reversed_npy_bytes"] for v in packs)==403322992,"byte conservation")
    return dict(packs=packs,script_sha256=sha(read(Path(__file__))),manifest_sha256=MANIFEST,
        transfer_sha256=TRANSFER,comparison_sha256=COMPARISON,stored_record_sha256=list(PINS),
        tensor_spec_sha256=spec,groups_sha256=sha(enc(groups)),python=[3,14,4],numpy=[2,4,1],safetensors=[0,8,0],
        pack_count=len(groups),unique_keys=208,payload_bytes=403296368,npy_bytes=403322992,manifest_bytes=len(raw),
        container_bytes=total,header_prefix_and_json_bytes=overhead,container_plus_original_manifest=total+len(raw),
        original_minus_pack_bytes=403322992-total,reverse_exact_files=208,original_stable_files=209,
        separate_process=True,different_trust_domains=0,temporary_containers_deleted=True,
        model_executed=False,generated_checkpoint=False,training=False,external_transfer=False,tmt1_claim=False)

if __name__=="__main__":
    os.umask(0o077)
    versions()
    if sys.argv[1:]==["--roundtrip"]:
        receipt=enc(run())+b"\n"
        with (HERE/"receipt.json").open("xb") as target:
            target.write(receipt)
            target.flush()
            os.fsync(target.fileno())
        sys.stdout.buffer.write(receipt)
    elif len(sys.argv)==3 and sys.argv[1]=="--private-receive":
        receiver(int(sys.argv[2]))
    else:
        raise SystemExit("Explicit opt-in --roundtrip required")
