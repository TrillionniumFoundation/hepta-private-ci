# 主线历史合并后的 HCSN 增量核查

日期：2027-01-01（America/New_York）。合并范围基准：`80601ec0b78f20a5d7840229eb6505c131a1ab12`；第 5–7 节分别补查 `4c2c01fd`、`06bd3a6b` 与 `a8db55c0` 的后续结果。
再后的Gaussian数值合同固定到e4b0a90f，见[独立审阅](GAUSSIAN_PROFILE_REVIEW_ZH.md)；本轮实现与证据的后继状态见[执行更新](INTEGRATION_PROGRESS_ZH.md)。本文模块数仍对应明确的历史截止点。

本轮已发布的 `f27d84da` 随后成为合并提交 `a24e7a2e` 的第二父提交；第一父提交为 `3c2d41d9`，合入另一工作线的 HIA union 历史。
终点相对 `f27d84da` ahead 2,005，包含历史合并；不能解释成 2,005 次新的研究实验。
全仓 compare 返回 300 个路径，未构成完整变更清单。本次改用具体 HCSN 目录元数据、变化子树及原文件逐项核查。

## 1. 从固定 199 模块到当前 200 模块

| 范围 | 结果 |
|---|---:|
| `7ef551bb` 的一级 HCSN 模块 | 199 |
| `80601ec0` 的一级 HCSN 模块 | 200 |
| 两个固定版本的树身份完全相同 | 187 |
| 同名但树身份变化 | 11 |
| 新增模块 | 2 |
| 从当前树移走的历史模块 | 1 |

新增为本轮 `phase_type_stem_20270101` 和并行工作的 `multi_observation_integer_odds_20270101`。
移走的 `wsp_native_value_20261105` 在原固定树中是三套历史构建源码快照，旧 Git 身份仍可定位；本轮没有执行该删除，也未把删除计为能力变化。
顶层另新增证据恢复脚本和外置归档清单。各模块前后树身份及 11 个变化子树的完整路径差异保存在 [`POST_MERGE_SCOPE.json`](POST_MERGE_SCOPE.json)。
固定 199 项索引继续用于历史源级审阅；新版本范围由本文件承接，避免将旧快照说成当前全集。

## 2. 11 个变化模块的含义

| 模块 | 核查到的变化 | 对当前判断的影响 |
|---|---|---|
| `continuous_prior_reference_20261231` | 新增长流 oracle、资格驱动、roundoff 与复核脚本 | 对应先前增量审阅的 T64 完整后验，不是新通用语义能力 |
| `editing_continuation_20261228` | 四个 Rust 文件 import 拆行 | 已读前后完整 diff，数值与执行逻辑未变 |
| `frozen_readout_ce_20261222` | runner 增加显式 `--archive`，README 改复算入口 | 原协议、梯度 Newton 求解与历史结果保持，仍不属于纯手填权重 |
| `frozen_readout_rls_20261222` | README 改用恢复后的 archive | 数值源码与结果未变；原分类退化继续保留 |
| `planner_r19_20261101` | transport 分片移出当前源码树，更新恢复说明 | 属于存储迁移，不新增实验；外置归档访问有独立要求 |
| `pred_observation_counts_20261231` | 新增面板物化、运行、收集和复核脚本 | 补足既有 count 数值工作流；不把文件数量计成新任务样本 |
| `qualification_20261229` | 增加稀疏 checkout 和 analytic 输入绑定检查 | runner 现在核对实际完整输入；theta-memory 目标计数更新为 45 |
| `reflected_comparison_20261221` | 从当前树移走旧 ZIP，README 说明固定 Git 恢复 | 保留原三臂协议与所有阴性结果；本轮未下载或重跑旧归档 |
| `reflected_normalized_bp_20261222` | `BUILD.json` 改名 `BUILD_RECEIPT.json`，保留 rename 记录 | 避免构建格式器误判；不代表新的科学运行 |
| `stateful_linear_operator_20261231_r19` | 完整 transient、独审、相位近似和 Colab v3/v4 原件 | 已在前次 18 文件增量审阅中纳入，保留确定年龄与有限 phases 的区别 |
| `theta_memory_20261229` | qualification 增加三个实际舍入破坏保持的边界例，revision 5→6 | 核函数未变；更明确要求检查 materialized 参数，不只检查线性化 delta |

本轮逐一读取九个变化代码文件的前后 diff。涉及公开恢复说明的 README 另行阅读；树身份相同的科学结果不再次计算为新证据。
表中的通过、失败和适用域来自对应固定原文；本轮没有代替这些工作线重跑整组历史实验。

