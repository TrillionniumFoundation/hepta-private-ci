"""Audit the pinned low-bandwidth consumer. No raw examples are written."""
import argparse, collections, hashlib, io, json, lzma, os, pathlib, runpy, zipfile
os.environ.update(OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check(value):
    if not value:
        raise ValueError("source or dimensions")


def read(folder=None):
    p = ROOT/"history_trimodal.py"
    check(sha(p.read_bytes())=="cdd965b1a482b96799c326f210523121ce910acb3d8e8b9488bca1fb30b9cc56")
    lib = runpy.run_path(str(p))
    raw = (ROOT/"history_av_sources.json").read_bytes()
    check(sha(raw)=="ff88a356041d4e6f81d412e6bb5c569d23c9e469de8e267f447df98d56ba8320")
    spec = json.loads(raw)
    check(spec["repo"]==lib["PROJECT"] and spec["commit"]==lib["REF"])
    rows,_ = lib["catalog"]()
    path,oid,n,digest = rows[-1]
    if folder is None:
        payload, = list(lib["git_blobs"](rows[-1:]))
    else:
        payload = (folder/path).read_bytes()
    lib["identify"](payload,oid,n,digest)
    check(digest==spec["input"]["sha"])
    z = lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=128*1024*1024)
    data = z.decompress(payload,max_length=8*1024*1024)
    check(z.eof and not z.unused_data)
    arrays = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        check(len(archive.infolist())==9)
        for item in archive.infolist():
            check(0<item.file_size<2*1024*1024 and item.filename.endswith(".npy"))
            name = item.filename[:-4]
            check(name not in arrays and name in spec["input"]["arrays"])
            if name in ("tokens","labels"):
                continue
            desc = spec["input"]["arrays"][name]
            arr = np.lib.format.read_array(io.BytesIO(archive.read(item)),allow_pickle=False,max_header_size=4096)
            check(arr.shape==tuple(desc["shape"]) and str(arr.dtype)==desc["dtype"])
            check(sha(arr.tobytes())==desc["sha"])
            if name!="ids":
                check(np.isfinite(arr).all())
            arrays[name] = arr
    check(len(arrays)==7)
    p = arrays["nibbles"]
    codes = np.stack([p>>4,p&15],-1).reshape(7442,4,8)
    levels = arrays["levels"]
    check(np.all(np.diff(arrays["edges"],axis=1)>=0) and np.all(np.diff(levels,axis=1)>=0))
    check(np.all(arrays["audio_train_sd"]>=.01))
    split = arrays["split"].astype(int)
    check([int((split==i).sum()) for i in range(3)]==[4984,1147,1311])
    groups = [s.split("_")[:2] for s in arrays["ids"].tolist()]
    people = [{g[0] for g,k in zip(groups,split) if k==i} for i in range(3)]
    check(sum(map(len,people))==len(set.union(*people)))
    return spec,codes,levels,split,groups


def features(codes,levels):
    return levels[np.arange(8)[None,None,:],codes].astype(np.float64)


def summarize(data):
    spec,codes,levels,split,groups = data
    stats = {}
    for k in (0,1):
        selected = split==k
        z = codes[selected]
        f = features(z,levels)
        stats[str(k)] = {}
        for mode,start in (("visual",0),("audio",4)):
            q = f[:,:,start:start+4]
            r = z[:,:,start:start+4]
            constant = np.all(q==q[:,0:1],axis=(1,2))
            variability = np.mean((q-q.mean(1,keepdims=True))**2,axis=(0,1))
            total = q.var((0,1))
            stats[str(k)][mode] = dict(rows=len(q),constant_frames=int(constant.sum()),
                                        distinct=int(len(np.unique(r.reshape(len(r),-1),axis=0))),
                                        temporal_fraction=(variability/total).tolist())
    for mode,t in spec["archive_held"].items():
        check(abs(1-(t["rmse_pooled_and_quantized"]/t["input_sd"])**2-t["original_variance_explained"])<1e-10)
        check(abs((t["rmse_pooling_only"]/t["rmse_pooled_and_quantized"])**2-t["fraction_of_squared_error_from_pooling"])<1e-10)
    return dict(input_sha256=spec["input"]["sha"],source_only_held_loss_checked_by_arithmetic=True,
                arrays_checked_without_label_or_prompt=7,clips=int(len(codes)),active_bits_per_clip=128,
                original_scalar_counts=[12*28*28,12*64],old_folds_train_dev_only=stats)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=pathlib.Path)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    result = summarize(read(args.root))
    b = json.dumps(result,sort_keys=True,separators=(",",":")).encode()+b"\n"
    out = pathlib.Path(__file__).with_suffix(".json")
    if args.check:
        check(out.read_bytes()==b)
    else:
        with out.open("xb") as f:
            f.write(b)
    print("legacy",sha(b),b.decode())
