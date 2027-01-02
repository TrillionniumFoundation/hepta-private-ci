# HCSN 干细胞架构审计与直接赋权验证

日期：2027-01-01（America/New_York）。主线审计基准：`7ef551bb88742cd8bf49d4dc5d80469ddc4505ed`。

本轮选定的研发组合为：**共享多尺度 HCSN 连续核、非衰减事实与程序状态、完整 belief 专化、带类型的角色读出及现有 Cell owner**。
已实际实现一个四相 phase-type belief 组件，直接写入 F32 权重，并通过独立数学基准、因果消融、冷恢复及 HIA 算术执行验证。
本轮新基座的通用语言／视觉／音频能力、真实设备操作和部署系统自行提出并采用编辑，仍是待完成的能力层。旧手机控制模型已有一条普通 App Notes NPU 成功记录，新的 316 维干细胞有 Adreno 数值验证，两者与本轮四相模型分别记账。

## 原生与联合状态进展（2027-01-01）

锁定 Hepta 自举 B3 已完成整组 190 个模块的第二次构建，新增完整 17 F32 Phase 核随原构建路径产出。随后 Rust 安全桥的三项实际测试一次通过；179 个数值样例、1,611 个 F64 输出对独立参考的最大绝对差为 `6.772360450213455e-15`，低于原门 `2e-11`。这一步尚不包含整个 Cell 包回归。

原测试记录器未识别存盘输出中已缺失 TAB 的样例行，外层 attempt02 因而保持失败记录。原始字节的独立恢复逐行匹配全部 179 个具名样例及原 JUnit；没有重跑模型或放宽容差。剩余三组原 Rust 门继续单独执行并登记。

多尺度 Pair 候选以六个明确填写的 F32 参数组合快、慢 C4 动力，保存完整 p16，并复用 Program 的持久目标状态。其首份源码与七项有限门已冻结，当前尚未执行。新增[联合 cutoff 证明](pair_joint_math_v1/JOINT_CUTOFF_PROOF_ZH.md)保证快轴均匀化保留慢轴边缘，允许任意相关先验和共同耦合似然；实际浮点累计误差另由数值门检验。

- [完整 B3 首次失败与第二次通过的原始构建记录](evidence/phase_static_b3_v2/README_ZH.md)
- [控制性能恒等式、共同噪声与动作可实现性审阅](latest_control_gaussian_review/control_performance/REVIEW_ZH.md)
- [独立 Gaussian／HIA 工作线的固定范围审阅](latest_control_gaussian_review/gaussian_increment/REVIEW_ZH.md)

## 入口

