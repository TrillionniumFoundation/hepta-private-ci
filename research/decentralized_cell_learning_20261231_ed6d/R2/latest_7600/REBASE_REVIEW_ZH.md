# 7600 主线：任意先验停止场与精确重基独立只读审计

固定仓库：TrillionniumFoundation/hepta-private-ci。固定提交：7600a0becdf68f7afebb9ccc8baf6b96f397ffc5。审阅对象为已发表源码、证明、协议和原执行归档。本轮没有导入或执行 field、solver、qualifier、reference，没有调用 forward/observe，没有重新拟合、重跑实验或执行原生代码。归档解码、哈希核对和已有 JSON 的比较不增加原实验检查数。

## 结论

在声明的静态二元、已知条件 IID 观察律、正固定费用与无折扣目标内，任意有理先验编译和条件未来重基的数学路径成立；本次未发现需要阻断该限定数学提案的源码矛盾。它补齐了“只支持半先验”以及“当前后验如何成为新轨道原点并保持条件未来”的具体表示缺口。

它没有闭合真实 owner 状态迁移、原生数值 profile、实际任务净收益或通用 BP 替代。一个直接从原件得到的重要结果是：**121/121 案例的新旧 numeric weights、shape、整个 linear_head 对象和动作数组均完全相同。** 105 个案例改变 task identity 和 artifact identity，16 个保持相同。所有新 initial_state 都等于对应旧 current_state 的保存行下标。这批重基资格检验了坐标、初始位置和任务身份的重述，并没有展示新的数值权重学习或性能提升。

“任意先验构造”与“沿同一后验轨道重基”要区分：前者能从不同赔率轨道编译不同精确控制头；后者在保持原法则和费用时应保存条件未来，不能把保持等价本身算成能力增长。

## 1. 实际读过的实现与证明

| 文件 | 固定 Git blob | 审阅重点 |
| --- | --- | --- |
| tools/hcsn/binary_stopping_field_20261231/field.py | 9366d8efab08ad8788c279183b7e8b7eb05318d8 | 输入位宽、canonical bytes、解析上限、动作和旧头合同 |
| tools/hcsn/binary_stopping_field_20261231/arbitrary_solver.py | be298233703f1d2ea7a1b5c08f892328a870d6db | 有限继续包络、精确三对角求值、单调扩张、预算拒绝 |
| tools/hcsn/binary_stopping_field_20261231/arbitrary_prior.py | b0c5f3af17e05585614f34ca7e8e2e72481f05af | 物化权重、完整 cold-load 重构、forward/observe |
| tools/hcsn/binary_stopping_field_20261231/arbitrary_reference.py | 685b153db7798f6fa72184540af09f79156ae23a | 不导入生产求解器的稠密全策略参考 |
| tools/hcsn/binary_stopping_field_20261231/arbitrary_rebase.py | 04fabffecbe1b701d519b052893d64c125353be1 | 当前行、赔率平移、可达图双射、完整声明与权限边界 |
| tools/hcsn/binary_stopping_field_20261231/qualify_arbitrary_rebase.py | e8b7a89bf34dd6c6fc185ab9edb8e130a480aaae | 实际调用、case 集合、独立对照、拒绝、计时口径 |

完整阅读了 ARBITRARY_PRIOR_THEORY_ZH.md、ARBITRARY_PRIOR_IMPLEMENTATION_ZH.md、STATIC_REVIEW_ZH.md、EXACT_REBASE_ZH.md 和 README_ZH.md。前述五份既有 Python 依赖在本次冻结协议中的字节身份与 7600 源一致；不能把新 rebase 模块误报为重新发明整个停止算法。

## 2. 任意先验编译真正扩展了什么

令隐藏态 Y∈{0,1} 在任务内固定，b=P(Y=0)，给定 Y 的观察条件 IID，正确符号概率 p∈(1/2,1)。正确终端预测奖励 1，错误奖励 0，每次观察费用 c>0，没有折扣；策略不能额外访问隐藏态信息。

令 λ=p/(1−p)，初始赔率 O₀=b/(1−b)，则 qₖ=O₀λᵏ/(1+O₀λᵏ)。一般 b 的轨道不必是半先验轨道的整数平移，因而只修改旧半先验头的标签是不够的。新 solver 通过有理比较定位自己的轨道，解决这一限制。

立即停止价值 G(q)=max(q,1−q)。任何至少观察一次的策略价值至多 1−c，所以 q 不在 (c,1−c) 时可以规范停止。这个范围来自整个无限问题的上界，不是随意截断。可能继续的整数格有限；其中仍可有停止行。c≥1/2、确定先验和空区间单独处理。