## 3. 整数赔率通用编译器已经获得实际结果

新编译器从静态二元隐藏态、已校准的对称观察、正有理通道费用和有限终端效用生成完整有限包络、策略、吸收矩阵 H 与占用矩阵 M。
观察赔率是公共有理底数的正整数幂，通道可有不同跳距；保持输入整数格，不自动 gcd 压缩。
它将先前固定 H/M profile 的手工策略构造扩展为这一声明域内的自动有界构造。[S1]

| 实际对象 | 固定原结果 |
|---|---:|
| 成功新编译、独立参考任务 | 各 18 |
| 完整策略分配／非空参考系统 | 21,677／21,673 |
| 精确残差方程 | 186,672 |
| 保存行／Q 标量 | 129／543 |
| 检查 | 750／750 |
| 新进程非初始状态恢复 | 3／3 |
| 加载、编辑与查询保护期间求解器调用尝试 | 0 |
| 科学墙钟 | 39.323335358 秒 |

候选采用策略改进和有理 Gauss–Jordan，独立参考枚举小域全部策略并用整数 Bareiss；二者共享 Python 精确整数／Fraction 基础，算法分别实现。
“加载没有求解器”不等于不做验证：加载仍检查完整矩阵残差、Bellman 行、child 和缓存来源。[S1]、[S2]

费用 `1/12` 的例子尤其重要：旧策略在 `k=±1` 失去最优性，差 `1/12000`，但初始 `k=0` 的最优值仍为 `19/25`。
只比较初态输出会漏掉真实的中间状态策略错误。更低费用 `1/100` 使包络扩到九个内部状态；缓存编辑正确拒绝扩域，新编译器另建完整策略。
这些是同一明确模型内的精确构造结果，不把改变费用后的值提高当作同任务收益提升。

后续基座可复用这类“声明模型→完整策略参数→冷消费”的决策器官；当前静态隐态和整数赔率假设必须保留。
本轮四相模型使用动态隐藏状态，不能直接把它的 posterior 塞进此编译器并继承最优性；需要新的联合状态与观察／费用合同。
该新结果尚未接入 HIA、原生 Cell owner 或实际手机，且来自并行工作，本轮只核读原文和冷进程摘要。[S3]

## 4. 正式 Rust 接入需按新基线重验

新合并改变了 `codex-rs/hepta-neuron` 的 Cargo、BUILD 和源码树。
固定 `7ef551bb` 上的 426 项 PhaseBelief 全 crate 通过，只属于该基线加冻结补丁的实际结果。
发布生产源码前应把本轮最小新增模块合到新的固定 main，再运行对应 crate 门；不得用旧测试结果代替新组合验证。
原 lib.rs 的新增内容主要为 memory qualification、F32/Q24 和多模态 F32 接口；本轮保留它们并独立插入 PhaseBelief。
构建资源也需保留已有 HIA fixtures，再登记本轮真实 F32 JSON fixture。
最终 Rust 接入状态、实际命令与源身份单列在生产结果中；本文件记录的是发现并处理重基准需求的源级依据。

## 5. 后续两个提交的补查

另固定到 `4c2c01fd4aa2a86d29ab06f2d2406add054269d9`，重新读取整个 `tools/hcsn` 一级目录：新增 `truncated_beta_gaussian_20261231`，现为 **201 个模块**，前述 200 个目录树身份均保持。
新原结果记录十条截断 Beta Gaussian 规则、204 个隔离根、204 个正权区间、408 项精确矩包围与 3,374 项正交检查；保存 F64 字面量的最大矩绝对误差约 `5.49e-17`。本轮核读理论、原结果和执行摘要，没有重跑。[S4]
该有限积分规则可为 T64 指定多项式量提供较紧凑的先验表示，但真实 F64 滤波、原 owner、HIA 和业务收益尚未由此验证。理论稿中的 authored/unexecuted 保留的是执行前状态，当前规则构造结论以实际结果为准。

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/80601ec0b78f20a5d7840229eb6505c131a1ab12/tools/hcsn/multi_observation_integer_odds_20270101/EXECUTION_RESULT_ZH.md
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/80601ec0b78f20a5d7840229eb6505c131a1ab12/tools/hcsn/multi_observation_integer_odds_20270101/README_ZH.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/80601ec0b78f20a5d7840229eb6505c131a1ab12/tools/hcsn/multi_observation_integer_odds_20270101/results/colab_v1/COLD_PROCESS_SUMMARY.json
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c2c01fd4aa2a86d29ab06f2d2406add054269d9/research/cell_system_review_20261231/pred_continuous_prior/gaussian_rule_r0/EXECUTION_RESULT_R0_ZH.md

