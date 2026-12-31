# Hepta 在线权重编辑：文献、数学边界与独立对照

日期：2026-12-31。仓库基准：`hepta-private-ci@f7b7fde8da1ef3c96ef904e51eeef686faf538b6`。本附件记录一手文献/官方代码核查、已有方法的条件推导和本轮实际执行的 64 组浮点数学控制。外部论文数值为作者报告，本轮未独立重跑其完整大模型实验。

## 1. 核心判断

授权 Agent/MCP 可见轨迹可作为分布式 Cell 的学习入口。有根据的路线是：统一状态、动作、结果语义；在线更新可解析参数块；以独立任务收益选择稀疏 Circuit；持续扩展、复用和压缩有效功能。通用 foundation model 还需要表示、覆盖、路由、容量和跨来源收益证据。

固定特征读出确实可以在线不调用 BP。传统编辑算法的闭式最终写入则经常依赖前面的梯度求解或元编辑器训练。近期 WSP 已有新计算安装和有限代自编辑的积极证据，也有未迁移、无新增能力和代理指标失效的结果。应按任务、模块和全部计算预算确定优势区域。

本轮 NumPy 实验是独立参考 oracle，使用标准 ridge/RLS 和子空间代数；仓库早已有 native 学习契约、QR 摘要、残差与特征传输实现。新增价值是核验、反例和边界，并非提出新算法。

## 2. 官方实现中的梯度成本

