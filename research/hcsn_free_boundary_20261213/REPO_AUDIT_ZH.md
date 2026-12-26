# hepta-private-ci 仓库与 HCSN 研究现状审计

审计日期：2026-12-13（America/New_York）。主线基准：`e76b324a27d8fdb4a3aeddbf2794123c860c48d5`。本报告是本轮工作开始时的证据盘点，不将同时进行的代码修复、实验或后续提交预先计为通过。

## 1. 判断

项目已经有实质实现：He–Xiong 解析定价与导数、原生 Rust 连续 QVI 推理、真实训练检查点、连续双通道网络、可反传隐式积分、固定特征权重编辑，以及比主线 R22 更新的研究分支。因此，把现状描述成“只有概念、没有训练”不成立；把主线 R22 当成整个项目的最新研究终点也不成立。

另一方面，现有证据不能支持“已获得普遍优于 Transformer 的全模态大模型”“解析解已替代所有 BP”“所有 blocker 已闭合”。所选最新研究分支的 54 项登记中，32 项为限定通过、16 项为部分、3 项为反例与条件解、3 项开放。本轮重新解析了 CSV，确认这些数量。**限定通过表示原命题被限定到给定物理核、参数域、协议、读出或数据；它不等于用户原始的无条件目标已完成。** [最新问题登记](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/audit/issues.csv)

真正需要推进的是：把研究线收敛为可重现、接口一致的模型版本；验证较新双贴合工作点的原生数值与训练链；在未反复使用的任务上建立相对于强泄漏、SSM、注意力与简单核方法的质量—时间收益；确认当前云端执行和实际资源计量。论文解析结构提供了可研究的归纳偏置和局部求解器，并不自动提供这些结论。

## 2. 本轮覆盖范围与证据等级

主线完整枚举 **12,548 条 tracked paths**；远端完整列出 **5,795 个 heads**。主线根目录数量为 codex-rs 10,329、qualification 689、tools 489、docs 244、scripts 190、.github 159、sdk 118、apps 93、experiments 37，其余见 `audit_scope.json`。全仓以 Rust 为主，6,834 个 .rs 文件，另有 532 个 .py、621 个 .md。

本轮读取、保存并对 Git blob 校验了主线 **45 个**关键源码/文档以及所选研究分支 **18 个**源码/结果/登记文件。对五条较新研究线的相关子树分别枚举 853、1,075、352、83、654 个条目；对第六条 November QVI 研究线只查目录与来源线索。子树条目包括目录，不能相加当作已深读文件数。

这属于**全仓清单覆盖、关键实现深读和研究证据追踪**；没有逐行审查 12,548 个文件，没有语义审查 5,795 个分支，没有在本审计子任务中重新执行历史 GPU 训练、全部证明脚本或全仓构建。下文的“历史报告通过”与“本轮独立枚举、读取、计数、核对”明确区分。各文件的 commit、Git blob SHA、SHA-256、字节数和 URL 已写入 `audit_scope.json`；原始快照副本也有独立 manifest。

所选研究来源：

| 研究线 | 固定提交 | 本轮关注内容 |
|---|---|---|
| main | `e76b324a27d8fdb4a3aeddbf2794123c860c48d5` | 原生实现、旧实验、导出与复现入口、CI |
| rollover-flow Dec12 | `1936e7e39c4f7ad82e2cb064086b5a04b290747d` | 双贴合动力学、任务结果、54 项登记、直接编辑反例 |
| continuous-flow Dec09 | `c405650b4e45fee90ad2198a35421283e91b792a` | 定价 V4、完整导数/历史研究、同目标头优化 |
| continuation Dec08 | `c3a090dc05ece8a6c821cd9fc39fd489ec33d38b` | 连续边界研究、QVI 导出器与 NumPy oracle |
| validation Dec07 | `efba60cdf5e2fb1ed41c0597e023381f349b017a` | 权重编辑、任务比较、结论边界 |
| implicit-control Dec08 | `a5522589982f1095925d4029b3dc20fbdf97f6a5` | QVI 训练资产、目标轨迹编译、锚定训练 |
| qvi-ndu-av Nov22 | `419cc6fba3ce7f1cdde6b96bbf92bc3e324c0560` | 目录级来源核查，未深读全部归档 |

