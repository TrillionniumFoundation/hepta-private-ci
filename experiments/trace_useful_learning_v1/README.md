# 去中心化轨迹学习、Cell Circuit 与可验证有用更新

研究及实施记录：2026-12-14，America/New_York。

审计基线：`hepta-private-ci` 的 `7f467abbd6d64bf4c939010d2f0863499f3fd09c`，
`Trillionnium-Chain` 的 `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`。
HIA 候选分别固定在 `84bd4e794cc0a95d8a3caed2eaee9ad65b16d360` 和
`f11f84e83efb62e46dd8e1b23fc58fb041af00ec`。主线与候选的功能不能相互替代。

## 1. 结论与这次完成的工作

**可行的近期目标是一个从授权的可见轨迹学习、共享兼容增量、按独立任务收益选择
模块的分布式模型系统。最终成为统一 foundation model，需要另行解决表征学习、
跨模型知识整合、长期任务覆盖和可持续训练；现有实现与本次实验尚未证明这一终点。**

用户更多，可能带来更多不同任务、纠错与可复用的计算；收益取决于这些信息的新增量、
可学习性、质量及使用成本。把相同训练集分到更多 cell、复制专家或增加边，不产生
额外信息。合适的工程目标是提高每单位有效数据和总资源获得的独立任务收益。

本次实际完成：

- 逐项清点两仓主线、模块责任和技术文档，深入核对采集、学习、评估、发布、Cell、
  Circuit、PoN 与 HIA 的关键调用路径。[CI 审计](REPOSITORY_AUDIT.md) 与
  [库存记录](AUDIT_INVENTORY.json) 保留覆盖范围和源码定位；这不代表逐行形式验证。
- 给现有 `HeadStatisticsV1` 接上实际的原生闭式求解器
  [`fit_cell_head_ridge_v1`](../../codex-rs/hepta-neuron/src/head_ridge.rs)。
  它产出真实 `CellHeadV1`，同时给出最终 Q24 参数的完整精确残差与训练目标误差上界。
- 在原始 Cargo 工作区、原始依赖图及锁文件下完成格式、严格 Clippy、示例构建和
  **316 项 Neuron 测试**。[原始日志与源码身份](native_validation/validation.json)。
- 完成 20 个独立问题种子的固定表征学习、非 IID 合并、在线 RLS、强梯度基线、
  用户分流、稀疏路由及信息缺失反例。[实验结果](evidence/RESULTS.md)。
- 在实际 Mac 与 Linux 两台机器各计算 216 行的精确统计量，合并后与中央 432 行
  的 169 个 Gram 和 39 个 RHS 整数完全一致。[双主机记录](distributed/RESULTS.md)。
- 在 Chain 独立研究目录实现 paired-group 收益判定的纯状态转换参考，含候选先冻结、
  新挑战后披露、跨尝试预算、重复曝光、NoUpdate 与 abort；16 项测试通过。
- 执行真实 Rust→HIA 桥接：原 QRR1 内核的 14 项控制符合预期，包括 8 个实际拟合
  坐标的 Q72 整数一致性和错误残差声明拒绝。该实验覆盖 3 features+bias。
- 随后实现独立 HRV1 HIA 内核，将 action-head 残差扩展到 1–64 features+bias、
  1–16 actions。82 个案例中 21,735 个接受坐标均与任意精度参考一致，包含保存的
  12-feature Rust 模型全部 39 个坐标；14 个不符合契约的控制正确拒绝。
- 完成 20 seeds × 3 场景的有限树状 cell 分裂/剪枝：实际产生有效结构，也暴露了
  搜索成本、强静态先验优势和严重遗忘。[结构实验](circuit_growth/evidence/RESULTS.md)。
- 对遗忘做独立受控修正：新增可观察任务上下文并冻结旧分支，20/20 seed 的旧输出
  字节保持不变；另一个新 cell 学会新任务。[保留实验](retention_probe/evidence/RESULTS.md)。

