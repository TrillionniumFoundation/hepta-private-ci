# 固定 C 的 305 世界 Q64 保存输出审计

## 主要结果与范围

本次将原固定 C 终点保留策略中的精确有理概率转换为预先固定的 Q64 向下网格概率，完成全部 305 个已曝光世界的保存输出审计。107 个世界存在一个分数终点控制，107 个概率均发生向下量化。own-law 的固定 η 风险上界在全部 305 个根保持合格；own 均值对 E6/R3 同时非回归仍为 239 根；两 law 的全部逐根门同时可证明为 232 根。原有 73 个联合失败根没有因量化变成通过，也没有原通过根变成失败。

本次没有新增 Actor、隐藏层重建、LP、DP、完整 PMF、世界、随机抽样、原生执行或价格注册。实际均匀 64 位随机源尚未验证，Q64 表仍是部署所需条件的一部分，production_NDU=false。

原固定 C 研究已发布于 commit `f4fb16611de99990cf888a1923732bbe90df6a39` 的 `research/wsp_fixed_c_terminal_305_controller_20261221_0b80/rog_audit_migration_v6`。本次保留 development177、previous_validation64、new_confirmation64 全部 177/64/64 世界；split 为 old 1、train 16、validation 16、IID 136、OOD 136。历史确认世界在本次研究中也已曝光。

## 冻结规则与信息边界

固定 `Q=2^64=18446744073709551616`。对精确保留率 `0<x<1`，保存整数 `k=floor(Q*x)`，未来仅在合格均匀整数 `U∈{0,…,Q−1}` 满足 `U<k` 时保留原提交，其余 STOP。`x=0` 保存 always_stop；`x=1` 保存 always_submit，不把 `k=2^64` 截断为 u64。冻结后没有选择其他位宽、方向、η 或候选。

907 个保存终点控制中，256 个始终 STOP，544 个始终提交，107 个为 `uniform_u64_less_than_k`。原提交方向、固定 C 的信息收集和停止路径不变；这是额外控制表容量，不等于原 196 个 head 权重。

候选和 own 检查仅读取原构造输出。305 候选、own 结果及 SEAL 全部写盘并 fsync 后，才读取原独立评价的保存 scalar。独立 law 没有用于选择网格、方向、η、阈值或候选。END 保存完整 open_log 与两阶段封存次序。

## own-law 的精确关系

每个实际分数 cell 均核对 `a>0`、`d>0`、`λ>0`、`a=λd` 及原风险约束绑定。`a=μ(2q−1)` 为均值系数，`d=μ[提交的 hinge 期望−STOP 的 hinge]` 为固定 η 的 hinge 系数，`τ=.05`。令 `ε=x−floor(Qx)/Q`，则：

\[
V_{64}=V-a\varepsilon,\qquad U_{\eta,64}=U_\eta-20d\varepsilon.
\]

第二项是固定 η 的 CVaR 上界，未重算量化后的实际 CVaR。实际分数 cell 的 `d>0` 使向下量化降低这个上界；`a>0` 同时使 own 均值只能下降。原固定 C 家族的 66 个 own 均值不可行根不能靠此量化挽救。

| 检查 | 根数 |
|---|---:|
| 原分数控制／发生量化 | 107／107 |
| own 固定 η 风险上界保持 | 305 |
| own 均值同时不低于 E6、R3 | 239 |
| 原 66 个 own 家族不可行根新增通过 | 0 |
| 两 law 全部逐根条件可证明通过 | 232 |
| 相对原联合逐根门的分类变化 | 0 |

最大 `ε≈5.392743847087994e−20`，最大 own 均值损失约 `2.1906239080899434e−20`，最大固定 η 风险上界降低约 `1.3730141482053549e−19`。显示小数不取代精确值；分数、case_id、index 均在 `SAVED_OUTPUT_SUMMARY.json` 与原全量输出中。

## 独立 law 的有保证区间

对同一终点决策作同币耦合，量化前后支付分布总变差至多 `ε`。提交与 STOP 支付差绝对值为 1，因此均值变化不超过 `ε`，CVaR95 变化不超过 `20ε`。本次将此界加到原保存的独立 scalar 上，没有新路径遍历、DP 或 PMF。

| 条件 | proved | disproved_by_bound | unresolved |
|---|---:|---:|---:|
| 独立均值不低于 E6 | 243 | 62 | 0 |
| 独立均值不低于 R3 | 251 | 54 | 0 |
| 独立 CVaR 不高于 E6 | 294 | 11 | 0 |
| 独立 CVaR 不高于 R3 | 294 | 11 | 0 |

`proved` 表示整个有保证区间均满足；`disproved_by_bound` 表示整个区间严格违背；`unresolved` 保留独立语义，本次恰好为零。四个独立条件同时可证明的根为 235，与 own 门相交后为 232。不同失败集合有重叠，不可直接相加。

