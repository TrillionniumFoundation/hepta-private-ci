# Hepta 多模态输出组合：L2 恢复结果、原约束修正与运行时推进

本次已把实际 L2 恢复的完整端点数据接收并推到研究分支，继续推进带符号 κ 恢复方法及下一轮实验。当前还没有获得通过全部原质量约束的共同 θF。本文把已完成的运行、数学推导和待执行方法分别记录，供后续实验直接接续。

## 1. 已完成的真实科学结果

L2 producer 正常结束，输出 57 个原文件共 49,620,458 B。它复用原 θ0 的 48 个 native VJP，重算 2,304 个收缩，在固定菜单内产生 λ=1、1/2、1/4 三个实际 F32 端点。没有为这一运行增加新 VJP。

独立接收器原作业 `1a295cea58c-d253-1254` 正常 exit 0，完成 **25,774,308 项检查**，包括完整参数编辑、32 棵树、32 份目标及 2,432 份实际媒体。运行 CPU 28.492 秒、wall 37.319 秒，输入累计 180,493,988 B。这些数字是接收器自己的工作量，不是大模型训练耗时。

完整七份实际接收数据共 1,640,389 B，已经发布到提交 [4c1f9e2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4c1f9e2d961669ee1b3efb1cae09e969a0f7a152)。原 producer 压缩包及有限模型输出已在其父提交 [2cd2036](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2cd20368bbeb3f656d838a79f290dbac88a33add) 保存。

| 端点 | continuous 原 κ 通过 | fine64 原 κ 通过 | legacy 原 κ 通过 | 共同 θF |
|---|---:|---:|---:|---|
| 原 θ0 | 16/32 | 16/32 | 32/32 | 未获得 |
| λ=1 | 24/32 | 24/32 | 31/32 | 未获得 |
| λ=1/2 | 21/32 | 21/32 | 30/32 | 未获得 |
| λ=1/4 | 20/32 | 20/32 | 30/32 | 未获得 |

三个端点都通过原文本、域、动作与参数范数门，并保持全局公开信息分区。每个端点各有一处 Hamilton CELL_EXIT，作为诊断保留。λ=1 的最大质量缺口从约 1.032816e−6 减少到约 3.28187e−7；实际参数编辑范数约 2.9336e−4，明显小于原允许的 1/8。它改善了可行性，但还没有满足全部 96 个原 κ。

旧选择结果原样保留：`NO_ACCEPTED_RESTORATION_DIRECTION`、`selected=null`、`thetaF=null`。独立接收验证的是保存端点及其精确质量/结构，原 VJP 的正确性和原 Gram 的生成没有由这次接收器重新证明。

## 2. 原问题与恢复算法额外加上的限制

原目标要求每个原质量坐标满足 Q_i≥κ_i；旧 Phase I 又加了所有 Q_i≥Q_i(θ0)。后一条件会缩小原可行域，可能排除允许消耗既有质量余量的有效改进。

实际旧结果中，λ=1、1/2、1/4 分别有 7、7、11 个 Q−Q0 负坐标，其中分别有 2、1、3 个仍满足原 κ。其余位置仍包含真正 κ 失败，所以不能删除附加门后把旧端点宣布成功。

下一方法的关键改变为：

1. 局部 RHS 使用带符号的 κ−Q，不裁成正部。
2. 删除独立的全行 Ac≥0 硬条件。
3. 全 96 个原 κ、实际 F32/codec 质量、域、动作、范数和资源限制照原定义验收。
4. Q−Q0 继续逐坐标报告。
5. 恢复接受使用精确违反度 (V∞,V1)，候选选择与 NDU/mean 两臂目标分开。

已完成的独立证明在 [full_theta_original_kappa_filter_addendum_v1/THEORY_ZH.md](full_theta_original_kappa_filter_addendum_v1/THEORY_ZH.md)。该附录给出固定三个 λ 的有限筛选：通过则 exact (V∞,V1) 严格字典序下降；它不声称这个有限过程总能找到 θF 或全局 NDU 最优。

## 3. 文本保持与方向尺度

文本质量 κ=1，因此任意小的实数损失变化都不能代替真实文本验收。已经证明在当前固定输入和后端下，逐字冻结 adapter_w/b 与 head0_w/b 四块，可保持所有文本 emission 和叶文本质量。

这固定 291,920 个参数字，保留 535,203 个可变字。下一方向模型采用先投影再归一化：从投影后的 48 个梯度方向重算范数和逐坐标 headroom，再重算全部 2,304 个 GᵀB 收缩。不能求解后清零一部分坐标并沿用旧 Gram。

