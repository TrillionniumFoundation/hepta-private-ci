"""Render only the sealed JSON collection; no numerical model execution."""
import hashlib
import json
from pathlib import Path
import time

P = Path(__file__).parent
started = time.perf_counter()
raw = (P / "GN_BCD_COLLECTION.json").read_bytes()
c = json.loads(raw)
rows = c["all_sixteen_endpoints"]
lines = []


def say(text):
    lines.extend(text.strip().splitlines())
    lines.append("")


def table(headers, values):
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
    for row in values:
        lines.append("| " + " | ".join(str(x) for x in row) + " |")
    lines.append("")


def f(x):
    return format(x, ".9g")


def name(r):
    model, backend = r["model"].split("__")
    return f"{r['seed']}/{model}/{'H' if backend == 'hcsn' else 'O'}"


say("""
# K20 同起点：一次 GN 与三周期 BCD 的完整 TRAIN 结果

## 结论及适用范围

唯一已授权运行完成全部 8 个原 K20 端点 × 2 种方法。8 个 GN 都在第一个冻结步长 α=1 通过严格实算 J 下降与 Armijo 门；24 个 B、24 个 A 的 BCD 子步均被接纳。没有重启、数值失败或丢弃不利成员。新增 56 次真实拟合、32 次 rank-SVD、32 次 QR、8 次 Cholesky 和 16 次显式三角代入，88 个完整检查点先持久化再前进。

四个 H 的 GN 总目标下降依次为 5.882607%、14.430771%、12.190698%、16.496499%，都大于三个 BCD 周期。不过 **930823/860203/H 的线性任务族风险升高 7.667929%**；930823/860201/H 的水平梯度范数也由 0.004148741 增至 0.004715757。目标下降没有变成逐族保护、驻点收敛或泛化保证。

缓存已存在时，GN 本轮实测增量更便宜；**把整段曲率缓存构造、原 QR 研究及可观察检查/归档成本归入后，GN 的成本优势反转**。这是改善与不同成本维度的比较，不能称同总预算支配。普通基线已接近其原目标驻点，目标变化很小；其四个配置的线性族都仍劣于原 CV 读出。

两方法的 H 终点目前都为 4/4 两族 TRAIN 风险低于原 CV 参考，原 K20 是 3/4。这是同一已知 TRAIN 的参数优化结果，不是重评旧 future 门。此阶段 0 新 future、teacher、encoder/kernel、科学 cohort；authority=UNANCHORED，adoption=HOLD，retention=NOT_ASSESSED，旧 clock 5 observed + 1 UNKNOWN 及历史未知消耗继续保留。

## 同一目标、参数及单位

完全沿用原 TRAIN 的尺度、λ=1e−4、mesh 权重 10 和共享 rank3 目标。B 为 28×3，A 为 8×3×4，C 为 2×4，共 188 存储系数，含 GL(3) 换基冗余；它不等于严格有效自由度。原固定基底 head 为 104 系数，完整状态读出为 904。没有增加细胞、split/merge、可训练状态维度或结构发育。

每个候选的 J 是 data + mesh + ridge。QR 同时迁移 A，保留同一物理系数与正则项，然后实际拟合 A/C。缓存梯度只用于提案，不能替代真实 J 门。每配置 512 行来自同一轨迹的两个 dt 和自相关时间点，不是 512 个独立样本；两 seed 的原目标 SHA 不同，原唯一标量位置共 2048，广播成两 dt 后为 4096 个残差位置。

下文 L/N 是原线性/非线性族，各两个输出；风险按原 output_scale 单位。J 数据项使用 target_scale 单位与输出求和，风险使用每输出均值，不能把表中的 L+N 直接当 J。旧 CV/full/K3 均是原已封 head 在同一目标的参考，没有重拟、重新 CV 或选择最优中间点。[S1–S3]

## 全部 16 个终点

J 下降列为相对各自原 K20 起点的百分比；L/K20 和 N/K20 大于 1 即该族退化。
""")
table(["配置", "方法", "最终 J", "J 下降 %", "L/K20", "N/K20", "J/full"],
    [[name(r), r["method"], f(r["final"]["J"]), f(100*r["J_drop_fraction"]),
      *map(f, r["K20_risk_family_ratio"]), f(r["reference_comparisons"]["full"]["J_ratio"])] for r in rows])
say("""
ordinary 的 J 变化为实测小变化，未提供区间误差证书或重复运行显著性；不能因为严格浮点比较通过便把它称为实用收益。GN 在 ordinary 的两点 J 略优于 BCD、另两点略差，不挑选最优方法作为新模型。

### 数据、时间 mesh 与 ridge 分开
""")
table(["配置", "方法", "data", "mesh", "ridge", "mesh/K20"],
    [[name(r), r["method"], *[f(r["final"][k]) for k in ("data", "mesh", "ridge")], f(r["K20_term_ratio"]["mesh"])] for r in rows])
