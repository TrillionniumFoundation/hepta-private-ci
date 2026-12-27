# 已编辑 checkpoint 的运行接入与长期 MemoryRead 需求

本文保留首次设计与对应资格的技术说明；后续三档训练、完整 latent、冻结测试及新增角色的当前状态见 [HCSN_Stem_Architecture_Audit_20261227_ZH.md](HCSN_Stem_Architecture_Audit_20261227_ZH.md)。复现命令以 [源码 README](../../tools/hcsn/rsi_stem_20261227/README.md) 为准。

日期：2026-12-27。对应 `checkpoint_runtime.py`、`qualify_checkpoint_runtime.py`。当前实现装入实际经过权重编辑的三个数值头，将它们接到已实现的 `SharedStemSession`。它不改动冻结的 v1 model、trainer、data 或 campaign runner。

## 1. 加载的究竟是什么

加载器在同一打开的文件上计算 checkpoint SHA-256 并执行 `torch.load(..., weights_only=True)`，防止 `last.pt` 被原子替换时，校验的文件与加载的文件不是同一份。可由调用方传入预期 SHA。载入时还检查：

- 模型实际为 8 输入、drive4/prediction4/value1、parallel scan 的当前 profile。
- model/config 的实际运行源码 hash 与训练合同一致。
- dataset hash、train-only normalization、normalization digest 一致。
- 每个权重 tensor 的 dtype、有限性、形状、最终 hash 与 checkpoint 的净变化证据一致。
- 至少有一次 accepted edit，并且权重中确有 tensor 不同于初始化。
- 真实目标模型与 tiny qualification 明确区别；默认拒绝将 tiny artifact 当目标运行模型加载，资格时须明确使用 `--allow-qualification-checkpoint`。

模型使用 meta module 接收已存储 tensor，再移到指定设备，避免重复随机初始化一整个大模型。训练集 mean/std 直接从 checkpoint 读取，不在新输入或评价集重新拟合。effective weights、训练 source、运行桥 source、normalization、schema、units、generation 和执行 profile 都进入运行 binding。

这些摘要用于绑定实际字节和语义。Python loader 不替代真实 owner 的源授权、签名校验或 native admission。

## 2. 严格保留当前已经训练的能力边界

`SharedStemSession` 的显式共享投影头是实际训练的 `drive`，宽度 4。`prediction` 也为 4 维。两者按 Cell 的 Q24 数值规则导出；超出 [-8,8] 会拒绝这次结果，而且不会提交本 session 的时间或状态。这个四坐标表示属于相对 quote/spread 领域；不是通用文字、图像或多模态语义表示。

Value 正确按以下公式还原：

\[
\widehat V_{\rm USD}=\widehat V_{\rm normalized}\,\sigma_{\rm train,USD}+\mu_{\rm train,USD}.
\]

只有该 checkpoint 的训练分区确有终值标签、当前输入又有已知 selected side/action-known 时，才返回 `value.usd`；否则为 `None` 并说明缺少哪类支持。USD 浮点结果携带单位和 normalization 身份，不会把它错误塞进无单位的 Q24 [-8,8] Value 字段。

当前没有训练 action、uncertainty 或 confidence，因此运行输出明确为：

- `decision.status = abstain`。
- `action_proposal = None`。
- `uncertainty = None`。
- `confidence_ppm = None`。
- `calibration_status = unavailable`。

Value 仍是历史 IB PAPER selected-behavior 的未校准估计，不是已实现收益、反事实动作价值或全局 NDU。没有补造策略标签、概率或权限。

## 3. 源观测时间和执行时间分别处理

事件 envelope 保留 host monotonic/deadline；可另外传入 `observed_at_micros`。它们不是同一个时钟。回放历史 quote 时，源数据可能相隔十秒，而程序几毫秒就处理完；队列和执行间隔也不能当成市场观测间隔。

提供源 observed_at 后，桥会核查 raw `log1p_delta_seconds` 和 `age_seconds` 与源时间一致，并保留独立的 source frontier。资格程序特意让 dispatch clock 与历史 observed clock 不同，验证该区分确实存在。旧 core 的 sigmoid duration 仍为内部时钟，没有因为这项接入就变成已识别的现实动力学。

## 4. 浮点分块必须成为运行身份的一部分

默认实际运行固定为 batch=1、chunk=1、parallel scan、checkpoint 原始 dtype。profile 还保留 Torch/ROCm/CUDA 版本、设备、matmul precision、TF32 标志和 CPU threads。改变这些配置需要另一个经过量测的运行 profile；诊断代码可以测其他 profile，但不会把它们的后继状态导入固定运行 session。

已经在实际训练过的 CPU FP32 tiny checkpoint 上量测两个真实 24-event 窗口：

- 48 次运行输出均成功；两个末点 Value 的 USD 反归一化正确。
- 运行桥与相同 chunk=1 profile 的纯模型诊断输出误差为 0。
- chunk=1 与完整 24-event batched 输出的最大差达到 `2.384185791015625e-7`。
- 即使这个 FP32 例子，Q24 输出仍可差 **4 个整数单位**，并不逐位相等。

BF16 的具体误差必须用目标训练 checkpoint 在目标设备上量测。不能把实数域的扫描等价、FP64 核资格或本例 FP32 误差当成 BF16 的逐位保证。重复相同 profile 的相等性也仅报告实测结果，不自动推导对所有硬件/驱动的确定性承诺。