| 方法 | 核查事实 | 一手来源 |
|---|---|---|
| ROME | 低秩最终写入前，目标向量使用 Adam/backward 求解 | [compute_v.py](https://github.com/kmeng01/rome/blob/main/rome/compute_v.py) |
| MEMIT | 批量写入前，compute_z 优化 latent delta | [compute_z.py](https://github.com/kmeng01/memit/blob/main/memit/compute_z.py) |
| EMMET | 等式约束批量闭式写入，论文仍保留目标向量优化步骤 | [EMNLP Findings 2024 及附录 A.2](https://aclanthology.org/2024.findings-emnlp.903.pdf) |
| MALMEN | 元编辑器训练和目标模型缓存阶段包含 backward | [ICLR 2024](https://proceedings.iclr.cc/paper_files/paper/2024/hash/f074097f6f186947726ef28819d589e7-Abstract-Conference.html)、[base.py](https://github.com/ChenmienTan/malmen/blob/main/editor/base.py) |
| AlphaEdit | 零空间约束用于最终修改，compute_z 仍含 Adam/backward | [官方实现](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)、[论文](https://arxiv.org/abs/2410.02355) |
| GRACE | 基础权重固定，但局部适配器 value 通过 Adam/backward 学习 | [NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/95b6e2ff961580e03c0a662a63a71812-Abstract.html)、[代码](https://github.com/Thartvigsen/GRACE/blob/main/grace/editors/grace.py) |
| WISE | 侧记忆用 SGD/backward 更新，再进行路由/合并 | [NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/file/60960ad78868fce5c165295fbd895060-Paper-Conference.pdf)、[代码](https://github.com/zjunlp/EasyEdit/blob/main/easyeditor/models/wise/WISE.py) |
| TTT / Titans | 在线学习成为序列状态或长期记忆更新机制 | [TTT，ICML 2025](https://proceedings.mlr.press/v267/sun25h.html)、[Titans，NeurIPS 2025](https://proceedings.neurips.cc/paper_files/paper/2025/file/a4ca07aa108036f80cbb5b82285fd4b1-Paper-Conference.pdf) |

官方文件读取时的 blob：ROME `7bd8e22c8c8c576822d2850963181884620b0c2f`；MEMIT `9aceb7c4a4b7fde9d66965c7d234fe262abb9fdd`；AlphaEdit `b204c90be297ed25571e563344eefab9a5f0dd9b`；MALMEN base `953a54047b88d43283229d30da64ce1a7a2c3568`；GRACE `af36f358f56fe540f16c252be9635a0f59fa5944`；WISE `8389360d872b135f650f4577da9c2d6a85a73607`。这些是文件 blob，而非仓库 commit。

## 3. 2026 年末 WSP 研究

近期条目为博文或预印本，按具体实验条件理解。

| 工作 | 核对结果与启示 |
|---|---|
| Sparks of WSP，11-02 | 作者报告 Qwen3.5-0.8B 编辑 0.016% 权重，50 pass 后 MATH-500 7.9%→48.1%，主要修复循环；新增 Gemma 3 270M 对照 6.8%→7.0%。一个 pass 包含许多样本/长生成，不能视为廉价一次调用。[来源](https://rikiyat.github.io/blog/weight-space-programming/) |
| WeightCode，v2 11-26 | 从规则/少量示范生成可复用权重程序，安装新指令组合和动作。可迁移程序比盲目复用相同 delta 更有依据；不能断言 WSP 只能修旧能力。[论文](https://arxiv.org/abs/2611.25476)、[代码](https://github.com/Gen-Verse/WeightCode) |
| SELFWRITE，11-22 | 作者报告五代自写低秩编辑，独立测试 avg@4 76.30%→77.75%，pass@4 82.60%→84.80%。这是有限递归编辑的正面证据。[来源](https://arxiv.org/abs/2611.29513) |
| ALTER，12-10 | 先用梯度 LoRA 学新任务，再由 WSP 控制作用范围以缓解遗忘。支持学习与编辑互补。[来源](https://arxiv.org/abs/2612.16706) |
| WSP Needs a Standard Library，12-14 | 静态代数原语通过 MCP/CLI/SDK 暴露，在若干 WeightBench 任务改善。直接对应 HIA 的解析原语和可检查补丁方向。[论文](https://arxiv.org/abs/2612.22773)、[代码](https://github.com/Exorust/wsp-toolkit) |
| When Agents Can Rewrite Model Weights，v2 12-29 | 48 个匹配编辑会话研究行为控制和修复；重评中改变截断响应生成方式已使原模型接近既有编辑结果。应加入解码修复/重试基线。[来源](https://arxiv.org/abs/2612.44245) |
| MapWSP，12-29 | 同类文本 perplexity 改善未迁移到其他文本/推理，四个 MapWSP 编辑中三个准确率下降。须记录跨任务正负迁移。[来源](https://arxiv.org/abs/2612.45923) |

Hepta 应分别支持解析参数估计、已知计算结构安装/修复、一般表示与策略学习。前两类有直接无 BP 空间，第三类的全面替代能力仍需验证。

## 4. 解析更新、合并和容量的严格条件

### 4.1 标准在线 ridge/RLS

设 \(f_W(x)=W\phi(x)\)，\(W\in\mathbb R^{p\times d}\)。在一个 epoch 内固定 encoder、特征坐标、单位、动作集合、目标含义和先验。对求解期间固定的目标 \(y_t\)、正权重 \(a_t\)、\(\lambda>0\)，考虑

\[
J(W)=\sum_ta_t\|W\phi_t-y_t\|^2+\lambda\|W-W_0\|_F^2.
\]

定义无先验统计量

\[
S=\sum_ta_t\phi_t\phi_t^T,\quad T=\sum_ta_ty_t\phi_t^T,
\quad c_a=\sum_ta_ty_{t,a}^2.
\]

\(S+\lambda I\) 正定，正规方程给出唯一最优解

\[
W^*=(T+\lambda W_0)(S+\lambda I)^{-1}.
\]

实现应解线性系统；病态浮点问题宜使用 QR/Cholesky/适当 SVD。数学推导可用导数，在线计算不必反向穿过 encoder。保存 \(P_{t-1}=(\lambda I+S_{t-1})^{-1}\) 后，标准 RLS 为

\[
g_t=\frac{P_{t-1}\phi_t}{a_t^{-1}+\phi_t^TP_{t-1}\phi_t},\quad
W_t=W_{t-1}+(y_t-W_{t-1}\phi_t)g_t^T,
\]

\[
P_t=P_{t-1}-\frac{P_{t-1}\phi_t\phi_t^TP_{t-1}}
{a_t^{-1}+\phi_t^TP_{t-1}\phi_t}.
\]

秩一逆更新与正规方程给出其与批量解的等价性。如果 continuation Q 目标随 Q、策略或 reset 分布改变，上式只解决某个固定快照的回归子问题。解析前向结构并不自动使所有参数的逆问题变成凸问题。

### 4.2 分布式合并

样本不重叠且语义契约一致时，\(S=\sum_iS_i,T=\sum_iT_i,c=\sum_ic_i\) 表示同一个实数二次目标；全局先验只加一次。各节点可以并行采集，不必维持同步反向传播链。

直接平均权重一般不等价。标量反例：\(W_0=0,\lambda=1\)，两客户端观察 \((x,y)=(1,1)\) 与 \((10,0)\)，本地解为 \(1/2\) 与 0，平均为 \(1/4\)，delta 求和为 \(1/2\)，集中解为 \(1/102\)。重复加入本地先验还会错误得到 \(1/103\)。

来源可信、目标一致、重复去除仍需系统层建立。统计量不能验证这些事实；单条行为轨迹也不自动给出未采取动作的反事实价值。

### 4.3 完整损失需要目标能量

Gram/RHS 能确定优化解，绝对损失还需常数项：

\[
J_{data}(W)=\operatorname{tr}(WSW^T)-2\operatorname{tr}(WT^T)+\sum_ac_a.
\]

含 bias 反例：两行原始特征都为 0、bias 都为 1；目标 \((1,-1)\) 与 \((0,0)\) 的 Gram/RHS 相同，最优损失却分别为 2 和 0。

基准 native `HeadStatisticsV1` 保存 Gram/RHS/样本集合，并未宣称能独立评完整目标；Python `mergeable_readout.py` 已保留正交残差。主线程据此增加逐动作目标能量。本研究线程已独立审查补丁的类型、排列、范围和测试逻辑，未发现阻塞缺陷。实际编译、提交和发布结果以主审计回执为准。

native 使用 Q24、单位权重、最多 \(2^{16}\) 行且目标绝对值不超过 \(8\cdot2^{24}\)。每动作 Q48 能量满足

\[
c_a\le2^{16}(8\cdot2^{24})^2=2^{70},
\]

16 动作总能量不超过 \(2^{74}\)。先转 i128 再平方能满足范围。该界覆盖统计量累积，不能直接覆盖任意 Q24 权重代入 \(WSW^T\) 的所有中间乘积。

### 4.4 保留子空间与容量

令旧 key 为 \(K_0\)，\(N\) 为 \(K_0^T\) 零空间正交基，限定 \(\Delta=ZN^T\)，则 \(\Delta K_0=0\)。对新 key \(K\)、目标残差 \(R=Y-WK\)，令 \(X=N^TK\)，有

\[
Z^*=RX^T(XX^T+\lambda I)^{-1}.
\]

它最小化 \(\|ZX-R\|_F^2+\lambda\|Z\|_F^2\)，同时保留旧 key 的局部输出。若 \(K_0\) 满行秩，零空间为 0，所有满足完整保留的编辑必须为 0；若新 key 在旧 key 的张成空间内，改变其输出与保留旧空间同样冲突。新增 Cell/特征、有界遗忘、路由隔离和知识压缩属于容量维护。

局部保留范围要随 encoder 变化重评；上游状态变化可使实际 key 移出保护集合。

### 4.5 表示漂移后的统计量

若对原始数据逐行建立 \(H_{new}=H_{old}A\)，旧摘要能按已知线性关系传输。如果新增特征 \(U\)，即 \(H_{new}=H_{old}A+UV^T\)，还需 \(H_{old}^TU,U^TU,U^TD\) 等交叉量。旧 Gram/RHS 一般不足以恢复它们。

仓库 `summary_transport.py` 已明确：线性关系由调用方建立，增广表示需要联合摘要。持续表示学习据此决定何时回放、重新采样或维护额外统计量。

## 5. 本轮实际运行结果

源码 `cell_editing_math_controls.py`；结果 `cell_editing_math_controls.json`。两个分布各 32 种子；每组 6 客户端、24 维特征、3 维输出、672 条训练记录、2,048 条合成评估输入。第二分布刻意让客户端只看到各自特征子块，用来构造异质性反例。全部为固定特征合成控制。

| 控制 | 结果 | 可支持的结论 |
|---|---:|---|
| 合并统计与集中批量解 | 最大逐元素差 `1.5543e-15` | 同目标、同坐标下符合加法恒等式 |
| RLS 与批量解 | 最大逐元素差 `1.4433e-15` | 当前数据/正则下数值一致 |
| iid 集中解测试 MSE | 均值 `4.0239e-6` | 固定线性目标的合成参照 |
| iid 本地权重平均 MSE | `4.0918e-5`；按样本数平均 `9.4012e-6` | 参数平均与集中目标不同 |
| 分离特征支撑的集中解 MSE | `4.0288e-5` | 合并保留各节点观察的方向 |
| 分离支撑的本地权重平均 MSE | `0.69380`；按样本数平均 `0.71085` | 该构造中会稀释独有方向 |
| 保护 key 的最大局部变化 | `4.164e-16` | 满足给定 key 保留条件 |
| 16 维中保护 12 维，学习 6 key | 相对残差 `0.33255` | 可用维度不足留下残差 |
| 16 维全部保护 | delta 范数 0，残差比 1 | 全保护时不能继续写入 |
| XOR-sign 仅仿射特征 | MSE `1.0` | readout 无法弥补表示缺失 |
| 加入乘积特征 | MSE `6.25e-18` | 结构/表示扩展可解除该限制 |
| 相同 Gram/RHS 的两组目标 | 能量 0 与 2 | 绝对损失需要额外常数项 |

七项验收全部通过。实验没有运行 BP，也没有测量 HIA 性能或基础模型任务能力。研究线程原运行约 1.61 秒；去掉 future import 后根线程复验约 2.68 秒，仅表示此小型数学控制的执行时间。它不计作持续研究时长，也不用于推断大模型成本。oracle 使用一般正权重和 float64；native 是 Q24 单位权重及 bias，native 变更须独立跑 Rust 测试。

## 6. Circuit、基础能力与有用工作

可见轨迹不能唯一恢复老师内部坐标：对任意可逆 \(A\)，有 \(W\phi(x)=(WA^{-1})(A\phi(x))\)。甚至 \(f_\theta(x)=\theta_1\theta_2x\) 的完整外部函数也只确定乘积。因此应学习任务所需功能和状态；未覆盖任务、私有状态、反事实动作效果仍需额外数据。

老师输出冲突时，需要来源可靠性、上下文和真实任务结果消歧。增加老师/用户只有在带来新的可靠信息并且模型能表示它时，才可能提高能力。

每条 Circuit 边应绑定类型、单位、encoder 版本、时序、reset 规则、允许副作用和成本。局部误差降低不能自动推出组合任务成功。若存在循环，以 \(G_{ij}\ge0\) 上界状态影响，存在 \(v>0,q<1\) 使

\[
\sum_jG_{ij}v_j\le qv_i\quad\forall i
\]

时，状态更新在对应加权无穷范数下是压缩映射。这是稳定性的充分条件；没有此界的循环需另外验证。组织形成应具体化为提高独立效用的建边、重复子图提取、低贡献边移除和保性能压缩。

有用工作的统计对象可以是配对增量

\[
D_j=U_j(candidate)-U_j(baseline)-\beta\Delta Cost_j.
\]

对固定候选、独立组且 \(D_j\in[a,b]\)，一次评估的一侧 Hoeffding 下界是

\[
\bar D-(b-a)\sqrt{\log(1/\alpha)/(2n)}.
\]

自适应候选反复访问相同保留集时，该界不能直接复用；需新确认集、多重比较预算或相应自适应验证。还要记录原任务损害和所有失败候选成本。评分方程不验证记录是否真实、授权、独立或未重复。

## 7. HIA 的作用与完整成本

HIA 适合提供统计量累积、稳定分解、子空间投影、低秩补丁、范围/范数检查、版本比较、原子激活和回滚等可检查原语。共享 ABI 和类型减少 Cell 连接的语义错误；本机编译的性能收益应在真实硬件与同精度条件下测量。

完整成本包含老师数据/结果确认、encoder 前向、激活/回放、传统编辑器预训练及 latent target 梯度、Gram/QR/子空间维护、通信/去重、Agent 规划与失败补丁、独立验证和实际服务。

普通 RLS 存储和单样本更新一般为 \(O(d^2+pd)\)，线性层 SGD 每样本可为 \(O(pd)\)。RLS 用更多单步代数获得该二次目标的准确解，不应无条件称每步更便宜。低秩可塑空间可减小维护成本。

基准 HeadLearningContractV1/HeadStatisticsV1 最大 64 维输入、16 动作，bias 后 Gram 为 65×65、RHS 为 16×65，i128 数值载荷 84,240 字节；逐动作能量最多增加 256 字节。65,536 个 Digest32 的裸 ID 另需 2 MiB，BTreeSet 还有开销。因此数值摘要固定并不代表精确去重的全部载荷与数据量无关。[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/head_learning_contract.rs)

## 8. 后续端到端实验协议

以下为待执行协议，而非本轮取得的模型成绩。

1. 分开测试工具选择/参数构造、多步可观测成功任务、需要新表示的跨任务迁移。
2. 在同数据和总预算下比较冻结模型、检索回放、解析 head、保护子空间、结构化 WSP、低秩 SGD 和混合方案；包含全部失败补丁/验证成本。
3. 按用户、工具族、来源老师、时间切分，独立确认集不交给编辑器。
4. 测 1、4、16 客户端的吞吐、通信、有效独立样本、跨来源收益、长期遗忘；重复同轨迹不算独立扩展。
5. 加入权重平均、重复数据、错误目标、变化 encoder、单位错配、可塑空间耗尽、无新信息客户端、仅改解码/harness 等对照。
6. 同时报任务成功、无旧故障条件下正确率、完成率、长度截断率、非目标任务、费用和时延，以区分能力与运行修复。
7. 求解绑定目标策略/epoch，NDU/Q/reset 的目标更新单独记录，避免把一次回归求解当作整个策略迭代收敛。

## 9. 关联源码与复现

- [native 学习契约及摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/head_learning_contract.rs)
- [QR 摘要和残差](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/parameter_field/mergeable_readout.py)
- [特征传输和 ridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/parameter_field/summary_transport.py)

```bash
OPENBLAS_NUM_THREADS=1 python3 cell_editing_math_controls.py \
  --output cell_editing_math_controls.json --seeds 32
```

结果 JSON 包含环境、每个种子的度量、全部验收条件和明确证据范围。该命令执行合成对照，不修改生产权重。
