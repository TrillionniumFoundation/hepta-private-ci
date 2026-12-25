# WeightLoop 官方复现、求解器数学边界与 Hepta 迁移

日期：2026-12-21（America/New_York）。上游版本：`limengran98/WeightLoop@cbd76b57e6ecfc0be0fda3c797146cb06e82f7be`。

## 已经完成的结果

本轮原样执行官方合成示例及全部 18 项原始单元测试：单次执行成功，零失败、零跳过。示例修改 128 个输出权重，隐藏偏置与标量输出偏置保持逐字节一致；保存后重载的查询输出完全相同。没有外部 LLM 调用，没有读取或修改 Pocket4、Hepta Neuron 或生产模型。

| 项目 | 原模型 | 编辑后 |
| --- | ---: | ---: |
| 150 个合成查询样本 MSE | 0.00464080644959493 | 0.001958806046622593 |
| 查询 BU20 | −2.9309776663353133e−16 | 0.8476527138439386 |
| 改变的输出参数 | 0 | 128 |
| 改变的隐藏偏置 | 0 | 0 |
| 保存／重载最大输出差 | — | 0 |

选中配方为 `output_lambda0.1_radius1.0`。选择只使用 75 个反馈样本及三折划分，不使用 150 个查询样本的结果。原始报告保留全部 12 个候选和 unchanged 基线；6 对 output/multilayer 配方的反馈损失及效用数值完全相同。

结果验证了固定反馈选择、输出层解析更新、参数保存及重载。它不构成大型模型隐藏电路修复、实际交易收益改善或上游四项原生科学任务的复现。后者需要任务适配器、模型、数据和完整运行记录；本轮没有把上游汇总表当作本机实验。

## 版本、执行边界与成本

`SOURCE_MANIFEST.json` 记录 14 个上游文件的字节长度、SHA256 和 Git blob。官方软件及文档的 MIT 许可与 `NOTICE.md` 完整保留。官方源文件未修改，执行前后均核对身份。

| 记录 | 固定身份／结果 |
| --- | --- |
| 执行器 | 4379 B；`1bd9342910c87d8b445607d942a44bdabd3b2f18fea7565fdd464b3c9c87d8d0` |
| 事前协议 | 1402 B；`9844efe7ecd385d9acacb8c73fc9a6987d32544b99158ffed7336deaf7905405` |
| 输入清单 | 3506 B；`413e3647edf9339be759a0929da38eaaf62794e3a5a3de6d0cef7691c1006571` |
| 原始 RESULT | 4063 B；`2b7d07c1ec82e53041ce2b88d984e0e792865acb67f7f2f109b56217576558af` |
| Python／NumPy／SciPy | 3.12.16／2.3.5／1.17.0 |
| CPU／线程 | affinity `[0]`，BLAS/OMP/MKL 各 1，nice 15 |
| 资源上限 | CPU soft/hard 30/35 s，地址空间 1 GiB，内部 40 s／外部 45 s 超时 |
| 官方示例 | CPU 0.222123891 s；wall 0.226871463 s |
| 官方 18 项测试 | CPU 0.733064799 s；wall 0.739642352 s |
| 结果 fsync 后 | CPU 0.971616776 s；wall 0.985061662 s |
| 峰值 RSS | 60,984 KiB |
| 退出状态 | 0，单次执行，无重试 |

内部时钟从执行器 `main()` 开始，覆盖初始化核验、数值库使用、示例、测试及结果落盘，不包含 Python 进入 main 前的启动开销和此前源码研究时间。两个阶段包含于总时钟，不能再次叠加。该固定合成功能验证不足一秒，采用本地 CPU，没有占用 Colab/Kaggle 长任务或启动大模型。

示例反向传播步数为 0；18 项测试包含一项官方 80 步 Adam 小测试，所以整个事件不能称为“零优化步骤”。全部数值 forward 没有事前逐次 instrumentation，本报告不事后虚构调用总数。

附加 `audit_saved_result.py` 只读取保存张量、比较已有指标及核算小型有理数反例：新 forward、拟合和查询评估均为 0。内部 CPU 0.012387058 s、wall 0.012401815 s，不含 NumPy 导入及解释器启动。

