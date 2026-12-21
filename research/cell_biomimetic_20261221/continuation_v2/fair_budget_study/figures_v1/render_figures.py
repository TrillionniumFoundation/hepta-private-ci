"""Render only previously retained fair-study statistics; no fitting or native execution."""
import argparse,csv,hashlib,json,math,shutil,time
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize

EXPECTED={"summary.csv":"e9b591a5e5d3ec55b42fdd8d605d23174c81a00df5d042954360e12ee06c9149",
"seed_summary.csv":"6e677ebe606ccbfa4eac288fe79b8b17167c000263fd33cc03b9482261fc4c46",
"paired_contrasts.csv":"072dd0c6c0c41c9bcdbbd6b5b5bd378826c711ad6cfbc095688ac674ab65dd00",
"cost_frontier.csv":"5b25c08f560d7b0bc0976fc0b0e7c7bc3ac507c522855d84360e9bcb5292c9e8"}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(x,m):
 if not x:raise AssertionError(m)
def read(p):
 with p.open(newline="") as f:return list(csv.DictReader(f))
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--source",type=Path,required=True);ap.add_argument("--protocol",type=Path,required=True);ap.add_argument("--output",type=Path,required=True);a=ap.parse_args()
 source=a.source.resolve(strict=True);out=a.output.resolve();require(source!=out and source not in out.parents,"Separate output only")
 out.mkdir(exist_ok=False);started=time.perf_counter_ns()
 inputs={}
 for name,identity in EXPECTED.items():
  p=source/name;require(sha(p)==identity,"Original input changed "+name);inputs[name]={"bytes":p.stat().st_size,"sha256":identity}
 cfg=json.loads(a.protocol.read_bytes());seeds=cfg["seeds"];targets=cfg["targets"];base=[m["name"] for m in cfg["candidates"]]
 models=base+[m["name"]+"__erase_mem" for m in cfg["candidates"] if m["memory"]]+["pred8_mem2__routed"]
 require(len(models)==16 and len(set(models))==16 and len(seeds)==8,"Frozen complete candidate and seed scope")
 summary={(r["model"],r["target"]):r for r in read(source/"summary.csv") if r["scope"]=="all_long"}
 per={(int(r["seed"]),r["model"],r["target"]):r for r in read(source/"seed_summary.csv") if r["scope"]=="all_long"}
 require(set(summary)=={(m,t) for m in models for t in targets},"All 80 summary cells")
 require(set(per)=={(s,m,t) for s in seeds for m in models for t in targets},"All 640 seed values")
 rows=[];matrix=np.zeros((len(models),len(targets)))
 for i,m in enumerate(models):
  for j,t in enumerate(targets):
   values=np.array([float(per[s,m,t]["mean_nmse"]) for s in seeds])
   require(np.isfinite(values).all() and (values>=0).all(),"Finite nonnegative metrics")
   mean,sd=float(values.mean()),float(values.std(ddof=1));r=summary[m,t]
   require(int(r["seeds"])==8 and math.isclose(mean,float(r["mean_nmse"]),rel_tol=1e-12,abs_tol=1e-14)
           and math.isclose(sd,float(r["mean_nmse_seed_sd"]),rel_tol=1e-12,abs_tol=1e-14),"Independent retained-seed aggregation")
   matrix[i,j]=mean;rows.append(dict(model=m,target=t,arithmetic_seed_mean=mean,sample_seed_sd=sd,**{str(s):float(v) for s,v in zip(seeds,values)}))
 with (out/"heatmap_values.csv").open("x",newline="") as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False,"svg.fonttype":"none","pdf.fonttype":42,"savefig.facecolor":"white"})
 positive=matrix[matrix>0];lo=math.floor(float(np.log10(positive).min()));hi=math.ceil(float(np.log10(positive).max()))
 display=np.ma.masked_where(matrix==0,np.log10(np.where(matrix>0,matrix,1.0)))
 cmap=plt.get_cmap("viridis").copy();cmap.set_bad("#e2e8f0")
 fig,ax=plt.subplots(figsize=(10.5,9.0));fig.subplots_adjust(left=.275,right=.88,top=.84,bottom=.12)
 im=ax.imshow(display,cmap=cmap,norm=Normalize(lo,hi),aspect="auto")
 labels=["Low-pass","Oscillator","Delay 4 events","First cue","Latest cue"]
 ax.set_xticks(range(5),labels=labels);ax.tick_params(axis="x",length=0,pad=9)
 ax.set_yticks(range(len(models)),labels=models);ax.tick_params(axis="y",length=0,pad=8)
 for i in range(len(models)):
  for j in range(5):
   val=matrix[i,j];txt="0*" if val==0 else f"{val:.2g}"
   color="#0f172a" if val==0 or (math.log10(val)-lo)/(hi-lo)>.66 else "white"
   ax.text(j,i,txt,ha="center",va="center",color=color,fontsize=9)
 for k in (9.5,14.5):ax.axhline(k,color="white",linewidth=2.2)
 for spine in ax.spines.values():spine.set_visible(False)
 cb=fig.colorbar(im,ax=ax,fraction=.04,pad=.035);cb.set_label("log10(arithmetic mean NMSE)",labelpad=10)
 fig.suptitle("Different mechanisms solve different memory tasks",x=.275,y=.97,ha="left",fontsize=16,fontweight="bold")
 fig.text(.275,.908,"All 16 prespecified candidates and ablations | 8 independent seeds\n4 gate families x 4 long horizons per seed; shared prefixes",ha="left",fontsize=10.5,color="#475569",va="top")
 fig.text(.275,.055,"Lower is better. 0* = exact fixed-routing output; excluded from log coloring.\nSlot count, metadata bytes and operation costs differ. No equal-compute claim.",ha="left",fontsize=10,color="#475569")
 for ext in ("png","svg","pdf"):fig.savefig(out/("fair_memory_mechanisms."+ext),dpi=160)
 plt.close(fig)
 contrasts={(r["candidate"],r["baseline"],r["target"]):r for r in read(source/"paired_contrasts.csv") if r["scope"]=="all_long"}
 paired=[];fig,axes=plt.subplots(1,3,figsize=(12.4,5.8),sharey=True);fig.subplots_adjust(left=.10,right=.97,top=.76,bottom=.16,wspace=.30)
 for ax,t,title in zip(axes,targets[:3],labels[:3]):
  vals=np.array([float(per[s,"pred6_mem2",t]["mean_nmse"])-float(per[s,"pred8",t]["mean_nmse"]) for s in seeds])
  mean,sd=float(vals.mean()),float(vals.std(ddof=1));r=contrasts["pred6_mem2","pred8",t]
  require(math.isclose(mean,float(r["paired_mean_difference"]),rel_tol=1e-12,abs_tol=1e-14) and math.isclose(sd,float(r["paired_difference_seed_sd"]),rel_tol=1e-12,abs_tol=1e-14),"Preserved paired difference")
  require(int(r["seeds_strictly_better"])==int((vals<0).sum()),"Preserved better-seed count")
  ax.axvline(0,color="#64748b",linestyle="--",linewidth=1)
  ax.scatter(vals,np.arange(8),s=34,color="#127c83",zorder=3)
  ax.errorbar(mean,9,xerr=sd,fmt="D",color="#c26036",ecolor="#c26036",capsize=5,markersize=6)
  ax.set_title(title,fontweight="bold",pad=10);ax.grid(axis="x",alpha=.16)
  ax.set_xlabel("Paired NMSE difference");ax.ticklabel_format(axis="x",style="sci",scilimits=(-2,2))
  ax.set_ylim(10,-.7);ax.set_yticks(list(range(8))+[9],labels=[str(s)[-2:] for s in seeds]+["Mean +/- SD"])
  for s,v in zip(seeds,vals):paired.append(dict(target=t,seed=s,paired_difference=float(v),mean=mean,sample_sd=sd))
 axes[0].set_ylabel("Seed suffix (20261221xx)")
 fig.suptitle("Eight slots: adding MEM also changes the PRED basis",x=.10,y=.94,ha="left",fontsize=16,fontweight="bold")
 fig.text(.10,.845,"Prespecified primary: pred6_mem2 minus pred8 | positive values mean higher error\nDots = paired seeds; diamond and bar = arithmetic mean +/- 1 sample SD, not a confidence interval",fontsize=10.5,color="#475569")
 fig.text(.10,.045,"The same 8 numeric slots do not imply the same metadata bytes, arithmetic or native cost.",fontsize=10,color="#475569")
 for ext in ("png","svg","pdf"):fig.savefig(out/("primary_paired_dynamics."+ext),dpi=160)
 plt.close(fig)
 with (out/"paired_values.csv").open("x",newline="") as f:
  w=csv.DictWriter(f,fieldnames=list(paired[0]));w.writeheader();w.writerows(paired)
 (out/"README_ZH.md").write_text("# 原保存数据的只读可视化\n\n两幅图均来自原 fair-budget 已保存 CSV，不重新拟合、生成数据或执行 native。第一幅完整展示冻结协议的 10 个基础候选、5 个 erase-memory 消融和1个固定 routed 对照；颜色只变换显示尺度，数值仍是8个 seed 的算术均值。精确零为固定 routing 直接输出，用灰色 0* 单列，不将零改写为正值。\n\n第二幅展示预声明主比较 pred6_mem2 − pred8 的三个动态目标，8个点是配对 seed；菱形和误差条为配对均值±1个样本标准差，不是置信区间。正值意味着候选误差更大。全部均值、标准差和 better-seed 数均从原 seed_summary 重新汇总并与原 summary/paired_contrasts 核对。统计单位为 seed；family、前缀和多个 horizon 不充当独立样本。\n\n原协议已明确数值槽位、metadata、参数和操作成本差异，本图不把8槽与10槽比较称为等资源，也不从误差图推出 runtime 优势。原执行尾部 schema 失败及只读恢复仍以 ../recovery_v1 的报告和原进程回执为准；绘图不改变原运行终态。\n\n可复现命令：python render_figures.py --source 原 evidence_v1 --protocol 原 source/PROTOCOL.json --output 新空目录。所有原 CSV 的 SHA 固定在脚本中。\n",encoding="utf-8")
 shutil.copyfile(Path(__file__),out/"render_figures.py")
 require(all(sha(source/n)==v for n,v in EXPECTED.items()),"Original inputs unchanged")
 files={p.name:{"bytes":p.stat().st_size,"sha256":sha(p)} for p in sorted(out.iterdir()) if p.is_file()}
 require(all(v["bytes"]<480000 for v in files.values()),"Individual artifact cap")
 result={"schema":"hepta.retained-fair-study.figures.v1","status":"PASS","inputs":inputs,"protocol_sha256":sha(a.protocol),"files":files,"verified_heatmap_cells":80,"verified_seed_cells":640,"verified_paired_seed_differences":24,"new_fits":0,"new_rng_draws":0,"new_native_calls":0,"wall_ns":time.perf_counter_ns()-started,"matplotlib":matplotlib.__version__}
 (out/"FIGURE_MANIFEST.json").write_text(json.dumps(result,indent=2)+"\n")
 print(json.dumps({"status":"PASS","files":len(files)+1,"bytes":sum(v["bytes"] for v in files.values()),"wall_ns":result["wall_ns"]}),flush=True)
if __name__=="__main__":main()
