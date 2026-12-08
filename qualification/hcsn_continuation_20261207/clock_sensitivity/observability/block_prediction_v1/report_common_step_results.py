"""Render all original finite returns, scalar diagnostics and observed costs."""
import hashlib
import json
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
EXECUTION = HERE / "common_step_execution_v1"
NAMES = ["J", "view0_L", "view0_N", "view1_L", "view1_N", "weighted_mesh"]


def load(path):
    return json.loads(path.read_bytes())


def pin(path):
    raw = path.read_bytes()
    return {"path": str(path.relative_to(HERE)), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def fmt(value):
    return f"{value:.12g}" if isinstance(value, float) else str(value)


def table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
        + ["| " + " | ".join(map(fmt, row)) + " |" for row in rows])


def label(name):
    return name.replace("__", "/").replace("ordinary_linear", "O").replace("hcsn", "H")


def main():
    started, cpu = time.perf_counter(), time.process_time()
    audit = load(HERE / "COMMON_STEP_METADATA_AUDIT.json")
    wrapper = load(EXECUTION / "WRAPPER-RETURN.json")
    numerical = load(EXECUTION / "NUMERICAL-RETURN.json")
    archive = load(EXECUTION / "ARCHIVE-RETURN.json")
    restored = load(HERE / "common_step_evidence_v1/LOCAL_RESTORE.json")
    common = load(HERE / "COMMON_PROTECTION_COMPLETE_COST.json")
    previous = load(HERE / "JOINT_STEP_COLLECTION.json")
    points, trials = audit["all_eight_points"], audit["all_forty_trials"]
    point_wall = sum(point["point_wall_seconds"] for point in points)
    point_cpu = sum(point["point_CPU_seconds"] for point in points)
    allocation = {}
    for backend in ("hcsn", "ordinary_linear"):
        subset = [point for point in points if point["point"].endswith("__" + backend)]
        raw_wall, raw_cpu = sum(point["point_wall_seconds"] for point in subset), sum(point["point_CPU_seconds"] for point in subset)
        allocated_wall = raw_wall + (wrapper["wrapper_seconds_before_receipt"] - point_wall) / 2
        allocation[backend] = {"point_wall_seconds": raw_wall, "point_CPU_seconds": raw_cpu,
            "allocated_current_wrapper_wall_seconds": allocated_wall,
            "allocated_current_driver_CPU_seconds": raw_cpu + (numerical["CPU_seconds_including_summary_io"] - point_cpu) / 2,
            "predictive_fits": 20, "prior_common_KKT_solves": 252,
            "passing_trials": sum(trial["passed"] for trial in trials if trial["point"].endswith("__" + backend)),
            "selected_points": sum(point["selected_alpha"] is not None for point in subset),
            "prior_named_conditional_wrapper_wall_seconds": common["backend_allocations"][backend]["conditional_prior_plus_current_wrapper_wall_seconds"],
            "prior_named_plus_current_wrapper_wall_seconds": common["backend_allocations"][backend]["conditional_prior_plus_current_wrapper_wall_seconds"] + allocated_wall,
            "shared_remainder_equal_allocation_not_separate_runs": True,
            "archive_transport_recovery_sidecars_not_in_this_wrapper_total": True}
    sidecar_names = ["COMMON_STEP_INPUTS_PREPARATION.json", "COMMON_STEP_READER_PREFLIGHT.json",
        "COMMON_STEP_DRIVER_PREFLIGHT.json", "COMMON_STEP_OPERATION_BUDGET.json", "COMMON_STEP_COMPLETE_PREFLIGHT.json",
        "COMMON_STEP_SOURCE_PACKET.json", "COMMON_STEP_REQUEST_PREFLIGHT.json", "COMMON_STEP_ARCHIVE_PREFLIGHT.json",
        "COMMON_STEP_ARCHIVE_REQUEST_PREFLIGHT.json"]
    sidecars = [{**pin(HERE / name), "original": load(HERE / name)} for name in sidecar_names]
    cost = {"schema": "hepta.common-finite-step-complete-observed-cost.v1", "original_wrapper": wrapper,
        "original_numerical_return": numerical, "original_archive_return": archive, "backend_allocation": allocation,
        "source_preparation_and_all_static_failures": sidecars,
        "local_original_return_collection": load(EXECUTION / "LOCAL-COLLECTION.json"),
        "local_collection_initial_failure": load(EXECUTION / "LOCAL-COLLECTION-FIRST-FAILURE.json"),
        "original_local_restore": restored,
        "local_scalar_audit": {key: audit[key] for key in ("metadata_files_read", "metadata_bytes_read_and_hashed", "wall_seconds_before_encoding", "CPU_seconds_before_encoding")},
        "prior_common_direction_cost_ledger": pin(HERE / "COMMON_PROTECTION_COMPLETE_COST.json"),
        "prior_GN_finite_grid_ledger": pin(HERE / "JOINT_STEP_COLLECTION.json"),
        "prior_full_named_upstream_ledger": pin(HERE / "UPSTREAM_COST_LEDGER.json"),
        "predictive_fits": {"prior": 832, "current_including_all_rejected": 40, "cumulative_named": 872},
        "block_fits": {"prior": 424, "current": 40, "cumulative_named": 464},
        "target_dependent_common_KKT_solves_paid_previously": 504, "new_gradient_or_direction_calls": 0,
        "new_future_teacher_encoder_kernel_scientific_N": 0, "original_UNKNOWN_execution_effect_and_cost": "UNKNOWN",
        "old_K3_step_timings": "MISSING", "old_clock": "5 observed + 1 UNKNOWN", "whole_project_total_cost_claim": False,
        "metadata_transport": {"H_binary_reads": 9, "bytes": 545816, "local_chunk_costs": restored["local_transport_chunk_cost"],
            "network_and_H_service_CPU": "NOT_INSTRUMENTED; not zero", "total_human_and_network_elapsed": "NOT_AGGREGATED"},
        "cost_rule": "Nested numerical timers are not additive. Disjoint archive/transport/audit stages remain separate. Same rule and fit count are not equal compute."}
    with (HERE / "COMMON_STEP_COMPLETE_COST.json").open("x") as stream:
        json.dump(cost, stream, indent=2)
        stream.write("\n")
    lines = ["# 原 K20 八端点共同方向的固定 40 格有限步：完整结果", "",
        "**本轮闭合的是：冻结 HCSN/ordinary 原状态特征后，共享低秩读出的 TRAIN 六项保护有限更新。"
        "四个 H 端点各有一个合格研究候选，普通模型四点全部 HOLD；第一对 H 的 L 误差仍为 ordinary 的 1.580021 倍。** "
        "这不是 HCSN 原生 state/kernel 更新，不是任意 Δt 稳定性证明，也不是持续任务净收益、采用或 RSI 证据。", "",
        "40 次真实 A/C 拟合、40 次 QR、40 次显式 rank-SVD、88 次完整目标评价全部完成；17 格通过、23 格拒绝，"
        "没有数值失败或重新派发。已知预测拟合累计 832→872，block fits 424→464；504 次既有目标相关 KKT 求解仍计费。"
        "本轮新 future/teacher/encoder/kernel/科学 N 均为 0。UNANCHORED / HOLD、retention NOT_ASSESSED 保持。", "",
        "## 1. 唯一原请求与封存身份", "",
        "数值源码 `cefc098330bd2ba0c09fda65053cf9eebaeffe23`；manifest "
        "`8becbd37efb73b6c14f83d878b03de1ae8c2161fbafbe52dcfd4ee99507b896c`。"
        "583,593 B 源码包 SHA256 `02082e3b23e8b4bcac013b72d6b197a55bf568d7a17cac188c4a08bcdd833eb3`。"
        "root 独立核对 12 个数值模块与原 Git bytes 及完整 34 成员包后，单次启动原冻结请求。", "",
        "ROG job `1a256d936d3-e37d-1d72a`；key `ca1a-k20-common-joint-finite-steps-v1-20261208`；"
        "request digest `48cca2fd761786b7d252f8c6c5434f78ff4ad836e1cd586bcfe9164bf9506d7e`。"
        "reused=false，exit=0，stdout 39,869 B、stderr 1 B 换行，完整 durable 回收；原 UNKNOWN 目录运行后仍不存在。"
        "旧 UNKNOWN 的历史执行/效果/成本没有被归零。Python 3.14.4、NumPy 2.3.5、单 BLAS、2 CPU/2 GiB。", "",
        "Colab 原请求仍 allocation_unknown/submit1/kernel0，Kaggle 原请求 kernels.get 403；沿既有授权使用 ROG CPU 回退，"
        "没有创建或替换云请求。", "",
        "## 2. 本轮修改了什么，仍没有覆盖什么", "",
        "原 K20 的 HCSN/ordinary 特征轨迹、完整 native state、参数、输入、物理时钟和标签均固定。"
        "变化只发生在共享 B(28×3)、八个 A_p(3×4) 与两 slow 通道读出 C(2×4) 的预测映射。"
        "188 是存储系数数目，存在 GL(3) 换基自由，不是严格有效自由度。"
        "每次将原 B 沿此前封存的共同方向移动、QR 保持同一系数函数，再真实重拟合 A/C；"
        "没有重新学习或推进 HCSN kernel/state，也没有新 population、split/merge 或新发育操作。", "",
        "六项为原 J、L(dt0)、N(dt0)、L(dt1)、N(dt1)、加权 mesh。"
        "两 dt 是同一物理轨迹的两个视图，不能算成独立任务或任意 Δt 的证据。"
        "每格从原 K20 起点重新建立，α 固定为 {.5,.25,.125,.0625,.03125}；"
        "全部五格原件回读完才选最大的通过 α，否则保留原值。trial01 是 α=.5；本轮没有 common α=1。", "",
        "接受条件仍是完整实际 J 严格下降、Armijo c=1e−4，以及四个实际风险和 mesh 分别不超过"
        "旧/重建 baseline 的较小者，正容差为 0。原近似负斜率只能进入预测模型，不能代替这五项实际保护。", "",
        "仍未覆盖：原生状态参数的学习与转换、跨任意步长的状态稳定、旧能力 held-out 保持、未见任务收益、"
        "实际原生 Dataset/CURRENT/ModelUpdate 采用，以及面对强 ordinary 的等信息/总预算系统比较。"
        "之前已见 future 的阴性、600 个曲率符号 UNRESOLVED 与 clock 5 observed + 1 UNKNOWN 均保留。", "",
        "## 3. 全八个端点的实际选择", "",
        table(["端点", "α", "原 J", "选后/保留 J", "J 相对变化%", "L0%", "N0%", "L1%", "N1%", "mesh%"],
            [[label(row["point"]), "HOLD" if row["selected_alpha"] is None else row["selected_alpha"], row["historical_baseline"]["J"], row["selected"]["J"],
              *[100 * row["selected_six_relative_changes"][name] for name in NAMES]] for row in points]), "",
        "这些百分比是原 TRAIN 指标的变化。不同 backend 的正则选择/特征坐标可能不同，不能只凭 J 的绝对值宣称跨模型优势；"
        "下面单列共同输出单位下的任务族 MSE。", "",
        "## 4. matched ordinary 的绝对质量", "",
        table(["seed/model", "H L-MSE", "O L-MSE", "H/O L", "H N-MSE", "O N-MSE", "H/O N"],
            [[row["pair"].replace("__", "/"), row["H_selected_family_MSE"][0], row["ordinary_unchanged_family_MSE"][0],
              row["H_over_ordinary_selected_family_MSE"][0], row["H_selected_family_MSE"][1], row["ordinary_unchanged_family_MSE"][1],
              row["H_over_ordinary_selected_family_MSE"][1]] for row in audit["paired_absolute_quality"]]), "",
        "**930823/860201：H 的 L-MSE=4.16609927309e−5，O=2.63673645928e−5；H 仍高 58.0021%。** "
        "四对 N-MSE 和另外三对 L-MSE 的 TRAIN 值较低，并没有消除这个反例，也没有提供泛化保证。"
        "H 4/4 可行与 O 0/4 可行是同一窄更新门的结果；不能把普通模型保留较好的既有能力解释成系统较弱。", "",
        "## 5. 全 40 格的原值、门槛与拒绝幅度", "",
        "下列 Δ 指候选相对原起点；Armijo margin=J_candidate−rhs，正数失败。"
        "保护 margin 是候选指标减去 min(旧值,重建值)，正数失败。"
        "ρ=实际 J 下降/近似一阶预测 J 下降；ρ<0 表示此次实际 J 上升。"
        "表格显示 12 位有效数字，完整原 FP64 与全部返回谱/rcond/残差/成本在 COMMON_STEP_METADATA_AUDIT.json 及原 RECORD 中。", ""]
    for point in points:
        name = point["point"]
        selected = [trial for trial in trials if trial["point"] == name]
        lines += ["### " + label(name), "",
            table(["阶段", "J", "data", "ridge", "mesh", "L0", "N0", "L1", "N1"],
                [[phase, value["J"], value["data"], value["ridge"], value["mesh"], *value["risk_per_view_family"][0], *value["risk_per_view_family"][1]]
                 for phase, value in (("原 K20", point["historical_baseline"]), ("选后/保留", point["selected"]))]), "",
            table(["α", "α·s_J", "实际 ΔJ", "ρ", "Armijo margin", "失败项"],
                [[trial["alpha"], trial["first_order_predicted_delta"]["J"], trial["actual_finite_delta"]["J"],
                  trial["actual_J_decrease_over_predicted_J_decrease"], trial["Armijo_violation_margin_positive_fails"],
                  ", ".join(trial["failed_checks"]) or "PASS"] for trial in selected]), "",
            table(["α", "L0 margin", "N0 margin", "L1 margin", "N1 margin", "mesh margin"],
                [[trial["alpha"], *[trial["protected_violation_margins_positive_fail"][key] for key in NAMES[1:]]] for trial in selected]), ""]
    lines += ["## 6. 负斜率与有限步为何不能互换", "",
        "用原缓存近似斜率 s_i 定义 R_i(α)=h_i(B_α,拟合后的A/C)−h_i(B₀,A₀/C₀)−αs_i。"
        "这里 R 包含有限步非线性、QR 曲线、近似消元/导数误差和浮点误差；未经导数认证，不能把 R/α² 称为真实 Hessian。"
        "本报告只用已保存标量计算差、比值和 αs，不生成新梯度、方向或拟合。", "",
        "H 四点在最小既定 α=.03125 的 J 下降/预测比依次为 .941485、.926982、.971572、.975152；"
        "这些已观测值与局部线性近似逐渐改善相符，但不足以证明全部小步必定安全。"
        "H930823/860203 原 GN 的 mesh 冲突被这个固定共同方向的有限 α=.125 候选避开；"
        "其 α=.5/.25 却提高两种 dt 的 L 风险，仍必须拒绝。H930827/860203 的 α=.5 使 mesh 上升，只有较小的既定格通过。", "",
        "ordinary 的 20 格中 19 格 J 实际上升，不是只差一个保守 Armijo 门；"
        "剩余 O930827/860203 的 α=.03125 让 J 下降 5.37450545006e−10，却提高两种 dt 的 L 风险与 mesh。"
        "O930827/860201 的最小格 J 增量只有 1.58768831415e−13，仍按原零正容差拒绝；"
        "这不是其真实导数符号或 Pareto 不可行性的区间证明。", "",
        "四个 O 的原近似 s_J 依次约 −1.23863e−8、−9.87707e−10、−3.15612e−10、−1.36917e−7。"
        "在当前固定步长范围内，余项压过小的一阶下降模型；该描述可由全 40 条 Δ/αs 原件复核。"
        "它不许可事后追加更小 α，也不说明不存在其他弱保护且 J 严格下降的方向。"
        "六梯度共同方向与目标 J-only GN 都是外部人工规定的算法，不能重新命名成 Hepta 自动演化的后代改进算子。", "",
        "## 7. 与已经公开的 GN 同网格比较", "",
        table(["方法/已有缓存条件", "新拟合", "通过格", "有候选 H/O", "driver wall s", "driver CPU s"], [
            ["历史 GN 方向的旧固定网格", 40, 15, "3/4；0/4", previous["driver_wall_seconds"], previous["driver_CPU_seconds"]],
            ["已封 common 方向的本轮固定网格", 40, 17, "4/4；0/4", numerical["wall_seconds_including_summary_io"], numerical["CPU_seconds_including_summary_io"]],
            ["common 方向生成本身（另计）", "504 KKT；0预测fit", "不执行 finite", "8 个近似提案", common["original_numerical_return"]["wall_seconds_including_summary"], common["original_numerical_return"]["CPU_seconds_including_summary"]]]), "",
        "旧 GN 的 40 格已经公开，这不是新的盲比较。两条历史路径的全部缓存、拟合和失败成本都保留。"
        "本轮 grid 加此前 common 方向 driver 合计约 10.019520659 秒 wall / 2.532641999 秒 CPU，"
        "还不含原曲率/QR/方向缓存、归档、恢复和网络；不能用本轮仅 40 fits 说成同总预算。"
        "原 GN/BCD 纳入曲率缓存后成本排序反转的记录仍在前置账中。", "",
        "## 8. 成本、监督访问与失败原件", "",
        table(["实际范围", "值"], [["A/C predictive lstsq", 40], ["显式独立 rank-SVD / QR", "40 / 40"],
            ["完整 J evaluations / 目标残差位置", "88 / 180,224"], ["solve RHS / identity / residual 各标签位置", "81,920 / 81,920 / 81,920"],
            ["命名预测标量乘 / 系数乘", "61,095,936 / 451,584"], ["完整输入 NPZ / bytes", "25 / 28,690,294"],
            ["解码原数组 / bytes", "154 / 7,905,664"], ["原 metadata / bytes", "88 / 11,186,058"],
            ["checkpoint / 数组 / 原 bytes", "56 / 3,592 / 29,431,648"]]), "",
        "40 是显式独立 rank-SVD 调用数；40 次 lstsq 的内部 LAPACK 分解和谱返回另包含在实测拟合成本，"
        "不能误称所有底层 SVD 只有 40 次。上述标量乘仅命名核心类别，不是全硬件 FLOPs。"
        "没有新增标签查询仍有真实监督计算：所有拒绝拟合、目标相关 KKT、残差/目标缓存访问均付费。", "",
        table(["观测范围", "wall s", "CPU s"], [
            ["原 wrapper", wrapper["wrapper_seconds_before_receipt"], wrapper["wrapper_process_seconds_before_receipt"]],
            ["child user+system", "已在 wrapper wall 内", wrapper["child_user_seconds"] + wrapper["child_system_seconds"]],
            ["driver 含摘要", numerical["wall_seconds_including_summary_io"], numerical["CPU_seconds_including_summary_io"]],
            ["完整原位归档+核验+XZ", archive["wall_seconds_including_metadata_and_fsync"], archive["CPU_seconds_including_metadata_and_fsync"]],
            ["229 metadata 本地恢复", restored["wall_seconds_before_receipt"], restored["CPU_seconds_before_receipt"]],
            ["56检查点/40门标量审计", audit["wall_seconds_before_encoding"], audit["CPU_seconds_before_encoding"]]]), "",
        table(["backend", "点内 wall", "点内 CPU", "共享余量均分后的 wrapper wall", "共享余量均分后的 driver CPU", "旧命名条件累计+新wrapper wall"],
            [[backend, value["point_wall_seconds"], value["point_CPU_seconds"], value["allocated_current_wrapper_wall_seconds"],
              value["allocated_current_driver_CPU_seconds"], value["prior_named_plus_current_wrapper_wall_seconds"]] for backend, value in allocation.items()]), "",
        "均分只是一种明确的成本分配，不是独立运行或同 compute 的证明；最后一列未偷偷加入归档侧支，也不能冒充全项目总成本。"
        "checkpoint 编码、写入、回读与总 driver 相互嵌套，不能重复相加。进程 maxRSS 为 80,200 KiB。"
        "COMMON_STEP_COMPLETE_COST.json 保存原返回、全部准备/失败与前置成本账 SHA 引用。", "",
        "本地日志收集第一次因 wrapper 对已带换行的 child 输出又加一个空行而触发严格行数断言；"
        "在任何衍生写入前失败，原源码/错误/未测 CPU 已保存，随后只修复本地 framing 恢复。"
        "源码预算 preflight 的旧 ast.BinOp 解析失败也保留。它们没有触发科学任务重跑。"
        "未记录的 CPU 明确 MISSING/NOT_INSTRUMENTED，网络和人工总历时没有完整累计，因此不宣称全量成本已知。", "",
        "## 9. 完整原件与复核", "",
        "归档 job `1a256de2fe1-e37d-1d75b`，0 新数值核；远端根 "
        "`/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/functional_K20_common_joint_finite_steps_complete_v1`。", "",
        table(["工件", "bytes/成员", "SHA256"], [
            ["FULL_ARTIFACT.tar.gz", "29,048,571 / 284", "a06dbd9dc13484cfdcdcccf2e256d5640f7d4e17fb233567e45d675f4ef7f1d6"],
            ["METADATA.tar.xz", "545,816 / 229", "50736a28f98d4409fc834baffb9199d5dc7fed347de15db22b8d417442468dcd"],
            ["INDEX.json", "完整成员索引", "652372c3393f010bbd91301fbc2906cb343da58a3756d69631a415ca6d28ddd0"]]), "",
        "全部 3,592 个数组的 header/dtype/shape/字节数/raw SHA 已在 ROG 核验；"
        "本地完整恢复 229 metadata、7,288,950 B，并再审全部 40 门、原 FP64 slope、56 checkpoint 与最终选择。"
        "大 NPZ 未重复本地下载，不把描述符核验冒充本地重读数组。source/原请求/原状态/全部 stdout/stderr 均在 Git 证据中。", "",
        "## 10. 下一步约束", "",
        "下一机制应先区分小斜率下的有限步余项、近似导数误差与真实状态学习瓶颈。"
        "本轮封存后只做原件推导，不追加更小 α、更多方向或新 future。"
        "进入 C 的实际状态方案须明确 native state/kernel 中哪些参数真的改变、save→restore→advance→read 的完整前后状态、"
        "旧能力和未见事件的保持；B 还需 strong ordinary 的绝对收益与完整预算。"
        "任何独立新试验要先给可证伪假说、源代码/预算/新数据冻结，不能把本轮 TRAIN 可行性升级成这些尚缺的结论。", ""]
    report = "\n".join(lines).encode()
    with (HERE / "COMMON_STEP_RESULTS.zh-CN.md").open("xb") as stream:
        stream.write(report)
    receipt = {"schema": "hepta.common-step-results-report-render.v1", "report_bytes": len(report),
        "report_sha256": hashlib.sha256(report).hexdigest(), "cost_ledger": pin(HERE / "COMMON_STEP_COMPLETE_COST.json"),
        "new_fits_gradients_or_objectives": 0, "wall_seconds": time.perf_counter() - started, "CPU_seconds": time.process_time() - cpu}
    with (HERE / "COMMON_STEP_REPORT_RECEIPT.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
