# Circuit adaptive 实验：独立数学与协议预审

## 审读对象与结论

初次协议审读：`circuit_adaptive/PROTOCOL.md`，7,565 字节，SHA256 `f4f89bbba330324be42613b211037d456cd8e828c899634544305315ac9f0ea3`。封存前最终实现与修订协议的审读结论见第 7 节。

继承的 encoder / 数据流实现为已审 `query_decoder.py`，SHA256 `94686d588feb9f282f5f1501d890bd3e5aae4bc75a5425722f73ce94cf8ea565`。初次协议审读时 adaptive 实现尚未落盘；第 7 节记录随后的实际代码复核。两阶段均发生于 fit / fresh 执行之前。

**协议在数学与实验目的上可执行，没有需要否决该方案的 blocker。** 这个结论限于已冻结的设计；实际代码仍须核对计数、source seal、完整图选择、输入隔离和求解 gate。不能把协议审查写成“程序已经通过”或“图学习已经有效”。

继承事实是 3 套固定随机 HCSN reservoir，隐藏参数更新 0。新研究改变离散 cross-edge mask，并重新拟合相同 query-local 读出头；它属于有任务监督的离线图搜索，不是用户群体自发组织或全模型训练。

## 1. 数据流与信息下界

输入可见性必须保持：Cell 0 只见 A 与 mask_A；Cell 1 只见 B 与 mask_B；Cell 7 只见当前 Q；其他 Cell 没有外部输入。readout 只使用 sink 的 3 个特征，以及 sink 当前已经接收的 Q。归一化、head、graph 只取决于 training / 原 development validation，不得取 fresh 标签。

gated8_centered 允许 Q<0、Q>0 各有一个 3 维 affine 头，共 8 个参数；12 个 center/scale 标量来自训练分支。Q 是已合法可见的局部输入，不是 A/B 的旁路，也不需增加跨时间记忆。它使解码器能够表达“按 query 选择不同 readout”，但不会制造从未到达 sink 的 A/B 信息。

给定冻结训练资料与模型参数，fresh A、B 相互独立且均为 Uniform[-1,1]，Q 为独立等概率 ±1，Y 在 Q<0 时为 A、Q>0 时为 B。若 sink 完全看不到 B，则对 Q>0 的最小总体条件 MSE 为 Var(B)=1/3，于是全体总体 MSE 至少 1/6；若同时看不到 A/B，则下界为 1/3。幅度变为 1.5 后，分别乘以 2.25，得到 3/8 与 3/4。

当前新实验只把 no_cross 的 1/3、3/4 下界作为理论参照是正确的。它们不是有限 1024 样本的硬阈值；不能把样本均值低于总体界当作实现失败或证明“超越 Bayes”。

必须没有 global readout、跨 Cell 的输入广播、全局按 episode 聚合状态、把 A/B 写进 normalizer 或预测端 target-dependent 分支。source mask、readout 切片和 graph mask 都应当在实际实现中核对。既有 no_cross 8 个 development episode 的反事实检查应保持 Q/时序不变，单独改变 A/B 并检查 sink 特征逐 bit 不变；它验证这组实现上的隔离，不能代替所有输入的形式证明。

### 路径与时间

采用 mask[receiver,sender] 方向。图论路径从 source 到 sink 是传输信息的必要条件；删除全部路径时可用上述独立性论证。

本任务最多 8 个节点，简单路径最长 7 条 cross edge；B 最晚在 step 20 起、持续 4 步，最终 readout 在 step 39。继承实现的一步消息延迟下，7 hop 仍处于可用时窗内。代码应确认确实沿这个继承更新顺序，不能把转置的邻接矩阵或不同的同步延迟当作同一协议。

即便路径存在，固定隐状态、弱权重、动力学混合、数值压缩和末端 3 特征瓶颈仍可能使信息无法保留或线性解码。连接约束只能排除明显不可能的图，不能证明任务能力。

## 2. 图条件和公平比较

协议列出 6 个固定条件，加上两个 search winner，共 8 个最终图条件：

| 条件 | cross edge 数 | 用途 |
|---|---:|---|
| no_cross | 0 | 无信息负对照 |
| dense | 56 | 所有跨边 |
| ring16 | 16 | 不使用任务 source 身份的规则图 |
| two_direct2 | 2 | 使用任务身份的最小直接输入参考 |
| collector16 | 16 | 两算法共享的任务知情起点 |
| random16 | 16 | 预先冻结、双 source 可达的单随机图 |
| random_search16 | 16 | 57 次全图随机搜索 |
| adaptive_swap16 | 16 | 57 次有状态局部交换搜索 |

collector16 的 receiver 2..7 各取 sender 0/1；receiver 0 取 1/2，receiver 1 取 0/2，确为 16 条 cross edge，每个 receiver 恰有 2 条非 self 入边，且两个 source 直接到达 sink。self edge 一律保留。

