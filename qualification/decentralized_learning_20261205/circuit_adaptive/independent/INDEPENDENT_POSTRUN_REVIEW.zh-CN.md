# Circuit adaptive：冻结图搜索结果的独立后验

## 已验证的结论

本轮进行了真实的、前向搜索与闭式读出拟合组成的图优化。独立复核确认全部候选、RNG proposal、接受状态、normalizer、λ 选择和 fresh 评分与已封存原件一致。

在这 **3 个固定随机 HCSN template** 上，adaptive_swap16 对共同 collector16 起点及同预算 random_search16 的 ID/OOD MSE 都更低；它没有普遍胜过更简单的图。仅 2 条直接边的 two_direct2 只需八分之一逻辑消息量，OOD 平均误差更低；第三个 template 的 dense 图也优于两种搜索。三张 adaptive 最终图仍保留两个 source 到 sink 的直接边，观察到的是任务知情起点上的局部重接，不能描述为自主组织或 foundation model 的形成。

本次独立重放用了 **8.347 秒整进程 wall、8.294 秒 CPU、0 次 head fit**。456 次小批次 forward、共 3,648 个 episode 的特征逐 bit 一致；所有重算的 MSE、stationarity、统计量与原记录最大差为 **0**。

## 1. 冻结顺序和审计范围

源代码与最终预审先发布：

- source commit：`c2ca6a2e322c7a7af955b1d3bccd53eab3d6980b`。
- fit 完整原件 commit：`8c6f18651f96432474dfe085c8e74f543aede0bb`；archive SHA256 `d4a010414c0d6c854e4afab241050aa4e7faca21a7dda7248fee558af2c12438`。
- fresh 完整原件 commit：`ec7844c3a0bc757e29ee69ee5e6d6e91b394721d`；archive SHA256 `e8ca3e02a4c57d4ec6229d9c3b4e2e9e2ace23ded478109471315bcc8a64a619`。

审计者在 root 通知全部原件已封存并发布之后，才打开 fit_v1 / fresh_v1。没有改变搜索算法、candidate、head、normalizer、seed、λ grid 或源制品。提交顺序由 root 的发布记录提供；独立 verifier 另行核查了本地 source seal、candidate seal、fresh-data-access marker 与逐文件内容。

原 fit 的完整进程 wall 为 24.8088 秒，399 次 forward / 47,736 episodes / 537 次 task head solve。fresh 为 25.5760 秒，48 次 forward / 49,152 episodes / 0 task fit。原实验和本审计均使用单数值线程，无 GPU。

独立脚本是 [independent_replay.py](independent_replay.py)，外层限制与发布身份记录在 [run_replay_bounded.py](run_replay_bounded.py) 和 [postrun_v1_outer_receipt.json](postrun_v1_outer_receipt.json)。完整结果在 [postrun_v1/INDEPENDENT_REPLAY.json](postrun_v1/INDEPENDENT_REPLAY.json)。

| 独立检查 | 完成量 |
|---|---:|
| upstream / base / adaptive 源内容 SHA | 128 |
| candidate seal 的内容 SHA | 65 |
| search candidate 的实际 FP32 train MSE | 342 |
| 共享 baseline 的唯一 head | 3 |
| final grid 的 validation candidate | 192 |
| 首次最小 λ 选择 | 24 |
| precast stationarity 检查 | 540 个保存副本 |
| 新数据按预冻结 seed 逐 bit 再生成 | 6 |
| fresh 完整条件评分 | 48 |
| 固定 template 内 adaptive 配对差分 | 42 |
| 小批次实际 forward 重放 | 456 次 / 3,648 episodes |
| 独立 task head fit | 0 |

540 次 stationarity 检查包括两套 search 各存一份共同 baseline 的 6 个副本，因此对应 **537 个唯一 task solve**，没有把复制的 baseline 当成额外训练。

## 2. 所有图在同一新数据上的结果

下表是三个 template 的等权描述均值，MSE 越小越好；没有把三个 template 当作足够大的总体随机样本。

