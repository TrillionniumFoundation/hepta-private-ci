"""Offline audit for the pinned HCSN NPY/NPZ inventory. No file extraction.

Inputs are Git blob bytes from a local content cache, or files from a pinned
checkout. No pickle deserialization, dataset/model execution or network IO.
The output contains counts and statistics, not tensor values or member names.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha1,sha256
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import struct
import zipfile
import zlib

os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np

BASE=Path(__file__).resolve().parent
INDEX="7a3300d5ae6342d84d62f2b4abee57980276889a60375ce8377b4e0960322f16"
MIB=1<<20
LIMIT=dict(file=8*MIB,physical_unique=64*MIB,compressed_member=8*MIB,
           expanded_member=32*MIB,expanded_file=64*MIB,expanded_unique=256*MIB,
           max_ratio=2048,members=1024,header=8192,ndim=16,elements=4*MIB)


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def index():
    b=(BASE/"array_review_index.json").read_bytes()
    check(sha256(b).hexdigest()==INDEX,"inventory identity")
    info=json.loads(b)
    entries=info["files"]
    check(len(entries)==len({p for p,_,_ in entries})==202,"inventory paths")
    check(all(re.fullmatch("[0-9a-f]{40}",oid) and 0<n<=LIMIT["file"]
              and Path(path).suffix in (".npy",".npz") and not Path(path).is_absolute()
              and ".." not in Path(path).parts for path,oid,n in entries),"inventory schema")
    check(sum({o:n for _,o,n in entries}.values())<=LIMIT["physical_unique"],"file total")
    return info


def category(path):
    name=Path(path).name
    if name.endswith(".npy"):
        if "/checkpoint/" in path:
            return "local_checkpoint"
        if "/sparse_program/" in path:
            return "sparse_program"
        if "/budget_controller_checkpoint/" in path:
            return "controller_checkpoint"
        if "/compact_checkpoint/" in path:
            return "compact_checkpoint"
        return "other_npy"
    if name=="head_edit.npz":
        return "remote_head" if "/remote_evidence/" in path else "local_head_examples"
    if name=="state.npz":
        return "state"
    if name in ("BASELINE.npz","SUFFIX.npz") or name.endswith(".ACTUAL.npz"):
        return "edit_and_bridge_fixtures"
    if name=="outputs.npz":
        return "scan_outputs"
    if name.endswith("_outputs.npz"):
        return "field_edit_sparse_outputs"
    if name=="TRAJECTORIES.npz":
        return "trajectories"
    return "other_controls"


def load_npy(b):
    # Bound the literal header and validate shape, dtype and exact extent
    # before allowing any allocation based on metadata provided by the blob.
    check(len(b)<=LIMIT["expanded_member"],"member cap")
    f=BytesIO(b)
    version=np.lib.format.read_magic(f)
    check(version in ((1,0),(2,0)),"unsupported NPY version")
    fmt="<H" if version==(1,0) else "<I"
    hlen=struct.unpack_from(fmt,b,8)[0]
    check(hlen<=LIMIT["header"] and hlen+8+struct.calcsize(fmt)<=len(b),"header cap")
    reader=np.lib.format.read_array_header_1_0 if version==(1,0) else np.lib.format.read_array_header_2_0
    shape,_,dtype=reader(f,max_header_size=LIMIT["header"])
    check(len(shape)<=LIMIT["ndim"] and all(type(i) is int and 0<=i<=LIMIT["elements"] for i in shape),
          "dimension cap")
    size=math.prod(shape)
    check(size<=LIMIT["elements"],"element cap")
    if dtype.hasobject:
        return None,"object_not_loaded"
    if dtype.fields is not None or dtype.subdtype is not None or dtype.kind not in "biufc":
        return None,"nonnumeric_not_loaded"
    check(0<dtype.itemsize<=16 and f.tell()+size*dtype.itemsize==len(b),"numeric payload extent")
    f.seek(0)
    a=np.load(f,allow_pickle=False,max_header_size=LIMIT["header"])
    check(type(a) is np.ndarray and a.shape==shape and a.dtype==dtype and not a.dtype.hasobject,
          "loaded layout")
    return a,None


def members(data,suffix,budget):
    check(len(data)<=LIMIT["file"],"physical cap")
    if suffix==".npy":
        budget[0]+=len(data)
        check(budget[0]<=LIMIT["expanded_unique"],"global cap")
        yield None,data
        return
    # No extraction. Inspect central directory limits before member reads.
    with zipfile.ZipFile(BytesIO(data),"r") as z:
        info=z.infolist()
        check(1<=len(info)<=LIMIT["members"],"archive member count")
        check(len(set(i.filename for i in info))==len(info),"duplicate archive name")
        expanded=sum(i.file_size for i in info)
        check(expanded<=LIMIT["expanded_file"],"archive cap")
        budget[0]+=expanded
        check(budget[0]<=LIMIT["expanded_unique"],"global cap")
        for i in info:
            check(i.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
                  and not i.flag_bits&1 and not i.is_dir() and i.filename.endswith(".npy"),
                  "not an admitted NPY member")
            check(not Path(i.filename).is_absolute() and ".." not in Path(i.filename).parts,"member path")
            check(0<=i.compress_size<=LIMIT["compressed_member"] and 0<=i.file_size<=LIMIT["expanded_member"]
                  and i.file_size<=LIMIT["max_ratio"]*max(1,i.compress_size),"member expansion cap")
        for i in info:
            try:
                with z.open(i) as stream:
                    b=stream.read(i.file_size+1)
                check(len(b)==i.file_size,"member extent")
                yield i.filename,b if zlib.crc32(b)==i.CRC else None
            except zipfile.BadZipFile as error:
                if not str(error).startswith("Bad CRC-32"):
                    raise
                yield i.filename,None


def head_change(named):
    keys=("weight.npy","bias.npy","old_weight.npy","old_bias.npy")
    check(set(named)==set(keys),"unexpected head components")
    w,b,w0,b0=(named[key] for key in keys)
    check(w.dtype==b.dtype==w0.dtype==b0.dtype=="<f4" and w.shape==w0.shape
          and w.ndim==2 and b.shape==b0.shape==(w.shape[0],)
          and w.shape[0]<=128 and w.size<=2**20,"head bounds")
    check(all(np.isfinite(a).all() for a in (w,b,w0,b0)),"nonfinite head")
    delta=w.astype("<f8")-w0.astype("<f8")
    shift=b.astype("<f8")-b0.astype("<f8")
    _,stat=analyze(delta,spectral=True)
    ss=np.linalg.svd(delta,compute_uv=False)
    old_norm=float(np.linalg.norm(w0.astype("<f8")))
    return dict(one_generation_elements=int(w.size+b.size),
                two_snapshots_elements=int(2*(w.size+b.size)),
                changed_weight_values=int(np.count_nonzero(w!=w0)),
                changed_bias_values=int(np.count_nonzero(b!=b0)),
                changed_weight_bitpatterns=int(np.count_nonzero(w.view("<u4")!=w0.view("<u4"))),
                changed_bias_bitpatterns=int(np.count_nonzero(b.view("<u4")!=b0.view("<u4"))),
                changed_weight_rows=int(np.any(w!=w0,axis=1).sum()),
                changed_affine_rows=int(np.count_nonzero(np.any(w!=w0,axis=1)|(b!=b0))),
                bias_and_weight_support_equal=bool(np.array_equal(np.any(w!=w0,axis=1),b!=b0)),
                changed_row_replacement_bytes=int(4*(w.shape[1]+1)*np.count_nonzero(np.any(w!=w0,axis=1)|(b!=b0))),
                delta_affine_rank_f64=int(np.linalg.matrix_rank(np.column_stack((delta,shift)))) ,
                changed_weight_columns=int(np.any(w!=w0,axis=0).sum()),
                distinct_weight_delta_words=stat["distinct_words"],
                delta_rank_f64=stat["rank_storage_eps"],delta_stable_rank=stat["stable_rank"],
                delta_rank_99_energy=stat["rank_99_energy"],
                delta_rank_f32_eps=int((ss>ss[0]*max(w.shape)*np.finfo("<f4").eps).sum()),
                relative_weight_delta_frobenius=round(float(np.linalg.norm(delta))/old_norm,9) if old_norm else None,
                f64_delta_reconstructs_stored_f32=bool(np.array_equal((w0+delta).astype("<f4"),w)
                    and np.array_equal((b0+shift).astype("<f4"),b)))


def analyze(a,spectral=False):
    # Canonical storage orientation and endian. Keep shape, dtype, signed
    # zeros and finite/NaN payload distinctions in the exact tensor identity.
    dtype=a.dtype.newbyteorder("<")
    data=a.astype(dtype,copy=False).tobytes(order="C")
    shape=list(a.shape)
    frame=json.dumps([dtype.str,shape],separators=(",",":")).encode()
    ident=sha256(frame+b"\0"+data).hexdigest()
    values,counts=np.unique(np.frombuffer(data,dtype=f"V{dtype.itemsize}"),return_counts=True)
    n=int(a.size)
    finite=np.isfinite(a)
    nonfinite=n-int(finite.sum())
    zeros=int(np.count_nonzero(a==0))
    bits=float(n*math.log2(n)-np.dot(counts,np.log2(counts))) if n else 0.
    stats=dict(dtype=dtype.str,shape=shape,elements=n,bytes=len(data),
               nonfinite=nonfinite,zeros=zeros,distinct_words=len(values),
               constant=(n>0 and len(values)==1),deflate_bytes=len(zlib.compress(data,9)),
               order0_bits=max(0.,bits))
    if spectral and a.ndim==2 and min(a.shape)>0 and min(a.shape)<=128 and n<=2**20 \
            and not nonfinite and dtype.kind=="f":
        w=a.astype("<f8")
        singular=np.linalg.svd(w,compute_uv=False)
        scale=float(singular[0])
        rank=int((singular>scale*max(a.shape)*np.finfo(a.dtype).eps).sum())
        energy=(singular/scale)**2 if scale else np.zeros_like(singular)
        total=float(energy.sum())
        stats.update(rank_storage_eps=rank,stable_rank=round(total,8),
                     rank_99_energy=int(np.searchsorted(np.cumsum(energy),.99*total)+1) if total else 0,
                     distinct_rows=int(len(np.unique(w,axis=0))))
    return ident,stats


def summarize(tensors):
    fields=("elements","bytes","zeros","nonfinite","distinct_words","deflate_bytes")
    totals={k:sum(row[k] for row in tensors) for k in fields}
    n=totals["elements"]
    bits=math.fsum(r["order0_bits"] for r in tensors)
    totals.update(arrays=len(tensors),constant_arrays=sum(r["constant"] for r in tensors),
                  empty_arrays=sum(r["elements"]==0 for r in tensors),
                  constant_elements=sum(r["elements"] for r in tensors if r["constant"]),
                  fp_elements=sum(r["elements"] for r in tensors if r["dtype"][1] in "fc"),
                  nonzero_finite=n-totals["zeros"]-totals["nonfinite"],
                  max_single_elements=max((r["elements"] for r in tensors),default=0),
                  order0_bits=round(bits,5),order0_bits_per_element=round(bits/n,7) if n else None,
                  zero_fraction=round(totals["zeros"]/n,7) if n else None)
    return totals


def inventory_stats(entries,blobs,stats):
    hits=[(f,b,n) for f,b,n in entries if b in blobs]
    ids={b:n for f,b,n in hits}
    occurrences=[r for _,b,_ in hits for r in blobs[b]["contents"]]
    keys=[r for b in ids for r in blobs[b]["contents"]]
    unique=sorted(set(keys))
    return dict(paths=len(hits),files=len(ids),physical_path_bytes=sum(n for _,_,n in hits),
                physical_unique_bytes=sum(ids.values()),
                path_expanded=summarize([stats[k] for k in occurrences]),
                file_dedup=summarize([stats[k] for k in keys]),
                tensor_dedup=summarize([stats[k] for k in unique]))


def public_record(info):
    return {k:(round(v,6) if isinstance(v,float) else v) for k,v in info.items()}


def run(args):
    meta=index()
    entries=meta["files"]
    pathmap=defaultdict(list)
    for f,b,n in entries:
        pathmap[b].append((f,n))
    check(len(pathmap)==105,"unexpected inventory")
    stats,blobs={},{}
    budget=[0]
    skipped=Counter()
    missing=[]
    quarantine={}
    changes={}
    for oid,items in sorted(pathmap.items()):
        f,n=items[0]
        suffix=Path(f).suffix
        check(all(Path(g).suffix==suffix and size==n for g,size in items),"inconsistent duplicate")
        root=(args.cache or args.checkout).resolve()
        source=(root/(oid if args.cache else f)).resolve()
        check(source.is_relative_to(root),"not under trusted input root")
        if not source.is_file():
            missing.append(oid)
            continue
        check(source.stat().st_size==n,"size mismatch "+oid)
        with source.open("rb") as fd:
            raw=fd.read(n+1)
        check(len(raw)==n and sha1(b"blob %d\0"%n+raw).hexdigest()==oid,"git identity "+oid)
        if args.checkout:
            for other,_ in items[1:]:
                alias=(root/other).resolve()
                check(alias.is_relative_to(root) and alias.is_file() and alias.stat().st_size==n,
                      "missing or inconsistent alias")
                with alias.open("rb") as dup:
                    check(dup.read(n+1)==raw,"alias differs from Git blob")
        spectral=any(category(g) in ("local_head_examples","remote_head") for g,_ in items)
        # Validate all member CRCs before interpreting any arrays.
        packets=list(members(raw,suffix,budget))
        failed=sum(member is None for _,member in packets)
        rows=[]
        labels=[]
        named={}
        if failed:
            quarantine[oid]=dict(failed_crc_members=failed,excluded_members=len(packets),
                paths=len(items),parent_directory_counts=dict(Counter(Path(g).parent.name for g,_ in items)))
        else:
            for filename,member in packets:
                if filename=="metadata.npy":
                    skipped["metadata_not_loaded"]+=1
                    continue
                arr,reason=load_npy(member)
                if reason is not None:
                    skipped[reason]+=1
                    continue
                key,record=analyze(arr,spectral)
                if key not in stats or ("rank_storage_eps" in record):
                    stats[key]=record
                rows.append(key)
                if spectral:
                    named[filename]=arr
                    labels.append(filename)
            if spectral:
                changes[oid]=head_change(named)
        blobs[oid]=dict(contents=rows,members=len(packets),head_fields=labels)
    if missing and not args.partial:
        raise ValueError(f"{len(missing)} / {len(pathmap)} unique blobs unavailable")
    groups=defaultdict(list)
    for row in entries:
        groups[category(row[0])].append(row)
    result=dict(schema="hepta.hcsn.numeric-array-review.v1",commit=meta["commit"],
                scope_paths=meta["scope_paths"],index_sha256=INDEX,runner_sha256=sha(Path(__file__)),
                numpy=np.__version__,zlib_version=zlib.ZLIB_RUNTIME_VERSION,limits=LIMIT,
                all_blobs_verified=not missing,missing_files=len(missing),
                missing_paths=sum(len(pathmap[b]) for b in missing),
                paths_by_suffix=dict(Counter(Path(f).suffix for f,b,n in entries)),
                unique_blobs_by_suffix=dict(Counter(Path(items[0][0]).suffix for items in pathmap.values())),
                all_payload_bytes_including_npy_headers=budget[0],
                checked_unique_members=sum(r["members"] for r in blobs.values()),skipped_members=dict(skipped),
                quarantined_archives=quarantine,
                quarantined_paths=sum(v["paths"] for v in quarantine.values()),
                quarantined_members=sum(v["excluded_members"] for v in quarantine.values()),
                crc_failures=sum(v["failed_crc_members"] for v in quarantine.values()),
                verified_blob_list_sha256=sha256(("\n".join(sorted(blobs))+"\n").encode()).hexdigest(),
                all=inventory_stats(entries,blobs,stats),
                groups={k:inventory_stats(v,blobs,stats) for k,v in sorted(groups.items())})
    dtype_stats=defaultdict(list)
    for row in stats.values():
        dtype_stats[row["dtype"]].append(row)
    result["unique_by_dtype"]={k:summarize(v) for k,v in sorted(dtype_stats.items())}
    # Use local path categories, not member names, to avoid leaking annotations.
    result["checkpoint_directories"]={}
    for d in sorted({str(Path(f).parent) for f,_,_ in entries if f.endswith(".npy")}):
        hits=[r for r in entries if str(Path(r[0]).parent)==d and r[1] in blobs]
        ids=[r for _,b,_ in hits for r in blobs[b]["contents"]]
        same_names=Counter(tuple(stats[k]["shape"]) for k in ids)
        result["checkpoint_directories"][d]=dict(
            shapes={str(k):v for k,v in sorted(same_names.items())},unique_arrays=len(set(ids)),
            occurrence=summarize([stats[k] for k in ids]),ordered_tensor_digest=sha256("".join(ids).encode()).hexdigest())
    heads={}
    for oid,items in pathmap.items():
        files=[path for path,_ in items if category(path) in ("remote_head","local_head_examples")]
        if not files or oid not in blobs:
            continue
        remote=[Path(f).parent.name.split("_")[0] for f in files if category(f)=="remote_head"]
        records=[stats[k] for k in blobs[oid]["contents"]]
        heads[oid]=dict(paths=len(files),remote_presets=remote,quarantined=oid in quarantine,
                        field_order=blobs[oid]["head_fields"],edit=changes.get(oid),
                        arrays=[public_record(r) for r in records],
                        array_content_group=[sha256(("array-review:"+k).encode()).hexdigest()[:16]
                                             for k in blobs[oid]["contents"]])
    result["heads"]=heads
    remote=[r["edit"] for r in heads.values() if r["remote_presets"] and r["edit"] is not None]
    result["remote_head_total"]={name:sum(r[name] for r in remote) for name in
        ("one_generation_elements","two_snapshots_elements","changed_weight_values",
         "changed_bias_values","changed_row_replacement_bytes")}
    local=[v["ordered_tensor_digest"] for k,v in result["checkpoint_directories"].items() if k.endswith("/checkpoint")]
    result["local_v1_v2_ordered_content_equal"]=len(local)==2 and local[0]==local[1] if not missing else None
    check(result["checked_unique_members"]==result["all"]["file_dedup"]["arrays"]+
          sum(skipped.values())+result["quarantined_members"],"member reconciliation")
    shape_counts=Counter((z["dtype"],tuple(z["shape"])) for z in stats.values())
    result["most_common_unique_shapes"]=[dict(dtype=d,shape=list(s),arrays=n)
                                         for (d,s),n in shape_counts.most_common(12)]
    result["max_arrays_by_group"]={}
    for name,group in sorted(groups.items()):
        keys=sorted({k for _,b,_ in group if b in blobs for k in blobs[b]["contents"]})
        if keys:
            r=max((stats[k] for k in keys),key=lambda z:z["elements"])
            result["max_arrays_by_group"][name]=dict(shape=r["shape"],dtype=r["dtype"],elements=r["elements"])
    return result


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    src=parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--cache",type=Path,help="blob directory named by Git object ID")
    src.add_argument("--checkout",type=Path,help="checkout of the pinned commit, paths from index")
    parser.add_argument("--partial",action="store_true",help="diagnose pending objects only")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    check(not args.out.exists(),"new output path required")
    result=run(args)
    with args.out.open("x") as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write("\n")
    print("all_blobs_verified",result["all_blobs_verified"],"files",result["all"]["files"],"pending",result["missing_files"],
          "skipped",result["skipped_members"])