- [HIA、Phase 子细胞、Gamma、PFT 与 R19 修复的执行更新](INTEGRATION_PROGRESS_ZH.md)
- [固定来源的 NDU／时钟／renderer 增量审阅](NDU_DELTA_REVIEW_ZH.md)
- [仿生 Cell 七族与 typed ports 研发提案（无新运行）](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a3725f4b98a1d450cd751934c6fffd383281d73/research/cell_system_review_20261231/20270101_NEUROBIO_CELL_ARCHITECTURE_DELTA_ZH.md)
- [架构、分裂分化、器官和 RSI 验收设计](ARCHITECTURE_ZH.md)
- [固定快照全部 199 模块的逐项研究索引](MODULE_AUDIT_INDEX_ZH.md)
- [主线历史合并后至 201 模块的增量核查](POST_MERGE_REVIEW_ZH.md)
- [分裂后证据融合、共同历史与时间传播](FUSION_CONTRACT_ZH.md)
- [父与两个子代的实际新进程恢复](evidence/rust_phase_parent_process_ci_v2/README_ZH.md)
- [可忽略自适应采样的证明与观察API边界](gamma_adaptive_sampling_v1/PROOF_ZH.md)
- [forecast/readout原接口边界及后继实现](FORECAST_READOUT_EXISTING_API_REVIEW_ZH.md)
- [真实预测目标分化与512项包回归原件](evidence/rust_phase_forecast_v1/README_ZH.md)
- [HIA数值核接入既有owner的安全桥、ABI和恢复合同](HIA_OWNER_ADAPTER_REVIEW_ZH.md)
- [四相核可达概率正下界与稀有观测下的均匀近似误差](phase_static_math_v1/PHASE_POSITIVITY_REVIEW_ZH.md)
- [严格Gamma入口、Gaussian编译失败与NDU控制的固定增量](LATEST_FINITE_INCREMENT_REVIEW_ZH.md)
- [审计期间新合入的主线研究](MAIN_DELTA_REVIEW_ZH.md)
- [独立架构分支、手机 GPU/NPU 与多模态补查](BRANCH_ARCHITECTURE_REVIEW_ZH.md)
- [WeightCode、Spec2Weights、HAR 与 HiEdit 文献补充](LITERATURE_UPDATE_ZH.md)
- [Colab CPU、冷进程与格式配方实际结果](CLOUD_VALIDATION_ZH.md)
- [正式 CellKernel 与 typed journal 接入评估](PRODUCTION_INTEGRATION_REVIEW_ZH.md)
- [Rust 完整状态与原 journal 的实际接入结果](RUST_INTEGRATION_RESULT_ZH.md)
- [实际模型与数学说明](../../../tools/hcsn/phase_type_stem_20270101/THEORY_ZH.md)
- [模型源码及运行说明](../../../tools/hcsn/phase_type_stem_20270101/README.md)
- [初始冻结协议](../../../tools/hcsn/phase_type_stem_20270101/BENCHMARK_PROTOCOL.md)
- [边界修复后的新轨迹确认协议](../../../tools/hcsn/phase_type_stem_20270101/CONFIRMATION_PROTOCOL_V2.md)
- [逐 episode 输出、输入摘要及版本关系](evidence/README.md)
- [新确认面板全部分数与配对区间](evidence/confirmation_v2_results.json)
- [实际写入的参数](evidence/authored_weights.json)

## 1. 当前主线的关键发现

固定主线共有 45,391 个树条目，其中 `tools/hcsn` 包含 199 个一级模块、4,209 个文件。
关键词路径清点为 8,413 条；当时 6,562 个远端分支名中有 356 个匹配本次相关关键词。
这是路径和分支元数据范围；关键实现、消费者和结果另行定点语义审阅，没有把分支名清点写成全部分支证明审计。
199 个模块已逐项记录入口含义与实际阅读范围，触及 241 个不同文件，43 个主入口文档全文阅读；其余未读内容在索引中明确列出。
后续固定到 `4c2c01fd` 的 `tools/hcsn` 有 201 个模块；历史 199 项索引与新增／变化范围由合并后核查共同承接。

| 现有构件 | 已建立的机制 | 对干细胞路线的判断 |
| --- | --- | --- |
| `direct_stem_20261227` | 输入条件化 renewal、多层连续状态、确定性参数和角色读出 | 连续动力骨架可复用；人工数值输入与探针头尚不提供通用语义 |
| `leased_stem_20261230` | 物理时间谱、事实槽、真实权重、冷恢复、split／rollback、HIA 仿射执行 | 适合作为集成起点；其回执任务的 ACT 仅由事实槽决定 |
| `semantic_weight_compiler_20261231` | 已知首达／reset 目标到实际动力参数 | 已有无梯度解析编译器，不应重复实现并计为新能力 |
| `program_cell_20261231` | 有限程序到整数参数、真实 sealed Cell kernel | 精确程序状态可复用；输入为已识别事件 |
| `belief_organ_20261231` | 固定子模型 mixture、持久后验与事务恢复 | 完整后验是推理状态，后验更新不等于权重编辑 |
| Cell owner／journal／roles | 类型化角色、分裂、证据、版本和恢复边界 | 沿已有生产边界接入新核，避免另造研究生命周期 |

主要原文件：[统一索引][S1]、[Cell runtime 审计][S2]、[leased stem][S3]、[direct stem][S4]、[program cell][S5]。

### 已有阴性结果决定下一阶段方向

这些数字来自固定主线原报告，本轮没有重跑这些历史实验：

- 99.55M／498.55M／998.19M 参数的解析场确实写入并执行，但对应紧凑 1,438 参数核更快、更准。
  同一闭环代价越低越好，零动作 0.171136，解析 drive 0.201206，解析 phase 0.325937。[S6]
