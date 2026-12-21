"""Plot the sealed actual-model result only; no fitting, model calls or data selection."""
import csv
import hashlib
import json
from pathlib import Path
import platform
import time
import warnings
import xml.etree.ElementTree as ET
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

BASE = Path(__file__).resolve().parent
SOURCE = BASE.parent/"actual_v1"
EXPECTED_ARTIFACTS_SHA = "60c5009aa25808d7c8de3ef6c35dbadd635d5a81e967b8afb693613715e972d5"
ARM_ORDER = ("direct_nll", "design951")
COLORS = {"direct_nll":"#2463A2", "design951":"#818B99"}
FAIL, PASS = "#A62D2D", "#166147"


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def extract():
    index_path, result_path = SOURCE/"PUBLIC_ARTIFACTS.json", SOURCE/"PUBLIC_RESULTS.json"
    assert identity(index_path)["sha256"] == EXPECTED_ARTIFACTS_SHA
    index = json.loads(index_path.read_text())
    assert identity(result_path) == index["files"]["PUBLIC_RESULTS.json"]
    result = json.loads(result_path.read_text())
    assert result["complete"] is True and result["final_parent_restored"] is True
    assert [a["id"] for a in result["arms"]] == list(ARM_ORDER)
    arms = {}
    for arm in result["arms"]:
        assert arm["evaluated"] and arm["parent_restored"]
        assert arm["metrics"]["fresh64"]["rows"] == arm["metrics"]["next64"]["rows"] == 64
        arms[arm["id"]] = dict(
            adaptation_mean_delta_nll=arm["metrics"]["fresh64"]["mean_nll_change"],
            next64_mean_delta_nll=arm["metrics"]["next64"]["mean_nll_change"],
            actual_protection_max_logit_drift=arm["metrics"]["protection"]["max_logit_drift"],
            protection_threshold_ratio=arm["metrics"]["protection"]["max_logit_drift"]/result["scientific_gates"]["protection_max_logit_drift"],
            actual_path_probability=arm["teacher_path"]["teacher_path_probability"],
            exact_greedy_sequence_including_eos=arm["greedy"]["exact_sequence_including_eos"],
            effective_risk96=arm["effective_risk96"], actual_risk96=arm["actual_risk96"],
            actual_risk_exposed64=arm["actual_risk_exposed64"], actual_risk_next64=arm["actual_risk_next64"],
            actual_exposed96_mean_delta_nll=arm["metrics"]["exposed96"]["mean_nll_change"],
            protection_max_abs_nll_change=arm["metrics"]["protection"]["max_abs_nll_change"],
            protection_top1_changes=arm["metrics"]["protection"]["top1_changes"],
            adaptation_max_abs_nll_change=arm["metrics"]["fresh64"]["max_abs_nll_change"],
            next64_max_abs_nll_change=arm["metrics"]["next64"]["max_abs_nll_change"],
            adaptation_mean_forward_kl=arm["metrics"]["fresh64"]["mean_forward_kl"],
            next64_mean_forward_kl=arm["metrics"]["next64"]["mean_forward_kl"],
            adaptation_top1_changes=arm["metrics"]["fresh64"]["top1_changes"],
            next64_top1_changes=arm["metrics"]["next64"]["top1_changes"],
            ideal_energy=arm["ideal_energy"], effective_energy=arm["effective_energy"],
            scientific_success=arm["scientific_success"], gates=arm["gates"],
            wall_seconds=arm["wall_seconds"], cpu_seconds=arm["cpu_seconds"], model_counts=arm["model_counts"],
            source_json_selector="arms[id="+arm["id"]+"]")
    data = dict(schema="pft.direct-nll.actual-figure-data.v1",
        provenance=dict(public_artifacts=identity(index_path), public_results=identity(result_path),
            sealed_manifest_sha256=result["manifest_sha256"], actual_execution_source_commit=result["source_commit"],
            model_revision=result["model_revision"], data_type="actual F32 model observations; not cached predictions"),
        arm_order=list(ARM_ORDER), arms=arms, scientific_gates=result["scientific_gates"],
        scope=dict(adaptation="64 rows already exposed and used for direct_nll fitting",
            independent_evaluation="next64 fixed before evaluation; not used for candidate fitting or selection before this run; now exposed",
            statistical_significance_claim=False, population_capability_claim=False),
        execution={key:result[key] for key in ("complete","scientific_success","final_parent_restored",
            "candidate_fits","reverse_ad_calls","model_file_writes","automatic_retries",
            "candidate_selection_from_next64","next64_tokenizations_started","next64_tokenizations_completed",
            "next64_parent_calls","model_counts","wall_seconds","cpu_seconds","max_rss_kib")})
    return data


