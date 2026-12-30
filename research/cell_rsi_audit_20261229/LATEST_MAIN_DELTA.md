# 最新 main 固定增量：七类细胞、RSI 与 HIA 判断更新

审计区间：`2b59076f64d65e5068fddbbae5590b07c517368f` → **`07111fcb2be4c72dd75695acb45d32dd5958f318`**。共 9 个提交、42 个新增路径，均在 `research/` 与 `tools/`，没有 `codex-rs/` 改动。读取固定 Git 对象，未 checkout、修改增量源码或重跑他人的实验。本文件只记录本轮独立的源码、保存结果及身份核对；下列历史执行不计入本轮新增实验数量。

**需要更新的主判断：已有实际固定 HX 函数的可执行权重准入；已有实际 HX→renewal→theta→字节损失的端到端训练。仍没有七类细胞联合学习、原生 HIA 编辑闭环或 RSI 已实现的证据。**

## 1. 实际 HX gain 约束已存在，适用范围必须保留

[G1] 的 `first_hit`、`hazards`、`admission`、`radial_admission`、`edit_bound` 已将抽象影响矩阵接到固定 BASE 的真实 HX 首达函数。对于声明的输入图

\[
x_i=1/200+(199/200)\,\operatorname{sigmoid}(\beta_i+\sum_j W_{ij}y_j),\quad y\in[0,1]^n,
\]

使用全域实数导数充分界，得到

\[
L_{ij}=\frac{2189}{1600}|W_{ij}|,\qquad
\gamma_j=\frac12-\frac{2189}{1600}\sum_i|W_{ij}|.
\]

基础 readiness 比较块要求 `gamma_j >= 1/10`，等价于每列 `sum_i |W_ij| <= 640/2189`。实现把实际 F64 权重转成精确有理数验收；超预算整列径向缩放后，对舍入远离零的项用 `nextafter` 向零调整，再验收最终存储值。它不是欧氏最近投影。编辑偏移界也以实际新旧权重和 bias 的精确差计算。[G1–G3]

本次从 [G3] 重新计数 **965/965** 条 `passed=true`，核对模型、资格脚本及协议的 3 个 SHA256 全部匹配固定新 main；没有重新执行这 965 项。原记录含 mp80、原 HX AD、密度积分、极端权重、行列方向负控。错误行和门给出正余量 `0.226375`，正确列门却拒绝该例，方向负控有实物证据。

以下仍开放：

- `1/10` 是 readiness 比较块余量，不能写成完整连续记忆系统的收缩率。[G2] 引用 `MEMORY_FEEDBACK_ZH.md`，但固定 `07111` 树的 `research/`、`tools/hcsn/` 中不存在该文件或同名 memory-feedback 模块；该联合门不能依据此引用认定已交付。
- Colab 文本模块采用原始卷积 `q'=-lambda*q+z`，不是单位 DC 增益低通 `q'=lambda*(R-q)`；其源代码也没有调用上述 HX 反馈准入器。两项进展目前是分开的实现。
- 该门约束特定输入图、固定金融参数下的动力学变化；没有证明任意神经参数、语义保持、任务收益或全部浮点求值的统一误差界。保护子空间、历史 parent 预算、列预算及编辑偏移必须联合处理；事后径向缩放不自动保留前一步的保护约束或最优性。[G1–G2, W3]

## 2. 新增真实学习结果：接线成立，质量优势未成立

[L1–L3] 的实际模型宽度为 8，固定完整 HX 通道与金融边界，经 opposed renewal 接 111 个正 theta 模式，再读出 256 类字节概率。可训练对象是 byte embedding 与 head；金融参数、正谱和模式速率固定。模型显式携带 `z,a,q_j`；记忆采用 token 边界后端点的零阶保持组合，不是同时耦合连续级联的精确解。

保存结果的 **13 类资格均通过**，包含真实前缀中间梯度、完整/分段 logits、状态与参数梯度比较。自然字节两次端到端训练的首步 embedding 梯度平方 L2 为 `1.1279714e-4 / 1.0746565e-4`，选中 checkpoint 的 embedding 变化平方 L2 为 **36.8690004 / 34.8574222**。这足以排除“只有 wrapper 可导而没有真实输入更新”的旧描述。[L2]

同一固定训练池，seed 为 30301 / 30302；下表均为测试 NLL，越低越好：