这是有证据的选样，不声称 Dec12 是 5,795 条分支中经全面比较后确定的唯一最新版本。其他分支、未读取归档、完整 CI 及生产运行不在本轮语义覆盖内。

## 3. 主线已经实现什么

| 模块 | 已实现内容 | 必须保留的边界 |
|---|---|---|
| R11 `numerics/kernel.py` | HX Eq. 8/9/12/A5/A7；边界、债务、权益、风险及前向自动微分；近界 ODE 十阶 Taylor 与 C2 拼接 | 默认区风险延拓仍可非 C1；混合精度内部使用 F64；不是全域 FP32 保证 |
| R22 `native_value_channels.../channels.rs` | Rust 双数，9 个物理参数加 log-distance，共 10 个方向、5 个输出；erfc 正态 CDF 与稳定积分 | 基准源第 161 行只接受 `x∈[0.005,0.6]`；有限参数盒，不覆盖近界与任意工作点 |
| `hepta-neuron/src/hcsn_qvi.rs` | 166 参数、8 cells、40 个活动格点、8 个年龄槽；连续边界交换；真实原生 forward | 固定物理参数；分布推进是显式 Euler 与年龄队列，不是整体闭式 O(1) 神经网络 |
| QVI trained fixtures | 真实 Colab 训练的 raw/anchored 检查点，Torch/NumPy/Rust 对照身份 | 1,495 条 training-only development 样本；不是官方测试集、生产准入或全模态训练 |
| `hcsn_pen_phase.rs` | 24-cell PenDigits 轨迹模型及原生推理 | F32 累积顺序差异存在；少量冻结回归样本不等于全部数据误差上界 |
| `weight_edit.rs` | 对冻结 affine head 做带秩、残差与信任范围检查的最小范数编辑 | 仅保证给定约束；不保证未提供的知识、更新后的特征或未知任务 |
| `multimodal_stem.rs` / `shared_encoder.rs` | Q24 模态投影、缺失 mask、共享编码器接口 | 接口接通不等于端到端学习原始全模态表征 |
| `hcsn_taskflow.rs` | 研究任务生命周期与外部执行监督 | 不是神经张量图或自动采纳实验产物的证明 |

