# 后继最小实现设计：先共同恢复，再等预算比较

## 1. 交付状态与单一主路径

这是静态设计，不是可以直接启动的 PROCESS。没有新 candidate、solver transcript、checkpoint、科学终态或成功门。没有修改原 full θ 三源码、原 assessment、model、codec、tree、κ 或旧目录。

推荐只实现一条主路径：以原 baseline 为共同锚，先用真实质量残差建立 elastic 局部模型，在固定 legacy count cell 中提出一个共享参数恢复方向；真实训练候选通过后，才从同一恢复 checkpoint 分叉为 mean/NDU 两个受约束目标臂。固定 cell 是局部算法的限制，不是把整个原共享策略类重新定义成这个 cell。

原 8 train packets 是全部设计/选择信息。preencoded bank 保持原身份，target 只进入损失和质量验收，不进入 initial/advance/policy/public history。原 c=initial text-memory 路由保持。c 由 adapter 和固定输入决定，flow 不直接改变它；text head 与 adapter 的更新仍能改变 text 输出。

## 2. 新接口的最小职责

### admit_training_anchor

输入为完整 F32 checkpoint/layout、8 个完整实际 train tree、原 κ、正常独立接收身份与原模块 pins。输出同 θ 的 16 block 顺序、827123 参数身份、每树 73 叶/76 payload/9 actor/5 个合法 action、三 law 的 96 个真实 Q、原 κ、固定 Q0 与 b=max(κ,Q0)。

同时绑定 72 个旧 Hamilton counts、实际 feedback 字、public partition 成员、全部 text target 字节相等事实、原 [0,1] terminal/RHS 域。计算并保存真实初始 Ψ∞、Ψ1 和逐行违约；不将 baseline 标成共同可行。

这些量来自正常原件与独立有理验收，不能用 soft terminal 填充 actual quality。缺件、域错误或 action 菜单变化保留为显式阻断。

### quality_proxy_outputs

每个 context 只建一份共享图，保留原 1 initial、8 advance、9 policy、76 head 的完整前向菜单，输出 73×4 提案质量张量。所有 VJP 都收缩到同一 θ 排列。

非 text 可显式采用 THEORY 第 6 节 codec 对齐连续质量；这是新提案代理，不改实际 codec/质量。text 在保持目标字节的局部模式下记作常量 1，另外保留所有实际 text endpoint guard。旧 soft cross-entropy 无论小于 1 还是由于 F32 舍入恰等于 1，都不能作为原 κ 门。

连续 family 用原 q=(1+11p)/16 和物理 reach 合成 73 μ，回传 dμ 与 dz。legacy-cell family 用 anchor 实际 μ_L 作常量，只回传内容质量；不能同时把 Hamilton 整数 weights 当作连续可微。fine 提案可共享 continuous 梯度，但真实 Q、b、residual 与全部 32 个实际门独立保留。

最小版本继续冻结 anchor 的实际 public feedback 作提案图常量，显式保存 feedback_derivative_included=false。它不是完整实际 codec-feedback 图的精确梯度。任何后继 soft-feedback 升级另有源码身份和误差边界。

### local_restoration_model

输入只含 train 原行、固定 anchor、代理 Jacobian 和 box/trust-region 界。按 THEORY 的三层字典序保存完整模型：最小 max deficit；固定第一层后最小总 deficit；固定前两层后最小步长。各层 residual、停止原因、有限精度和 solver 状态完整保留。

不能因 solver success 把 t 改成 0，也不能将 text 等式、精确 κ 或 baseline anchor 转为容差允许违约。若系数来自 F64，保存完整二进制身份。独立有理复核能核这些代理系数与 residual，不能据此证明实际 neural derivative。

solver 可用依赖、具体实现与最大迭代数在后继执行包中明确绑定。本包没有假定远端已安装 SciPy，也没有安装或运行依赖。

### actual_train_endpoint

先保存完整更新 F32 checkpoint/layout，再用原 model/tree/codec 从头生成 8 个 train tree。记录真实 F32 编辑、全 forward、全部 media bytes、feedback、公开 actor identity 和四类质量。

使用原三 law/三 profile 完整 assessment；除原 32 κ 外，逐行保存 Q_new-Q0。通过总数不代替原有理差。文字同时核真实 bytes 与原质量。负值/结构 failure 保留，不 clip、不删叶，不借独立 signed 扩展改变本原域。

重新比较全部 72 个 actual Hamilton counts 与 anchor。变化则保存 CELL_EXIT，本固定 cell 方案不接纳。public partition 成员变化则保存 PARTITION_CHANGED，最小固定图版本也不接纳。即使成员不变，feedback/actor/terminal 仍重新验收，不能复用旧图数值。

## 3. 首个有限菜单建议，尚未形成执行合同

首个新实现只做一个共同 Phase I round，不重跑旧 paired one-step。建议名义半径沿用原 1/8，endpoint λ∈{1,1/2,1/4}，顺序固定，三者都完成原训练菜单。这是方法设计建议，没有使用 eval 值选择它；在源码/成本冻结前没有产生任何候选。

每个 λ 均对同一完整方向进行 F64 更新、box4 处理、F32 RNE，并保存实际字节。nominal direction 的约束不能替代 F32 编辑后的实际门。零方向、所有 λ 得到同一 F32 checkpoint、或全都 CELL_EXIT，均可成为正常负结果。