def save_data(data):
    (BASE/"ACTUAL_FIGURE_DATA.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    with (BASE/"ACTUAL_FIGURE_DATA.csv").open("w",newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["arm","panel","metric","value","threshold","passed","source_selector"])
        for name in ARM_ORDER:
            a = data["arms"][name]
            for panel,metric,key,threshold,gate in (
                ("adaptation64","mean_delta_nll","adaptation_mean_delta_nll",.01,"exposed64"),
                ("independent_next64","mean_delta_nll","next64_mean_delta_nll",.01,"next64"),
                ("protection16","max_logit_drift_over_threshold","protection_threshold_ratio",1.,"protection")):
                writer.writerow([name,panel,metric,repr(a[key]),repr(threshold),a["gates"][gate],a["source_json_selector"]])


def draw(data):
    plt.rcParams.update({"font.family":"Noto Sans CJK JP","axes.unicode_minus":False,
        "font.size":11,"axes.spines.top":False,"axes.spines.right":False,
        "svg.fonttype":"path","svg.hashsalt":"pft-direct-nll-actual-v1"})
    figure = plt.figure(figsize=(13.6,6.7),facecolor="white")
    grid = figure.add_gridspec(1,2,width_ratios=[1.42,1],left=.075,right=.975,bottom=.225,top=.755,wspace=.30)
    ax, bx = figure.add_subplot(grid[0]), figure.add_subplot(grid[1])
    figure.suptitle("一次冻结的实际模型评价：两臂均未通过联合科学门",fontsize=19,fontweight="bold",y=.975)
    figure.text(.5,.91,"全部指标来自实际 F32 前向；阈值保持不变",ha="center",color="#475569",fontsize=12)
    handles = [Patch(facecolor=COLORS[n],label=n+("（新候选）" if n=="direct_nll" else "（原比较臂）")) for n in ARM_ORDER]
    handles.append(Line2D([0],[0],color=FAIL,linestyle="--",linewidth=1.5,label="固定验收上限"))
    figure.legend(handles=handles,loc="upper center",bbox_to_anchor=(.5,.875),ncol=3,frameon=False,fontsize=11)
    x, width = np.arange(2), .31
    for j,name in enumerate(ARM_ORDER):
        a = data["arms"][name]
        values = [a["adaptation_mean_delta_nll"],a["next64_mean_delta_nll"]]
        passed = [a["gates"]["exposed64"],a["gates"]["next64"]]
        positions = x+(j-.5)*width
        ax.bar(positions,values,width,color=COLORS[name],zorder=3)
        for position,value,ok in zip(positions,values,passed):
            ax.text(position,value+.045,f"{value:.6f}\n"+("通过" if ok else "失败"),
                ha="center",va="bottom",fontsize=11,color=PASS if ok else FAIL)
    ax.axhline(.01,color=FAIL,linestyle="--",linewidth=1.5,zorder=4)
    ax.set_ylim(0,2.12)
    ax.set_yticks(np.arange(0,2.1,.5))
    ax.set_xticks(x,["已用于拟合的 64 行\n适配面板","候选封存后评价的 64 行\n独立评价面板"])
    ax.set_ylabel("平均 ΔNLL（相对共同父模型，nat/行）",labelpad=10)
    ax.set_title("A  适配后的改善未延续到下一批",loc="left",fontsize=13,pad=15,fontweight="bold")
    ax.text(.02,.97,"固定上限：0.01；纵轴从 0 开始",transform=ax.transAxes,va="top",color="#475569",fontsize=10)
    ax.grid(axis="y",color="#E3E7ED",linewidth=.7,zorder=0)
    ratios = [data["arms"][n]["protection_threshold_ratio"] for n in ARM_ORDER]
    bx.bar(np.arange(2),ratios,.50,color=[COLORS[n] for n in ARM_ORDER],zorder=3)
    bx.axhline(1.,color=FAIL,linestyle="--",linewidth=1.5,zorder=4)
    for j,(name,ratio) in enumerate(zip(ARM_ORDER,ratios)):
        ok = data["arms"][name]["gates"]["protection"]
        extra = f"失败：超出 {(ratio-1)*100:.3f}%" if not ok else "通过"
        bx.text(j,ratio-.075 if ok else ratio+.035,f"{ratio:.5f}×\n{extra}",
            ha="center",va="top" if ok else "bottom",fontsize=11,
            color="white" if ok else FAIL,fontweight="bold" if ok else "normal")
    bx.set_ylim(0,1.36)
    bx.set_yticks(np.arange(0,1.26,.25))
    bx.set_xticks(np.arange(2),ARM_ORDER)
    bx.set_ylabel("实际最大 logit 漂移 / 固定门限 "+r"$10^{-5}$",labelpad=10)
    bx.set_title("B  实际保护门：新候选略超限",loc="left",fontsize=13,pad=15,fontweight="bold")
    bx.text(.02,.97,"16 行保护面板；1× 为固定上限",transform=bx.transAxes,va="top",color="#475569",fontsize=10)
    bx.grid(axis="y",color="#E3E7ED",linewidth=.7,zorder=0)
    figure.text(.075,.115,"独立评价面板在本次运行前未用于拟合或候选选择；本图制作时结果已暴露。",fontsize=11,color="#334155")
    figure.text(.075,.065,"仅一次固定 64 行评价，无统计显著性或总体能力结论。完整运行完成，父模型状态已恢复。",fontsize=11,color="#334155")
    figure.savefig(BASE/"ACTUAL_NLL_AND_PROTECTION.png",dpi=180,metadata={"Description":"Frozen actual model evaluation; no new fitting or model calls."})
    figure.savefig(BASE/"ACTUAL_NLL_AND_PROTECTION.svg",metadata={"Date":None,"Description":"Zero-based axes. Fixed NLL and protection thresholds. Both arms fail joint scientific gates."})
    svg_path = BASE/"ACTUAL_NLL_AND_PROTECTION.svg"
    svg_path.write_text("\n".join(line.rstrip() for line in svg_path.read_text().splitlines())+"\n")
    plt.close(figure)


def write_review(data):
    a, b = (data["arms"][name] for name in ARM_ORDER)
    e = data["execution"]
    text = f"""# 实际模型评价短评：适配门通过，独立评价与保护门仍失败

两臂均完整执行，父状态均恢复，联合科学验收均失败。direct_nll 在已用于拟合的 64 行上通过 mean ΔNLL 门，但在封存后评价的下一批 64 行上失败；其实际保护 logit 漂移也超过固定门限。下表和图全部取自冻结的实际 F32 模型输出，没有用缓存预测替代。

![两臂实际 NLL 与保护门](ACTUAL_NLL_AND_PROTECTION.png)

## 1. 实测结果

| 指标 | direct_nll | design951 | 固定原门 |
|---|---:|---:|---|
| 已拟合 64 行 mean ΔNLL | {a["adaptation_mean_delta_nll"]:.17g} | {b["adaptation_mean_delta_nll"]:.17g} | ≤ 0.01 |
| 下一批 64 行 mean ΔNLL | {a["next64_mean_delta_nll"]:.17g} | {b["next64_mean_delta_nll"]:.17g} | ≤ 0.01 |
| 保护 16 行最大 logit 漂移 | {a["actual_protection_max_logit_drift"]:.17g} | {b["actual_protection_max_logit_drift"]:.17g} | ≤ 0.00001 |
| 保护漂移 / 门限 | {a["protection_threshold_ratio"]:.15g} | {b["protection_threshold_ratio"]:.15g} | ≤ 1 |
| 保护最大绝对 ΔNLL | {a["protection_max_abs_nll_change"]:.12g} | {b["protection_max_abs_nll_change"]:.12g} | ≤ 0.00002 |
| 保护 top1 改变行数 | {a["protection_top1_changes"]} | {b["protection_top1_changes"]} | 0 |
| 完整 33 步实际路径概率 | {a["actual_path_probability"]:.17g} | {b["actual_path_probability"]:.17g} | ≥ 0.95 |
| 含 EOS 的完整贪心序列 | 一致 | 一致 | 完整一致 |
| 旧 96 行实际风险 | {a["actual_risk96"]:.17g} | {b["actual_risk96"]:.17g} | ≤ 0.000025 |
| 旧 96 行有效更新风险 | {a["effective_risk96"]:.17g} | {b["effective_risk96"]:.17g} | ≤ 0.000025 |
| 旧 96 行实际 mean ΔNLL | {a["actual_exposed96_mean_delta_nll"]:.12g} | {b["actual_exposed96_mean_delta_nll"]:.12g} | ≤ 0.01 |
| 联合科学验收 | 失败 | 失败 | 全部门同时通过 |

direct_nll 的适配面板改善是真实测得的；但下一批 mean ΔNLL 比原比较臂高 {a["next64_mean_delta_nll"]-b["next64_mean_delta_nll"]:.12g}。这说明本次固定数据上的适配成功没有延续为下一批质量门通过，不能据此宣称已解决泛化问题。实际保护漂移超过门限 {(a["protection_threshold_ratio"]-1)*100:.12g}%，严格保留失败；路径与旧风险成功不能抵销这一独立条件。

均值也不等于逐行无损。direct_nll 在适配 64 行的最大绝对 ΔNLL 为 {a["adaptation_max_abs_nll_change"]:.12g}，下一批为 {a["next64_max_abs_nll_change"]:.12g}；对应 mean forward KL 分别为 {a["adaptation_mean_forward_kl"]:.12g} 和 {a["next64_mean_forward_kl"]:.12g}，top1 分别改变 {a["adaptation_top1_changes"]} 与 {a["next64_top1_changes"]} 行。这里没有把 ΔNLL 与 KL 混同。

## 2. 执行完整性与成本

冻结回执 complete=true、scientific_success=false、final_parent_restored=true。两个候选各实际执行 81 次 backbone hook 和 81 次 head hook，各处理 306 个 prompt items、40,224 个 input tokens；这些是运行计数，不是互不重叠的数据样本数。

包括共同父模型评价，整个任务的 backbone/head 完成计数分别为 {e["model_counts"]["backbone_calls"]}/{e["model_counts"]["head_calls"]}，prompt items 为 {e["model_counts"]["prompts"]}，input tokens 为 {e["model_counts"]["input_tokens"]}。总墙钟 {e["wall_seconds"]:.9f} 秒、CPU {e["cpu_seconds"]:.9f} 秒，最大 RSS {e["max_rss_kib"]:,} KiB。direct_nll / design951 两臂墙钟分别为 {a["wall_seconds"]:.9f}/{b["wall_seconds"]:.9f} 秒；该单次任务没有速度优越性比较。

next64 tokenization 开始和完成均为 1 次，共同父模型 next64 前向调用 4 次。实际评价期间 candidate_fits、reverse_ad_calls、model_file_writes、automatic_retries 均为 0，没有按 next64 选择候选。独立评价面板在本次运行前未用于拟合或选择；评价结束后已暴露，未来不得继续将同一面板称为未见验收。

## 3. 图的口径和可复现性

图 A 的纵轴从 0 开始，直接展示两个固定 64 行面板的平均 ΔNLL，虚线保留原 0.01 门。图 B 也从 0 开始，展示保护实测最大 logit 漂移与原门 0.00001 的比值；1 倍即门限。没有截轴放大小幅超限，没有置信区间或显著性主张。这里只描述一次固定面板观测，不推断全体能力或证明所有后续方法都不可行。

完整精度绘图数据见 [ACTUAL_FIGURE_DATA.json](ACTUAL_FIGURE_DATA.json) 和 [ACTUAL_FIGURE_DATA.csv](ACTUAL_FIGURE_DATA.csv)；源码为 [plot_actual_results.py](plot_actual_results.py)，PNG/SVG 和数据身份见 [FIGURE_RECEIPT.json](FIGURE_RECEIPT.json)。绘图程序只读取两份冻结公开 JSON，不读取语料、下一批特征或标签，不启动模型或拟合。

冻结公开来源：[PUBLIC_ARTIFACTS.json](../actual_v1/PUBLIC_ARTIFACTS.json)、[PUBLIC_RESULTS.json](../actual_v1/PUBLIC_RESULTS.json)。

- PUBLIC_ARTIFACTS SHA-256：{data["provenance"]["public_artifacts"]["sha256"]}
- PUBLIC_RESULTS SHA-256：{data["provenance"]["public_results"]["sha256"]}
- 已封存候选 manifest SHA-256：{data["provenance"]["sealed_manifest_sha256"]}
- 实际评价源码提交：{data["provenance"]["actual_execution_source_commit"]}
- 固定模型 revision：{data["provenance"]["model_revision"]}
"""
    (BASE/"ACTUAL_RESULTS_REVIEW_ZH.md").write_text(text)


def main():
    started = time.perf_counter()
    data = extract()
    save_data(data)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        draw(data)
    render_warnings = [str(w.message) for w in caught]
    if any("Glyph" in message and "missing" in message for message in render_warnings):
        raise RuntimeError("Missing glyph in scientific figure")
    write_review(data)
    from PIL import Image
    with Image.open(BASE/"ACTUAL_NLL_AND_PROTECTION.png") as im:
        im.load()
        pixels = np.asarray(im)
        png_size = list(im.size)
        assert pixels.std() > 1 and im.size[0] >= 2000 and im.size[1] >= 1000
    svg_root = ET.parse(BASE/"ACTUAL_NLL_AND_PROTECTION.svg").getroot()
    assert svg_root.tag.endswith("svg")
    filenames = ("plot_actual_results.py","ACTUAL_FIGURE_DATA.json","ACTUAL_FIGURE_DATA.csv",
        "ACTUAL_NLL_AND_PROTECTION.png","ACTUAL_NLL_AND_PROTECTION.svg","ACTUAL_RESULTS_REVIEW_ZH.md")
    receipt = dict(schema="pft.direct-nll.actual-figure-receipt.v1",
        source=data["provenance"], files={name:identity(BASE/name) for name in filenames},
        rendering=dict(png_dimensions=png_size, svg_xml_valid=True, png_decoded=True,
            nonblank=True, zero_based_axes=True, no_axis_breaks=True, warnings=render_warnings,
            font="Noto Sans CJK JP", svg_glyphs_embedded_as_paths=True,
            nll_display_decimals=6, ratio_display_decimals=5, raw_data_roundtrip_precision=True),
        software=dict(python=platform.python_version(),matplotlib=matplotlib.__version__,numpy=np.__version__),
        scope=dict(new_model_calls=0,candidate_fits=0,new_data_reads=False,
            read_sources=["PUBLIC_ARTIFACTS.json","PUBLIC_RESULTS.json"],
            interval_estimates=False,significance_claim=False,population_capability_claim=False),
        plotting_wall_seconds=time.perf_counter()-started)
    (BASE/"FIGURE_RECEIPT.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(dict(source_sha256=data["provenance"]["public_results"]["sha256"],
        files=receipt["files"],rendering=receipt["rendering"],plotting_wall_seconds=receipt["plotting_wall_seconds"]),ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