say("""
H 的 GN 四点 data 与 ridge 都下降，但 mesh 并非都改善。930823/860203/H 的 mesh 上升，930827/860203/H 的 mesh 约翻倍。它们在固定完整 J 中仍被接受；这正说明固定加权总目标不能代替单项资格。旧时间稳定 gate 没有因此升级。

### 原 CV 与完整读出参照
""")
table(["配置", "方法", "风险 L", "风险 N", "L/旧 CV", "N/旧 CV", "L/full", "N/full"],
    [[name(r), r["method"], *map(f, r["final"]["risk_per_family"]),
      *map(f, r["reference_comparisons"]["old_cv"]["risk_per_family_ratio"]),
      *map(f, r["reference_comparisons"]["full"]["risk_per_family_ratio"])] for r in rows])
say("""
GN 与 BCD 的 H 都达到 4/4 两族 TRAIN 低于原 CV，但完整 904 系数读出仍明显更低。共享 rank3 的必要性与最佳性没有被证明。H 对同 seed/model ordinary 的两族 TRAIN 都较低者，两方法仍各为 3/4；维数、标签和规则匹配不等于实际计算预算相同。[S2]

## 求解、方向与终点梯度

GN 全部 α=1、半径缩放均为 1；普通方向的范数远小于 H。H 的大幅 warm 目标上升是在新基底上沿用原头时的中间值，之后真实 A/C 拟合才产生被接受的候选，所有中间数组和成本都保留。没有把未 refit 的状态作为新模型采用。
""")
table(["配置", "‖d‖", "缓存 g·d", "Cholesky 相对残差", "三角解相对残差", "warm J", "A 条件数"],
    [[name(r), f(r["direction"]["capped_norm"]), f(r["direction"]["gradient_dot"]),
      f(r["direction"]["factor_backward"]), f(r["direction"]["solve_backward"]),
      f(r["events"][0]["warm_objective"]["J"]), f(r["events"][0]["solver"]["condition"])] for r in rows if r["method"] == "GN"])
table(["配置", "方法", "水平 ‖GB‖", "GB/K20", "‖GA‖", "‖GC‖", "最终 A 条件数"],
    [[name(r), r["method"], f(r["final_gradient"]["horizontal_basis_gradient"]["frobenius"]),
      f(r["horizontal_gradient_ratio_K20"]), f(r["final_gradient"]["norms"]["heads"]["frobenius"]),
      f(r["final_gradient"]["norms"]["slow"]["frobenius"]), f(r["events"][-1]["solver"]["condition"])] for r in rows])
say("""
16 次终点梯度均为真实新计算，未冒充缓存。A/C 梯度在约 1e−14/1e−15 量级而 H 的水平 GB 仍明显非零；第一组 H 的 GN 梯度范数上涨。因此没有联合驻点、全局最优或下一步仍下降的保证，也未重新计算这些新点的曲率谱。原 K20 的 600 个 UNRESOLVED 与条件 QR 界结论保持不变。

32 个 A 设计的数值 rank 均为 26，24 个 B 设计均为 92；完整逐步奇异谱、原 rcond 阈值和 stationarity 在 collection 和原 RECORD 中。它们是浮点诊断，不是精确秩或机器区间证明。[S2–S3]

### 固定 BCD 三个周期

每列是一个完整 B→QR→A 周期相对前一周期的 J 下降百分比，全部 48 子步保留。
""")
bcd_cycles = []
for r in rows:
    if r["method"] == "BCD":
        previous = r["initial"]["J"]
        values = []
        for event in r["events"]:
            if event["block"] == "A":
                values.append(f(100*(1-event["after"]["J"]/previous)))
                previous = event["after"]["J"]
        bcd_cycles.append([name(r), *values])
table(["配置", "周期 1", "周期 2", "周期 3"], bcd_cycles)