two_direct2 是必要的强参考：若仅用 2 条直接边已达到搜索图的效果，不能把 16 边复杂图包装为“组织涌现”。它与 16 边图通信预算不同，必须一起报告精度与逻辑 payload；并不能因其用了任务身份就将其排除，因为两个 search 起点也已使用该身份。

两算法的精确匹配范围是**搜索阶段**：

- 共享 collector train forward 与 fixed-λ head solve 各一次，单列。
- random：57 个非 baseline、内部不重复、双 source 可达的完整 16 边图。
- adaptive：57 个非 baseline、内部不重复、双 source 可达的完整 16 边图；每次从当前 accepted 图替换一个 receiver 的一条入边，保持 2 入边。
- 每个候选使用 128 train episodes、一次 forward、一次固定 λ=1e−8 的 head solve；各自合计 57 forward / 57 solve / 912 条边×forward。
- 每 episode 的逻辑数据 payload 为 edges×40×3×4 bytes；它没有包含 headers、重传、mask 分发或网络编排费用。

最终 8λ grid、validation forward、固定图评估、反事实诊断、初始化、seal、压缩与序列化都不能漏算。若 final winner 等于 baseline，或者两 search 恰好碰到同一图，任何缓存复用都必须在完整计数中如实记录，不能把缓存返回冒充额外一次真实 forward。

同数量 encoder 查询和同逻辑边工作仍然不等于所有 wall/CPU 成本完全相同。proposal generation、重复过滤、可达性检查和 sequential search 控制开销须单列并计入完整成本；当前数值矩阵乘法仍按 dense shape 执行，故 logical payload 降低不构成测得的 CPU / 网络吞吐加速。

## 3. 搜索目标、选择和单调性

对每个 graph，训练特征先决定自己的 train-only branch center/scale。定义该固定训练程序的评分 F(G) 为：λ=1e−8 拟合 head 后，实际 FP32 training prediction 的 MSE。这就是两算法共同的选择函数；不是另一个未记录的 FP64 MSE，也不是原始未归一化物理坐标下固定正则几何的统一目标。

random 选择 baseline 与 57 个候选中首次达到的最小 F。adaptive 只在新 F 严格更小时接受，并从 accepted 图继续 proposal，所以其当前 F 单调不增；最后 accepted 图也等于已访问候选与 baseline 的首个最小值。需要保存实际 proposal/evaluation/acceptance 索引、每个候选 mask 与评分，独立复算这个不变量。拒绝候选没有 head；协议中的 head / features 保存要求应解读为已经实际 evaluated 的候选。

后续最终图使用 old validation 从同一 8λ grid 选 λ。因此，“搜索阶段 F 单调不增”不代表 final validation MSE、新测试 MSE或最终选中 λ 的 training MSE都单调变好。必须保留 search score 和 final head score 各自含义，不能更换为最有利的一种口径。

两个算法允许回退同一个 baseline 是公平而且必要的；它保证的是搜索评分不劣于起点，并不保证泛化。随机 search 的 57 张图与 adaptive 的 57 张图产生方式不同，这正是被比较的算法差异，不应人为要求它们来自同一分布。

20,000-proposal ceiling 达到即保留失败并中止，不得偷偷加预算。每个 receiver 有 7 个非 self sender，其中 2 个已存在、5 个可替换，单步 proposal 恰为协议定义的图交换。须在实现里确认没有把 self edge 算进删除/新增候选。

### 非 submodularity 陈述

协议的反例正确：设两条 serial edge e1/e2 是唯一 source→sink 路径。对“是否连通”效用，e2 在空图上的边际增益为 0，在包含 e1 的图上为 1，违反 submodularity 的边际递减条件。

这说明一般连接效用不具备该保证，不能据 dense 图中各边的独立 deletion score 拼出具保证的最优稀疏图。它没有声称当前 MSE 函数已被形式化分类为某一种集合函数；新局部搜索也不保证全局最优、近似比或 fresh 泛化。

## 4. SVD 与数值资格

将旧 epsilon-only cutoff 改为 FP64 epsilon×max(augmented_design.shape)，并在 fit 前声明，是合理的后继实验变更。旧实验已经发现 6 个**未被 validation 选中的**零 λ candidate 数值 rank 膨胀；这些旧结果继续保留，新 cutoff 不能追溯改写旧制品。

实现注意：

1. cutoff 必须传给 GELSD 的 relative cond 参数；不是直接把同一数值当作绝对 singular-value 阈值。
2. D 是实际 FP32 design 转为 FP64 的同一矩阵，y 为同一 target，w 为尚未量化的 FP64 solution。增广 ridge 块使用 sqrt(nλP)，其中 n=128 是总体行数；branch intercept 不惩罚，6 个 slope 惩罚。
3. gate 采用同目标一阶条件
   maxabs(Dᵀ(Dw−y)+nλPw)/(1+maxabs(Dᵀy)) ≤ 1e−7。
   不能换成 FP32 deployed weights 的梯度，也不能拿 half SSE / mean SSE 的不同缩放混用。
