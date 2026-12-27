# 2026-12-27 有界最新来源复核附录

## 范围、时间与身份

本附录依据本轮 AUDIT_SCOPE、SOURCE_INDEX 及 owner/Chain/HCSN 来源索引，复核指定的 **6 个仓库分支**。HEAD 观察时间为 **2026-12-27 13:42:17–13:42:28 America/New_York**（18:42:17–18:42:28 UTC）；正文复核完成于 2026-12-27 18:49:33 UTC。跨仓读取不是原子快照，之后的变化不在本次结论内。完整 commit/tree/blob、比较入口及 17 份新读取材料的身份见 [MAIN_LATEST_REFRESH_20261227.json](MAIN_LATEST_REFRESH_20261227.json)。

这里只检查 HEAD、固定提交间的路径变化和直接相关的新材料。同一 commit/tree/blob 不重复全文。它不是 37 个发现仓库的全量逐行审计，也不是已部署服务现场检查。本节没有重跑科学实验，没有下载或重新哈希远端多 GB 权重和原始输出数组；这些字节核验属于原执行报告，本次核对其来源及范围。

| 仓库 / 分支 | 原审计 SHA | 本次 HEAD | 状态 |
|---|---|---|---|
| hepta-private-ci / main | `52232ed6968dfb1ab94af122ea11f635ae7b2725` | `0ee2e903989acacb471fdb183b163f6d6208fd88` | 变化 |
| hepta-papers / journal/jmlr | `da4625531ec6f317aaf05e4e8b8f50040b47a3b4` | `da4625531ec6f317aaf05e4e8b8f50040b47a3b4` | 相同 |
| Hepta / main | `e8e4620c38ddad64a57a8fc54aed027fb85b82b7` | `e8e4620c38ddad64a57a8fc54aed027fb85b82b7` | 相同 |
| hepta-runtime / main | `ba4ff924efcf02d166394bf6da010631de2f4eac` | `ba4ff924efcf02d166394bf6da010631de2f4eac` | 相同 |
| HeptaTorch / main | `5475867f9ca08c4a7a192796fdee896b0e489c32` | `c5bfac80356b7307869aa8d2f92d890f2f1298a2` | 变化 |
| Trillionnium-Chain / main | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 相同 |

private-ci 从原 52232ed 到本次 HEAD 为 39 次提交、246 个变更路径；从上一附录 c0f2ddb 起为 20 次提交、99 个变更路径，集中在 HCSN 研究与工具目录。HeptaTorch 为 12 次提交、265 个变更路径。比较接口未报告过大，根树结果未截断。没有把只看过变更元数据的路径称为已深入审阅代码。

## 1. 三个稠密 direct-stem 规模已实际完成数值功能核验

此前 c0f2ddb 的“新 direct-stem 只有 smoke 实跑”描述，应限定在那个旧快照。新材料提供 0.1B、0.5B、1B 实际稠密 F32 参数的 CPU 构造收据、完整 GPU 功能核验 JSON 及外层进程收据。各有 18 项检查通过，独立列出的 CPU/GPU 诊断也通过。它们属于新的两状态、32 维事件输入 dense direct-stem，不是旧四维规则网格的三种计数，也不是语言模型训练结果。来源：[架构](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/ARCHITECTURE.md)、[CPU 构造收据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/direct_stem/construction_receipt.json)、[0.1B 原始报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/0.1B_cuda.json)、[0.5B 原始报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/0.5B_cuda.json)、[1B 原始报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/1B_cuda.json)、[外层进程收据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/full_scale_execution.json)。

| 规模 | 实际参数标量 | NPY 工件字节（含容器） | CPU 构造窗口 / s | 资格完整子进程 wall / CPU s | 原门 |
|---|---:|---:|---:|---:|---:|
| 0.1B | 100,824,092 | 403,322,992 | 8.817628 | 10.672394 / 75.295048 | 18 / 18 |
| 0.5B | 503,687,196 | 2,014,812,272 | 28.136025 | 26.106991 / 166.489143 | 18 / 18 |
| 1B | 996,692,508 | 3,986,869,360 | 57.142583 | 52.576657 / 282.314434 | 18 / 18 |