实现对继续块作精确三对角求值，从全停止开始，仅在观察价值严格高于 G 时加入继续集合。已加入行保持 V>G，因此集合只增不减，最多 N 次非空增加和 N+1 次价值求值。此结论依赖停止/观察结构与全停止起点，不能搬到任意多动作 MDP。每个有限表策略 proper 的几何尾论证先于 optional stopping，故不存在以最优性反过来假定可积性的循环。

输出是 one-hot 状态到三个 Q 值的有理表；forward 实际读取保存行，observe 只允许继续行消费符号。这里没有任意 encoder 向量、自然语言语义训练或未知观察律估计。外部终止行的观察 Q 仍使用邻点真实最优值，而不是把上界 1−c 填成精确 Q，这一点源码处理正确。

“任意”仍受工程准入约束：64 位有理输入、至多 64 个内部状态、保存索引绝对值至 256、发现步至 512、策略求值至 65、归一化分数至 8192 位、有理 API 操作至 200,000、artifact 至 4 MiB。超预算拒绝，不能外推为任意精度/参数都能在固定资源内完成。

## 3. 条件未来重基为何成立，以及它检查了哪张图

在旧当前轨道索引 k* 处，选新先验 b′=qₖ*，新索引 j=k−k*。对非确定先验，

\[
\frac{b'}{1-b'}\lambda^j
=\frac{b}{1-b}\lambda^{k_*}\lambda^j
=\frac{b}{1-b}\lambda^{j+k_*}.
\]

因此映射下 posterior 相同，正符号概率 (1−p)+(2p−1)q 相同，两个终端奖励及观察费用相同，正负符号仍对应 ±1。相同后续历史规则有相同条件未来分布；同一规范平局规则给出相同最优 Q、V、未来期望观察数 T 和成功率 S。b=0/1 单独处理。新轨道初始索引是 0，不代表保存数组下标必须为 0。

实现并非只比较一个浮点数或 prior 字段：

1. propose 完整 cold-load 旧头，重新按参数构造并比较 canonical 字节，再校验 current_state 是保存行；
2. 用该行精确 posterior 重新构造新头，保留 p/c；
3. 在 LoadedHead 实际允许的图上，从指定当前行与新 initial 分别遍历，检查平移映射双射；
4. 对映射内所有行比较 posterior、符号概率、动作、Q/V/T/S 和两条允许符号边；
5. verify 再完整加载两头，重建声明，并比较声明 canonical 字节。

终端行 children=None，不允许强制继续。331 个行对和 340 个边对属于这个最优策略图，不是所有强制继续行为的实际执行覆盖。一般条件未来关系来自 Bayes/IID 代数与停止最优性；不能把有限计数当成一般定理的替代品。

还须区分 artifact membership 与真实 owner currentness：current_state 可以是头内保存但从旧初始策略不可达的行；本模块没有读取 journal 或证明该 owner 真的位于该行。提案没有伪造这一权限，相关字段明确为 false。

## 4. 原始证据核验与一项新增静态发现

完整原归档 EXACT_REBASE_RAW.zip 为 352,358 B，SHA256 ccbec54929c4acf15dc27dbddb4b79c82c95ec5165216c77cbf921b0f33cb4a1，Git blob 9088cb1c43b1b58fc6a6be0f74aa278628d30548。只读解码后，275 个成员无重复，CRC 通过；外层 274 条清单和原执行 271 条清单的每个 size/SHA256 均再次核对。原执行目录为 272 文件、823,535 B，包含清单自身。

原 RESULT.json 的 SHA256 为 fab730d7082bf01f02ad1988edec32fca4388fb3267ca994f9c0f69274d300e9，协议为 2dafb07553426a59c821c998840332f70bcc1cbda4a485d5da1d0d363013b66d。其 2,357 条已有 accepted 记录均为 true，原 terminal 记 process exit 0。本次没有重新执行这些检查。

| 原件项目 | 核对结果 |
| --- | ---: |
| 旧配置 / 重基案例 | 16 / 121 |
| 可达行对 / 允许符号边对 | 331 / 340 |
| 原 forward / observe 调用 | 662 / 682 |
| 终端观察拒绝 / 其他命名拒绝 | 161 / 20 |
| 独立稠密参考调用 / 策略枚举 | 21 / 672 |
| task identity 改变 / 相同 | 105 / 16 |
| 新旧数值权重表相同 | 121 / 121 |
| 新旧 shape 和整个 linear_head 对象相同 | 121 / 121 |
| 新 initial_state 等于旧 current 的保存行号 | 121 / 121 |

662=2×331，682=2×340+两次净索引反例转移；这些口径相容。独立参考只覆盖 p=3/4,c=1/16 子面板，共 21 次，每次 32 个策略。它不导入生产 field/solver，确有不同求解路径，但不是全参数域穷举或 672 个独立真实任务。