say("""
## 真实成本及不能省略的前置成本

数值 job `1a25610cc24-e37d-1ca1d`，PID 471806，succeeded/0，stdout/stderr 完整持久；源码 `cac92e1c7db727f80934fe5a2bda2404bbc24b49`，manifest `ea85ec59bd76f516579b490155748fcf886c634291f94b9028d2b0dbe05d6eef`。ROG Python 3.14.4、NumPy 2.3.5，BLAS 单线程，2 GiB 上限，峰值 RSS 87052 KiB。原 Colab UNKNOWN 和 Kaggle 403 没有重提交。

含总结 I/O 的 driver 墙钟 1.442776719s、CPU 0.999705341s；child 加日志 fsync 1.553600595s；外层到写 receipt 前 1.586857788s，其中源码准备 0.033247996s。wrapper CPU 0.010258989s、child user/system 0.995551/0.095784s。上述区间有包含关系，不相加冒充多个执行。

每 GN 新拟合一个 994×26、4 RHS 的 A 设计；每 BCD 新拟合三个同尺寸 A 和三个 3976×92、1 RHS 的 B。GN 额外 75×75 Cholesky 与两次 75 维显式三角代入全部计数；没有把额外 LU 隐藏在一次 solve 中。

这里的 **32 次 rank-SVD 是 32 次显式、独立的基底 rank 检查 API 调用**。另外 56 次真实 `numpy.linalg.lstsq` 拟合各自产生原奇异谱，并包含其内部 LAPACK 分解与数值工作的实测 wall/CPU；未逐个计数底层内部分解，不能将“32”理解为整个执行只有 32 次底层 SVD，也不能将拟合内部工作算为零。
""")
cost = c["new_physical_cost_including_summary"]
table(["全阶段账项", "实际值"], [[k, cost[k]] for k in (
    "completed_solves", "attempted_A", "attempted_B", "attempted_rank_svd", "attempted_qr",
    "direction_cholesky_calls", "direction_triangle_calls", "direction_kron_calls", "gn_trial_attempts",
    "objective_evaluations", "solver_rhs_label_equations", "design_identity_label_terms", "solver_residual_label_terms",
    "objective_label_residual_terms", "objective_prediction_scalar_multiplies", "product_scalar_multiplies",
    "direction_scalar_multiplies", "decoded_arrays", "decoded_bytes", "input_sha_bytes",
    "journal_bytes_written", "journal_files_written", "journal_raw_array_bytes", "journal_completed_checkpoints")])
say("""
新增解析梯度为 16 点、64 次 residual contractions、96 次 parameter contractions；残差访问 98304 个重复位置，11,108,352 + 258,048 次相应标量乘法，另系数乘法 43008，梯度实测 0.010249265s。它们重用含标签的残差，不是零监督计算。

仅本具名 observability 拟合链：原 464 + K20 新 272 + 本轮 56 = 792；block fits 为 56 + 272 + 56 = 384，block rank-SVD/QR 各累计 192。此前各基底学习、168 次 CV、oracle/SVD、失败与恢复等账未移除；旧曲率构造的 8 thin-QR、8 complete-QR、8 SVD、8 诊断 solve、24 eigh，及 QR 窄界约 296,348,512 次显式矩阵标量乘法仍另计。此处不是全项目成本或科学 N。[S4]

### 两种成本视角与所有成员

增量列包括本次分支、共同 driver/外层可观察开销按 1/16 分摊，GN 专属新缓存读取 0.055586971s 仅按 1/8 分给 GN。inclusive 数值列再加原曲率执行 0.875471826s（仅 GN/8）及原 QR 研究执行 1.144928702s（双方/16）。最后一列进一步纳入所列前置/归档/恢复计时：曲率可观察合计 1.427275538s，QR 2.020475323s，本次共同 sidecar 3.036339944s。完整逐项原账与原逐点成本均保留，均分不是假设原实际耗时相等。
""")
table(["配置", "方法", "原分支 wall s", "原分支 CPU s", "增量覆盖 s", "inclusive 数值 s", "inclusive 全部已列计时 s"],
    [[name(r), r["method"], f(r["branch_wall_seconds"]), f(r["branch_CPU_seconds"]),
      f(r["allocated_incremental_outer_covered_wall_seconds"]), f(r["conditional_inclusive_numerical_outer_covered_seconds"]),
      f(r["conditional_inclusive_all_listed_timed_components_seconds"])] for r in rows])
table(["四成员组", "增量覆盖 s", "inclusive 全部已列 s", "J 下降之和"],
    [[k, f(v["incremental_outer_seconds"]), f(v["conditional_all_listed_seconds"]), f(v["sum_J_drop"])]
     for k, v in c["group_summaries_TRAIN_only"].items()])