| 图条件 | cross edges | 逻辑 payload / episode | ID MSE | OOD MSE |
|---|---:|---:|---:|---:|
| no_cross | 0 | 0 B | 0.32988059 | 0.76991027 |
| dense | 56 | 26,880 B | 0.11542477 | 0.25192182 |
| ring16 | 16 | 7,680 B | 0.17879575 | 0.41573689 |
| two_direct2 | 2 | 960 B | 0.10652398 | **0.23565922** |
| collector16 | 16 | 7,680 B | 0.11549971 | 0.25783553 |
| random16 | 16 | 7,680 B | 0.17386798 | 0.41539240 |
| random_search16 | 16 | 7,680 B | 0.12215398 | 0.28090266 |
| adaptive_swap16 | 16 | 7,680 B | **0.10478215** | 0.24143273 |

adaptive 相对 collector 的描述均值降低约 9.28% ID、6.36% OOD；相对同预算 random search 降低约 14.22% ID、14.05% OOD。相对 two_direct2，adaptive 的 ID 均值仅低 0.00174183，OOD 均值反而高 0.00577351。

这些逻辑 payload 按 edge×40 steps×3 FP32 messages 计算，不包含 headers、重传、mask 分发和协调。实现仍执行 dense-shaped 矩阵运算，没有测得真实网络吞吐或稀疏硬件加速。

### 逐 template 对照

| template | split | collector16 | random_search16 | adaptive_swap16 | two_direct2 |
|---|---|---:|---:|---:|---:|
| 65201 | ID | 0.17603068 | 0.19167865 | 0.15608903 | 0.15706414 |
| 65201 | OOD | 0.39883716 | 0.45943650 | 0.38838164 | 0.33619309 |
| 65203 | ID | 0.14124166 | 0.14344966 | 0.12953543 | 0.13685424 |
| 65203 | OOD | 0.33279964 | 0.33295149 | 0.29922439 | 0.33538777 |
| 65209 | ID | 0.02922680 | 0.03133363 | 0.02872200 | 0.02565357 |
| 65209 | OOD | 0.04186978 | 0.05032000 | 0.03669216 | 0.03539678 |

同一 template 内各图使用完全相同的新 episodes，所以这些是合法配对比较；3×2 个表格项并不意味着 6 个独立训练 template。原 normal 95% 区间仅描述固定 template 的 episode 误差或配对误差差分，没有升级成跨任务、跨用户或跨训练运行的总体置信声明。

## 3. 搜索确实发生了什么

每个方法、每个 template 精确执行 57 个完整图 forward 与 57 个 λ=1e−8 的 head solve。所有 evaluated candidate 都有 16 条 cross edge、每 receiver 两条非 self 入边，两个 source 均可达 sink。两个方法共享同一个初始 collector train forward / head，且都允许回退。

独立 verifier 从 RNG seed 开始重放每一次 proposal，核对 mask_hex、重复/路径拒绝、上一 accepted index、严格小于比较、后续 proposal 使用的 incumbent，以及包含 baseline 的首次 argmin。

| template | 方法 | 全部 proposal | 接受改善次数 | winner index | baseline train MSE | winner train MSE |
|---|---|---:|---:|---:|---:|---:|
| 65201 | random | 72 | 3 | 47 | 0.18613537 | 0.12689949 |
| 65201 | adaptive | 64 | 8 | 37 | 0.18613537 | 0.14631877 |
| 65203 | random | 79 | 1 | 38 | 0.11159925 | 0.10131639 |
| 65203 | adaptive | 70 | 3 | 49 | 0.11159925 | 0.07669046 |
| 65209 | random | 70 | 2 | 40 | 0.02366123 | 0.02111254 |
| 65209 | adaptive | 57 | 5 | 40 | 0.02366123 | 0.02116534 |

三个 adaptive winner 相对 baseline 最终替换 5、3、4 条边，source 0 与 source 1 到 sink 的最短路径始终都是 1 hop。算法从已经有直接任务结构的 collector 出发，改变的是其他连接与反馈。当前结果没有展示从无连接状态自发发现远程路径。

训练集最小值也不是 fresh 排名保证：template 65201 和 65209 中，random 的 fixed-λ train MSE 比 adaptive 更小，fresh 表现却更差。这正是保留独立 fresh 阶段的意义；不能用训练损失改善自动签发“有用工作”或泛化奖励。

final grid 的 λ 选择属于后续读出选择，独立检查了 24 个首次 argmin。搜索阶段的固定 λ training 分数与最终 head 分数没有混用。

## 4. 信息瓶颈仍然存在