所有数值头完全相同是直接比较原保存 JSON 的新发现，不是再求解后的结果。这符合“重基保持条件未来”的目的，却不能用来声称新学习效果。本批案例也没有覆盖保存头 shape 改变的正例；一般完整旧表与新表不必同构，原文已正确限定到当前可达图。

## 5. 成本、计数与验证代价

原 EXECUTION_RECEIPT 记 5.395986409 秒，范围是模块入口到 RESULT 写入并读回，截止最终 receipt、manifest、stdout 之前。它不是完整冷进程时间、CPU 总成本、HIA 性能或真实 agent 端到端耗时。

N+1 和 O(N²) 只描述该策略阶段的有理 API 运算；不包括定位、分数位数、T 求解、序列化、loader 重构或执行环境。Exact 对归一化 Fraction 检查位宽，短暂整数乘积不等于同样的进程内存上限。

当前 loader 通过完整重求验证头。每个成功 case 至少发生五次 field 构造/重构：proposal 的旧加载与新构造，verify 的旧/新加载，再加 cold-new-load。因此 121 成功 case 对应至少 605 次完整构造/重构调用，另有旧头准备、负控和独立枚举。这里是源码调用路径的静态计数，不是新测时，也不把不同大小的求解当作等成本单位。

这套验证不是已证明便宜的 PoUW 验证器：proposal 和 verifier 的主工作都包含重求解。当前没有证明验证成本低于生成、没有真实任务收益减去采集/构造/验证/通信/存储/执行总成本的账，也没有贡献去重后净收益结果。

## 6. 已闭合与未闭合

| 问题 | 本次可以支持的状态 |
| --- | --- |
| 半先验外的有理初态表示 | 已有独立精确编译器；需同时满足各预算 |
| 同法则、同费用下以当前 posterior 重述条件未来 | 数学提案和有限 CPU 原件已支持 |
| 全部旧表无损迁移 | 没有此结论；仅当前允许图对应 |
| 真实 owner 正在该 current_state | 未验证；仅检查 artifact membership |
| 原任务权限/目标身份自动延续 | 不成立；105/121 改变 task identity，提案不授权 |
| 累计次数、已付成本、绝对 deadline | 必须由原 owner 保留；该 API 不接收或迁移它们 |
| HIA/Rust/Cell 原生使用新 schema | 本次无资格，不继承旧 profile |
| p、b 来自真实轨迹的可靠估计 | 未解决；参数由调用方明确提供 |
| 实际用户收益与 PoUW 净收益 | 未测；模型内 Q/S 不是现实效用证据 |
| 替代通用 BP / 汇聚大模型能力 | 未支持；本问题已给出完整有限控制法则 |

原净索引反例也核对一致：正、负两次转移回到同一行/净索引 0，已付 2c=1/32；剩余 V=393/448，扣除这段费用是379/448。不能由净索引重建总观察数，不能因“新先验”重置任务时钟。原控制目标是无界期望停止；保存相同绝对 deadline 是外层必要条件，却不使这里的无界 Q 自动成为有限 deadline 的精确最优值。

## 7. 对后续实现的最小含义

若接现有 owner，下一步应把数学提案作为无权限输入：绑定真实当前 checkpoint/序列、完整旧/新 head 身份和目标关系；由原 owner 核准迁移，并保留 lineage、累计费用、实际 effect 计数和原绝对期限。变换后的 one-hot 状态映射与新 schema 必须显式准入，不能借用当前任意 encoder 或旧 Q24/HIA 字宽合同。接入不应新造第二条事实来源或绕开现有采用门。

若目标是证明直接编译/编辑在一个真实子任务上有优势，则需另固定可信输入含义与法则估计来源、真实未来评价和完整成本账。改变 p 是改变观察法则，改变 c 是改变目标，二者不属于这次等价重基。若仍保持 p/c 和正确 posterior，重基的目标是保持行为和值，而不是制造正收益数字。

本审阅把该成果视为明确、可核查的解析控制部件进展；它仍不能证明一般表征学习、未覆盖任务能力或开放式多 Cell 训练可以全面免除 BP。

## 来源

- [精确重基说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/research/hcsn_binary_stopping_field_20261231/EXACT_REBASE_ZH.md)
- [精确重基源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/tools/hcsn/binary_stopping_field_20261231/arbitrary_rebase.py)
- [任意先验编译器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/tools/hcsn/binary_stopping_field_20261231/arbitrary_solver.py)
- [独立稠密参考](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/tools/hcsn/binary_stopping_field_20261231/arbitrary_reference.py)
- [完整原执行归档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/research/hcsn_binary_stopping_field_20261231/rebase_qualification/EXACT_REBASE_RAW.zip)
- [原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7600a0becdf68f7afebb9ccc8baf6b96f397ffc5/research/hcsn_binary_stopping_field_20261231/rebase_qualification/RESULT.json)