say("""
H 的 GN 下降更大，但 inclusive 成本更高，且一族退化；不能从一个总 J/秒比率推出带族保护的支配。ordinary 的小目标变化也不支持继续无条件增加计算。所有计时是一次有序执行，未做重复计时统计。

“全部已列计时”仍有明确缺口：原曲率/QR 归档 timer 停在 COMPLETE/METADATA 尾段之前；曲率 source-only preflight 和本地恢复没有完整计时；网络、工具传输、人工推导与全工程成本未被覆盖。旧 TRAIN launch 的历史执行/成本 UNKNOWN、K3 未落盘逐步时间 MISSING、旧 clock 1 UNKNOWN 均保留。源检查/归档是实际发生的 sidecar，不是新模型训练。分摊各列是同一物理执行的不同视角，不能彼此加总。

原 block_math 的个别失败分支可能在细分计时累加前抛错；本次没有发生该失败，但解释仍保留：若失败，trial/branch 总 wall/CPU 才覆盖完整尝试，不能把 fine-grained seconds 之和冒充完整失败成本。

## 原件、来源与恢复范围

归档 job `1a2561440e6-e37d-1ca67` succeeded/0。归档器未导入 NumPy，不重做模型，只核原 bytes、NPY header/shape/dtype/C-order 和 SHA。24 个源码、355 个结果成员、88 检查点链、16 终点及 3872 个 raw arrays（26,145,312 B）全部核验。归档含 metadata+fsync 1.463229183s；其中原核验 0.323908978s，不能再次重复相加。

- 完整远端包：`/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/functional_K20_GN_BCD_TRAIN_complete_v1/FULL_ARTIFACT.tar.gz`，25,090,846 B、397 成员；SHA-256 `356369df58d4afd5e37bac25749b09485d362aafe4f57978197bd2e30db48b72`。
- INDEX SHA-256：`2ffb149c17d2ab1dfc53e204968816056b4b0fb16c158e3504067b51c2f59803`。
- Metadata 包：1,392,763 B、310 成员；SHA-256 `a590dfd6f53d2a09448fcfc9d8e3abb63fb2b4eb2fc64d48bd925c234ce9b595`。22 个版本绑定分块全部取回并核整体 SHA，308 个 indexed 成员本地逐文件校验，另 INDEX/COMPLETE。
- **88 个完整 NPZ 仍在远端完整包内，本地没有声称全部数值原件读回。** 本地 metadata 在 `gn_bcd_evidence_v1/`，恢复 commit `1c0f782`；全部 source/journal/descriptor/原 stderr 和完整返回都保留。
- 旧 source v1 未运行；真正数值执行使用修复后的 v2 packet SHA `9d55a9327a811da062ad7cb7ca7c6dbb5c45a2420279facda74c34a270df042b`。输出目录 create-only 拒绝旧目录零写入，首次恢复失败也保留原参数/中间返回。

## 下一步的窄问题

目前只授权继续推导 TRAIN 总目标下降与逐族保护的联合准则。最简单可检验条件是仍以原完整 J 作为优化目标，同时把每 dt、每 family 的原风险上界作为候选接纳条件；拒绝必须保留已付全部求解及原状态。它不会自动保证存在可接受步，更不能替代旧能力 retention、新 future、独立验证或真实 ModelUpdate/采用权限。

本报告没有执行该新准则、重新选择模型、重跑任一旧候选或开启 future。后续应先证明共同下降方向/有限步失败行为、约束与目标的不同导数及参数可行性，再冻结任何实际新试验。不能把本轮人工设计的数值求解器称为结构发育 D、自动后代改进 E 或 RSI。

## 精确证据来源

- [S1] 同目录 `GN_BCD_FROZEN_DESIGN.zh-CN.md`、`GN_RUN_PROTOCOL.md`、`GN_RUN_SOURCE_PINS.json`，源 `cac92e1c7db727f80934fe5a2bda2404bbc24b49`。
- [S2] `gn_bcd_evidence_v1/functional_K20_GN_BCD_TRAIN_v1/results/RESULTS.json` 与完整 stdout：原全部方法/中间步骤/目标/梯度/成本。
- [S3] 同目录 `GN_BCD_COLLECTION.json`：只读原 JSON 生成的全部 16 终点、原 spectra/rcond、逐步 J、成本分摊及完整引用；collector 不导入数值库、不拟合、不读目标数组。
- [S4] `UPSTREAM_COST_LEDGER.json`、`K20_COLLECTION.json`、`CURVATURE_COLLECTION.json`、`QR_BOUND_COLLECTION.json` 和各原件目录。历史证据及 UNKNOWN/MISSING 不回写。
- [S5] `GN_OPERATION_RECEIPTS.json` 与 `gn_bcd_evidence_v1/LOCAL_RECOVERY.json`：归档终态原 MCP 文本（保留整数 fingerprint 原文）、远端版本和本地恢复范围。报告/收集是另一次 JSON 分析，实际时间在各 RECEIPT 中，不伪装为零成本。
""")
content = ("\n".join(lines).rstrip() + "\n").encode()
with (P / "GN_BCD_RESULTS.zh-CN.md").open("xb") as out:
    out.write(content)
receipt = {"schema": "hepta.GN-BCD-report-JSON-rendering.v1", "input_bytes": len(raw),
    "input_sha256": hashlib.sha256(raw).hexdigest(), "report_bytes": len(content),
    "report_sha256": hashlib.sha256(content).hexdigest(), "new_numeric_steps": 0,
    "seconds_including_report_write": time.perf_counter() - started}
with (P / "GN_BCD_REPORT_RECEIPT.json").open("x") as out:
    json.dump(receipt, out, indent=2); out.write("\n")
print(json.dumps(receipt))