gated decoder 已把 query 的局部选择功能显式放进合同，图也保留两个 source 路径，但两个 template 对 A 的表现仍远差于 B：

| adaptive template | ID：Q<0 / A | ID：Q>0 / B | OOD：Q<0 / A | OOD：Q>0 / B |
|---|---:|---:|---:|---:|
| 65201 | 0.27234057 | 0.03136571 | 0.73634388 | 0.04447332 |
| 65203 | 0.26088478 | 0.00072669 | 0.60671985 | 0.00351037 |
| 65209 | 0.03425486 | 0.02318914 | 0.03462322 | 0.03884353 |

A 比 B 更早出现，需要维持更久的信息。上述差异与早期信号保持或末端 3 特征的可解码性不足相容，但仅凭线性 head 的误差，不能断言原 28 维状态已经完全没有 A 信息。路径可达不等于记忆保存，也不等于读出可恢复。

no_cross 的 ID 样本均值略低于总体 1/3 不构成矛盾；总体下界是对新 episode 分布的期望，不是每批 1024 样本的硬验收阈值。复核保留了原 5 个信息隔离诊断，并重放 A/B 反事实，全部逐 bit 一致。

## 5. 数值与资源资格

所有 precast first-order residual 都通过同一 gate，最大为 **6.29164561778361e−13**，远低于 1e−7。3 个 no_cross 的零 λ head rank 都是理论上的 2，前轮 unused ghost-rank 情形没有在本轮该条件中再出现。

比较同一 FP32 design 下的 deployed FP32 weights 与已冻结 precast FP64 weights，在 48 个 fresh 条件中：

- 最大 MSE 差：6.464595081467905e−8。
- 最大单条 prediction 差：1.3686307340776693e−6。

这些量级不能解释主要 graph MSE 差距。它们是后验数值诊断，没有据此重新选择图或 λ。数值残差小也不是所有输入、所有目标或任意权重误差都小的证明。

fresh 原记录最大 mass error 为 1.1920928955078125e−6，最小 state 为 0，均处于协议阈值内。独立小批次 replay 重新经过同一 finite/mass/state 检查，并覆盖所有保存的 search candidate 和 final/fresh graph。它重放了每组前 8 个 episode，而非对原全量每个 episode 的完整状态递推重新执行；完整保存的每行 feature / prediction / MSE 则全部重算。

本次外层核验设置 60 秒 wall、55 秒 CPU 上限，实际 8.347 / 8.294 秒退出 0，无 timeout，峰值 RSS 约 67,828 KiB。没有新拟合或新搜索。

## 6. 对原目标的有效推进与未闭合项

本实验把“能否在固定 Cell 动力学上，通过前向候选评估学出更好的连边”推进为一个有真实结果、完整失败约束和独立复算的小型正例；同预算 random search 与强 two_direct2 基线都保留，未挑掉不利结果。

仍未闭合的跨层问题包括：

- 这里没有真实用户并发、异步网络、失联或恶意参与者；query/candidate 计数不等于真实去中心化训练吞吐。
- 三套 reservoir 隐藏参数仍固定随机；只学习图和局部 head，不能称为端到端新 foundation model。
- 这里的 task 是已知两输入/query 规则，起点使用了该结构。用户增长能否带来可迁移的新表示、层级与专门化，仍须其他任务和数据验证。
- HIA12 是 Q24 width64 native head seam，A14 是 p≤65 FP64 ridge profile，本研究是 Python FP32 HCSN。它们尚未经过同一端到端数据、量化、identity 和目标合同的桥接验证。

最后一项已经进入后续部署资格任务。额外的 [POSTHOC_Q24_DOMAIN_CHECK.json](postrun_v1/POSTHOC_Q24_DOMAIN_CHECK.json) 只检查本轮冻结 design / weight 的数值范围：48 个 fresh 条件的 8 维 design 全部在 ±8 内；24 个唯一 head 中有 7 个的权重超过 ±8，最大 16.310827255249023。因此“直接零填充到 width64”不能对所有 head 静默通过原 HIA 范围 guard。该检查没有改变候选，也不是新的泛化结果；桥接必须明确记录拒绝或声明并验证新的等价表示变换，不能剪裁权重冒充同一模型。

本后验文件与预审分开保存，冻结 source / fit / fresh 原件保持不变。