- 自然字节任务的直接读出 NLL 约 4.752–4.770，同池 bigram 为 2.377333；已有 CE 路径使用梯度，不能归入本次严格直接赋权路径。[S7]
- 181 参数 regime 候选的新四族均值改善，仍因 Markov／high-hazard 回归和同时下界失败而拒绝采用。[S8]
- 核心动力改变后，固定旧特征键的保护不能自动保护重放后的新状态；已有历史重放与独立轨迹守卫保留这一失败。[S9]

这些结果支持优先研究“输入是否包含需要的信息、状态是否保留它、输出是否因果使用它”，而不是继续扩大相同低维规则的参数文件。

## 2. 本次实际写入的权重

新模型的隐相位沿 `0→1→2→3→0` 以速率 `r` 跳转。相位 0／1 对应正状态，2／3 对应负状态；符号停留时间为 Erlang-2，均值为 `2/r`。
三路带噪传感器的准确率由明确规格给定：0.62、0.78、0.93。实际 F32 回读值决定模拟器、候选和独立 oracle 的同一生成律。

构造器写入 **25 个 F32 元素**：1 个速率和 `3×2×4` 个发射元素。这些元素含对称重复，不是 25 条独立知识。
四个相位概率和物理时间是运行状态，以 F64 消费；没有梯度、优化器、拟合或 GPU。
先写入故意错设的 `r=0.5` 对照，再根据已知平均停留 2 秒直接改为 `r=1`；这个父版是实验控制，不是设备上发现的部署模型缺陷。

给定列生成元 `Q=r(P-I)`，预测和观测更新为：

\[
p^-=e^{Q\Delta t}p,\qquad
p^+_i=\frac{L_i(y)p^-_i}{\sum_jL_j(y)p^-_j}.
\]

候选用解析相位转移；独立基准单独构造 `Q` 并调用 SciPy `expm`，不复用候选公式。
相位 0 和相位 1 都对应当前正标签，但延迟 `1/r` 后，正标签概率分别约为 0.7542 与 0.4446。
因此完整相位状态可改变同样当前二值标签下的最优动作，保留的连续状态有明确用途。

## 3. 新确认面板结果

先完成初始 6,000 条独立轨迹，并通过 HIA 重放相同轨迹。独立审查发现输入域边界后，修复源码，并提前记录三个全新种子，再完成 6,000 条确认轨迹。
总共 **12,000 条不同轨迹**；同轨迹的 Python 与 HIA 执行不重复计样本。每组 2,000 条独立 episode，每条只评分一个终端目标；缺失率为 25%。

以下为修复后新确认面板的自然对数损失，越低越好；冻结评分规则先将概率裁剪到 `[1e-12, 1-1e-12]`，再计算损失：

| 方法 | 高频观测 | 不规则间隔 | 较长预测时距 |
| --- | ---: | ---: | ---: |
| 直接赋权四相组件 | **0.547918** | **0.598341** | **0.653741** |
| 独立精确四相 Bayes | 0.547918 | 0.598341 | 0.653741 |
| HIA 四相更新 | 0.547918 | 0.598341 | 0.653741 |
| 同均值停留时间的二态 Bayes | 0.563759 | 0.604459 | 0.665397 |
| 最后一次传感器＋精确时间先验 | 0.601273 | 0.612031 | 0.659528 |
| 故意半速率父版 | 0.597550 | 0.623421 | 0.698822 |
| 删除连续状态 | 0.693147 | 0.693147 | 0.693147 |
| 冻结时钟 | 4.201072 | 3.406703 | 4.302024 |
| 真实反向发射权重 | 1.259685 | 1.034788 | 0.839161 |

候选准确率分别为 **72.20%、67.65%、61.45%**。
相对二态 Bayes 的 log-loss 改善及描述性配对正态近似 95% 区间为：

| 组 | 均值改善 | 区间 |
| --- | ---: | --- |
| 高频观测 | 0.015841 | [0.008915, 0.022767] |
| 不规则间隔 | 0.006118 | [0.001352, 0.010885] |
| 较长预测时距 | 0.011657 | [0.004245, 0.019068] |

