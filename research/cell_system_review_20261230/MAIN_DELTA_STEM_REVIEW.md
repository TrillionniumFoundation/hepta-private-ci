# 推送前 main 增量：Direct Stem V2 来源兼容与实际资格

原审计基线：`adb081b28a1daa46552f022510e37db7a520270b`。
本次只读增量终点：`2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b`。
本记录只读取固定 Git 对象、JSON 与源码差异；没有执行历史模型、资格脚本、Torch、native 工件或训练，
没有切换工作树或修改 sparse 配置。唯一新写入为本审阅报告。

## 1. 对总审计的修正

**最新 main 新增了可复核的 Direct Stem V2 来源兼容修复，并保留了一次真实的加载、前向、参数导出与跨进程状态延续资格运行。**
这项进展应纳入“已有可用的干细胞研究基础”，不能称为仅有计划、接口或未执行的来源修复。

该资格限于冻结 CPU F32 smoke 模型及其具体来源／加载／状态／导出合同。
它没有训练更新、旧 checkpoint payload 资格、自然任务质量收益或新的 HIA 数值执行。
“生产 HCSN `CellKernelV1`、typed journal、普通请求及采用链仍未接通”的判断不变。

两个固定提交共有 147 个路径差异，其中 Direct Stem 工具 13 个、对应研究包 120 个。
`codex-rs/`、`docs/`、`scripts/`、`tools/hcsn/cell_graph_20261229/` 均为零差异。
因此本增量没有改变已审阅的生产 kernel、默认 provider、普通任务学习链、文档 verifier 或本轮有限图回放器。
其余 14 个路径属于另行审阅的增量，不由本报告推导结论。

## 2. 核心源码实际改变了什么

| 文件 | 新行为 | 保留的边界 |
|---|---|---|
| `source_profiles.py` | 明确区分已知历史 V1 与当前 stable-gap V2；绑定 schema、compiler、profile 定义和 upstream 文件身份 | caller 不能用任意摘要或相同形状声明一个新 profile；归档识别不等于执行资格 |
| `program.py` | 构造当前 V2 schema，写入精确 profile 与来源声明 | 仍为解析式参数构造；不将参数数量解释为知识或语义能力 |
| `consumer.py` | 分离 manifest 检查、完整归档检查与模型加载三个 API；当前 loader 在 Torch 模型加载前拒绝历史 profile | manifest-only 不声称读完 payload；完整归档通过不授予执行；不重解释历史 checkpoint |
| `hia_renewal/native_renewal.py` | upstream comparison 检查源码文件、已缓存父包、模块 origin 和两个入口函数的 code object；采用明确当前 profile | 不清除或重标缓存以强行通过；不能认证任意动态 globals 或被篡改解释器；本次没有新增 native 数值运行 |
| `compatibility_qualification_v1/` | 8 个 Python 源文件组成的显式资格包（含 `__init__.py`），覆盖当前加载、有限前向、导出、fresh-child 续算及拒绝行为 | 不是普通请求的自动路径，也没有加入自动测试发现 |

新的两个 profile 为：

- `direct-renewal-normalized-143a05e-v1`：已知历史声明及归档核验。
- `direct-renewal-stable-gap-3e9df1af-v2`：当前冻结 upstream 的执行 profile。