## 无梯度更新的准确含义

官方 `docs/LLM_ROLE.md` 与 `programs/static_reference.py` 明确分开 LLM 提出的有界更新程序／范围和使用反馈数据的固定数值拟合器。functional 编辑器采用 ridge 线性方程与有限差分方向；static 模块对 MSE 使用解析线性求解，对其他目标使用有梯度的 L-BFGS-B，同时提供固定预算 Adam 对照。

应分别报告 LLM 调用、forward、反馈标签、有限差分、线性求解、优化器步骤和质量。无需反向传播可能减少重复训练成本，但仍可使用反馈与数值优化，并不自动优于相同预算的传统训练。

## 官方示例的隐藏层分支为何不构成隐藏修复证据

示例固定 seed 17、128 个隐藏特征，真实信号仅使用两个特征，部署输出权重初始为零。隐藏方向差分为

\[
J_j=\frac{\operatorname{ReLU}(z+\epsilon d_j)w_0-
\operatorname{ReLU}(z-\epsilon d_j)w_0}{2\epsilon}.
\]

因为 \(w_0=0\)，所有 \(J_j=0\)；正 ridge 的隐藏方向解也为零。multilayer 随后执行的输出层更新与 output 分支相同。保存张量确认 128 个隐藏偏置未变、128 个输出权重改变，六对配方的 pair loss 和 utility 完全一致。

这解释了示例为何能够验证工作流，却不能区分输出层重拟合与隐藏电路定位。上游也把它标为合成机制示例；这一边界不构成对整项研究的否定。

## 解析 MSE 的下降恒等式与 F32 提交

固定训练折、作用域和权重程序，令 \(A\) 为缩放后的仿射头矩阵、\(e\) 为原始残差、\(Q=\operatorname{diag}(q_i)\succ0\) 为归一化样本权重，\(P\succ0\) 包含正 ridge 及半正定 preservation。目标为

\[
L(z)=(e+Az)^\top Q(e+Az)+z^\top Pz,
\quad H=A^\top QA+P\succ0,\quad b=-A^\top Qe.
\]

理想实数极小点为 \(z_*=H^{-1}b\)，且

\[
L(sz_*)-L(0)=-s(2-s)z_*^\top Hz_*.
\]

因此 \(0<s<2\) 时目标不增加；\(z_*\ne0\) 时严格下降。官方允许的步长 \([0.05,1.5]\) 在此区间内。该结论仅针对固定训练折正则目标，不能外推为查询质量、决策回报或 NDU 的保证。

若 F32 提交后的缩放坐标是 \(sz_*+\xi\)，则

\[
L(sz_*+\xi)-L(sz_*)=2(s-1)\xi^\top Hz_*+\xi^\top H\xi.
\]

\(s=1\) 时一阶项消失，仍有非负二阶误差。若实际求解点为 \(v\)、残差 \(r=Hv-b\)，则

\[
L(sv)-L(0)=-s(2-s)v^\top Hv+2s v^\top r.
\]

对实际求解点再施加缩放坐标舍入误差 \(\xi\)，还需加上 \(2[(s-1)Hv+r]^\top\xi+\xi^\top H\xi\)。这里的误差是在 `(final_weights-w0)/scales` 坐标中计算，不能直接以原始 F32 字节差代替。提交后应复核实际目标及字节身份。官方 static 实现确实计算 `objective_after_native_rounding`；以上实数恒等式不是任意浮点求解器的无条件保证。

## 径向截断一般不是球约束 QP 最优解

functional helper 先求 ridge 解，再将超出 L2 或 RMS 半径的解统一缩小。这给出可行点，但对各向异性二次型通常不是受限最优解。

取 \(F(x)=\tfrac12x^\top\operatorname{diag}(1,4)x-(3,16)x\)，\(\|x\|_2\le1\)。无约束解 \((3,4)\) 被截为 \(x_c=(3/5,4/5)\)；另一个同球面点为 \(x_a=(7/25,24/25)\)。精确有理数核算得到