区间为逐 episode 损失差均值加减 `1.96×SE`，其中 `SE` 为损失差的样本标准差除以该组 episode 数的平方根；未做同时多重比较校正。两个组的准确率差区间仍含 0，不能把所有准确率差都称为明确改善。
候选与精确四相 Bayes 如预期相同；此结果支持已知生成律内的状态贡献，不建立超越最强解析基准或通用 Transformer 的结论。

归档中的 `episodes.jsonl` 保存逐 episode 输出与输入摘要：输入哈希、观测数量、剩余时间、delay、目标和各方法的预测概率。
完整观测序列与隐藏相位路径未逐项写入该文件；输入可按冻结生成器、种子和环境重新生成。

![冻结初始面板与新确认面板](phase_confirmation.png)

## 4. HIA、状态恢复与边界修复

新确认运行执行 **3,021,018 次 HIA 入口调用**，该观测更新路径及宿主预测对独立基准的最大差为 `3.4416913763379853e-15`，低于预设 `2e-11`。
HIA 源经固定 Hepta 编译器直接发出 x86-64 机器指令，宿主工具链只链接对象文件。
上述任务面板的原生范围为观测更新中的标量加、乘、正除法；转移系数、数组遍历、I/O 和事务由 Python 提供。
最终延迟 forecast 仍由 Python／NumPy 的 `Model.forecast` 执行，因此本面板验证的是部分原生观测更新路径。
完整确认循环耗时 142.242675272 秒，包含 oracle 和所有对照，不作为孤立 kernel 吞吐 benchmark。

另有 20,090 组除法、10,000 组加乘、1,000 组数组 forward，以及非法概率、零 evidence、最小次正规 evidence 检查。
13 项模型测试覆盖真实存储权重的冷进程消费、不可变状态、分裂状态隔离、实质编辑后旧状态拒绝、原权重回退、同刻传感器和相位年龄信息。

本次独立审查找到并修复：

1. 完整构造器中的极小反向概率与舍入为 1 的补数，可能使 16 传感器联合似然下溢；当前存储域限定为可表示的互补内点。
2. `physical_time=1e16` 时，`elapsed=1` 可能推进概率但不改变 F64 时间戳；当前明确拒绝无法使绝对时间严格增加的正间隔。
3. 归一化先检查有限正质量；无实质 F32 改动的 edit 保持权重身份，不计作学习。

v1 原始记录保留；v2 使用新源码身份。`runtime_id` 只绑定模型源，不覆盖 NumPy、平台和自定义后端；跨环境数值／恢复条件另有记录。

通过 HeptaRuntime 的 Colab CPU 已完成同版本 13 项测试和额外冷进程样例，结果收回且自有资源已释放。该检查不增加独立任务轨迹数，不构成云端 HIA 运行。详细环境及格式配方范围见 [云端结果](CLOUD_VALIDATION_ZH.md)。

## 5. 距离完整目标仍需完成的工作

| 工作 | 当前状态 | 完成条件 |
| --- | --- | --- |
| 已知律直接赋权及连续相位贡献 | 本组件已验证 | 保留公开协议、强基线与真实参数消费 |
| 正式 HCSN CellKernel | 原journal/clone、父与两子新OS进程已实测；新forecast目标分化V2为512通过/1跳过、4项定向通过，fix/fmt成功 | 真实artifact／daemon准入、新目标校准、不同过滤权重分化与业务消费 |
| 原始多模态 Encoder | 尚未由本次构权建立 | 从实际像素／语音／文本取得任务语义，独立验证 |
| 多模态 Decoder 与器官 | 尚未建立通用输出能力 | 真实文本／图像／音视频 artifact 和任务完成指标 |
| 未知世界与模型失配 | 任务面板采用已知律；另有声明先验族内Gamma完整后验原型 | 先验外失配、非平稳性、相关噪声和实际费用下评价 |
| 手机／电脑端到端动作 | 本实验未执行设备任务 | 新鲜 UI 观察、实际执行回执、失败恢复和完成判断 |
| 自主权重编辑 RSI | 本轮由外部助手编写候选 | 本地提议、独立未来评价、真实采用、下一任务冷消费与多轮净收益 |

详细依赖、分裂分化和 G1–G9 门槛见 [架构文档](ARCHITECTURE_ZH.md)。
组织融合另有九项固定反例检查：共享祖先证据必须去重；同刻独立 likelihood 可用共同 prior 修正，分别传播后的端点 posterior 一般不能直接相乘。推导、真实 F32 参数与完整数值向量见 [融合合同](FUSION_CONTRACT_ZH.md)。

