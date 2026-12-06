# HCSN 实际跨 Cell 耦合与 Neural Circuit 因果审计

固定来源：`951e6f06b6b5a0595a3714df7767426f8e71c546`。只读输入：`/tmp/hcsn-input-67ad8f`。本轮读取源码、12 个标准化 FP32 模型、原始训练模型及保存的 feature 数组，重建初始化并实例化固定几何；**没有调用 `Network.forward`、没有拟合、没有生成数据、没有修改根任务已封存源码/候选/输出。** 原型检查命令耗时 0.563 秒。4 个直接源码文件和 12 个 FP32 模型的 SHA-256 在检查前后完全一致。

## 1. 关键结论

1. **跨 Cell 耦合是真实、稠密、非零的。** 12 个模型均有 `recurrent.shape=(8,24)`，192 个系数全部非零；其中 56 条跨 Cell 有向边对应 168 个系数，其余 24 个是 self-feedback。不存在“R 全零，所以删边数学无效”的退化。
2. **当前 12 个 FP32 候选使用固定随机 reservoir。** `input`、`bias`、`recurrent` 逐 bit 等于 `initialize(seed)` 一次量化到 FP32 的结果，隐藏训练步数为零。拟合的是标准化后的 25 参数 readout，外加 48 个训练统计量。
3. **旧 primary 训练确实更新过耦合，不能一概说从未训练。** 三个 HCSN 的 selected epoch 都是 80，`||R_selected-R_initial||₂` 分别为 6.433356、4.642660、8.058226。但这些模型仍是固定全连接 support；训练连接强度不等于学会增删通信边或形成新拓扑。
4. **尚无跨 Cell 通信的独立因果收益证据。** 原“去第二消息内容/置换 query”干预改的是全局外部输入。全部 Cell 都直接看见全部输入，最后 head 又读取全部 Cell 特征，所以成功完成原任务不要求 Cell 间存在通信。
5. **存在可严格证明的即时消息瓶颈。** 每 Cell 用 3 个特征概括 28 个状态；两个 refractory queue 位置具有相同消息。它们下一步行为不同，却不能由当前消息或当前最终 head 区分。这不等于整个动态网络只有 3 维，也不证明原任务的失败。

源码依据：[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/model.py)、[真实 FP32 backend](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py)、[标准化拟合入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/standardized_fp32_readout/run.py)。逐模型数值、权重初始化相等性和输入 hash 存在同目录 `CIRCUIT_CAUSAL_INSPECTION.json`。

## 2. 实际结构和解析约束

设第 i 个 Cell 的状态为 `s_i∈R²⁸`，三维摘要为 `m_i=Fᵀs_i`。对于概率模型，状态是 26 个 active nodes 加 2 个 refractory queue 值。每一时间步的原公式是：

\[
z_i=W_i x+b_i+\sum_{j=1}^{8}R_{ij}m_j,
\qquad u_i=30\tanh(z_i/30),
\qquad s_i^+=\Phi(s_i,u_i).
\]

`R_ij` 是 1×3 block；全部 Cell 接收相同五通道 `x=(a,mask_a,b,mask_b,query)`。最后将 8×3 特征拼接成 24 维，再标准化并线性读出。`Network32` 的完整 recurrence 在 FP32 执行；标准化和拟合 head 位于其外部，不能直接把标准化 head 交给 raw-feature `Network32.forward` 当成正确最终预测。

在上述实数公式的局部导数中，i≠j 时：

\[
\frac{\partial s_i^+}{\partial s_j}
=\frac{\partial\Phi_i}{\partial u_i}
\bigl(1-\tanh^2(z_i/30)\bigr)R_{ij}F^\top.
\]

这是 28×1 与 1×28 的乘积，**每个跨 Cell Jacobian block 的秩至多为 1**。整个单步耦合项可分解成 `D R_off blockdiag(Fᵀ)`，秩至多为 8。它说明各目标 Cell 每步只接受一个标量 drive，不是 28 维任意外部控制。它没有限制每 Cell 的本地动态总 Jacobian 为低秩，也不排除多时间步积累复杂信息。FP32 的离散舍入不应被当成具有同样普通微分的实数函数。

实际保存的 `R` 数值秩均为 8，`W` 数值秩均为 5。因此，不存在简单的全局输入矩阵降秩；“每 Cell 的单标量驱动”和“整个输入只剩一维”是两回事。三类概率模型的 `F` 在 simplex tangent 上秩为 3，27 个自由度中的至少 24 个方向在当前摘要里不可见，但可以在后续本地动力学中重新影响可见特征。