\[
F(x_c)=-657/50,\qquad F(x_a)=-17897/1250,
\qquad F(x_c)-F(x_a)=736/625>0.
\]

该例具有相同 ridge 形式：\(\lambda=1/10\)、\(p=5/22\)、\(G=\operatorname{diag}(17/22,83/22)\)，满足 \(H=G+pI\) 和 \(p=\lambda\operatorname{tr}(G)/2\)。反例不是由非正定目标或非法正则造成。

一般地，若活跃边界解仅是 \(c x_*\)、\(0<c<1\)，KKT 要求 \((1-c)Hx_*\) 平行于 \(x_*\)；除无约束方向恰为特征向量等特殊情形外，并不成立。精确球约束解应求 \((H+\mu I)x=b\)、\(\mu\ge0\) 及互补条件。

这是通用 helper 的数学边界，不是官方示例选中配方触发该反例的实测结论，也不代表整个 WeightLoop 失效。

## 对实际 Hepta 的迁移

本研究已经在真实 196 参数头完成解析更新与 PGD 对照，并从原始字节审计正定性、半径及近优差距。联合解析头距离保存 MSE 球约束极小值至多约 \(5.15\times10^{-15}\)，PGD 2000 与其在 134,211 个保存状态上选择相同行动，但在 305 环境上的严格质量门槛均未通过。继续提高同一 MSE 求解器精度不足以解释或修复收益下降。

保存轨迹因果诊断把最严重已知损失定位到 Continuation 行动切换：`development_174` 的状态 18 从 action 1 改成 action 2，首次到达该分歧的概率为 1；该环境根回报的 regret 全部来自 Continuation，终端 regret 为零，调用次数也未增加。下一项候选应直接约束可访问状态的行动间隔，并使用独立质量门拒绝失败修改。

| 环节 | 可采用的机制 | 仍需独立验证 |
| --- | --- | --- |
| 权重理解 | 固定参数范围、坐标与字节绑定 | 结构解释是否对应真实故障 |
| 计划 | 有界配方、反馈折内选择、共同父参数锚点 | 目标是否表达全局 NDU 与风险 |
| 编辑 | 解析仿射头、小型受限 QP、原生提交 | 最优性、浮点误差、跨张量事务 |
| 验证 | 原生重载、完整候选评价、保存全部候选 | 新环境、端到端收益及风险 |
| 回滚 | 父参数保存、质量拒绝、精确字节恢复 | 并发 writer 和生产生命周期 |

已完成的 HIA 原生整数资格检查及 Runtime F64 编辑／回滚可以承接坐标与字节层；候选规划、价值门槛和完整控制器仍需分别闭合。本次复现不会自动把整个系统变成 HIA 原生。

## 完整交付及来源

归档包括固定官方源码、协议、执行器、START/RESULT、原始 stdout/stderr、原模型／新模型／反馈 NPZ，以及保存结果和有理数审计。执行器使用排他输出目录，拒绝覆盖旧事件；重现时应复制源码和协议到干净目录，保留原事件，不得删除旧结果后冒称同一次首次执行。

- [固定版本 WeightLoop](https://github.com/limengran98/WeightLoop/tree/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be)。
- [LLM 角色](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/docs/LLM_ROLE.md)。
- [复现指南](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/docs/REPRODUCIBILITY.md)。
- [functional 实现](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/weightloop/functional.py)。
- [static 实现](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/programs/static_reference.py)。
- [实际 196 参数比较](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ee71992b317f7af6de27b6fd554d91e5303804c3/research/wsp_ownc_head196_comparison_20261221_0b80)。
- [实际二次规划精确审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e487315222cf4c4400308b0c27ab33eb4a667676/research/wsp_head196_actual_exact_qp_20261221_0b80)。

上游 `STATIC_REFERENCE.json` 的 source_sha256 与当前导出的 static 文件哈希不同，原始字段均保留。导出说明提到排除动态部分，因此可能指生成时源文件身份。本轮不据此断言损坏，也不把未经核实的生成时身份当作当前文件相同字节证明。
