# Gaussian HIA R2：实际原生与 VM 数值资格

## 结论

同一 R2 ELF 已实际执行。三组原始 n33 先验 × constant/alternating × 两种首符号，共 12 条原固定轨迹，全部完成 genesis 与 64 次更新。job `1a2d0c96e18-5600-335` 权威终态为 durable succeeded、exit 0；未超时、未取消、没有自动重试。

这是独立 HIA R2 kernel 资格。没有调用旧 qualify_gaussian_nodes.py，没有重投原 Gaussian projection 云任务或改写其 UNKNOWN 状态。新规则构造、新随机观察、训练、owner、adopt 均为 0。

## 输入与身份

编译器固定 Hepta `4959d90065628ef211531e7272e74d4f980d11b3`。复用 compiler-only 的 67,816B ELF，SHA-256 `ae8bb3b9e9fb3597aeb64a5063799e50e4d8ca1f030a19a0b942422d9d81d7c1`；本门禁没有重新编译或修改它。Core SHA 为 `d71b8c398542838e644249282be1e51c214ea1b2d39def5912d8b59351458e44`。

六份完整规则取自 hepta-private-ci `3f0a37f05ceb6ed5f5e95aae0551450eb965054c`；新交付 ZIP 为 1,911,413B、SHA-256 `fd7cb86d15c26c88ca71bd8b8f5ec3bc21207cf6aba0be264dab29b6fdad87a2`。每个成员完整大小/SHA/Git blob 与 CRC 均核验。此容器不是原 2,074,673B 云执行归档。[输入清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f0a37f05ceb6ed5f5e95aae0551450eb965054c/research/cell_system_review_20261231/pred_continuous_prior/gaussian_node_r2_inputs/RULE_INPUT_MANIFEST.json)

旧 packer 将 R1 profile/source 纳入 model-id。新版本仅更新二者；三对相同规则的实际新旧 packing 比较证明 Model [0,32) 与 [64,1712) 字节不变，仅 [32,64) 身份改变。准备阶段旧/新 packer 各 3 次，filter/VM/native 为 0；具体模型身份见 INPUT_PREPARATION.json。

原 host 源保持 SHA `ee08c2a7604660a0cb55d7a1e54ef82661ecb57fc611ca877fd41670384adc94`。精确参考保持 SHA `9d68781969a58884231144b39c67c9086c728283ba02c16c0a8c4c89e0366e3e`，含 84 个 checkpoint 与 12 个 T64 下一预测。这是原固定面板，不是新 holdout。[原参考](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f0a37f05ceb6ed5f5e95aae0551450eb965054c/tools/hcsn/gaussian_node_filter_20270101/REFERENCE_WITH_NEXT_R0.json)

## 实际计数

| 项目 | 结果 |
| --- | ---: |
| native 正向 | 780：seed 12、step 768 |
| Core 普通拒绝 | 11，状态 10，完整 Output 不变 |
| ABI 拒绝 | 2：extent=1、overlap=4，未进 Core，完整 buffers 不变 |
| native 总调用 | 793：gp_seed 18、gp_step 775 |
| 官方 VM | 23：正向 12、拒绝 11 |
| VM 总 ticks | 52,579,805 |
| native/host 完整质量数组比较 | 780 组，每组 2,178 项 |
| 精确 scalar 比较 | 756 |
| host 派生 T64 下一预测比较 | 12 |

VM 面板在执行前固定：每组先验的 constant、首符号 0 取 genesis/T1/T2；alternating、首符号 1 取 T64。VM 独立计算同一完整快照，没有将全部 768 步都跑到 VM。

使用未修改的官方 reference_observation，返回每个完整 buffer 的实际 SHA-256；本次所有根的长度和摘要与 native 一致。此 API 不返回 raw VM buffer，因此不声称保存了 VM 全帧或直接逐字节比较两份 raw bytes。native 全帧和 VM ledger 均保留。[官方 adapter](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_buffers.py)

native 使用固定 pointer/u64-length ABI，返回高 32 位 ABI 状态、低 32 位 Core 状态。正向分配活着且互不重叠，只读输入逐字不变，前后 32B red zone 不变；重叠负例使用真实同一 backing allocation。[固定 ABI](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_native_byte_abi.py)

## 数值与资源

host 用 math.fsum，HIA 用固定相邻树，按执行前冻结的门比较。

| 比较 | 最大实际误差 | 冻结门 |
| --- | ---: | ---: |
| native/host 单质量 | 5.551115123125783e-17 | 2e-12 绝对 |
| native/host evidence/forecast | 3.3306690738754696e-16 | 2e-12 绝对 |
| 精确参考非累计 scalar，含派生 next | 4.4015603954825556e-16 | 2e-12 绝对 |
| 累计 evidence | 1.2601311932733196e-15 | 2e-11 相对 |

精确门用 Fraction.from_float 与原 rational reference 检验。均值、协方差和 T64 下一预测由 host 算子读取 native 质量计算，不能称为 native 导出；native 提供质量全帧、单步 evidence 和观察前 forecast。

VM 最大 seed/step ticks 为 2,069,231 / 5,481,899，低于原静态界 2,606,801 / 7,328,998。正向 scratch 峰值 43,560B，一次分配并释放；所有普通返回为零 live owners/bytes/local loans。该 ledger 是 VM 证据，不伪装 native allocator 动态跟踪。

状态同时核对真实输入 State 摘要、Model identity、history、cursor/horizon、generation/sequence、marker、保留字、S0、正常数域与归一化。generation 为 0x8000000000000013，没有经 JSON 浮点往返。T63→64 实际通过，T64 再更新实际拒绝。

## 原件与复核

完整 NATIVE_VM_R2_RAW.zip 为 **29,269,170B**，SHA-256 **b3390f57c3a75e2c1377e45704b62b9476ae5dc332bbf5c4830ac58fd2979fc2**。2,395 个唯一成员包含 2,370 个原输出、23 个冻结输入、两份 manifest；其中保存 780 native 全帧、780 host 质量数组、780 Control、23 VM report。

主门禁全量回读；独立只读 job `1a2d0cd934b-5600-36c` 再核对所有成员完整大小/SHA、manifest 原字节及无 FAILURE，exit 0，没有再运行 kernel。32,201B 小收据包已按 immutable version 读取落地，SHA 为 `6ce90da147c76c86cce2270ba66c8af83436606fccc40bd007f440a1cdf97719`。大归档原件保留在 ROG，准确路径与当时传输状态见 RAW_CUSTODY_R2.json；后续实际传输由独立收据更新，不重跑实验。

完整 compiler base/candidate、23 输入、解释器与 ELF 的前后守卫通过。主进程 -I -S -B、禁止优化模式、拒绝外部 HEPTA 实现选择器；限额为 wall 540s、CPU 软限 480s、地址空间 2GiB、原输出 64MiB、归档 32MiB。最后轨迹约 53.381s 完成，检查阶段约 54.309s，不作速度优越性推断。

## 未覆盖边界

支持固定三组规则和 12 条原轨迹上的 R2 native forward 与选定 VM 对照；未授予所有参数/全部 binary64 输入、普遍 Core→machine refinement、分配失败/中断/部分提交、外部 owner journal、并发接纳撤回回滚、daemon/service 安装、真实观察接线或自主 RSI 资格。原 UNKNOWN 云实验最终科学结果仍未解决。