源码锚点：[R11 的已存在近界方法，L1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py#L1)，[R22 输入域，L161](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/tools/hcsn/native_value_channels_r22_20261102/channels.rs#L161)，[QVI 分布推进，L482](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/hcsn_qvi.rs#L482)，[权重编辑契约，L1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/weight_edit.rs#L1)，[QVI fixture 范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/fixtures/hcsn_qvi/README.md)。

需要修正一个容易误读的字段：`TRAINED_EXPORT.json` 的 `training_executed:false` 说明这次**导出步骤**没有重新训练，不能据此否认源检查点曾经训练。raw 与 anchored 在该开发样本上的记录分别为 1,135/1,495 与 1,357/1,495；不能把锚定后的开发集提高包装成独立测试泛化。原生实现中的 `MU=-0.5`、`SIGMA=0.25` 等常数以及年龄推进规则，也要与后来的 HX 双贴合振荡器分开命名。

仓库根 README/readiness 文档明确限制“静态文档证据”向“运行与生产就绪”的外推。STATUS 的 planned/source_implemented/execution_pending 等标签是契约成熟度，不意味着仓库里不存在研究实现。[主线状态说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/docs/STATUS.md)

## 4. 较新研究已经推进到哪里

### 4.1 原金融解析核与神经动力学的关系

Dec12 使用 `x=log(V/B)`、慢恢复态 `h`，以权益归一化值 `A=E/B` 和总债压力 `R=1-M/M∞` 构造 `K=1+cA/(1+A)`，再定义

```text
dx/dt = -K(x)(x-b) - g R(x) + h + u
dh/dt = epsilon (g R(x) - h)
```

价格函数来自金融模型；慢恢复、反馈、驱动、时间协议及神经解释是新增设计。原 first-passage risk 不是可以随意指定并自动满足 smooth-pasting 的独立 vanilla put。Dec12 为总债与清算价值增加相切约束，联立求回收率与边界，工作点 `B=57.825647061334`、`alpha=0.939617135566`。这一条件一般不能与任意外生回收率同时成立。[Dec12 模型与双贴合工作点，L19](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/README.md#L19)

**工程上最直接的遗漏：该 alpha 不在主线 R22 的 [0.59,0.61] 参数盒里。** 因而即使补上 R22 的 `x<0.005`，也不能宣布已经覆盖 Dec12 新模型的全部数值域。应明确不同模型版本与参数域，分别验证，再讨论合并。

Dec09 V4 已有 80 位高精度原闭式 resolvent oracle；138 个样例、1,242 个参数导数比较通过，主样本归一化价格误差最大约 9.35e-12、参数误差 1.70e-9，保留 17 个真实负 continuation 值。这是**历史标量参考质量证据**，不是原生 Rust/HIA/GPU 性能证明。R11 已存在十阶 ODE Taylor，因此后续 R22 近界移植应标为能力回迁和数值缺口修复。[V4 数值记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/evidence/hx_price_gradient_v4_summary.json)

### 4.2 连续交换与 BP

Dec09 已记录真实 26 参数、两层 Torch 网络的 816 个 Jacobian 比较、96 个独立 block 比较、9,918 个不变量检查；物理核固定。Dec12 又把隐式中点的隐函数导数用于真实字节预测训练。它们足以支持“在规定条件下，连续边界/报价网络可以用 BP”，无需把 step 函数当成唯一神经消息载体。[Dec09 blocker B17](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/evidence/BLOCKER_REGISTER.json#L134)

仍须保留横穿、局部事件次序固定、可逆隐式 Jacobian、释放保序等条件。已有研究同时给出任意零延迟正反馈的多解反例，以及任意有限矩无法精确闭合任意年龄分布的反例。持续发放需要动力系统条件；一次过阈、价值相切或连续消息本身不能推出稳定脉冲周期。1024 层传波成功也可能依赖补源、时延对齐和额外参考信号，不能直接解释为 1024 层语义计算收益。[Dec12 条件与反例登记](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/audit/issues.csv)

## 5. 真实任务与性能：正结果和负结果必须一起保留

下表均为固定 Dec12 分支的**历史实验记录**，本审计没有重新训练。字节任务表中的比较处在同一行实验口径，不能跨行把不同预算的秒数比较。

| 同组比较 | 已记录结果 | 能支持的判断 |
|---|---|---|
| 手写数字，五种子 | HX 95.39%，LIF 90.83%，小 Transformer 97.00%，tanh 97.06%，去风险 95.44% | 比该 LIF 强；金融风险通道未显示独有收益 |
| 音视频四分类 | HX 55.48%，LIF 52.70%，小 Transformer 56.00%，tanh 57.07%，去风险 56.30% | 小任务可训练；不能声称整体超越注意力 |
| 字节预测，1,179,648 参数、512 字节上下文 | HX+attention 1.978183 bit/byte、5.295 秒；双层 attention 2.072797、6.387 秒；leak+attention 1.921740、5.142 秒 | 混合结构有价值；同规模强泄漏混合更好且稍快 |
| 同上显式工作张量 | HX 混合 210.14 MiB；attention 267.01；leak 混合 210.01 | 对该实现有存储差异；不是整机峰值、能耗或 FlashAttention 比较 |
| 四个配对种子、1,200 步、同一重接表 | 隐式 2.4015027 bit/byte、6.629 秒；显式 2.4156179、4.676 秒 | 隐式略改善质量但慢约 42%；解析/隐式不自动更快 |
| 新的 17 个文件，470,016 目标字节 | 等文件 HX 2.02753，attention 2.04747，LIF 2.20801，leak 2.03037，去风险 2.01651 | HX 与 leak 差距很小，去风险更好；按字节加权排名又变 |
| 同一权重评 34 个模块 | HX 2.18175，去风险 2.18258，leak 2.18788，attention 2.19160，LIF 2.36593 | 更换测试面板即可改变若干排名 |
| 音视频 64 演员四折、按人平均 | 未压缩 72.99%，75 字节 HX 68.56%，整数差分 70.27% | 可做受带宽限制通信；未证独有压缩优势 |

依据：[模型小任务表，L61](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/README.md#L61)，[尺寸原始 CSV](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/sequence/sizes.csv)，[积分器原始 CSV](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/sequence/root.csv)，[新文件、双面板与音视频，L134](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/RESULTS.md#L134)。本轮独立解析了两个原始 CSV，确认表中数值。

最新记录累计 630 次小型 GPU fits，包含 382 次原训练、92 次新文件复跑、92 次同权重双面板训练与 64 次重现检查。它们涉及重放、相同语料和消融，不能作为 630 个独立样本。最大已列规模约 118 万参数，当前证据没有原始全模态大模型预训练，没有跨设备能耗胜出，没有独占设备峰值功率测量。GPU 是 RTX 4060；注意力对照也不是所有现代高效 attention 实现。[重复性与范围，L138](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/RESULTS.md#L138)

更早主线 R12 的 IID/OOD 效用差区间均跨零，保守成本门未过；R19 在相反或延迟生成机制下出现负迁移。它们不能否定后来的全部改进，但必须作为分布外和强基线设计依据保留。[R12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/tools/hcsn/unified_cell_r12_20261031/REPORT_ZH.md)，[R19](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/experiments/hcsn_unknown_generator_r19_20261101/REPORT_ZH.md)

## 6. 直接编辑能替代哪些 BP，不能替代哪些

主线编辑器确实求解 `A delta^T=R`，通过两次正交化的 row QR 得到可行时的最小 Frobenius 范数更新。约束上限为 256 特征、16 输出、512 行，含数值秩和残差门。这个结构适合冻结特征上的局部纠错、保持行、线性读出编译。新表征从标签中如何发现、深层状态如何变化、未列出的旧知识如何保持，仍是另外的问题。[源码 L1 与 L21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/codex-rs/hepta-neuron/src/weight_edit.rs#L1)

Dec09 对固定特征同一 CE 目标做 24 对、48 次收敛拟合，显式解析梯度 Newton-CG 相对 Torch backward 的 CPU 时间比 B/A 几何均值为 1.12004628；B 臂有 264 次真实 backward，A 臂为零。该测量有价值，但包含 NumPy/Torch 实现差异，使用共享 Linux 主机，不是全网训练节省 12% 的测量。[配对报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c405650b4e45fee90ad2198a35421283e91b792a/qualification/hcsn_continuous_flow_20261209/evidence/PAIRED_SCIENTIFIC_SUMMARY_SANITIZED.md)

Dec12 的更直接检验揭示了关键 blocker：

- 47 次整步编辑提议中，20 次在旧码上改善、重新编码后退化。
- 相同短预算 48 字节方案，直接写入 1.212 秒、345 条正确；16 步 BP 为 1.072 秒、356 条正确。
- 通过“每行只激活一个原型”把 CE 化为可直接求解的分组问题，75 个配置达标，但数字/音视频/动作准确率为 91.39%/53.37%/79.06%，普通头同组梯度法为 96.06%/62.59%/92.94%。
- 真实 QVI 局部硬插值可纠正指定 60/60 条，但留出从 93.11% 降至 86.76%；带保护的追加只纠正 38/60 条，却保留 93.51% 留出质量。

这些不是“尚未写好某个优化器”的单一工程缺陷，而是固定特征、可解目标和重编码之间的模型选择问题。可用的路线是可证明的局部解、变分/隐式求导、受保护编辑与端到端训练共同存在；不能把较新权重编辑论文的局部能力当作从零预训练的普遍替代。此报告也不把仓库引用论文等同于已经复现论文的大模型实验。[直接重编码对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/directgate/README.md#L62)，[CE 模型限制与结果，L171](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/RESULTS.md#L171)，[真实编辑的留出回退，L78](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/README.md#L78)

## 7. HIA、生产接入与复现

HIA 在这套构建中已有明确位置：把有限的量化通信与比较决策降到整数核，验证状态机、定点算术、消息表示和执行证据。Dec12 的 HIA 核主要是比较器/传输决策与独立 ELF 翻译核验，不能据此宣称 HIA 已执行全部浮点 HX 定价、GPU 训练或生产 BP。可选 Rust 编码器、报价接收器与复用槽有历史 307 项通过记录，但需要显式调用，未替换主线默认模型或上线服务。[运行时与 HIA 范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/audit/issues.csv)

主线的 QVI README 提到独立 exporter bundle。全 main tree 确实没有 `build_golden.py` 或 `export_trained.py`，但本轮已在 Dec08 continuation 分支找到并保存原脚本及 NumPy oracle。**结论应是“未汇入 main、复现入口未直接连接”，不是“源训练/导出代码丢失”。**

恢复位置为：

```text
commit c3a090dc05ece8a6c821cd9fc39fd489ec33d38b
research/hcsn_continuous_boundary/audit/native_continuation/hcsn_qvi_native/
    export_trained.py
    build_golden.py
    fixtures/numpy_oracle.py
```

[导出器源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/audit/native_continuation/hcsn_qvi_native/export_trained.py)。训练资产还出现在 implicit-control 分支的归档树，尚未在本审计中重新训练。

另有独立的主线入口问题：R19 campaign 导入的 `experiments/hcsn_unknown_generator_r18_20261101`，continuous-task audit 导入的 `tools/hcsn/continuous_task_r18_20261101`，以及 native-kernel 路线依赖的 `tools/hcsn/addressed_decision_r15_20261101` 不在此 main 的完整 tree 中。历史 pinned checkout 或显式恢复可能复现原结果，但不能让新用户在当前 checkout 上盲目运行并声称入口完整。应提供隔离历史恢复、明确依赖 manifest 或将必要最小代码迁入；不能依靠环境中偶然存在的旧目录。[R19 import，L16](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/experiments/hcsn_unknown_generator_r19_20261101/campaign.py#L16)，[continuous-task import，L20](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e76b324a27d8fdb4a3aeddbf2794123c860c48d5/tools/hcsn/continuous_task_r19_20261101/audit.py#L20)

本轮观察主线受保护，GitHub blocking-ci run `49186249456` 有多项通过，包括 scope、codespell、blob size、Python SDK、contract gate、Windows native、cargo deny、build/test 等；另有 queued/in_progress 作业。没有观察到完整最终全绿矩阵，因此不能报告全仓 CI 已通过，也不能把排队当失败。此状态是观测时刻的快照，后续必须重新查询。[该次 CI](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49186249456)

本轮随后完成了 [隔离恢复入口](REPLAY_RECOVERY_ZH.md)：三个历史输入清单共同固定的 18 个依赖中，16 个缺少 main 路径，另两个只是末尾换行不同。新增离线缓存、精确 manifest 和默认只读的恢复工具，在新目录恢复固定字节。unknown-generator 的 175 个档案原本就在三个 transport part 中，已经完整核验 97 个内容对象；不能把未物化路径误写成证据丢失。恢复后 7 个冻结/发布绑定匹配、六模块导入与四个 `--help` 通过；原 continuous confirmation/followup 的两个 `false` 保持不变。历史 native 编译器绝对路径仍缺失，原科学 campaign 未重跑，所以这里闭合的是依赖及档案准备，未宣称全部历史执行环境已重建。

根 `AGENTS.md` 已读取：研究放 research/ 合适；Python 3、不引入 future imports；Rust 使用项目的 just fmt 与针对性 just test；小步修改与实测，不能拿静态 readiness 充当生产证据。所查 research、tools/hcsn、hepta-neuron 路径没有更具体的 AGENTS。审计文档没有触发需要额外用户确认的规则。

## 8. 面向原目标的剩余工作与闭合标准

随后补做了 [入口与工程集成审计](INTEGRATION_AUDIT_ZH.md)，对主线和最新快照的完整路径清单、39 份关键文件及六条调用链留存身份。主线已有真实 Rust 构建、Agentd 的 Pen 模型数值预测、任务回执接口和工程 CI；不能概括为只有研究脚本。另一方面，默认 bootstrap 为 None、actor 需显式装配，HCSN worker 到候选及消费者的默认闭环尚无本次源码证据。PD01、QVI、Rollover encoder 与本轮 contact 算子分别记账，未审查外部已安装产品的运行配置，也未把历史测试数量当作本轮新执行结果。

| 缺口 | 已有进展 | 能够闭合该缺口的证据 |
|---|---|---|
| 统一模型身份 | 原金融核、QVI、PEN、双贴合 oscillator、隐式训练体均存在 | 固定版本的状态/参数/读出/重置/积分器 schema；每个 checkpoint 与代码、数据、算术模式绑定 |
| 原生定价与完整参数域 | R11 近界、Dec09 V4 参考、R22 原生局部域 | 覆盖所选新模型实际 alpha 与边界邻域的独立高精度误差/导数验证；不能只扩大 assert |
| 全网络学习收益 | 小任务、字节预测、受带宽通信已训练 | 预先固定的新数据、强泄漏/SSM/现代注意力对照、配对随机种子、含前端的同质量首达时间 |
| BP 替代边界 | 冻结特征、目标轨迹、部分凸子问题直接解 | 新表示学习与重编码成本纳入；质量不降的全流程时间收益；目前已有普遍替代反例 |
| 大模型与全模态 | 最大约 118 万参数、小型 GPU 训练 | 原始多模态数据、明确规模曲线、资源预算与公平质量/成本测量；不能用模态接口代替 |
| HIA 作用域 | 定点接口、有限比较与消息验证 | 明确需要执行的算子、实际执行后端、端到端数值身份；推理/训练/翻译验证分别记账 |
| main 可复现性 | exporter 源码已找回，历史依赖可追溯 | 新环境按唯一入口从 pinned source 到样本产物完整重现，缺依赖即明确失败 |
| 云端完整性 | 旧报告有 Colab/Kaggle 未决请求记录 | 本轮资源状态、请求 ID、分配/提交/执行/产物哈希闭环；历史未知状态不当成新成功 |
| 运行与发布 | 可选原生组件、历史针对性测试 | 新提交的针对性测试与 CI 结果、默认路径/产品采用范围明确 |
| 连续研究时长 | 旧登记明确未完成 20 小时主动研究 | 实际研究活动及证据累计；后台睡眠、长实验或续研定时器不替代主动推导与实验 |

最后三项开放登记为 B16（全模态/规模/能耗）、N05（云执行完整性）、N06（持续研究时长）；另外 16 项“部分”仍需要按原目标保留为未完整闭合。任意正反馈全局正则、任意有限矩精确闭合等已有反例的问题，应以反例和正确条件结束该命题，不能不断增加实验后改称无条件通过。工程 blocker 可以修复，科学优势必须由新的证据建立。