IID/OOD 充分符号检查显示同时存在负根和正根，不表示平均增益失败。原 305 研究八个保存的 IID/OOD 平均增益均精确为正；本次没有重新累加可能产生巨大公共分母的跨世界均值。

## 唯一执行与完整失败保留

原 v1 job `1a29c542929-d253-81b6` 明确 durable failed、exit 1。首次 ZipFile 读取中央目录时，惰性导入 `encodings.cp437` 被固定 open hook 拒绝。完整 traceback、控制流、current_index=null 和 quantize 未调用共同说明尚未解码第一例、尚未进入独立阶段；没有仅凭文件缺席推断历史无执行。v1 key 不再回放。

父代理审阅后的 v2 唯一数值源码修订是在 hook 前显式 `import encodings.cp437`。输入 manifest、公式、305 轴、资源和读域不变。原源、协议、完整日志、最小 diff 和失败边界均保留。v2 协议 SHA256 `8f5997038d2e377efcacb7d39d32dce872f1465e86e744d5bc3d3e27fdb3763f`，entry SHA256 `2fdbb73d6897edddd7a4102f68d017635cf8159af8d3c579deb6e0d4f276ee3c`。

v2 job `1a29c5b7a53-d253-8294`，key `wsp0b80-fixedc-q64-saved-output-floor305-reviewed-once-v2`，request digest `56cb99684fdc06a27b5b763eac792efb989635a5b985e0f2d846250b91f150a9`。H 原始终态为 succeeded、exit 0、output_complete=true、output_durable=true，stdout 573 B、stderr 0 B，无超时、取消或自动重试。

admission 中 `SCIENCE_H_STATUS_RAW.json` / `SCIENCE_H_READ_RAW.json` 曾用于复制 v1 失败证据；create-only 拒绝覆盖后，实际 v2 成功收据另存 `V2_SCIENCE_H_STATUS_RAW.json` / `V2_SCIENCE_H_READ_RAW.json`。命名及运输问题不改变科学结果，不能将 v1 收据误称 v2 终态。

## 成本、原字和复核

冻结上限为单 CPU、nice≥15、CPU 30/31 秒、GNU timeout KILL 60 秒、H 90 秒、AS 512 MiB、整批输出 4 MiB（含 128 KiB 终末 reserve）；标量 16,384 bit、运算前中间量 32,770 bit。

实际 scalar 操作 28,890 次、最大运算前位数 1,361。END 前 CPU `.187084239 s`、wall `.18055717297829688 s`；输出 fsync 后 CPU `.18782803 s`、wall `.18173393583856523 s`。这是程序记录范围，完整终态由 H durable exit 0 绑定。输出共 246,474 B。元数据恢复、运输、保存输出汇总和归档另列为非科学 I/O。

| 输出 | 字节数 | SHA256 |
|---|---:|---|
| Q64_CANDIDATES.json.gz | 27034 | `9969b0d7efb7966cc3ea3924a53a7a014ec8c24ab3365856bb3b082b0e7da2a5` |
| OWN_CHECKS.json.gz | 110179 | `e87835ac9b3f9a311545a2b88f2bfa5676e5bb4a2c0704050ac4d6a577733269` |
| AUDIT.json.gz | 102856 | `379cf5bc639f5a9155c67d6bf3ec4fecf5374fd8af6b8eadcf3fb950147a3247` |
| START.json | 294 | `1eb9c121ccc5b62a10ce54c5004f01563d1243e794c07b883f916742d6e80ef4` |
| SEAL.json | 562 | `8a2163843ff4a71f9d5a79617a7a470ba613d8154204b3ecf9abd1c8718237e8` |
| END.json | 5549 | `931ce6afe053906b08825ae0d138921e1b07ca2f94ec4f05c5892354c36eb31a` |

所有 gzip 均按固定版本完整恢复，核存储 SHA、解压长度及解压 SHA。阅读保存输出无需重跑原事件。原输入由 manifest 的 20 个构造 ZIP、GLOBAL_SEAL 和原 scalar 结果绑定，原 305 包为 `Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip`，12,318,004 B，SHA256 `17aa64b3f81b454387a77355cd9d6771c4fa4557273d7f2cab074a062a4a241b`；本次没有重传此大包。

本次完整交付保留 v1/v2 源、协议、请求/终态、输出和运输失败。Library 配额已满，不重复尝试上传或删除既有文件；精确交付 manifest 如实区分本地/Git 和 Library pending。实际 Q64 部署还须合格随机字、整回合随机合同、原生指令行为、价格及生产目标注册。固定 C 族的 66 个 own 不可行根需要改变策略支持或路径，无法由此家族的进一步拟合、精细求解或向下量化消除。