| 方法 | 30301 | 30302 | 实际解释 |
|---|---:|---:|---|
| 固定特征直接投影读出 | 4.769873 | 4.752126 | 同平方目标拟合更好，概率质量差 |
| 同 MSE 的 head BP | 4.785757 | 4.781318 | 不能与 CE 混为同目标 |
| 固定特征 head CE BP | 2.783355 | 2.787990 | 明显优于上述 MSE 两臂 |
| embedding + head CE BP | 2.713810 | 2.703525 | 实际端到端更新改善 NLL，ECE 未同步改善 |
| 相同训练池 bigram | 2.377333 | 同一个计数模型 | 优于全部 HCSN 臂 |

直接解的真实目标最大残差为 `9.114439 / 8.972210`，两者 `consistent_at_tolerance=false`。直接解训练 MSE 优于同损失 BP，但把单个硬标签的平滑 log 概率回归后再 softmax，并不等于恢复真实条件概率；[L4] 明确给出了目标/link 失配的推导。不能据这些记录宣称通用无需 BP 学习、语义参数反演或优于现存 agent。

边界与成本也必须带入主报告：512 个 32-byte 窗口共 16,384 个目标槽位，可能重叠；测试章已被其他架构实验观察，且每窗口重置状态。只有两 seed；没有新独立语料、长上下文或多模态质量证据。直接求解自身 `0.433819 / 0.280152s`，同 MSE BP 更新 `0.421682 / 0.433816s`，并非两个 seed 都更快。科学脚本主体 `39.7816s`，含资格 driver `51.2689s`，CPU 单线程、峰值 RSS `658616 KiB`。[L1–L2]

执行来源是既有 HeptaRuntime Colab request `hcsn-hx-theta-byte-20261230-r2-v1`、adapter job `2ca7290c-5989-4f9e-8f2d-43acd9e393f7`。执行收据有 `exit_code=0`、远端 `succeeded`；收集收据有 `COLLECTED`、`release.phase=released`。本次核对 [L2] 声明的 **13 个源码 SHA256 全部与固定 `07111` 一致**。`SAVED_RESULT_REVIEW.json` 的 2698 项是先前保存记录核对，不是 2698 次训练，本轮没有重复运行它。[L5–L6]

## 3. WSP 增量主要增加了可达性结论

原 92 臂与完整 parent 球 24 臂的结果文件已经存在于旧基线 `2b5907`；新报告再次整理它们，不能计作这 9 个提交新运行的 116 臂。

本增量真正新增 [W1–W2]：对缓存的实际 `scorer.1→GELU→scorer.3` 重算 child/parent PRICE 下游，二者基线均过预声明门。随后在固定 encoder、四行编辑支持、原 parent 每层 `0.005` / global `0.0025` 预算下，联合 W1+head 的实数可达上界排除 **31/31** 个错误行。粗界最小 margin/bound=`5.555807811`，细化界=`36.317136391`；本次独立重新聚合全部 31 行，四种范围的汇总均与保存结果相同，执行源码与声明协议哈希匹配。

这说明该受限分支的失败不能只归因于优化器没训练够。按预声明条件，没有追加训练；结果明确记录 `weights_edited=false`、`new_observations=0`、`encoder_forwards=0`、`ACT_evaluated=false`、`NDU_or_return_improvement_proved=false`。它不是原生 F32 全域误差证明，也不排除改变 encoder、支持集或预算后的能力。

OMS 增量检查记录旧审计 extent 后新增字节与记录均为 0，没有新增 broker 请求或权威终态，E5 不能由此闭合。[W4] 原生 WSP 合同也明确：隔离 Python adapter 写回、HIA 数值核、Runtime journal 是分开的证据；需要同一实际候选通过完整原生路由及故障恢复，才能称原生闭环。[W5]

## 4. 对七类细胞及下一步的直接影响

以下是工程映射建议，不是新增实验已经实例化七类细胞的声明。

| Family | 本增量可复用的进展 | 下一项仍需验证 |
|---|---|---|
| Perception | 真实 byte embedding→有界 HX 坐标图已有更新 | 多模态观测、实际来源契约与统一 Cell 接入 |
| Memory | theta 模式状态携带、前缀梯度和分段一致性已有记录 | 完整反馈记忆门、长上下文任务收益与目标 dtype |
| Prediction | 实际下一字节训练、多个真实质量指标 | 独立未见任务及同质量成本；目前未胜同池 bigram |
| Control | 实际 HX 列预算、编辑 hazard 偏移可成为候选门 | 联合状态/策略/NDU 的有效映射与收益方向 |
| Action | 本增量没有新的七类细胞外部动作执行证据 | 同候选原生执行、未知终态恢复及相应真实输入 |
| Verification | 明确协议、负控、最终参数准入与保存记录 | 将相同模型/候选/状态身份绑定到 HIA native 路由 |
| Learning | 实际 CE 更新与直接读出对照，不再只有局部导数资格 | 持续学习、保留能力、更新规则本身改善的等预算对照 |