此外，`DELAY=2` 是本地 refractory reset 队列，不是 WAN 消息延迟。现有实现每步先读取全部 Cell 的同一时刻摘要，再同步更新全部状态；没有证明异步网络、掉线、陈旧消息或不同步 Cell 的容忍性。

## 3. 一个严格的信息混叠反例

对 HCSN、generic_rewards、generic_force，原特征矩阵的最后两行完全相同：

\[
F_{26,:}=F_{27,:}=(9.8,-0.6,-0.5).
\]

考虑概率单纯形上的两个状态 `s=e26` 和 `s'=e27`，即质量分别全在两个 queue 位置。它们的 `m` 相同，因此所有接收方在该步得到的消息相同，当前 affine head 的结果也相同。可是本地 step 中：

- `age[0]` 在本步注入 `reset`；
- `age[1]` 在本步移动到 `age[0]`。

所以两者下一状态不同：一个返回 active reset 分布，另一个仍留在 refractory queue。当前三维消息不能表达“下一步即将释放”与“还需等待”的区别。这个反例也可放在 simplex 内部，使用两个正分布 `s±ε(e26−e27)`，避免依赖边界状态。

这是观测映射的解析非单射性；没有断言上述两个完整状态都能被原 40-step 输入协议精确到达，也没有断言原 a/b 任务需要区分它们。若后继任务需要其他 Cell 提前一拍作决策，必须比较保留 age 差值/预测释放量的消息与当前三维摘要。增加消息字段会增加字节和接口成本，应明确预算，不能免费扩维。

## 4. 现有因果解释中的两个混淆

### 4.1 `generic_rewards` 不只改最终 readout

原协议将它描述为 reward/readout feature 对照，但相同 `features` 同时用于 `state@features` 的最终读出和每步 `y@recurrent.T` 的反馈。更换 F 后：

\[
\Delta z_i=\sum_j R_{ij}(F_{new}-F_{old})^\top s_j.
\]

因此即使 force、初始权重和状态更新公式相同，也同时改变耦合消息及后续 hidden trajectory。四架构整体比较仍有意义；不能把差异归因于“仅最终 readout reward 更好”。要隔离这种因果贡献，应明确分开 `F_message` 与 `F_readout`，做冻结其中一个的对照，而不能改完后沿用旧模型身份。

### 4.2 直接清零跨边还移除了常量 bias

概率模型特征包含固定 offset，初始状态又固定。首步的跨 Cell 信息完全是与样本无关的确定常量。原三个 HCSN 的初始跨边 drive 最大绝对值分别约 0.604、0.322、0.593；首步清零边就改变这些 bias，尚未删除任何关于 a/b 的 Cell 间信息。

更一般地，写成 `m_j=μ_j+(m_j−μ_j)`，其中 μ 只由训练轨迹确定。删除 `R_ij m_j` 同时删除 `R_ij μ_j`。至少应增加**以固定训练均值替换动态跨边消息**的干预，以分开常量基线与动态信息。冻结 head 下的删除/置换测试能证明模型是否依赖该通信，但性能下降仍不自动证明通信优于重新拟合的无通信对照。

## 5. 原任务为什么不能证明通信必要

原任务是先给 a，稍后给 b，再给 query，目标为 query=-1 时返回 a，query=+1 时返回 b。所有 Cell 都看见两段消息及 query，因此一个完全没有跨 Cell 通信的算法已经能精确解决任务：

\[
A^+=mask_a\,a+(1-mask_a)A,
\quad B^+=mask_b\,b+(1-mask_b)B,
\quad \widehat y=\tfrac{1-q}{2}A+\tfrac{1+q}{2}B.
\]

这不是声称当前固定 HCSN 参数能精确实现该公式；它严格说明**任务的信息分配本身不要求通信**。全局 readout 读取全部 Cell 又提供了另一条汇总通路。只看原 MSE 很低，不能区分共同输入驱动的平行滤波器、有效 reservoir 耦合和学习出的任务通信组织。

## 6. 最小后继试验：先测依赖，再测必要性和稀疏化

下述是待执行规格，不是已完成实验。保留根任务全部既有制品，在独立新目录冻结协议、代码、父模型 hash 和新结果。

### A. 不训练的原模型通信诊断