4. 保存每个 λ 的 singular values、rank、precast weights、FP32 weights、center、scale、penalty、precast residual 和实际 FP32 scoring predictions。
5. finite / stationarity gate 是有用的必要数值检查，不是“近似梯度小便保证病态问题的权重误差小”定理。残差、rank、条件性、precast/deployed 差异仍应作为结果诊断。
6. 任一失败按既定协议中止并保存 partial，不静默删掉难求解候选或临时换 λ。

新 gate 与 cutoff 对固定图、random 候选和 adaptive 候选一视同仁。raw reservoir 隐藏数组需继续逐 bit 等于 initialize(seed).astype(FP32)，避免将 adapter 变更描述为隐藏权重训练。

## 5. Fresh 评估与证据顺序

协议指定 ID seeds 151601/151603/151609、OOD seeds 161601/161603/161609，每个 template / distribution 1024 episodes。相对于已审 decoder 研究的 131xxx / 141xxx，这是新的 seed 合同。

实现必须在 fresh process 的数据生成之前检查 source seal 与 candidates seal；source seal 应覆盖新 adaptive 源码、继承 helper、wrapper、protocol、独立预审和 120 个 upstream inputs。后继不能仅复制旧 query source seal 后再导入未绑定的新 adapter。

source/protocol 先发布；fit raw、全部 search records / heads / masks、最终 validation 选择及 seal 再发布；之后才生成 fresh；fresh raw 立即发布。首轮已丢失的 Circuit B 制品仍应诚实标记为 unavailable，不从摘要重新制造原 SHA 或 seal。

统计解释必须准确：有 3 个固定 reservoir template，每个配一个新的 ID / OOD 数据 seed；不是对每个 template 做 3 个独立重复，也不是 9 个 template×seed 组合。图与图的差分必须在同一个 template、同一批 episodes 上配对。沿用的 mean±1.96×SE 可作为固定 template 的逐 episode 描述区间，但不能把 3 个 template 的平均当作已稳健估计总体用户分布，也不能在众多 pair 中事后挑一个区间作显著性发现。

最终无 refit 的独立复算应覆盖：

- 所有 evaluated masks 的 degree / source reachability、proposal→acceptance→current 状态和 57+57 计数。
- 训练 scores 的 FP32 bit semantics、两算法与 baseline 的首次 argmin。
- 所有 final λ 的 validation MSE、首次 argmin、冻结 normalizer 和 head。
- 所有 fresh MSE、query-conditional MSE、配对差分，及必要的 tiny forward / no-path 反事实。
- 原 raw、源码和全部 seal 未改变；fresh head fit 数为 0。

## 6. 预审处置

当前协议可进入实现审查。上述预算与统计解释应在结果 metadata 中明确；若实现保持同一数值/数据合同，没有必要追加长训练或重跑此前资格。本 review 没有运行训练，没有查看新 fresh 数据，也没有基于任何新结果调整目标。

本文件记录 fit 前的协议与实现审查；运行后的 postrun 复核另存，避免覆盖 fit 前的事实。

## 7. 封存前实际实现复核（最终可运行结论）

在任何 adaptive fit / fresh 执行之前，进一步审读以下真实文件：

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| adaptive.py | 30,015 | a4a277f0e6127577e33826d90eb3c646beee4b4d708f7ffd6920d969bfaa9010 |
| run_bounded.py | 2,312 | 163fd107ee60b17f6c519d509b12c4b1a12f240aeae04017789f3f2330ac7496 |
| PROTOCOL.md 最终 metadata / 失败边界修订 | 8,672 | 3b89971c7144d7ba6c3bcf93d67c48ad360061d503baa560cb0cf3e139c20cab |

**最终结论：上述实现可按协议执行一次有界 fit；fit 完整制品封存并发布之后，可在独立进程执行一次有界 fresh。没有剩余的设计或静态实现 blocker。** 这不预判优化结果，也不等于运行已经成功。

### 已对照的实际代码