原基线中的 upstream `model.py` 已经是 stable-gap 文件；旧 program／consumer 的来源声明尚未与它一致。
本增量修复这项不一致，**没有再次改写状态方程或 upstream 模型数值代码**。
`upstream/model.py`、`upstream/config.py` 和 `hia_renewal/renewal.so.base64` 在两个提交中的 Git blob 均相同。
当前 model SHA-256 为 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`，
config 为 `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`。

## 3. 已保存的真实执行

研究包路径为
`research/ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1/`。
本节数字核对了完整 `actual/results/QUALIFICATION.json`、`actual/RUN_RECEIPT.json`、
`observations/ROG_RUN_RECEIPT_V1.json`、有限 overview 与资格源码，不只读取 README 的总通过字段。

唯一实际 job 为 `1a2c64a072f-49c7-200a0`，保存的权威回执为 succeeded、exit 0、scientific_passed true。
`full.py` 实际流程包含构造、当前加载、顺序／并行前向、前缀状态导出、fresh child 后缀续算、
冷重载原参数，以及从已加载参数导出后再重载。并非六次不同自然任务或六轮学习。

| 观测 | 实际值 |
|---|---:|
| 顶层模型 forward 进入／完成 | 6／6 |
| Linear 进入 | 96 |
| Dense linear MAC | 1,830,400 |
| Cell-coordinate updates | 6,400 |
| 返回 Tensor 逻辑字节 | 30,688 |
| 模型参数 | 37,212 个标量，32 个 Tensor |
| loader 调用／累计参数赋值 | 4／148,848 个标量 |
| 解析构造／从实际参数导出 | 1／1 |
| 拒绝案例 | 25（24 个固定拒绝记录，加 1 个跨根导入拒绝） |
| backward／optimizer update／native 数值调用 | 0／0／0 |

原 `combined_meter.root_entries` 是顶层 forward 计数，不能读作 NDU 标量求根。
MAC 与 cell-coordinate 计量排除了非线性、导入、I/O、哈希等，不是完整端到端 CPU 成本。

四组比较的逐项门均通过：

| 比较 | 资格语义 | 实际最大绝对差 | 门 |
|---|---|---:|---|
| cold_original | 原工件冷重载对照 | 0 | exact，atol=rtol=0 |
| cold_export | 从实际参数导出后重载 | 0 | exact，atol=rtol=0 |
| parallel | 并行与顺序扫描比较 | 1.7881393432617188e-7 | atol=2e-4，rtol=2e-5 |
| resumed | 原前缀与 fresh-child 后缀组合 | 0 | atol=2e-4，rtol=2e-5 |

父 PID 4170482、恢复子 PID 4170529；原始参数、输入、初始状态和 CPU RNG 保持检查通过。
恢复状态显式标记为 `research-local continuation; no owner authority`，
`session_id=direct-compat-smoke-v1` 是研究标签，不是生产会话或授权。
这构成有限研究状态的真实跨进程延续证据，不能替代 durable owner、跨账户或外部服务事务。

运行环境为 Python 3.12.3、Torch 2.9.1+cpu、CPU float32，Torch／interop 各一线程。
ROG 路线说明记录：当时可见的正常 Colab 是 Python 3.13.18／Torch 2.14.1，
因此这一冻结 F32 consumer 资格选择匹配版本的 ROG 环境。
不能从本轮审计会话缺少可调用云连接，推导整个项目的所有 Colab／Kaggle 账户均不可用。

监督器科学阶段记录 3.3648464160069125 秒；完整 H 墙钟保持未知。
资源记录仍明确 `aggregate_enforcement_established=false`，不能从单 PID cgroup 观察推导完整进程树的 2 GiB 约束已证明。

## 4. 本次只读身份复核

为区分“保存回执”与“已应用的正式源码”，本次对固定新提交做了字节核对：

- `PUBLIC_MEMBER_MAP_V1.json` 的 64 个公开成员全部核对 Git blob、字节数和 SHA-256，零不一致。
- 其中 44 个为原始公开文件、8 个为未改依赖、12 个为正式资格源码；没有反序列化私有模型或状态。
- `transport/SCIENTIFIC_SOURCE_FREEZE_V2.json` 的 20 个 scientific source 均与新提交对应 canonical 文件的字节数及 SHA-256 一致。
- 本次没有执行上述来源中的 Python 函数，也没有复现模型或 native workload。身份匹配不能升级为本次新运行。

`CANONICAL_APPLICATION_MAP_V1.json` 中 `production_application_done=false` 属于发布前的只读比较记录；
`SCIENTIFIC_SOURCE_FREEZE_V2.json` 的 `SOURCE_ONLY` 同样是其当时来源冻结状态。
不能用这些保留的历史字段否认后续实际作业或新提交中已经存在的工具修改；
也不能把“正式 tools 入口已应用”扩张为生产 `CellKernelV1` 已整合。

公开包保存 64 个成员及映射，142 个私有 checkpoint／Tensor／输入／状态成员只公开身份，原字节留在 ROG。
本报告没有独立读取那些私有原件，不能声称重新完成其数值验证。
旧 checker 的失败与后续修订仍保留；本次只读审阅没有用新的模型运行覆盖它们。

## 5. 尚未改变的结论与建议写入总报告的增量

1. **补充一项已完成的研究工程进展**：当前 V2 来源兼容、四次真实加载、六次前向、实际参数导出与 fresh-process 续算已有一次有限资格，并已落入正式 tools 源码。
2. **保持历史覆盖限制**：`historical_manifest.available=false`、`historical_payload_qualified=false`；没有旧 checkpoint payload 的真实加载／续算资格，也没有跨 profile 逐位等价结论。
3. **保持任务质量和学习限制**：`quality_claim=false`，backward 与 optimizer update 均为零；自然视频等此前负结果不因这次兼容修复而改善。37,212 参数 smoke 资格不能覆盖 0.1B／0.5B／1B 模型或七族自然语义能力。
4. **保持 HIA 范围**：本新增作业 native 数值调用为零；不能加到本轮 53,760 次有限图 native 调用，也不能升级完整 tensor／循环／学习路径的资格。
5. **保持生产与普通任务缺口**：生产目录没有变化，因此既有 HCSN 研究 session 与真实 provider／typed journal／learner／独立评价／采用链之间的整合仍须完成。
6. **保留固定证据基线**：本轮 395 项限定 Rust、53,760 次图回放和 development gate 记录不改写成对新 main 的重新执行；相关源码无差异是身份结论，不是全 workspace 或新提交 CI 已运行的证明。

可直接加入总 README 的简短表述：

> 推送前 main 增量 `2d7c12b2` 已落地 Direct Stem V2 来源兼容修复，保留一次 ROG CPU F32 smoke 资格：
> 4 次实际加载、6 次 forward、参数导出再加载与 fresh-process 状态续算通过，25 个拒绝门通过。
> 该作业没有训练更新或 native 数值调用，未提供旧 checkpoint；生产 kernel 和普通任务接入目录未变。

## 6. 固定来源

以下均按 `2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b` 读取：

- [研究发布说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/research/ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1/README_ZH.md)。
- [完整实际资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/research/ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1/actual/results/QUALIFICATION.json)。
- [实际 job 回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/research/ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1/observations/ROG_RUN_RECEIPT_V1.json)。
- [公开成员与正式源码映射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/research/ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1/PUBLIC_MEMBER_MAP_V1.json)。
- [来源 profiles](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/tools/hcsn/direct_stem_20261227/source_profiles.py)、[consumer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/tools/hcsn/direct_stem_20261227/consumer.py)、[有限资格流程](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/tools/hcsn/direct_stem_20261227/compatibility_qualification_v1/full.py)。