## 6. 审计期间主线新增成果

增量审阅固定到 `f260bb7b`，读取 18 份关键原文件，覆盖 12 个提交相对基准的相关变化；被审成果来自并行工作线，本轮没有重跑或认领这些实验。
R19 已有常数时钟完整瞬态参考；H/M 固定多通道 profile 已实际执行；连续先验 T64 结构流已有云端数值结果。
该次审阅时 Core v9 计数核仅完成构建；后续 `06bd3a6b` 已发布固定 24 例的 72 次原生调用及原 owner 完整返回帧验证。新结果仍不包括业务 owner、Beta 积分、后验归一化或 RSI，见[合并后核查第 6 节](POST_MERGE_REVIEW_ZH.md)。另一个绑定 57 个路径的 Rust 集成候选 R1 有 18 项库测试失败，其生产门仍开放；这不是本轮对当前 main 运行全仓 CI 的结果。

这些进展要求保留确定不应期的真实年龄，并允许固定先验族内的完整参数后验推断。它们丰富了可用算子，没有关闭通用模态语义或部署系统自主改进的能力缺口。
具体结果、失败与固定来源见 [MAIN_DELTA_REVIEW_ZH.md](MAIN_DELTA_REVIEW_ZH.md)。

### R19 后继边界修复（单独记账）

[ScheduledLaw 修复][S10]以 17 新例及 94 个仅构造兼容窗口通过 299 项检查；[共享核心与 entropy 消费修复][S11]以 21 新案、旧 34 案仅构造及独立参考通过 341 项检查，均为首次本地 CPU gate。
这两个历史版本精确区分初始释放类别，但共享核心 resolved-tiny 案仍有20%有效时间相对差，仅验非原子结构。后继[精确有效时间修复][S12]保留完整E及逐层余时，16配置首次820项通过；原20%窗口及第二事件正余时丢失都已复现并在新候选数值验证。
旧 v4／3300／3265 项资格不自动转给新源；冻结 `FixedQuadrature` 未修复。完整数量、原反例、独立审阅及公开原件见[统一执行进展](INTEGRATION_PROGRESS_ZH.md)。

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/hcsn/README_ZH.md
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/cell_system_review_20261231/CELL_RUNTIME_AUDIT.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/tools/hcsn/leased_stem_20261230/README_ZH.md
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/tools/hcsn/direct_stem_20261227/upstream/model.py
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/tools/hcsn/program_cell_20261231/THEORY_ZH.md
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/hcsn_foundation_20261227/RESULTS.md
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/hcsn_continuation_20261229_r2/INTEGRATION_ZH.md
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/research/hcsn_rsi_continuation_20261231/regime_panel/README_ZH.md
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7ef551bb88742cd8bf49d4dc5d80469ddc4505ed/tools/hcsn/replayed_feature_edit_20261230
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/568c2bc90ec6acc2283d3c89fbeff34e8fc19c8f/tools/hcsn/stateful_linear_operator_20261231_r19/scheduled_clock_20270101/release_boundary_20270101/README_ZH.md
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/tools/hcsn/stateful_linear_operator_20261231_r19/core_release_boundary_20270101/README_ZH.md

### 实际预测目标分化

[生产接口](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bbb9e0baf08b65643442136f7ff8ae73a958d51d)与[生命周期测试](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e5390d23fde8261f67c2dddbd7ead86122358da)沿用原owner/journal，保留17 F32过滤参数和完整潜态，分别绑定H=0及H=1.6秒。相同观测后潜态逐bit相同，实际选择为a与b；同H、不同标签对照读出相同。V2真实定向4通过、包512通过/1默认跳过，fix/fmt均exit0。tested/final身份分别保存，格式后未重测；新H校准、业务收益、异过滤权重迁移和采用仍分别验收。[完整原件](evidence/rust_phase_forecast_v1/README_ZH.md)

[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a87f663968c4e137cf6de5ce6df21fd2d4408c2/tools/hcsn/stateful_linear_operator_20261231_r19/exact_elapsed_20270101/README_ZH.md
