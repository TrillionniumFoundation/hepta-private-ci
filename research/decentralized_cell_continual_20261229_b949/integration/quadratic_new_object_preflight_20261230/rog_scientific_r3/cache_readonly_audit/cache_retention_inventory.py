"""Read only the completed ROG r3 output tree and NPZ headers. No scientific imports."""
import ast,hashlib,json,os,stat,struct,sys,zipfile
from pathlib import Path
root=Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-independent-rog-20261230-r3/output")
if root.resolve()!=root or not root.is_dir():raise ValueError("fixed unredirected output root required")
rows=[];total=0;npz=[]
identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink)
for dirpath,dirnames,filenames in os.walk(root,followlinks=False):
    if len(rows)>256:raise ValueError("file bound")
    for name in dirnames:
        s=(Path(dirpath)/name).lstat()
        if not stat.S_ISDIR(s.st_mode):raise ValueError("redirected directory")
    for name in sorted(filenames):
        path=Path(dirpath)/name
        if path.resolve()!=path:raise ValueError("redirected file")
        fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
        try:
            before=os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>4<<20:raise ValueError("regular file bound")
            with os.fdopen(os.dup(fd),"rb") as f:raw=f.read(before.st_size+1)
            if len(raw)!=before.st_size or identity(before)!=identity(os.fstat(fd)) or identity(before)!=identity(path.lstat()):raise ValueError("changed file")
        finally:os.close(fd)
        total+=len(raw)
        if total>16<<20:raise ValueError("total bytes bound")
        rel=path.relative_to(root).as_posix()
        rows.append({"path":rel,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
        if path.suffix==".npz":
            import io
            members=[]
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if len(z.infolist())>32 or sum(x.file_size for x in z.infolist())>8<<20:raise ValueError("npz member bound")
                for item in z.infolist():
                    if not item.filename.endswith(".npy"):raise ValueError("unexpected NPZ member")
                    with z.open(item) as f:
                        prefix=f.read(8)
                        if prefix[:6]!=b"\x93NUMPY":raise ValueError("npy header")
                        size_bytes=2 if prefix[6]==1 else 4
                        if prefix[6] not in (1,2,3):raise ValueError("npy version")
                        header_size=int.from_bytes(f.read(size_bytes),"little")
                        if header_size>16384:raise ValueError("header size")
                        h=ast.literal_eval(f.read(header_size).decode("utf-8" if prefix[6]==3 else "latin1").strip())
                        if set(h)!={"descr","fortran_order","shape"}:raise ValueError("header schema")
                        members.append({"name":item.filename,"uncompressed_bytes":item.file_size,"compressed_bytes":item.compress_size,"header":h})
            npz.append({"path":rel,"arrays":members})
rows.sort(key=lambda r:r["path"]);npz.sort(key=lambda r:r["path"])
if len(rows)>256:raise ValueError("file bound")
print(json.dumps({"schema":"hepta.quadratic.rog-r3.readonly-cache-inventory.v1","root":str(root),
"files":rows,"file_count":len(rows),"total_bytes":total,"npz_headers":npz,
"imports_numpy":False,"imports_torch":False,"model_forward_calls":0,"fit_calls":0,
"numeric_arrays_deserialized":False,"source_and_output_files_modified":False},sort_keys=True))