先只用三个 HCSN seed 和已存在的 128 train / 64 validation 数据，避免扩展成大实验。

1. 原 hidden forward 从训练轨迹取得每发送方的固定三维均值 μ；不使用 validation/test label 求均值。
2. 对四种条件执行同一 FP32 后端：原通信；仅移除跨边、保留 self-feedback；跨边消息替换为训练 μ；同一时间步跨 episode 固定置换发送方消息。后两种保持消息数量、形状与原权重，head、center、scale 全部冻结。
3. 原条件必须与已保存特征和最终标准化预测匹配；报告其他条件的 MSE、预测差、state 概率不变量和完整调用成本。置换是离线诊断，不能冒充在线可部署数据路径。
4. 原 64 validation 已用于旧候选选择，故这是观察结果后的诊断，不是新独立泛化结论。若原通信不优于这些干预，保留该负结果，不继续把原成功当通信有用的证据。

### B. 堵住信息旁路的通信任务

仍用 8 Cells、28 状态、40 steps、相同 a/b/query 分布，但建立显式的 per-Cell 输入视图：A source 只见 a，B source 只见 b，sink 只见 query；其他 Cell 看不到原始 a/b。最终 head **只读取 sink**，不能再次拼接所有 source features。输入路由和最终 readout 的变更必须是新版本合同。

这个设置给出无需训练就成立的负对照界：如果在读出截止时间前 B 到 sink 没有任何因果路径，b 与 sink 可见信息独立，且 `b∼Uniform[-1,1]`。query 两值等概率时，任意 predictor 的总体 MSE 至少为

\[
P(q=+1)\operatorname{Var}(b)=\tfrac12\cdot\tfrac13=\tfrac16,
\]

即使 a 已完全可知。如果两个 source 都无路径，界为 1/3。这个界要求排除输入广播、global head、label 泄漏和 deadline 后信息；它可直接暴露实现中的旁路。它是新任务的界，不能套在当前广播输入的旧实验上。

### C. 相同推理通信预算下比较固定图和数据选出的图

保留原 Cell 动态和固定权重，用显式 block mask 控制 `R_ij`，保留 self-feedback。最小比较为：无跨边；固定双向环；预先固定的随机图；训练数据选择的稀疏图；dense 原图作为额外成本参照。

双向环、随机图和选择图都限制为每 Cell 两条 incoming 跨边，共 16 条。选择图可先用有上限的逐边训练集消融分数取 top-2，明确这是数据驱动的离散图选择，不声称无搜索成本或连续拓扑涌现。每个最终 mask 都要重新从其训练 features 拟合相同 head、训练统计，并用相同预登记规则选择；不能沿用 dense head 的失配去贬低稀疏图。图搜索的全部尝试进入训练成本，固定/随机基线给相同总计算上限；若比较完整生命周期等成本，还需给它们同成本的候选搜索对照，不能只声明推理边数相等。

只在候选、均值、head 和测试种子均冻结后生成新测试。冻结后再做消息均值替换、置换、删关键路径。选择图应胜过同预算的固定/随机图，且正确消息的贡献应在这些干预中消失；否则不声称学出有用 Neural Circuit。

## 7. 通信预算能精确算到哪里

三维 FP32 消息是每条有向边 12 bytes。忽略报头、同步、重传及共享广播实现时，原 56 条跨边按逐边单播逻辑计为每步 672 bytes，40 步每 episode 为 26,880 bytes；16 边为 7,680 bytes，8 边单向环为 3,840 bytes。最终收集 24 features 还需另计 96 bytes；新 sink-only 合同则另定其读出成本。这些是逻辑 payload 预算，原 NumPy 程序没有实际网络传输，不能写成测得的网络带宽。

稀疏化只减少每轮边数，不自动减少同步轮数。若每四步才交换并保持旧消息，可将通信轮数从 40 降为 10，但会改变动态合同；应单独测延迟和质量，尤其本例 refractory phase 已存在即时摘要混叠。真实跨 WAN 试验需计入尾延迟、丢包和陈旧版本，而不是把本地 `DT=0.025` 当成已满足 25ms 网络 deadline。

**当前真正 blocker：** 缺少跨 Cell 通信必要性的任务合同、同预算固定/随机/学习图对照、以及保持训练/读出公平的消息因果消融。继续改 readout 数值求解能改善数值稳定性，但不能关闭这一 Neural Circuit 证据缺口。