候选先通过完整性、原域、all-five-actions、text、cell/partition 和全部 baseline nonregression，再按真实 (Ψ∞,Ψ1) 选择严格下降点。若残差相同，可预先规定实际 F32 编辑范数较小者优先，最后使用冻结 λ 顺序；不以 NDU 或 eval 打破恢复平局。必须保存全部候选。

- 最佳 Ψ∞仍正：PARTIAL_RESTORATION，不能作为已认证可行 seed。
- 没有合格下降点：NO_ACCEPTED_RESTORATION_DIRECTION。
- 资源/封装未完成：INCOMPLETE/UNKNOWN，保留实际前缀，不能以已完成子集宣称全菜单通过。
- 只有真实 Ψ∞=0 且全部门通过，才产生 COMMON_FEASIBLE_CHECKPOINT；ROOT 独立接收后方可用于下一阶段。

科学启动仍由 ROOT 冻结 source、INPUT、PROCESS、solver/candidate 上限、CPU/wall/RSS/output caps 后唯一 dispatch。本设计没有无限重试、后台续研或旧作业重放。

## 4. 共同恢复后的公平两臂

ROOT 接收共同可行 checkpoint 后，另一个新合同才执行 paired constrained objective step。两臂从同一 θF 完整字节开始，使用同一质量 Jacobian、三 law/baseline anchors、text/cell/partition 条件、trust-region、endpoint 菜单、local solve 次数、实际重建次数及资源上限。唯一不同是目标线性项：g_mean 与 g_NDU。

比较表保留原 baseline、原失败 mean/NDU 单步、共同 Phase I 点、新两臂全部 endpoint；各 law×profile 的实际分数和所有质量行分别报告。mean 在最终主 NDU 上更强时如实保留，不因其训练目标名称而排除它。

选择仍使用原主 NDU 的 2^-32 unquantized 比较标准与正常有理区间。所有候选和 train decision 在加载 heldout 前冻结。heldout 只作原独立检查，不能反送修复、改步长、改权重或重新选择；cold-load 完整菜单在后继具体合同中明确保留。此处没有运行它们。

## 5. 资源成本不得隐藏

P=827123。一份质量 Jacobian 有最多 48 个非 text scalar VJP，即 8 contexts×3 modalities×2 families。这与旧 16 个 objective VJP 不同，不能称为“仍是原单步费用”。

若保存 48 条 F64 dense full-parameter 梯度，原始数据为 48×P×8 字节。单条在原 8 MiB 单文件帽以内，但整批原始矩阵超过原 256 MiB 总输出帽；不能默认旧合同自动覆盖它。

推荐明确采用矩阵算子或流式 VJP 收缩，保存最终实际使用的完整方向、全部系数、梯度块承诺及 residual。减少存储不意味着接收方能从 SHA 重建 VJP；该限制必须写明。若要求逐个独立重构原 VJP，需要完整中间数值或另一个正常模型重算合同。

matrix-free 的重复 VJP/JVP 次数必须计费；dense/Gram 的 O(MP) 存储与 O(M²P) 工作也必须计费。不能只报小 QP 的 M 维复杂度，隐去 P 维收缩。目前未执行任何 kernel，不声称 fit 原时间/内存。

每个完整 train endpoint 需要 8 棵树：8 initial、64 advance、72 policy、608 head，以及原每 head 的 emit/decode/feedback/quality。完整三 law/三 profile cohort 的原保守上限为 96 个质量行、672 次 local、240 次 Q80 inverse（19200 次 inverse 比较），来自至多 64 个子公开类与 8 个根类。不能因为当前每 context 恰有 7 组就缩小后继验收上限。

名义三个 endpoint 至少需要 24 个新 train tree。baseline 验证、proxy forward、48 VJP、local solve、有理 assessment、checkpoint/media、失败前缀、publication 与独立接收是额外真实费用。

旧任务 180 CPU / 240 wall 秒、1 GiB / swap 0、单核与输出帽原件不变。后继可以在相同资源帽内冻结新菜单，但未执行前不能保证完成。若不能落入具体合同，应先静态改进 kernel，或把恢复和目标比较分别做成有正常证据的有界阶段；不能无限增预算或将旧 UNKNOWN 重放。

## 6. 独立接收分层

| 层 | 可以复核 | 不能据此推出 |
|---|---|---|
| byte/normal | 完整源/输入/产物/实际终态 | 科学候选通过 |
| 参数编辑 | θ、direction、scale、box、逐字 F32 RNE | VJP 是实际序列化目标导数 |
| 代理模型 | 保存系数、线性 residual、solver 停止状态 | 原非线性质量可行 |
| 物理 law | 全 actor 的 F32 归一、Hamilton/fine counts、73 μ | codec 内容/target 质量正确 |
| codec/质量 | payload、decode、target、全部有理 Q、κ与不回退 | NDU 最优 |
| 递归 NDU | 真实 public classes、actor 一致、三 profile、Q32/Q80 | 全 θ 或连续时间全局最优 |
| 公平边界 | 等预算、train 冻结、原 heldout/cold 检查 | 总体泛化或基础 encoder 已训练 |

新增主要工程是质量输出/VJP、共同恢复模型、逐候选实际接纳和完整计数。现有真实 tree/codec 与独立有理链可复用其定义和已审机制；原文件不可覆盖。本包将这条实现路线具体化，没有声称上述新增工作已经执行。