下一步应复用现有 HX 准入器，先补齐适用于实际记忆归一化和状态域的联合条件；将候选实际字节、保护子空间、parent 已消耗预算及全域 hazard 偏移绑定为同一验收对象。随后将已验证的小模型接入现有 typed Cell/Worker/HIA 路由，以同一候选做执行与恢复资格，并在预先冻结的独立任务上比较质量与完整成本。上述增量支持这条具体接入路线；没有证据要求因此重写全部框架，也没有闭合 RSI 的自改进评价与长期能力保持问题。

## 5. 固定来源与本次核对范围

下列链接全部固定到 `07111fcb2be4c72dd75695acb45d32dd5958f318`。本次只读解析、哈希核对和汇总重算；未访问私有 checkpoint 原件、重跑科学实验或取得新 HIA 资格。

- **G1**：[HX admission model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/tools/hcsn/hx_feedback_admission_20261229_r2/model.py)，SHA256 `3a9e9b30dd006030c8cc89b680acd5b01426cbab2679bfcb38f09a14ee1594b2`。
- **G2**：[HX_FEEDBACK_ADMISSION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/research/hcsn_continuation_20261229_r2/HX_FEEDBACK_ADMISSION_ZH.md)，尤其第 2 节对联合记忆的限制与缺失文件引用。
- **G3**：[RESULTS.local.v1.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/tools/hcsn/hx_feedback_admission_20261229_r2/RESULTS.local.v1.json)，SHA256 `e59c0e1972188e77512380460e254bf70494de949539dea3a7567876ae011863`；记录 `checks`、`source_sha256`、`wrong_row_control`。
- **L1**：[集成 PROTOCOL.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/tools/hcsn/integrated_operator_20261229_r2/PROTOCOL.json)。
- **L2**：[RESULTS.colab.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/tools/hcsn/integrated_operator_20261229_r2/RESULTS.colab.json)，SHA256 `1c5c743db276ece08514318c64e78117437b67bf0e1c69f873cd4c91e94f3773`；记录 `qualification.checks`、`results.runs`、`results.same_pool_bigram`。
- **L3**：[集成 model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/tools/hcsn/integrated_operator_20261229_r2/model.py)，SHA256 `ea541d6f86582b2484487cbc3326b5262bb4c95228a4d1313e95214715c9d239`。
- **L4**：[INTEGRATION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/research/hcsn_continuation_20261229_r2/INTEGRATION_ZH.md)，含 log-label 回归与 softmax link 的条件期望推导。
- **L5**：[执行 EXECUTION.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/tools/hcsn/integrated_operator_20261229_r2/receipts/EXECUTION.json)、[收集 COLLECT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/tools/hcsn/integrated_operator_20261229_r2/receipts/COLLECT.json)。
- **L6**：[SAVED_RESULT_REVIEW.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/tools/hcsn/integrated_operator_20261229_r2/SAVED_RESULT_REVIEW.json)。
- **W1**：[表示可达性 RESULT.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/research/wsp_checkpoint_bridge_20261229_c072/checkpoint_ablation/representation_reachability/RESULT.public.json)，SHA256 `01b605cc6023ae72e01b4c2c9ee4979a300990fc034117b538d685c1d2f3d757`；记录 `per_wrong_row`、`summaries`、`input_hashes`。
- **W2**：[REPRESENTATION_REACHABILITY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/research/wsp_checkpoint_bridge_20261229_c072/checkpoint_ablation/representation_reachability/REPRESENTATION_REACHABILITY_ZH.md)。
- **W3**：[HCSN_CONTRACTION_BRIDGE_REVIEW_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/research/wsp_checkpoint_bridge_20261229_c072/HCSN_CONTRACTION_BRIDGE_REVIEW_ZH.md)，尤其第 4 节的约束交集及第 7 节 HIA 所需身份与最终写回验证。
- **W4**：[OMS_APPEND_CHECK.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/research/wsp_checkpoint_bridge_20261229_c072/checkpoint_ablation/OMS_APPEND_CHECK.public.json)。
- **W5**：[WSP_IMPLEMENTATION_CONTRACT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07111fcb2be4c72dd75695acb45d32dd5958f318/research/wsp_checkpoint_bridge_20261229_c072/WSP_IMPLEMENTATION_CONTRACT_ZH.md)。