这对生产恢复的要求是：owner 应保留已提交的实际 Q24 读数、profile digest 和状态快照；同一 operation 的 replay 使用已提交回执。不得把更换 chunk 后的重新计算当作原回执的逐位恢复。

### 目标 checkpoint smoke 命令

在含已冻结 model/config 和本次新增桥文件的目录，用目标 Torch Python 执行：

```bash
python qualify_checkpoint_runtime.py \
  --checkpoint /home/alex/hcsn_stem49878/runs/0p1b_all_seed49878_v1/last.pt \
  --dataset /home/alex/hcsn_stem49878/data/stem_observed_combined_v3.npz \
  --device cuda --generation 1 --max-episodes 1 \
  --output /home/alex/hcsn_stem49878/runs/0p1b_all_seed49878_v1/runtime_qualification.json
```

这个命令加载完整 100M checkpoint，只量测一个真实 terminal 窗口及多个计算 profile，不启动训练。运行资格不授予发布或下单权限。

## 5. 默认短记忆的严格含义

冻结相同输入率时，当前单个 renewal 单元的两状态差满足：

\[
\|\delta s_{t+1}\|_\infty\le q(\Delta)\|\delta s_t\|_\infty,
\quad
q(\Delta)\le\max\{e^{-0.5\Delta},\,0.25+0.75e^{-0.75\Delta}\}.
\]

默认最小内部时长 0.05 给出 `q <= exp(-0.025) ≈ 0.975309912`。只对这项**同输入、单层状态差**上界而言，连续 28、120、185 次最短步，初态扰动上界分别降至初值的 1/2、5%、1% 以下。实际 learned duration 大于最小值时该单元的局部衰减还可能更快。

这些数字不是全网络的实测记忆长度。上层输入会受下层状态影响，dense residual 的增益也没有被这个局部证明控制，不能把该 q 乘到整个 RSI 系统上宣称全局收缩。它足以说明：把长期事实、任务承诺或可撤销证据仅寄托在局部占用状态中，缺少可靠的存储契约。

当前 recurrent state 每独立序列的 FP32 基础占用为 `2 × layers × width × 4 bytes`：100M 档 192 KiB、500M 档 480 KiB、1B 档 760 KiB。它不随序列历史长度增大；相应的代价是有限状态不能被当作任意历史的无损存储。4096 Cell 共享同一 invocation 的特征，不等于不同 principal/run 的私有状态可混用。

## 6. 明确的长期 MemoryRead 接入方案

### A. 短状态 owner

将 `(b,ready)`、逻辑序号、源 observed_at、host monotonic、normalization、weights generation 和 execution profile 一起作为 checkpoint schema。key 至少包含 principal/run/stream 与模型身份。权重变更后，不能直接把旧状态视为新模型的同语义状态；采用明确的状态映射或从 owner journal 重放，重新验收后切换。

需要闭合的接线是已有 native owner 的 admission、journal、checkpoint 和 replay，不应另建一套暗含权限的 Python 发布通道。当前研究桥仅持有进程内状态，尚未完成这项生产接线。

### B. 带来源的精确事件与事实存储

长期信息进入既有 MemoryRead/source-owner 路线，保留 source owner、scope、observed/latest-observable/finalized 时间、单位、revision、撤销/修订链、pending/censored/terminal 状态与使用权限。引用精确事实和 receipt，不要求小占用状态记住全部文本或真实执行细节。

当前四维 quote 表示适合领域数值比较，不能直接宣称可用于通用语义检索。首阶段按结构化 schema、instrument、episode、时间、source completeness 和 revision 检索；通用文本/图像检索需另有真实训练的前端与相关性监督。

### C. 多时间尺度状态作为可对照的补充

独立 `PhysicalMemoryBank` 可以提供明确秒制的快慢摘要，候选时间常数由实际任务时域决定，并与固定 persistence、精确历史检索比较。对保持值用上一事件 zero-order hold；对脉冲消息要另设事件响应。时间常数长会同时延长有效记忆与过时信息的保留。

这项 bank 不在当前冻结的 8 维 v1 core 内。增加输入列意味着新的 feature schema、normalization 和 checkpoint，必须重新训练/对照，不能在现有权重前静默拼接字段后继续叫同一个模型。

### D. 从可追溯记忆到权重编辑

只把有来源、可授权、已观测到目标的 replay 转成编辑候选。原始事实仍留在可修订存储；权重不是唯一事实副本。编辑后检查旧任务回放、时间外推、撤销/修订影响和实际资源成本，再由既有 owner 选择、发布或回滚。

目前固定 4 条训练 replay guard 是本轮优化门的一部分，不能代表所有角色和长期场景的 retention 证明。应增加跨时间、跨任务、相互冲突/撤销样本，独立未来窗口验收，再讨论全局 NDU 净收益。

### 必须用真实任务闭合的验收

在相同数据与计算预算下比较：当前 HCSN、只编辑头、固定 persistence、结构化精确 MemoryRead、MemoryRead 加 HCSN、可选多时间尺度摘要。量测未来预测、带单位的 Value 误差、检索来源正确性、修订/撤销遵守率、旧任务遗忘、跨 scope 隔离、实际延迟与内存。全局 RSI 稳定或净效用提升需要这些系统级证据，不能从单 cell 的 q 上界推断。