独立理论同时给出了 law 误差、固定媒体外松弛及模型证书范围，见 [full_theta_text_subspace_and_law_error_v1/THEORY_ZH.md](full_theta_text_subspace_and_law_error_v1/THEORY_ZH.md)。这些结构保证帮助构造候选；这个子空间里没找到解，不证明全参数问题不可行。

## 4. 质量变化归因：Colab 原请求

新的数据诊断精确分解：

ΔQ = Σ p1(q1−q0) + Σ(p1−p0)q0。

第一项记录在最终概率下的媒体质量变化，第二项记录原媒体质量下的概率分配变化。它对三个 λ、三种 law、八个 context、四种模态共 288 个坐标运行固定菜单，并验证恒等式和 TV 范围界。所有 unavailable 情形、原质量门和原选择记录都会保留。

7 份 private input 共 1,297,681 B，已经逐字核验。正常 HeptaRuntime Colab 计划选择 sunfo CPU，原 private-cpu-process-60-v1 资源合同保持。第一次 plan 因调用方重复列了系统保留的 attestation 名称而 exit 2，尚未启动科学程序；纠正命令后正常计划通过，系统自动加入两份必需证明文件。

唯一 execute 请求为 `ndu-l2-quality-colab-original-execute-v1`。H 调用正常 exit 0，但返回的云作业 `dece0ed2-4d02-4f9a-9f02-b9cbf56fac71` 为 `RECONCILIATION_REQUIRED`：runtime/kernel 已确认绑定，run 结果为 UNKNOWN，观察错误为 `FileNotFoundError`。随后原请求 inspect 仍为 UNKNOWN；collect 正常返回 `REMOTE_COMPLETION_UNCONFIRMED` 并拒绝把它记成科学完成。没有重提 run，没有更换帐号重跑，没有 ΔQ 数值结论。输入、源码、独立 peer 和原观察记录一并保存，运行接口继续排查。

## 5. 全仓审计与实际修复

固定审计基线 9b849 的完整逐文件覆盖已到 **1,543** 个路径；经过逐文件身份转移核验，当前 main `dd25ea1` 的覆盖为 **1,545** 个路径。固定仓库共有 12,636 个 blob，因此全仓审计仍在推进；vendor 范围另行列出，不能把路径清单当成全文审阅。

本次新增 B29/B30/B31 三批各 50 个原源路径。完整阅读账、被截断而零计入的阅读记录、替代完整阅读、源码针及 ROOT 接收记录都已收录。

正常功能修复及原测试结果：

| 修复 | 原测试结果 | GitHub |
|---|---|---|
| Automation 恢复与 taskflow 状态一致性 | default 142/142；feature 148/148，含一次原配置 flaky 重试 | [PR 8768](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8768) |
| Fleet lease ledger 容量事务原子性 | 53/53 | [PR 8769](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8769) |
| Matrix outbox 调度及 opaque cursor 原样保存 | store 62/62；SDK final-poll 11/11 | [PR 8771](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8771) |

上述原测试均正常 exit 0，完整 stdout/stderr 已回收；没有放宽原重试、deadline 或权限。原测试通过与 GitHub Actions 状态分别记录。F30 的失败诊断有界等待及 HMI writer 关闭错误传播已经完成独立静态 peer，实际当前 main 合并基线及编译门正在推进。

## 6. HIA 的现实接入状态

当前 HIA manifest 请求未能运行：沿其原作业观察，终态 exit 127，已配置 release 的 Python 路径不存在。原错误和空日志已保留，不能据此声称当前 HIA tensor/训练后端已经可用。

HIA 的直接作用仍是实现有界控制内核、可验证参数变更和高效执行。是否带来训练速度优势，需要同一算法、同一输入与实际后端的测量；语言本身不补足可行性证明、梯度正确性或全局最优证明。

## 7. 接下来需要得到的实质结果

- 完成原 Colab ΔQ 归因，明确实际媒体与概率分配的贡献。
- 执行带符号 κ、文本投影后重新归一化的恢复版本，严格验证小模型和真实端点。
- 找到全部原 κ 可行的共同 θF 后，才从完全相同字节开展 NDU 与 mean 的同预算比较。
- 扩展到原始四模态 encoder 的真实训练和 heldout 泛化。目前固定 embedding 与 827,123 参数研究模型的结果不能替代这一层。
- 将实际权重生成、验证、加载与运行时消费连成同一条产品路径，并继续审完剩余实现、测试及仓库范围。

本次新增推导、正常运行记录和未完成状态都绑定到源码及原作业。没有通过修改旧结论、扩大菜单或延长单个计算来宣称 blocker 全部闭合。