## 6. Core v9 计数核已补上原 owner 完整输出帧的实际执行

后继提交 `06bd3a6b356f5027329b050ea0a1c2a24da4f2c6` 有 12 个路径变化，均为 count 工作流与研究记录；没有改动本轮 Rust crate。新增结果把此前“已构建、原生运行待验”的时点推进到了固定 24 例的实际原 owner 验证。本轮读取其完整中文结果、交付清单和机器结果，没有重跑或认领该工作线的执行。

原监督终态为 `succeeded / exit 0`。两次编译发射、48 次 CoreVM、48 次 admission native、24 次原 owned native；原生调用合计 72 次，26 个原生子进程。72 个真实返回 buffer 共 3,201,789 字节；八个正例比较全部 66,560 个 u64 槽，16 个拒绝例保持输入输出。独立只读 collector 的 68,431 项核对不计为新的数值实验。[S5]

这是单一 HIA 代码代次与 lease 的完整帧资格：一次代码采用、一次 acquire、一次 release、24 completed、零 pending，关闭后再次回读 72 个原 artifact。原数据中的 T63 用独立组合参考生成，不能写成已经实跑一条 64 步串行历史；大于 `2^53` 的计数仍以完整整数保存。

该结果尚不包括 PRED/Agentd 的业务 owner、连续先验 Beta 积分、后验归一化、任意观测历史的当前性、任意 buffer alias、跨重启恢复、业务采用或 RSI。私密原 SQLite、身份和全部 bytes 未在本轮逐件下载；核查范围是固定公开原结果与交付身份。26.1715 秒为结果写出前的整体墙钟，不是单核性能优势。[S5]、[S6]

[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/research/cell_system_review_20261231/pred_count_kernel/COUNT_FRAME_RESULT_R0_ZH.md
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06bd3a6b356f5027329b050ea0a1c2a24da4f2c6/research/cell_system_review_20261231/pred_count_kernel/COUNT_FRAME_RESULT_R0.json

## 7. 固定 H/M 的直接费用编辑已有完整区域

后续七个提交固定到 `a8db55c09783f7028ea1022b7faa6a4a316b2131`，新增费用区域构造、冻结输入和 Colab 原结果；没有改动本轮 Rust crate。本轮完整读取 153 行 `cost_region.py`、255 行理论及 RUN、STATUS 和区域摘要，未重跑原资格。

在固定观察律、先验、整数格、通道顺序和终端效用下，已验证源策略的值为 `v(c)=HG−Mc`。全内部域的各动作 Bellman 不等式成为费用向量的有理线性半空间；新包络包含于原内部域另由最近两个外部点的完全信息优势给出。该区域对既有缓存准入合同是必要充分的，不是所有策略或所有新任务的最大可解域。[S7]

原 Colab CPU 一次执行完成 127/127 检查，40 个实际 Budget 的新线性求解、策略评价和缓存生成次数均为零；11 次异常为冻结协议中的预期拒绝。两通道基线共 24 条约束：20 条 Bellman、两条正费用、两条外部包络。固定第二费用 `7/50` 时，第一费用精确截面为 `[7/160, 233/2800]`；固定第一费用 `2/25` 时，第二费用为 `[202/1475, 14/75]`。此前 `1/12` 编辑的 `1/12000` 状态缺口恰对应越过第一截面的上端。[S8]

端点可能改变规范平局动作，源 H/M 仍代表原见证策略，不能重贴成新规范策略的实际占用或唯一梯度。这里可复用的是有明确数学域的参数编辑与越界定位；未建立自然模态语义、未知观察律、业务采用或自主 RSI。原执行科学墙钟 0.266691071 秒，自有 Colab 资源已确认释放；这些是并行工作线的记录。[S9]

[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8db55c09783f7028ea1022b7faa6a4a316b2131/tools/hcsn/multi_observation_integer_odds_20270101/cost_region_v1/THEORY_ZH.md
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8db55c09783f7028ea1022b7faa6a4a316b2131/tools/hcsn/multi_observation_integer_odds_20270101/cost_region_v1/colab_validation/REGION_SUMMARY.json
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8db55c09783f7028ea1022b7faa6a4a316b2131/tools/hcsn/multi_observation_integer_odds_20270101/cost_region_v1/RUN_ZH.md
