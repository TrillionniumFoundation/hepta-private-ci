"""Render the sealed scalar audit and actual cost returns; no model execution."""
import hashlib
import json
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
EXECUTION = HERE / "common_protection_execution_v1"


def read_json(path):
    return json.loads(path.read_bytes())


def fmt(value):
    return f"{value:.12g}" if isinstance(value, float) else str(value)


def table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
        + ["| " + " | ".join(map(fmt, row)) + " |" for row in rows])


def main():
    started, cpu = time.perf_counter(), time.process_time()
    audit = read_json(HERE / "COMMON_PROTECTION_METADATA_AUDIT.json")
    prior = read_json(HERE / "JOINT_STEP_COLLECTION.json")
    archive = read_json(EXECUTION / "ARCHIVE-STDOUT.bin")
    xz_read = read_json(EXECUTION / "COMMON_XZ_READ.json")
    xz = json.loads(xz_read["stdout"]["text"])
    source = (EXECUTION / "stdout.bin").read_text()
    decoder, returns = json.JSONDecoder(), []
    while source.strip():
        value, end = decoder.raw_decode(source.lstrip())
        returns.append(value)
        source = source.lstrip()[end:]
    wrapper, numerical = returns
    rows = audit["rows"]
    labels = {row["point"]: row["point"].replace("__", "/").replace("ordinary_linear", "O").replace("hcsn", "H") for row in rows}
    point_wall = sum(row["point_wall_seconds_including_POST"] for row in rows)
    point_cpu = sum(row["point_CPU_seconds_including_POST"] for row in rows)
    allocated = {}
    for backend, values in audit["backend_costs_exclude_shared_preparation_and_summary"].items():
        wall = values["point_wall_seconds_including_POST"] + (wrapper["wrapper_seconds_before_receipt"] - point_wall) / 2
        cpu_seconds = values["point_CPU_seconds_including_POST"] + (numerical["CPU_seconds_including_summary"] - point_cpu) / 2
        old = prior["backend_cost"][backend]["conditional_inclusive_all_listed_wall_seconds"]
        allocated[backend] = {**values, "allocated_current_wrapper_wall_seconds": wall,
            "allocated_current_driver_CPU_seconds": cpu_seconds,
            "prior_conditional_all_listed_wall_seconds": old,
            "conditional_prior_plus_current_wrapper_wall_seconds": old + wall}
    complete_cost = {"schema": "hepta.common-protection-observed-cost-ledger.v1",
        "original_wrapper": wrapper, "original_numerical_return": numerical, "original_archive_return": archive,
        "original_lossless_XZ_transport_return": xz, "backend_allocations": allocated,
        "original_local_restore": read_json(HERE / "common_protection_evidence_v1/LOCAL_RESTORE.json"),
        "original_recovery": [read_json(HERE / "common_protection_recovery_v1" / name) for name in ("WORKTREE-RESTORE.json", "SOURCE-PACKET-RESTORE.json")],
        "archive_request_preflight": read_json(HERE / "COMMON_PROTECTION_ARCHIVE_PREFLIGHT.json"),
        "metadata_audit_wall_seconds": audit["wall_seconds_before_output"],
        "metadata_audit_CPU_seconds": audit["CPU_seconds_before_output"],
        "prior_branch_ledger": {"path": "JOINT_STEP_COLLECTION.json", "sha256": hashlib.sha256((HERE / "JOINT_STEP_COLLECTION.json").read_bytes()).hexdigest()},
        "original_predictive_fits": 832, "new_predictive_fits": 0, "new_target_dependent_KKT_solves": 504,
        "new_direction_proposals": 8, "new_finite_trials": 0, "new_teacher_future_science_N": 0,
        "original_UNKNOWN_execution_effect_and_cost": "UNKNOWN", "old_K3_step_timings": "MISSING",
        "old_clock": "5 observed + 1 UNKNOWN", "whole_project_cost_claim": False,
        "network_round_trip_and_human_work_total_seconds": "NOT_AGGREGATED; raw tool observations retained; not model CPU",
        "partial_original_gzip_read_bytes": 65536, "complete_XZ_read_bytes": 1914552,
        "H_binary_read_calls": 31, "H_binary_read_max_decoded_bytes_per_call": 65536,
        "note": "Nested timers are not additive. Archive, transport, recovery and audit are separately reported; no scientific rerun."}
    with (HERE / "COMMON_PROTECTION_COMPLETE_COST.json").open("x") as stream:
        json.dump(complete_cost, stream, indent=2)
        stream.write("\n")
    lines = ["# 原 K20 八端点共同保护方向：完整实际结果", "",
        "**八点均得到通过冻结机器门的近似共同下降方向；本阶段没有执行任何有限步，没有更新可采用模型。** "
        "504 次目标相关小型 KKT 求解全部计费，832 次既有预测头拟合保持不变。"
        "结论仍为 TRAIN 机制诊断、UNANCHORED / HOLD、retention NOT_ASSESSED、科学 N=0；旧 future 阴性不被覆盖。", "",
        "## 1. 唯一执行与原件身份", "",
        "源码 bc019867839a0b7a8bba386a7160369a8f197312；source manifest "
        "0ada5fd836fbcebda4899eefc5f220db6b3cdd6f2e24f8261ee9ac2565a2ff4d。"
        "原请求由 955a303 冻结，环境清空后源码包逐字节恢复，同一 request 未改写。", "",
        "ROG job `1a256b42204-e37d-1d4f4`，key `ca1a-k20-common-protection-direction-v1-20261208`；"
        "request digest `937fd8534f018d05f5d8754124ac3bc6584c1060b3514a52817a1c62f5b673ca`。"
        "原 return 0，durable / complete，无截断、无自动重试。运行后及归档后原 UNKNOWN 输出目录均不存在；"
        "这不证明旧未知执行的成本为零。Python 3.14.4 / NumPy 2.3.5、单 BLAS、CPU 200%、2 GiB。", "",
        "Colab 原请求仍 allocation_unknown / submit 1 / kernel 0，Kaggle 原请求 kernels.get 403。"
        "本轮采用已授权 ROG CPU 回退，没有创建、重发或替换云请求。", "",
        "## 2. 固定定义与边界", "",
        "列顺序固定为 J、L(dt0)、N(dt0)、L(dt1)、N(dt1)、mesh。L/N 是原两任务族，两个 dt 是同一物理轨迹的视图，"
        "不能把它们算成独立样本。六梯度保留完整 reduced-Jacobian 残差校正，按原正 baseline 换成相对单位；"
        "只对方向几何换单位，未改 J、λ、mesh 或风险定义。", "",
        "使用原 L 所定义 P=L Lᵀ，穷举全部 63 个非空支持，固定最小范数/bitmask tie-break。"
        "最终半径 Δ=1 是原 75 维水平坐标的欧氏范数；不是按结果重选的 P 半径。"
        "每个支持的完整原生求解返回与失败门均先持久化、回读，完成 63 个后才选择。", "",
        "504 次机器秩全部等于系统维数。355 个支持仅因至少一个 λ<0 按零容差拒绝，"
        "没有负权重裁剪或失败重启；149 个支持可供选择。机器满秩/残差及全局 KKT 门是浮点诊断，"
        "没有区间误差证明；600 个旧曲率符号 UNRESOLVED 保持原样。", "",
        table(["端点", "可选/63", "所选 mask", "λ[J,L0,N0,L1,N1,mesh]", "所选秩/维", "欧氏半径"],
            [[labels[row["point"]], row["support_statuses"]["FEASIBLE_NUMERICAL_SUPPORT_RETURNED"], row["selected_mask"],
              ", ".join(fmt(value) for value in row["selected_lambda"]), f'{row["selected_machine_rank"]}/{row["selected_dimension"]}', row["actual_radius"]] for row in rows]), "",
        "完整 504 项状态、残差、rank/rcond 门及选取复核见 COMMON_PROTECTION_METADATA_AUDIT.json。"
        "求解器全部原返回谱存在远端完整 NPZ；本地只回收元数据与明确列举的小数组原值，不声称已下载全部谱数组。", "",
        "## 3. 全八点原绝对 baseline", "",
        table(["端点", "J", "L(dt0)", "N(dt0)", "L(dt1)", "N(dt1)", "mesh"],
            [[labels[row["point"]], *row["baseline"]] for row in rows]), "",
        "H/O 原绝对质量不同，保护可行性与系统优越性不能互换。此阶段无任何新 head 或新任务结果；"
        "上述 baseline 没有被方向提案改变。尤其既有 GN 联合步 H930823/860201 的 L 风险仍比 matched ordinary 高约 1.88146 倍；"
        "该旧结论仍有效，不能用 H 的方向斜率幅度宣称净收益。", "",
        "## 4. 全八点新方向的原单位斜率", "",
        table(["端点", "dJ", "dL(dt0)", "dN(dt0)", "dL(dt1)", "dN(dt1)", "dmesh"],
            [[labels[row["point"]], *row["raw_slopes"]] for row in rows]), "",
        "## 5. 同一方向的相对单位斜率", "",
        table(["端点", "dJ/J", "dL0/L0", "dN0/N0", "dL1/L1", "dN1/N1", "dmesh/mesh"],
            [[labels[row["point"]], *row["relative_slopes"]] for row in rows]), "",
        "全部 48 个原单位 dot 与 48 个相对单位 dot 通过固定负阈值门。"
        "raw/relative guards、全局 KKT margins、旧 GN slope 交叉核验误差均保留于 audit；"
        "它们未把缓存梯度或近似线性消元误差变成严格真实导数证书。", "",
        table(["端点", "所选 KKT backward", "rcond 绝对阈值", "全局 KKT 最小 margin", "全局机器容差", "方向三角解 backward"],
            [[labels[row["point"]], row["selected_KKT_backward"], row["selected_default_rcond_threshold"], min(row["global_KKT_margins"]),
              row["global_KKT_machine_bound"], row["direction_triangle_backward"]] for row in rows]), "",
        "## 6. 对机制的实际约束", "",
        "H930823/860203 的原 GN 在起点 mesh 正斜率；当前共同方向的六项相对斜率约为 "
        "[-0.799725,-0.799725,-0.800085,-0.805089,-0.799725,-0.799725]。"
        "这说明在已固定近似局部梯度下，原 GN 的 mesh 冲突并不等于所有方向都冲突。"
        "这不是 finite α 可行性的证明，也不是对模型泛化的证明。", "",
        "ordinary 四点的 J 相对下降斜率分别约 −3.99704e−6、−3.17083e−7、−4.43307e−8、−1.91902e−5。"
        "其中普通方向范数未触及 Δ=1，H 四点均触及半径上限；该既定规范造成的步长尺度差异必须保留。"
        "不能根据 tiny slope 另加更密网格、调容差或只报告 H；有限步仍可能因曲率、数值舍入或原全保护门而全部 HOLD。", "",
        "## 7. 实际计算与成本", "",
        "本次新增 504 次目标相关 KKT lstsq、56 个三角向量解、8 个方向提案；0 新预测头拟合、0 finite trial、"
        "0 teacher/future/encoder/kernel/科学 N。lstsq 的内部 LAPACK 分解/谱返回成本包含实际 solver 计时，"
        "不能把 0 新预测头拟合说成 0 监督计算或 0 矩阵分解。", "",
        table(["类别", "实际值"], [["KKT lstsq", 504], ["KKT 设计元素", 8952], ["三角解/行", "56 / 4200"],
            ["命名矩阵乘/标量乘", "749 / 20,498,538"], ["命名 dot/标量乘", "4357 / 166,623"],
            ["norm/位置", "2232 / 127,584"], ["原 NPZ 读/bytes", "32 / 48,806,968"],
            ["解码原数组/bytes", "88 / 22,764,992"], ["checkpoint", 528], ["原 checkpoint 数组/bytes", "13,761 / 25,572,808"]]), "",
        "这些乘法计数只是预定义操作类别，不是总硬件 FLOPs。原 32 个 NPZ/101 个 metadata、"
        "原标签残差和目标相关缓存、所有 355 个拒绝支持、全部编码/持久化/回读成本均计入实际 driver。", "",
        table(["观测范围", "wall 秒", "CPU 秒"], [
            ["原 wrapper（receipt 前）", wrapper["wrapper_seconds_before_receipt"], wrapper["wrapper_process_seconds_before_receipt"]],
            ["child user+system", "见 wrapper 包含范围", wrapper["child_user_seconds"] + wrapper["child_system_seconds"]],
            ["driver 含 summary", numerical["wall_seconds_including_summary"], numerical["CPU_seconds_including_summary"]],
            ["504 KKT 子计时", numerical["cost_including_summary"]["kkt_lstsq_wall_seconds"], numerical["cost_including_summary"]["kkt_lstsq_CPU_seconds"]],
            ["完整归档及核验", archive["wall_seconds_including_metadata_and_fsync"], archive["CPU_seconds_including_metadata_and_fsync"]],
            ["完整 tar 无损 XZ 运输编码", xz["wall_seconds_including_receipt_and_fsync"], xz["CPU_seconds_including_receipt_and_fsync"]],
            ["本地元数据审计", audit["wall_seconds_before_output"], audit["CPU_seconds_before_output"]]]), "",
        "wrapper CPU 是父进程，child CPU 单列；wall 与各内部子计时相互嵌套，不能相加。"
        "driver checkpoint 写入并全量回读 55,132,043 B，2650 文件；写入、编码和回读分别约 4.887827、0.850027、0.038164 秒。"
        "过程 max RSS 101,268 KiB。数据读取与证据开销远大于本轮小 KKT 求解本身。", "",
        table(["backend", "点内 wall", "点内 CPU", "共享余量均分后 wrapper wall", "旧条件累计 wall", "旧条件累计+本轮 wrapper wall"],
            [[backend, cost["point_wall_seconds_including_POST"], cost["point_CPU_seconds_including_POST"], cost["allocated_current_wrapper_wall_seconds"],
              cost["prior_conditional_all_listed_wall_seconds"], cost["conditional_prior_plus_current_wrapper_wall_seconds"]] for backend, cost in allocated.items()]), "",
        "两 backend 各 252 次小求解、各 4 点，同程序并不等于同实际 compute。共享 wrapper 剩余按八点等份；"
        "历史条件累计沿 JOINT_STEP_COLLECTION 原口径，包括旧曲率/GN/QR/方向侧支，保留旧 GN 含缓存后的成本反转。"
        "本轮 archive/XZ/recovery/local-audit 另列，未偷偷混进上述 solver 比较。"
        "COMMON_PROTECTION_COMPLETE_COST.json 保存完整原成本对象、恢复/本地回收及前置账引用。", "",
        "832 次旧预测拟合及其中 424 次 block fits 没有归零；旧未明 TRAIN 的执行/业务效果/成本仍 UNKNOWN，"
        "K3 缺失计时仍 MISSING，clock 仍 5 observed + 1 UNKNOWN。"
        "网络往返/人工推导没有完整累计计时，因此这里不是全项目总成本，不能宣称同预算支配。", "",
        "## 8. 完整原件和独立本地回读", "",
        "ROG 根目录 `/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/functional_K20_common_protection_complete_v1`。", "",
        table(["工件", "bytes", "SHA256"], [
            ["FULL_ARTIFACT.tar.gz / 2693 members", 28263573, "1f408a7061a68de281158b63088d4aade363c9643a5d3b4c42ada49eeb03b5f0"],
            ["METADATA.tar.gz / 2166 members", 4882621, "b8577e37dd93419dde747308bd02e948b1beb0b7ddc446a0e0bf50ca7dc3174b"],
            ["METADATA_TRANSPORT_v1.tar.xz", 1914552, "04fc5140e66bb50e6dcd3ab835da877e81ac2a6b4d768d27736ec879661cd3bd"],
            ["解压后的同一原 tar 字节流", 38338560, "9351b5595afbe9cc3eb433866612bf91a64bf7d44062e21258575e309a4cca10"]]), "",
        "归档作业 `1a256ba11b9-e37d-1d54b` 对所有 13,761 个数组逐 NPY header、dtype、shape、完整字节/SHA 核验，"
        "528 完整 manifest/POST 链逐一验证；没有导入 NumPy 或重算模型。"
        "无损运输作业 `1a256c109fc-e37d-1d5a3` 保留原 gzip，不假称新压缩字节是原 gzip 身份。", "",
        "本地 `common_protection_evidence_v1` 有全部 2166 原 metadata（34,224,205 B），逐成员 SHA 与原 INDEX 一致；"
        "112 个小数组的 552 个原 FP64 位置按原 bytes 逐 bit 回转。"
        "独立 audit 再读核 2114 metadata、30,211,408 B，验证所有支持选择、完整链与原 scalar 门。"
        "大 NPZ 完整保存在 ROG，不声称已本地下载。", "",
        "## 9. 下一阶段的范围", "",
        "先封这些原结果。下一窄有限步方案仍原八起点与这八已封方向，"
        "固定 α={0.5,0.25,0.125,0.0625,0.03125}，原 retraction/refit、同尺度 J strict+Armijo1e−4、"
        "四风险与 mesh 零正容差、旧/重建 baseline 取较严门；完成全 40 格后选最大合格 α，否则 HOLD。"
        "此处只记录后续已批准准备的协议范围，本报告未执行这些新 fits；实际执行须另冻结源码/request 并审查。", ""]
    report = "\n".join(lines).encode()
    with (HERE / "COMMON_PROTECTION_RESULTS.zh-CN.md").open("xb") as stream:
        stream.write(report)
    receipt = {"schema": "hepta.common-protection-report-render.v1", "report_bytes": len(report),
        "report_sha256": hashlib.sha256(report).hexdigest(), "new_numerical_execution": 0,
        "wall_seconds": time.perf_counter() - started, "CPU_seconds": time.process_time() - cpu}
    with (HERE / "COMMON_PROTECTION_REPORT_RECEIPT.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