Chain 对应材料位于
[qualification/trajectory-useful-learning](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/feature/chain-trace-useful-learning-20261214/qualification/trajectory-useful-learning)。
此链接是工作分支；各实验自身记录实际执行的源文件哈希和固定基线。

## 2. 两个仓库目前分别承担了什么

| 层次 | 已有实际实现 | 仍需接通或验证的关键部分 |
|---|---|---|
| 观察与回放 | terminal capture、immutable records、observer/replay、ledger、部分共享运行时组合 | 常规用户入口到真实第三方 agent、授权轨迹、退出/撤回及训练 owner 的完整路径 |
| Cell 计算 | 固定 Q24 affine head、共享 encoder、独立 value/uncertainty 输出、资源与作用域边界 | 通用 tokenizer/backbone、真实多模态表征、长期非线性表示学习 |
| Cell 更新 | `CellUpdatePortV1` 提案接口、generation、dataset 与 trainable-mask 检查；本次新增实际 ridge fitter | 主线具体生产 learner adapter、完整 artifact generation、owner 发布和实际安装回读 |
| Circuit | 有界任务图、router/child、兼容 encoder/generation 的组合 | 基于独立收益的 birth/split/merge/prune、任意规模拓扑、真实闭环任务验证 |
| 学习评估 | ProductRunner 根据 estimator receipts 生成区间；签名、冻结计划、holdout owner 与保留机制 | 当前 Agentd 的 supplied-bundle V2 路径尚未统一到 sealed ProductRunner receipt |
| Chain | 有界整数计算复核、model evidence、组合/小图演化、window/exposure/NoUpdate 机制 | 无许可独立评价、真实需求、跨身份试验预算、经济净收益、公开奖励与生产采用 |
| HIA | 两仓候选中存在真实 typed source、native 编译与 opt-in caller；QRR1 已实际执行 | 默认全仓 HIA 替代、全部能力与性能闭合；通用训练与 Cell 生长并未因语言变化自动成立 |

CI 主线有 12,578 个 tracked paths、40 个模块绑定。Chain 主线有 41,834 个
tracked paths，其中大量是 formal/evidence，保留 26 个 Rust package。
文件数量不转化成产品完成率。CI HIA 候选有 40 个 `.hepta`，Chain 候选有
1,005 个 `.hepta`；后者的 26 个原 Rust package 仍未退休、九项整项目 gate 仍开放。
详细证据及已有不利结果见两仓审计，不用候选文件数量替代运行结果。

本次另修正 `EVIDENCE_ADMISSION.md` 中将 signed V2 错写为 crate-internal 的文字，
使其与 `PRODUCTION_CONTRACT.md` 和实际 Agentd 调用一致。该文档修正没有完成
Agentd 的 estimator 路径迁移。

## 3. 用户使用其他 agent 时，究竟能学到什么

可采集对象是用户明确授权的输入、可见回答、可见工具调用/结果、环境状态、
修改与任务结果。外部 agent 不开放的 hidden state、权重、概率和内部推理并不
存在于这些轨迹中。即便只有可见行为，仍可做行为模仿、偏好学习、结果预测和
工具策略学习，但不能从有限轨迹唯一恢复教师的完整内部算法。

推荐数据结构包括：来源及授权范围、任务/用户/episode 的不透明标识、观察版本、
动作语义、工具结果、可验证任务结局、反馈、时间、教师/模型版本、encoder/schema、
使用与撤回状态。模型版本与任务上下文都不能省略：同样的输出字符串可能对应
不同动作、单位或成功条件。

训练数据、调参数据与最终评价数据按用户/任务来源或更大的相关 cluster 分开。
一段会话中的几千 token 仍可能只提供一个强相关观察单位。对私有低熵 prompt
直接公开哈希也不等于隐私保护；优先保留本地原始轨迹，并使用 owner 管理的不透明
标识和经授权的必要统计量。充分统计量本身仍可能泄露数据，尤其在小样本情况下。

上线分三个时期推进：