子进程时间覆盖其启动至退出；构造时间只按原构造收据自己的窗口报告。这些执行未与匹配的紧凑解析或已训练基线形成随机重复比较，不能据此宣称学习效率优势。旧四维展开模型相对 1,438 标量紧凑基线的负结果仍属于旧模型族，既未被这里的新构造消除，也不能直接移植为新模型的成本比较。

**执行版本不能换成发布版本。** 三规模 GPU 运行来自 frozen v1 提交 `9f30703313a5e8f9f50860792524c18e8f3fc642`，协议 SHA-256 为 `7fe72bc06b9a2582d48b0311d9234d19ed323cf1147abdb664836e9d56003834`。当前 0ee2e903 承载后续归档和说明。[FINAL_DELIVERY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/FINAL_DELIVERY.json) 明示 `reporting_v2.full_scale_gpu_v1_rerun=false`；reporting v2 的 smoke、失败注入及留证改进不是又一次三规模 GPU 执行。

[v1 ERRATA](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/DIRECT_STEM_QUALIFICATION_V1_ERRATA.md) 保留了重要限制：CPU/GPU 诊断不属于 v1 顶层 18 门；v1 只在成功路径保存完整 raw arrays，后来新增的失败留证控制不能追溯覆盖旧版本。三份成功报告均记录 raw outputs，本次未重新取回数组核算。小型参考测试临时创建后清零的 CPU 随机 Linear，与全规模解析构造及 loader 的 RNG 不变记录须分开表述。

## 2. 有限编辑与本地 continuation 是新进展，生产 owner 仍未接通

三规模资格输入为固定 `[4,6,32]` F32 数值事件，实际设备是 AMD Radeon 890M（使用 ROCm 的 `cuda` 接口）。七个 head 各输出四个数值坐标；PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 的名字不是七类真实任务已经完成的证据。权重由紧凑解析规则展开，参数标量很多不等于获得了同样多独立知识，更不证明已从 prompt/solution 唯一反推未知权重。

三规模 ACT-head 的 CPU 有限锚点编辑随后进入完整 GPU consumer。新 key 请求位移 0.03125，实际分别 **0.03125125169754028、0.031249165534973145、0.03125041723251343**；两个保护锚点的最大偏移分别 **1.4551915228366852e-11、2.9103830456733704e-11、1.1920928955078125e-7**。同配置冷重载、rollback 逐字节一致。这证明指定有限锚点上的功能，不证明未知任务保留、语义编辑或跨数值配置逐位一致。来源为上节三份原始报告。

[另一个 0.1B local-session v1.2 执行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/direct_stem/local_session_v1/v1_2/execution.json) 使用三个不同进程完成同 CPU 配置的 baseline/prefix/resume，十类输出逐字节相同、十种身份变化被拒绝。snapshot 为 198,326 B；编排 wall 11.948370514997805 s，子进程 CPU 总量 36.665761 s。执行栈提交 `20be00585afe3f97c1dcabce32d63e714f314b15`，范围明确是研究本地 continuation、没有 owner/fencing authority。没有 head edit，也不是两宿主 owner 接入；不得与 default-state 冷重载合并成一个更强结论。

最新 FINAL_DELIVERY 保持 `general_foundation_quality_qualified`、`production_cell_adoption_qualified`、`full_hia_forward`、`all_original_blockers_closed` 为 false。三份报告的 `semantic_quality_claim`、`NDU_quality_claim`、`calibration_claim`、`production_admission` 也均为 false。0.5B/1B 全模型的 canonical PFT owner/chunk admission、生产 fencing/路由切换和 accepted next-use 仍是开放要求；research chunked V2 不等于生产准入。

## 3. HIA 新增有界两状态原生核，完整模型仍在核外

[hia_renewal/README.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/hia_renewal/README.md) 与 [QUALIFICATION.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ee2e903989acacb471fdb183b163f6d6208fd88/research/hcsn_foundation_20261227/hia_renewal/QUALIFICATION.json) 记录两状态仿射更新：