- 邻接矩阵使用 receiver,sender；继承 BASE.forward 先屏蔽外部输入，只取 sink 的 features[:,21:24]，并以 repeat(mask,3) 屏蔽 recurrent 的 message block。没有 global head 或输入广播。
- source seal 先验证固定 upstream Git blob / commit / 120 files，再导入 backend；新 adapter 的源码、runner、protocol 和本 review 另行绑定。fresh 在生成数据前验证 source 与 candidate 两组 seal。
- 搜索 mask 确由 binary int8 构造；每行保留 self+2 个不同非 self sender。BFS 方向正确。random mask seed、adaptive receiver / old / new sender 的 RNG 顺序均与协议一致。
- 57 个 evaluated candidate 在各自 search 内不重复、排除 collector baseline。路径不全或重复只消耗 proposal，不算 forward；上限不够即失败。adaptive 的下一 proposal 取当前 accepted 图，严格小于 current FP32 training MSE 才接受，ties 保留最早候选。
- 两 search 都从相同 baseline_run / baseline_head 开始；baseline forward / solve 各一次，winner features 缓存供 final grid。不同 search 不暗中共享 candidate forward，预算比较不会因缓存重复图被改写。
- 所有 search / final center、scale 都只取 train features，分支由已可见 Q 定义。原 validation 只选最终 λ；新 fresh process 没有 normalizer 或 head refit。
- SVD 使用 gelsd、relative cond=eps64×max(augmented.shape)，precast stationarity 与相同 FP32 design 转 FP64、nλ penalty 完全一致；所有实际训练评分采用 FP32 weights 与 FP32 design。
- final λ 选择是 np.argmin 的第一个最小值，candidate 保存对应 FP64/FP32 weights 与固定 normalizer。fresh 只做读取、forward、design、prediction 和统计。
- 继承的 params_for 逐 bit 检查 input/bias/recurrent 等于随机 initialize(seed) 的 FP32 量化值。forward 复制 params 后施加 mask，不在 search 中修改原隐藏数组。

### 精确任务预算

每个 template：

- 隔离诊断：5 forward×8 episodes。
- 共享 collector：1 forward×128，1 solve。
- 两 search：114 forward×128，114 solve。
- 未缓存 fixed final train features：5 forward×128。
- 8 张 final 图的 validation：8 forward×64。
- 8 图×8λ：64 final solves。

三套 template 合计 **399 forward、47,736 forward episodes、537 task head solves**；537=342 search+3 shared+192 final grid。fresh 合计 **48 forward、49,152 episodes、0 task head solves**。每进程另有一次固定 4×4 warmup SVD；它没有任务数据，不能计作 task fit，也不能隐去其完整进程成本。

source 前置 import、共同工作、proposal 检查、压缩 / 序列化及 runner 等候都计入 whole-process receipt。搜索 stage 的 wall/CPU 分开保存。输出统计为 24 个 final fit 条件、48 个 fresh 条件以及 42 个 adaptive-versus-reference 的固定 template 内配对差分。

### 已修复并复核的失败留痕

初版只在 57 个 candidate 全部成功后保存 search NPZ，失败时会丢失当前 search 的内存前缀；final grid 的 list comprehension 也缺少失败 λ 前缀。这一问题已在 fit 前修复，没有利用任何 adaptive 结果调参：

- solve 失败保留 design、target、penalty、λ、已经得到的 precast / deployed weights、rank、singular values 与 stationarity。
- search 失败尽力保存 completed mask/head/features 前缀、pending mask/features、每条 proposal 的 mask_hex、失败原因与 current 上下文。
- final grid 按 λ 顺序执行，CURRENT 带 λ index/value，失败时保存此前全部已完成解。
- 原错误必须继续传播；不会因保存失败而替换 candidate、重试或加预算。

早期修补中，保存诊断自身发生 I/O 错误会遮蔽 primary error；最终 preserve_primary context manager 已覆盖 solve、search、grid、top-level failure receipt，以及已有 primary error 时的 final execution receipt。它给原错误加 note，尽力写 stderr，随后保留原异常继续传播。没有 primary error 时，正常 receipt 写失败仍然失败，不伪装成功。

对 exact reviewed helper 做了三项极小合成注入：secondary OSError、secondary OSError 再加 stderr BrokenPipe、正常诊断路径，全部通过；两项异常情形中重新抛出的对象仍是同一个 ArithmeticError，secondary note 正确保留。只执行 AST 提取的 helper，未执行模块顶层、未读任务数据、0 forward、0 fit，用时约 0.000064 秒。检查脚本与结果另保存在独立审查目录的 check_failure_helper.py / FAILURE_HELPER_CHECK.json。

这些是普通 Python exception 路径的 best effort。SIGKILL、机器 / 文件系统丢失可能阻止内存前缀落盘，最终 protocol 已明确此边界；outer process log / receipt 只能保存已经写出的内容，不能补造丢失的 raw。

### 运行后的独立复核

本审查没有执行 adaptive 训练、没有读取新的 ID/OOD 结果。已另行准备无 refit 的 independent_replay.py，待 source→fit→fresh 发布完成后再执行，逐项重算全部 342 个 search candidate 的训练评分、RNG proposal / acceptance、192 个 final grid candidate、24 个 λ argmin、48 个 fresh MSE 和 42 个配对差分，并对 retained graph 做小批次 forward 重放。结论将写入新的 postrun 文件，不覆盖本预审。