1. **观察学习。** 已有 agent 继续完成用户任务；本地 cell 学习可见动作与结果，
   候选只在隔离环境或记录回放中评价。
2. **学生闭环。** 学生在获准的任务上执行，记录其访问到的新状态，再获得实际
   结果或纠正。这一步解决仅模仿教师状态分布无法覆盖学生错误后的分布变化。
3. **组织化与整合。** 经独立评价保留的专长进入可组合模块；定期把有用行为蒸馏
   到共同 backbone/接口，并验证旧任务、新任务、迁移和对外部教师的依赖。

[DAgger](https://proceedings.mlr.press/v15/ross11a.html) 给出了处理学生诱导状态分布
的经典路线。教师分布上的一步错误率不能直接当作长程 agent 的成功率：有界成本下，
朴素模仿的最坏累计误差可按 `O(T² epsilon)` 增长。[推导](THEORY.md)。

## 4. 无 BP 更新：精确可解的部分与表示学习

令固定语义特征加 bias 后为 `z`，目标为 `y`，动作 head 为 `W`，共同 prior 为 `P`。
本次原生实现明确采用所有坐标（包括 bias）都正则化的目标：

\[
F(W)=\sum_i\|Wz_i-y_i\|_2^2+\lambda\|W-P\|_F^2,
\qquad\lambda>0.
\]

每个 cell/client 累积未正则化的统计量：

\[
G_c=\sum_{i\in c}z_i z_i^\top,\qquad
H_c=\sum_{i\in c}y_i z_i^\top.
\]

对数据不重叠、encoder/schema/目标/单位/动作映射完全兼容的 clients，

\[
W_*=(\sum_c H_c+\lambda P)(\sum_c G_c+\lambda I)^{-1}.
\]

这是集中式最优解的精确分解。全局 prior 只加一次。平均各自训练的 `W_c` 一般
不等于此解，即使按样本量加权、正确分摊局部正则也不等价。不同 tokenizer、
latent basis 或神经网络结构之间不能直接套用这个求和公式。

本次原生求解器用 Cholesky，矩阵宽度 `p=d+1`，动作数 `a`：矩阵构造
`O(np²)`，求解 `O(p³+ap²)`；它不是原生 RLS。另有 Python 在线 RLS 实验与
Sherman–Morrison 推导，单次更新 `O(p²+ap)`，且需计入 encoder forward、
矩阵内存、定期数值校验和通信。维度很高时，闭式更新也可能比梯度步骤昂贵。

“类神经算子”结构可以进一步解释这条路线。如果算子写成
`T_theta(f)(x)=sum_pq theta_pq a_p(f) b_q(x)`，且输入函数特征 `a_p`、输出基
`b_q` 固定，配合二次目标时可把系数拟合转化成上述线性问题。学习这些基函数，
或同时优化带非线性的多层算子组合，则不再自动满足同一个凸二次目标。受保护
表示的零空间编辑也有容量限制：保护集合满行秩时，精确保持它的非零线性编辑
不存在。此时需要新增表示/模块或重新分配容量。[精确条件与证明](THEORY.md)。

### 数值结果可以怎样复核

V1 统计量支持 1–64 features、1–16 actions、最多 65,536 个不同 sample IDs。
Q24 输入的外积以 signed i128 Q48 精确累积。最终量化参数的 Q72 残差为

\[
R^{72}_{aj}=\sum_k G^{48}_{jk}w^{24}_{ak}
 +\lambda^{24}2^{24}(w^{24}_{aj}-p^{24}_{aj})
 -H^{48}_{aj}2^{24}.
\]

它覆盖全部坐标、bias 和非对角项。令解码后的残差为 `R`，则

\[
F(W)-F(W_*)=\operatorname{tr}(R(G+\lambda I)^{-1}R^\top)
\le\|R\|_F^2/\lambda.
\]

实现从精确整数残差计算向上舍入的浮点上界。该上界同时包含求解和参数量化误差，
界定的是提供数据上的固定二次目标。真实任务收益、输出范围、旧能力保留及是否
安装候选仍需各自评价。HIA 算出一致的非零残差只说明算术一致；必须再检查残差
大小或相应误差上界，不能把 status 0 当作模型最优或更有用。

### 最新权重编辑技术的适用位置

| 方法/来源 | 可以借鉴的机制 | 不能从名称推出的结论 |
|---|---|---|
| [AlphaEdit, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html) | 在保护表示的零空间内编辑 | 保护有限表示集合不等于保护所有未来行为 |
| [M-ORE, ICML 2026](https://proceedings.mlr.press/v306/li26ji.html) | 模态分离统计、固定低秩空间、递归更新 | 每次编辑相对历史长度恒定，不等于总成本为常数；可访问作者稿仍形成 edit-loss gradient |
| [StableEdit, ICML 2026](https://proceedings.mlr.press/v306/ma26f.html) | value-gradient 归一化与 ridge 稳定化 | 具有闭式写入步骤不等于全程无梯度 |
| [UltraEdit, 作者 v3 标注 TMLR 2026](https://arxiv.org/abs/2505.14679) | 单次 hidden state 与其 gradient 驱动参数改动 | training-free 与 backward-free 不同；发表状态的核查边界见参考文献 |
| [CrispEdit, ICML 2026](https://proceedings.mlr.press/v306/ikram26a.html) | 受约束的低曲率/二阶投影 | 不能作为普适无 BP 表征学习的证据 |
| [LocFT-BF, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html) | 合理 minibatch/epoch 与局部参数位置 | 单样本反复过拟合的弱 FT 不足以证明编辑优于 BP |

更合适的训练体系是快慢两层：在已有表示上对 head、局部算子与兼容低秩增量做
解析更新；遇到缺失变量、新模态、长程控制或容量不足时，更新表示并蒸馏、回放和
重验。固定表示的信息缺失无法仅靠编辑参数消除。本次配对反例中，完全相同的
可见特征对应相反目标，最佳固定表示 MSE 约 0.331522；补入任务交互特征后才可
消除这一不可识别性。[完整来源与出处边界](REFERENCES.md)。

## 5. 怎样建立高效 Neural Circuit

### 跨模型先对齐功能，再谈参数合并

共同接口可以是具有明确语义的工具动作、候选答案、可验证局部结果、引用、
不确定度或约束变量。不同 encoder/tokenizer 的内部向量，必须有单独训练和验证的
适配器，或通过共同输入上的输出蒸馏对齐。
[FedDF](https://proceedings.neurips.cc/paper_files/paper/2020/hash/18df51b97ccd68128e994804f3eccc87-Abstract.html)
提供功能级异构融合的先例；它没有让不兼容参数自动可平均。

如果各专家的条件任务价值为 `u_j(x)`，理想路由满足

\[
\mathbb E[\max_j u_j(X)]\ge\max_j\mathbb E[u_j(X)].
\]

专长互补因而可能优于任一固定专家。实际收益要扣除价值估计误差、错误路由、
通信与重复计算。如果各价值估计的误差最多 `epsilon`，选择估计最优专家的
条件损失最多增加 `2 epsilon`，再加受限搜索未覆盖理想专家的差距。
将路由策略压缩到单个学生还要计入蒸馏近似误差与闭环状态变化。
该不等式给出可行机制，不保证任意模型集合都能取长补短。

### 用户增长何时支持无 BP 扩展

在固定的 d 维表示上，可以构造随独立用户数据增长的 cell 系统：以
`K = m^d` 个网格叶节点表示局部条件均值，每个叶节点通过计数与目标和解析更新。
在独立同分布、条件噪声方差有界和 Lipschitz 回归条件下，选择
`m` 与 `n^(1/(d+2))` 同阶，可使精确算术下的期望 excess risk 以
`O(n^(-2/(d+2)))` 趋零。固定强度的 sum-loss ridge、预先固定的有界先验
也有一致性结论；mean-loss 下固定正则化一般不满足同一结论。
[完整存在性构造与证明](SCALING_EXISTENCE.md) 给出有限样本界、空叶节点、
多输出、容量、路由成本和固定精度的条件。

该结论以给定表示下的最优条件均值为参照，缺失信息带来的不可约误差仍然存在。
这一构造把新增独立信息与容量配置联系起来。它不保证逐个新增用户时实际误差
单调下降；维度增加会降低速率，固定容量和 Q24 精度也限制渐近结论。
网格路由由构造预先给定，实际有收益的结构发现仍需下面的候选与验证机制。

### 结构变化必须获得可测的边际收益

一个可实施的生长过程是：用训练残差/不确定度提出专门化 cell；冻结 split/新边/
merge/prune 候选；在新用户组上比较完整候选与实际 parent、最强固定调度器及
必要的旧任务对照；只有达到预先规定的收益与资源条件才保留。重复能力、低调用
价值或没有净收益的结构保留 parent 或提出压缩。结构发现的先验、候选搜索开销和
拒绝率应一同报告。

图的成本至少包括活跃节点数、关键路径、消息字节数、encoder 重复计算、远端
往返和常驻内存。训练并行不要求推理时每个神经元都跨公网通信：

- 高频互动的 cell 尽量放在同一设备、进程或区域，共享 encoder 与中间结果。
- 跨设备发送较粗粒度任务、微批或紧凑增量；避免每个 token 经过多个广域网跳数。
- 通过 top-k、低置信度升级、缓存与负载反馈限制活跃路径；定期剪掉无效边。
- 递归回路使用明确步数、状态范围和停止条件；若要无限迭代意义下的稳定性，
  需验证收缩条件，不能靠图的外形推断稳定。

共同表示 head 的一份统计量约需 `16[p²+ap]+32n` bytes（此处只是整数矩阵和
sample IDs，不含签名、传输、元数据）。当 d 很大而每个客户端数据少时，矩阵
上传比发局部输出更贵，应考虑预先固定低秩基、分层合并或异步较大批次。

[Continual Model Routing, ICML 2026](https://proceedings.mlr.press/v306/bell26a.html)
研究了模型和任务持续增长时的路由更新。持续出现新模型本身并不替代路由学习、
旧能力保留和成本控制。

## 6. Useful work：从计算一致到有用更新

应分别记录四件事：是否执行了声明计算；是否产生独立可测的任务收益；是否新增且
具有授权、可归属的贡献；谁有权采用、支付或改变链上状态。当前 PoN 整数验证为
第一项提供实际组件，其他项目需要额外证据。

参考评估协议把父模型、完整 candidate（含 encoder/router/graph/runtime）、强
对照、任务分层、成本上限和统计预算先固定。之后 owner 才向 evaluator 披露
新的挑战。每个独立 group 产生 paired difference：

\[
D_g=\ell_{reference}(g)-\ell_{candidate}(g)\in[-1,1].
\]

第 `t` 次尝试的第 `k` 项比较使用

\[
\alpha_{t,k}=\delta/[K t(t+1)],\qquad
LCB=\bar D-\sqrt{2\log(1/\alpha_{t,k})/n}.
\]

在候选先冻结、groups 满足条件独立、观察真实且试验预算完整记账的条件下，
所有尝试的错误下界断言概率合计最多 `delta`。未通过的完整评价返回 NoUpdate；
缺失或取消的执行是 abort；两者都消耗尝试号，已披露挑战不能重新包装为新数据。
新 plan/parent 还需消耗 study 级预算，例如再用 `delta_s=delta_total/[s(s+1)]`，
否则每换模型就重新领取 5% 并不能保持长期 5% 的保证。

这个分布无关下界很保守。若 `alpha=0.00625`、真实收益约 0.02，要让半径低于
收益就需要超过 25,375 个独立 groups。token 数量不能解决独立样本不足。
评价的成本可能大于一次 head 更新，因此应批量评价与复用合法的配对设计，
而不是每一步更新都上链结算。更有效率的方差自适应检验需要另行证明和冻结协议。

资源按自己的单位分别设 cap：训练/评价 CPU 时间、服务 p95、传输 bytes、常驻
bytes 与保留 byte-seconds。不能把这些数值直接加到准确率，也不能把符合上限称为
已证明经济净利润。奖励还需使用不可复制的已知贡献标识、真实需求与边际增益；
同一候选和已知 update 不能因换身份重复计酬。隐蔽控制者、语义近重复与一般神经
网络的函数等价并未被一个内容哈希解决。

建议链上保留有限 commitment、版本关系、评价摘要、预算消费和争议/采用结果，
大规模轨迹、梯度、矩阵和模型执行放在链外。现有 W1 proof 的实测材料约
49,188 bytes/block，也提示应计入现有证明负担。学习收益尚不应直接替换 fork-choice
或把没有独立验证的模型分数当安全权重。本次参考组件保持现有权限和采用边界，
没有安装模型或打开奖励。

## 7. 本次实验告诉了什么

20 个种子对应独立合成问题；训练、验证和最终用户流分开。区间跨种子计算，
不把同一用户里的多行当作独立重复。全部原始结果、调参候选和失败保留。

| 比较 | 实际观测 | 对系统设计的含义 |
|---|---|---|
| pooled ridge / merged ridge / RLS | heldout MSE 均约 0.00679846 | 兼容精确统计量可恢复同一凸目标 |
| L-BFGS | 同样 MSE，20/20 收敛 | 强梯度基线也达到同一个最优点 |
| Adam，16 个 validation 选型 | MSE 0.00683274 | 应计入合理调参，不能只比弱单样本 FT |
| 简单平均 / 样本加权 head | MSE 0.0103615 / 0.00887460 | 非 IID 模型平均损失信息；本比较已分摊局部正则 |
| Python ridge / L-BFGS 平均时间 | 约 0.01135 s / 0.00461 s | 本场景闭式路径没有时间优势；精确整数构造有成本 |
| 同 432 行拆到 1–16 cells | 模型完全相同；估算上行 17,152→67,072 bytes | 节点数并非信息量 |
| 1→8 个不同用户且样本增多 | MSE 0.12556→0.00679846 | 匹配分布下新增有效数据有帮助 |
| learned router / strong fixed cue scheduler | 93.1380% / 94.6354% | 此学习 router 尚未胜过强任务先验 |
| 新任务函数变化 | 原 ridge MSE 约 0.817592 | 原任务拟合不证明新任务能力 |
| 真实 native 单分片 / 8 分片 | 20/20 输出逐字一致，重复 sample 拒绝 | 实际原生合并与候选构造接通 |
| 实际 Mac + Linux | 208 个合并矩阵元素全部精确一致 | 异构主机可合并同一整数语义；同一控制者下的演示 |

native 约 0.020–0.021 s 是冷进程与 JSON 输入的端到端时间，不与 NumPy 单次
kernel 时间直接比较。路由面板是 NumPy 实验；0/1/10/50 ms RTT 是公开声明的
情景参数，没有测到真实 WAN 吞吐。该轮专家图是预设的；以下单独的后续实验
才实现了有限候选类中的结构变化，两者没有混为同一次实验。

### 后续：有限结构学习、遗忘及有条件的修正

新实验固定最多四个 affine 叶子、八轮更新与训练生成的有限轴向阈值候选。
每轮提案在新的 2,048 个合成用户组出现前冻结，以用户组配对差的经验 Bernstein
下界决定结构是否改变，复杂度价固定为每个额外叶子 0.025。这个价是设计 proxy，
实际 CPU、wall time、拟合次数、节点、边和调用量另行计量。

| 场景 | 观测 | 含义 |
|---|---|---|
| 固定分段任务 | 20/20 生长到四叶；clipped risk 0.080201，对照 pooled 0.455787、强静态分区 0.0083569 | 受控结构学习有效，仍落后于正确分区先验 |
| 分段转线性 | 20/20 最终回收到一叶；新任务 risk 0.00657736 | 新分布上的资源回收成立 |
| 同一漂移场景的旧任务 | raw MSE 从 round4 的 0.183703 升至 2.259266，clipped risk 升至 1 | 回收与滚动 refit 没有保持旧能力；禁剪枝也严重遗忘 |
| 线性/噪声控制 | 480 个 learner rounds 全部 NoUpdate | 此有限控制内未出现无收益生长 |

正式结果包含 1,440 个 learner rounds、743 个实际 gate、282 次接受和 1,158 次
NoUpdate。这里的 NoUpdate 只表示结构提案未被接受；每轮权重 rolling refit 本身
未过 gate。因此统计保证只涉及 candidate 相对本轮 refit-parent 的复杂度目标，
不能当作相对上一轮模型、强静态对照或旧任务的所有更新保证。每个 study 使用
`alpha=0.05/(8*3)`，没有把它外推为全部 60 studies 的联合 95% 保证。

搜索并非免费：跨三场景描述性均值中，adaptive 每 study 训练约 0.10724 s、
291 次 ridge fit，强静态分区约 0.00876 s、32 次 fit；拒绝候选的成本计入。
全部 60 个 study、开发阶段记录和压缩用户级结果均保留。

![Finite cell growth and measured forgetting](circuit_growth/evidence/growth_and_retention.png)

进一步修正直接保留真实 round4 旧树，给输入增加可见的 old/new task-context，
以固定选择器调用旧树或新训练的一叶。新叶只用原训练角色第 7/8 轮的 384 行；
独立终测使用新角色 101/102，既不拟合也不选参。

- 20/20 旧分支摘要及旧输出字节完全相同，最大变化为 0。
- 新任务 clipped/raw MSE 约 0.00649246；旧任务 raw MSE 约 0.182061，等于同一
  新测试集上原旧树的值。保留的是原函数，包括其已有误差。
- Head scalars 56→70、叶子 4→5、节点 7→9；需要额外容量和正确上下文。
- 错换 context 时，旧/新任务 raw MSE 分别约 2.25889/2.07454；未知 context 拒绝。

这一构造明确满足 `F(x,old)=F_old(E(x))`。若共享 encoder、路由或循环状态改变，
不再能直接使用此恒等式。原构造中 old/new 具有同一输入分布、每个输出的目标
相差幅度 1.5；在等概率且 context 不可见时，最优未截断 population MSE 为
`1.5²/4+0.08²=0.5689`。修正通过提供缺失信息和保存旧函数解决这个特定冲突，
没有实现自动任务识别。由此可以明确下一步目标：学习可靠的任务表示与路由，
同时把完整候选相对实际已安装模型的旧任务保持纳入采用门槛。

## 8. HIA 的实际价值与边界

HIA 可用于表达可复核的形状、单位、范围、内存与任务资源契约，编译固定 kernel，
并使 agent 生成的局部算子具有可检查的执行边界。本次确实从原 HIA typed source
经 pinned native selfhost compiler 发射机器码，运行了 QRR1 残差核，并与 Rust、
Python 任意精度结果逐位比较。

原 QRR1 的范围只有四个坐标，不能截取 65 维 Gram 的部分块便宣称完成全维验证。
本次后续 HRV1 已以独立 namespace 和布局覆盖完整 action×coordinate 残差。
它验证完整矩阵、所有跨块非对角项、数值范围和累加；内存接口明确要求 input、
output、scratch 存活、容量充足且两两不重叠。它没有验证矩阵来源或 PSD，训练
目标误差界仍依赖合法 Gram 等条件。[全头验证记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/feature/chain-trace-useful-learning-20261214/qualification/trajectory-useful-learning/HIA_FULL_HEAD.md)。
语言能降低特定实现和复核成本，但不能增加轨迹中缺失的信息、
凭空保证泛化、自动选择图或使其他模型的权重空间变成兼容。

## 9. 尚未闭合的系统级条件与验收方式

| 优先级 | 条件 | 可以关闭它的实际证据 |
|---|---|---|
| P0 | 标准用户入口与授权可见轨迹接入 | 至少两个独立 harness 的完整采集→撤回→数据 owner→候选链路，保存真实运行与失败恢复记录 |
| P0 | 具体生产 learner/owner/安装链路 | 真正实现 CellUpdatePort，完整 generation/artifact，隔离训练预算、失败 NoUpdate、发布后 readback 与回滚 |
| P0 | 所有正式 consumers 使用实际 estimator 证据 | Agentd supplied-bundle 路径迁移；真实挑战 owner 的 fenced CAS、跨进程披露与恢复验证 |
| P1 | 独立任务学习与闭环泛化 | 未见用户/任务/未来时间窗，强单教师、最佳固定路由、蒸馏、FT 基线及旧任务保持 |
| P1 | 生长和组织结构的净收益 | 限额 birth/split/merge/prune，独立验证每次结构变化，失败与剪枝留痕；相同数据/资源预算对照 |
| P1 | 表示学习和异构教师融合 | 多 encoder/tokenizer 的功能适配、适度 backbone 更新与周期蒸馏；量化对各教师优点的保持及负迁移 |
| P1 | 无许可贡献与奖励归属 | 独立控制者、真实数据/需求、抄袭与隐蔽重复处理、完整 lifetime 试验预算和实际奖励成本 |
| P2 | 通信与可靠性收益 | 不同地理区域的真实延迟/抖动/退出，吞吐与p95、总CPU/GPU/带宽/存储成本，完整版本采用路径 |
| P2 | foundation model 声称 | 足够广的独立任务能力、长期表示学习、统一可部署 artifact、未见任务迁移及可量化减少外部教师依赖 |

这些条件不能由合成拟合、更多文件、成功算术复核或一个长时间进程替代。本次新增
的结果按其实际执行范围关闭局部问题；没有把尚未运行的系统级验收写成完成。

## 10. 复现与文件导航

从 `codex-rs` 按仓库要求使用 `just`：

```sh
just fmt
just fix -p codex-hepta-neuron --locked -- -D warnings
cargo build --locked -p codex-hepta-neuron --example head_ridge_fit
just test -p codex-hepta-neuron --locked --test-threads 2
```

Rust 工具链、构建设置、实际日志和 source hashes 在
[native_validation](native_validation/validation.json)。
实验执行器的临时二进制在一次环境恢复后被清除；已有运行记录保存其真实 SHA256，
后续确定性读取检查与重编译运行没有混为一次。当前源码可按相同工具链重新构建。

- [THEORY.md](THEORY.md)：可观察轨迹、合并、RLS、残差误差界、路由、回路和评估推导。
- [SCALING_EXISTENCE.md](SCALING_EXISTENCE.md)：增长 cell 的条件性一致性、维度代价、
  sum-loss ridge、固定精度及与当前实现的边界。
- [verify_algebra.py](verify_algebra.py) 与 [algebra_results.json](algebra_results.json)：
  32-seed 数值代数及精确 Fraction 控制。
- [run_experiment.py](run_experiment.py)、[协议](evidence/protocol.json)、
  [结果](evidence/RESULTS.md)：20-seed 固定表示和路由实验。
- [distributed/RESULTS.md](distributed/RESULTS.md)：两台真实机器的输入、精简 receipts
  和独立复算，复算命令默认不联系远端。
- [circuit_growth](circuit_growth/README.md)：有限 cell 生长/剪枝、用户级统计证明、
  完整 20×3 场景结果、成本与遗忘。
- [retention_probe](retention_probe/README.md)：显式上下文、冻结旧分支的条件性保持
  证明与 20-seed 修正实验，保留错误标签控制。
- [REFERENCES.md](REFERENCES.md)：15 项一手来源、正式出版/作者稿的核查边界。
- Chain 对应目录：有用更新参考 gate、16 项语义测试、主线/HIA 审计、真实 HIA 桥接。

本研究没有额外启动自动续研任务或以等待时长作为成果。每项结论对应可查看的源码、
推导或实际执行记录。
