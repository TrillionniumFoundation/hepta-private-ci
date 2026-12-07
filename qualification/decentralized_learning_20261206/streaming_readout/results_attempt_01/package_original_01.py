#!/usr/bin/env python3
"""Archive the unique completed development streaming study; never rerun it."""
import hashlib,io,json,os,pathlib,statistics,tarfile
R=pathlib.Path("/home/qian-qi/hepta-streaming-readout-dcd208d0bfcd");A=R/"attempt-01"
def ident(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
outer=json.loads((A/"OUTER_EXECUTION.json").read_bytes())
if outer["exit_code"]!=0 or outer["error"] is not None:raise RuntimeError("original command incomplete")
data=json.loads((A/"data/RESULTS.json").read_bytes());rows=data["rows"]
if len(rows)!=144:raise RuntimeError("row count")
bad=[{k:r[k] for k in ["seed","family","law","policy","basis","artifact","deviation"]} for r in rows if not r["deviation"]["empirical_tolerance_all"]]
def med(x):return statistics.median(x)
groups=[]
for key in sorted({(r["family"],r["law"],r["policy"],r["basis"]) for r in rows}):
 rs=[r for r in rows if tuple(r[k] for k in ("family","law","policy","basis"))==key]
 batch=[med(r["batch_timing"]["stream_ns"])/med(r["batch_timing"]["dense_ns"]) for r in rs]
 single=[med([x["stream_ns"] for x in r["single_timing"]])/med([x["dense_ns"] for x in r["single_timing"]]) for r in rs]
 groups.append(dict(zip(("family","law","policy","basis"),key),seeds=len(rs),tolerance_passes=sum(r["deviation"]["empirical_tolerance_all"] for r in rs),batch_stream_over_dense_median=med(batch),batch_ratio_min=min(batch),batch_ratio_max=max(batch),single_stream_over_dense_median=med(single),single_ratio_min=min(single),single_ratio_max=max(single),max_absolute_deviation=max(r["deviation"]["max_absolute"] for r in rs)))
summary={"schema":"hepta.streaming-readout.original-observed-summary.v1","source_commit":outer["source_commit"],"fit_commit":outer["fit_commit"],"original_job":"1a24c635ccd-e37d-1480a","rows":len(rows),"empirical_tolerance_passes":len(rows)-len(bad),"empirical_tolerance_failures":bad,"outer_execution":outer,"groups":groups,"no_extra_fit_forward_fresh":True,"normalization":"original per-coordinate FP32 subtraction and division retained","accumulation":"declared FP64 streaming accumulation differs from original FP32 dense reduction","tolerance":"1e-4 + 1e-5 * abs(original dense prediction)","timing_scope":"original paired timing arrays only; five alternating batch pairs per row and eight selected single episodes; no rerun","speedup_proved":False,"model_quality_proved":False}
files={}
for prefix,root in [("original",A),("source",R/"source-01c1d4be"),("references",R/"references")]:
 for p in sorted(root.rglob("*")):
  if p.is_symlink():raise RuntimeError("linked archive input "+str(p))
  if p.is_file():files[prefix+"/"+p.relative_to(root).as_posix()]=p.read_bytes()
if sum(n.startswith("original/data/") for n in files)!=148:raise RuntimeError("all 148 original data files required")
files["run_attempt_01.py"]=(R/"run_attempt_01.py").read_bytes()
files["OBSERVED_SUMMARY.json"]=(json.dumps(summary,sort_keys=True,indent=2)+"\n").encode()
lines=["# 流式读出：唯一 development 运行的完整结果","","144 个固定 T 读出候选中，140 个满足原先冻结的逐输出经验容差，4 个失败。全部 148 个原始 data 文件，包括 144 份逐输出 comparison 数组和全部原 timing arrays，均保留。","","源固定于 01c1d4be55e28a650f022e1b23b4a0170e42ea6a；拟合结果固定于 b977d75a3483ea57641b266db36f11fc7eb02b5c。运行仅使用既有 development validation 数据；0 新 fit/SVD/network forward/fresh 访问/候选选择变更。","","## 数值与成本边界","","原 FP32 每坐标归一化保留；流式版本使用 FP64 累加，因此不承诺原 FP32 dense reduction 的 bitwise identity。四项失败保持原容差 1e-4+1e-5|dense|，没有提高阈值或替换 reference。","","状态包含 query 未知时的两条分支：affine 每 episode 16 B numeric + 1 B query；affine+RFF64 为 1040 B numeric + 1 B query。这些仅为动态数值数组，不包括 model tables、Python/allocator 对象、incoming buffers、临时数组或网络 framing。完整 model-table 与算术计数逐行保留。","","当前 Python 流式实现的 paired CPU 延迟高于 dense，因此不能称加速。下表 stream/dense 大于 1 表示更慢；每个 group 先取单个 seed 的原 5 对 batch median，再取 6 seeds 的 median。single 列采用每个 seed 原 8 个预选 episode 的 median，再取 6 seeds 的 median。它们是同机该实现的有限运行，不是 HIA、训练时间或端到端部署 benchmark。","","| family | law | policy | basis | 容差通过/6 | batch stream/dense | single stream/dense | 最大绝对偏差 |","|---|---|---|---|---:|---:|---:|---:|"]
for g in groups:lines.append("| {family} | {law} | {policy} | {basis} | {tolerance_passes}/6 | {batch_stream_over_dense_median:.3f} | {single_stream_over_dense_median:.3f} | {max_absolute_deviation:.9g} |".format(**g))
lines+=["","原外层 wall {:.9f} 秒，child user {:.9f} / system {:.9f} 秒，max RSS {} KiB（Linux 原单位）。".format(outer["wall_seconds"],outer["child_user_seconds"],outer["child_system_seconds"],outer["child_max_rss_platform_units"]),"","相同既有 episode 被 timing 重复调用，不是独立新数据。独立 development 轨迹数、调用数和边界用例均保留于原 SOURCE/RESULTS/BOUNDARIES 与 stdout 中。40 项边界用例的通过不取消 4 项数值失败。此包仅归档与计算既有计时的描述统计，没有再次执行预测、边界测试、拟合或训练。",""]
files["README.zh-CN.md"]="\n".join(lines).encode()
manifest={"schema":"hepta.streaming-readout.archive-members.v1","all_148_data_files":True,"members":[{"name":n,**ident(b)} for n,b in sorted(files.items())]}
files["ARCHIVE_MEMBERS.json"]=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
os.umask(0o077);O=R/"publication-01";O.mkdir(mode=0o700,exist_ok=False)
for n in ["README.zh-CN.md","OBSERVED_SUMMARY.json","ARCHIVE_MEMBERS.json"]:
 with (O/n).open("xb") as f:f.write(files[n])
arc=O/"streaming-readout-original-qualification.tar.xz"
with arc.open("xb") as out:
 with tarfile.open(fileobj=out,mode="w:xz",preset=6) as tf:
  for n,b in sorted(files.items()):
   ti=tarfile.TarInfo(n);ti.size=len(b);ti.mode=0o600;ti.mtime=0;tf.addfile(ti,io.BytesIO(b))
 out.flush();os.fsync(out.fileno())
with tarfile.open(arc,"r:xz") as tf:
 if {x.name for x in tf.getmembers()}!=set(files):raise RuntimeError("archive members differ")
 for x in tf.getmembers():
  if not x.isfile() or tf.extractfile(x).read()!=files[x.name]:raise RuntimeError("roundtrip failed")
entries=[]
prefix="qualification/decentralized_learning_20261206/streaming_readout/results_attempt_01/"
for n in ["README.zh-CN.md","OBSERVED_SUMMARY.json","ARCHIVE_MEMBERS.json",arc.name]:
 b=(O/n).read_bytes();entries.append({"path":prefix+n,"native_path":str(O/n),"encoding":"base64" if n.endswith(".xz") else "utf-8",**ident(b)})
pub={"schema":"hepta.streaming-readout.publication-manifest.v1","entries":entries,"archive_members":len(files),"archive_roundtrip":True,"original_data_files":148,"new_execution":False}
with (O/"PUBLICATION_MANIFEST.json").open("x") as f:json.dump(pub,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps({"publication":pub,"summary":summary},sort_keys=True),flush=True)