\[
b'=d_b b+g a+r_b,\qquad a'=d_a a+r_a.
\]

Q24 native 核完成 12 条、各 512 步轨迹，共 6,144 个状态步、12,852 次 native 调用，与整数参考的最大 word 差为 0。相对 F64 状态最大误差为 1.3383468335792514e-6、1.274517831273414e-6；固定实系数的统一量化界为 8.692344029744458e-6，不自动覆盖上游系数制备误差。独立 RK4/仿射参考最大差为 2.6225910332300373e-11。原生工件 SHA-256 是 `2f2ee4cbc8bb4f4cd9b1c4589057ca07f61b5c16e79a02ab7efc84ddd642e028`。

这只覆盖两状态递推。矩阵、通道、指数系数准备、RMS、gate、head 仍在核外；`runtime_slot_changed=false`，`independent_native_refinement_proved=false`。早期 Float32 admission 超界失败及后续显式量化边界调整仍被保留。结果支持 HIA 可执行这个有界小核，不支持完整 HIA 基础模型或全成本 NDU 收益。

## 4. HeptaTorch 新增实际冷构建失败，不能按源级门宣布完成

[current-audit.md 最新记录](https://github.com/TrillionniumFoundation/HeptaTorch/blob/c5bfac80356b7307869aa8d2f92d890f2f1298a2/docs/current-audit.md) 列出六阶段源级门通过；[原 64 模块累积构建说明](https://github.com/TrillionniumFoundation/HeptaTorch/blob/c5bfac80356b7307869aa8d2f92d890f2f1298a2/tools/current_runtime/cumulative_original64_cold_r47_v1/README.md) 保持原 14 个限制。另直接读取 [FAILED_BUILD.json](https://github.com/TrillionniumFoundation/HeptaTorch/blob/c5bfac80356b7307869aa8d2f92d890f2f1298a2/validation/r47-c192-original16MiB-link-diagnosis-v1/FAILED_BUILD.json) 与 [DIAGNOSIS.json](https://github.com/TrillionniumFoundation/HeptaTorch/blob/c5bfac80356b7307869aa8d2f92d890f2f1298a2/validation/r47-c192-original16MiB-link-diagnosis-v1/DIAGNOSIS.json)：

64 个实际 compiler 子进程均 exit 0；linker exit 2、stdout/stderr 为空，没有产生新 native image。原 linker 布局需要 **16,834,560 B**，固定上限 **16,777,216 B**，超出 **57,344 B**；duplicate/unresolved globals 均为空，原限制没有提高。报告保持 `runtime_qualified=false`、`full_pytorch_rewrite_complete=false`。两个 318 用例 workload 没有由这次失败构建启动。应记为“64 模块编译完成，原容量冷链接门失败”，不能把源级 coverage 当作完整执行或生产部署。

## 5. 未变化来源与总目标

hepta-papers journal/jmlr、Hepta main、hepta-runtime main、Trillionnium-Chain main 与原固定 SHA 相同，未重复读全文；没有新稿件改变本轮已有 PFT 训练状态/损失场语义和可辨识性限制。

private-ci 的 `codex-rs`、`docs`、`evidence` 根子树与原 52232ed 相同，因此此前九个 Agentd/Neuron/NDU/CLAIMS 文件 blob 均未变化；精确身份见 JSON。HeptaTorch 的 `runtime`、`hia`、`bindings`、`compatibility`、`tests`、`.github` 子树也未变化，新内容在 docs/tools/validation。树身份只支持相应源码没有变化，不能确定另行部署的服务状态。

本次把 HCSN 结论推进到：**三个直接构造的稠密事件骨干已有实际数值功能、有限编辑及局部生命周期证据**。语义任务、独立未来质量/保留、全成本 NDU、生产 owner 和完整 HIA 执行仍开放。“只凭初始 input 与最终 solution 直接唯一求权重”及“真实 owner 接通后的高效去中心化训练”总目标没有因此闭合。

