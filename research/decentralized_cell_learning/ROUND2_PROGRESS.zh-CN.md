# Cell 轨迹学习、直接权重编程与 Neural Circuit：第二轮审计及执行记录

日期：2026-12-27，用户时区 America/New_York。本轮续作的可核验起点为
08:31:42（13:31:42 UTC）。最终执行截止、提交映射和文件身份以交付回执为准。
本文接续[首轮审计](AUDIT_AND_DESIGN.zh-CN.md)，没有创建定时续研任务。

## 一、结论与当前实现层次

这个方向可以分阶段实现：用户继续使用允许接入的 Agent，本地观察器取得
可见请求、动作、工具返回与任务结果；Cell 在明确的表示和动作契约下形成
候选；新旧模型经未来任务、保留任务、完整成本和真实后续使用比较，才进入
当前 owner 的采用流程。多个 Cell 可以组成有条件执行的 Circuit。

本轮已经把一组实际观察到的工具轨迹接到原生 head 求值、Chain 的独立冷进程
比较和真实后续工具执行，并根据失败连续改进四代方法。它支持受控局部任务
的学习与直接权重编程，不足以证明开放用户网络已经形成新的 foundation model。

核心研究结论是：**已知结构的局部功能可以直接编入权重；一般表示学习和
跨任务信用分配不会因此自动消失。** 精确构造能够保证一个声明域上的数值
行为，但该域是否表达了用户意图、模型是否在新任务上有净收益，需要另外测量。
省略未选 Cell 的真实执行已经实现，节省 forward 次数与提高端到端性能分别报告。

当前最有希望的结构是一个可持续增加表示、专长与条件分支的模块化模型。
它可以先表现为统一接口和目标下的模型网络，是否最终压缩成单一稠密模型，
需要单独的蒸馏或参数学习阶段；路由连接本身不能保证无损融合所有教师优点。

## 二、最新仓库状态与审计边界

首轮已盘点 Hepta 的21,240个 tracked paths、5,915个远端 heads，以及
Chain 主线的41,872个 tracked paths、434个 heads，随后核对相关更新。
完整树盘点与学习、Circuit、owner、会计及发布路径的语义审阅是不同范围；
本报告不把路径清单说成逐行证明了所有历史分支。

| 对象 | 本轮固定事实 | 意义 |
|---|---|---|
| Hepta 构建主线 | 合并到 `66837aac10f5fd6a76637a49de41470673195461`；本地 merge `ca83ebc…` | 原生构建和依赖有确定基线 |
| 后续主线复核 | `60366fd8c451991e185c54c8b2bdc4eb9c125439`；81个变化路径均在 Cell research | 无本轮原生库/依赖源码重叠 |
| Hepta 已发布原生阶段 | merge、来源账本、快照求值、首版 shared-router；最后远端 `8cc9f8b…` | 树、父提交关系和源码已回读 |
| Chain 主线 | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 主线和整合候选分开记录 |
| Chain 原整合基线 | `66585be5b018df47fcc005ea9cb9ef544dd3e88d`；26 packages、39 procedures | 沿已有评估/会计接口推进 |
| Chain v13 本地源码 | S=`78d844dd500852ae80c5be6938f098a98edba8aa` | 10个实际源码/规范路径 |
| Chain v13 metadata | M=`6e783177b8915b060792d0016b2c1d700b6d6bdc` | 仅两个元数据文件；历史v2–v12共22个文件未变 |

后续主线四份关键文档实际回读表明：Objective 候选既有记录为331项选择、
296通过、35失败、另6项默认忽略；修正源码已准备，记录中没有新的 Rust
执行。T8 的10份 core 与10份依赖已恢复并通过静态准备检查，但 world、fit、
native 实际调用均为零。这些上游事项保持未闭合。源身份与完整差异名单在
交付包的 `native-exact-patch-validation/newer-main-overlap.json`。

### 现有 Cell 框架适用到哪里

仓库已有 prepare/infer/decide/commit/update 生命周期、精确统计量、版本化
候选、typed ports、带界反馈图、ordered head bank、冷加载和 FinalUse。
应扩展这些接口，把学习接入、当前版本切换和实际消费连起来；没有证据支持
为了“仿生”先整体推倒运行时。

`CellRoleV1` 当前定义11种语义职责：Representation、MemoryRead、Predictor、
Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、
Communication。角色描述本身不授予执行权限，也不表示已训练出11种认知能力。
早先“七类细胞”的概念分类不能直接当作当前实现类别的精确数量。最终边界
应由输入输出契约、失败模式、状态生命周期和实际贡献决定。

## 三、从其他 Agent 的可见轨迹获得训练数据

本轮先冻结8类数值工具、特征、拆分和选择规则，再启动不接收答案表的协作
Agent。由它选择工具请求，独立收集器执行并保留公开事件；实际取得8个
smoke 和64个训练请求，全部通过单独受理检查。

观察器核对任务、命令、参数、工具源码、退出状态、返回和样本身份。训练
目标由观察到的动作形成。原始 Codex CLI 两次捕获启动失败均保留，最终
producer 明确为 `collaboration-agent-selected-owned-subprocess-v1`，没有
把替代 producer 写成 CLI 成功，也未声称这些事件来自独立用户。CLI失败
保存捕获回执、退出状态和stderr摘要；受可见事件边界约束，原始stdout/stderr
不在该捕获器中完整保留。这与Circuit逐进程完整raw归档的保存范围不同。

详见[事件适配](round2_trajectory/OBSERVED_AGENT_ADAPTER.md)、
[恢复记录](round2_trajectory/EXECUTION_RECOVERY.md)与
[冻结协议](round2_trajectory/PROTOCOL.md)。教师模型自身推理成本未取得，
因此完整教师成本是未知项，不能记为零。

### 生产接入的实际链路

1. Exporter 在授权范围内导出可见事件，给出 episode、环境版本和用途范围。
2. 受理器核对动作及结果，把同一任务的重放、翻译和衍生记录归为同一簇。
3. 现有表示能表达的更新进入快速 head 学习；表示缺失形成新的表示学习任务。
4. 候选冻结后，独立未来任务与保留任务决定是否更新；失败也记账。
5. owner 按当前版本采用候选，持久记录，再冷加载并完成真实下一次使用。
6. 有用学习与普通服务分账；一次改善不能因复制多个 Cell 而重复支付。

本轮实现了一个受控研究实例的可见采集、候选比较及实际后续工具执行。
持久生产 exporter、独立用户来源、完整 owner 采用、奖励结算尚未由此完成。

下图表示完整目标链路；生产 owner 和结算仍按上述未闭合范围处理：

```mermaid
flowchart TD
    A["授权的可见轨迹"] --> B["来源与真实结果受理"]
    B --> C["冻结表示与动作契约"]
    C --> D["局部编程或拟合"]
    C --> H["表示缺失与新专长任务"]
    H --> D
    D --> E["未来、保留和成本比较"]
    E --> F["生产 owner 采用候选"]
    E --> I["NoUpdate 保留原模型"]
    F --> G["实际后续任务消费"]
    I --> G
    G --> B
    G --> J["服务与学习收益分账"]
```

## 四、失败驱动的四代方法与全部实际结果

初始特征为指令文本的64维 Q24 哈希 unigram/bigram；任务ID和数值数组不作为
特征。V1 未来/保留/后续使用数量为32/16/16；V2–V4各为64/32/32。
版本间模板不同，后续方法使用此前失败的信息改进；这是连续方法开发，不是
互相独立的确认性重复。

| 冻结比较 | 未来任务 parent→candidate | 保留任务 parent→candidate | 原先正确后退化 | 决策 | 实际下一次工具结果 |
|---|---:|---:|---:|---|---:|
| V1 pooled ridge | 6→28 /32 | 12→8 /16 | 6 | NoUpdate | parent 2/16 |
| V2 pooled ridge | 8→47 /64 | 21→16 /32 | 8 | NoUpdate | parent 4/32 |
| V2 residual edit | 8→52 /64 | 21→12 /32 | 11 | NoUpdate | parent 4/32 |
| V2 anchor constrained | 8→37 /64 | 21→17 /32 | 7 | NoUpdate | parent 4/32 |
| V3 feature extension | 10→64 /64 | 20→20 /32 | 0 | 本地 Selection | candidate 19/32 |
| V4 direct patch | 10→64 /64 | 17→17 /32 | 0 | 本地 Selection | candidate 32/32 |
| V4 ridge extension | 10→62 /64 | 17→17 /32 | 0 | 本地 Selection | candidate 30/32 |

七组比较共208次实际后续工具调用。每组包含 parent、candidate 和被选后续
head 的三个真实冷进程；原生分数按独立整数参考回读。后续动作又交给真实
工具执行，最终列不是只比较动作字符串。全部成本、原始输出和选择门在
[RESULTS.json](round2_trajectory/RESULTS.json)与
[RESULTS.md](round2_trajectory/RESULTS.md)。

V2–V4 的简单词法对照均为满分。这是能追踪误差来源的受控工具语法，不是
开放语言能力评测；V4 的32/32不能直接换算为独立用户的学习收益。

### V2：零空间保护的范围

对32个旧训练锚点作受约束编辑，原生类别32/32不变，最大分数漂移一个 Q24
单位；未见保留表达仍有7个退化。设锚点矩阵 A、更新 D，AD=0 只保证 A
行空间上输出不变。对新输入 z 分解行空间内外部分，zD=z_perp D。近似约束
E=AD 时，完整界为：

\[
\|zD\|_2\leq\|zA^\dagger\|_2\|E\|_2+\|z_\perp\|_2\|D\|_2.
\]

有限锚点低漂移不能推广为全语言不退化。两次向零截断的差只需一个最终
Q24单位余量，但实际求解残差与锚点条件数仍须计入。

### V3：局部表示与触发歧义

特征扩为 `(phi,h)`，只拟合新增8维局部坐标。h=0 时旧分数逐整数不变。
候选通过冻结门，但实际后续使用19/32。短语表含 `in`、`that` 等通用片段，
会造成多动作匹配。另一个独立问题是 ridge 扩展拟合一类输入的平均旧残差，
不能保证抵消每个新输入各自的旧响应。不能把全部实际错误追认成单一原因。

### V4：直接构造权重

V4 按预定规则裁掉同动作短语中的真子片段，只使用训练可见的短语映射。
令 h 为零向量或动作 one-hot，g=sum(h)，旧头为 phi W+b，构造：

\[
\psi=(\phi,g\phi,h,g),\qquad
V=\begin{pmatrix}W\\-W\\I\\-b\end{pmatrix},\qquad
\psi V+b=(1-g)(\phi W+b)+h.
\]

g=0 保留旧头，g=1 时旧响应在一次整数除法前精确抵消。本次权重构造没有
优化器和 BP。96个激活输入原生 one-hot 精确相等、32个零门输入分数不变、
128个旧头/重嵌入比较相等；有限执行与代数恒等式分别记录。

错误触发仍会精确地产生错误动作；value/uncertainty 写零不等于学到置信度。
移除冲突短语可能让歧义输入变为唯一匹配，因此短语表缩小不保证激活域缩小。

## 五、原生 API 与表示绑定

已发布来源账本和快照求值通过原始 release 包测试345项、零跳过。账本限制
256个来源、65,536条样本，保留撤回 tombstone，从保留来源重建精确统计量；
撤回最后一个来源返回无候选。它不代替来源授权，也不会自动去除进入 encoder、
先验、触发器或历史选择的间接影响。

快照求值只加载冻结 head，不夹带拟合；完整 head、encoder、动作轴、请求和
输入绑定独立核对。三个冷进程没有共享候选结果表。

新增 `HeadExactPatchV1` 只接受 `Preserve` 或声明动作，由内部构造 phi、
gphi、h、g，派生新 schema/encoder epoch、lifted parent 和下一 generation
candidate。调用者不能通过该接口独立提供不一致的坐标块。

`candidate()` 导出的普通 head 仍须配合正确表示契约；导出权重后再用任意
SharedEncoder 提供向量，不享有类型化展开函数的几何保证。请求/原 roster
完整身份须保留 `binding_digest()`，不能仅保存 action digest。独立静态
复核与实际包测试分别记录，详见[API复核](round2_trajectory/NATIVE_API_REVIEW.md)。

## 六、高效 Circuit：实际省略计算与完整成本

Circuit 研究使用保留的 MASSIVE 派生面板：114个训练来源、472个开发实例、
2,318个测试翻译实例，后者对应232个原始来源。训练覆盖60类中的38类，四个
语言 shard 分别37/25/25/27条。公开且已暴露的面板不按独立用户计数。
全部63维特征和60个输出动作保留，四个 native heads 覆盖16+16+16+12类。
five-expert router 使用按来源簇分组的 out-of-fold 目标和开发集固定采用规则。

| 方法 | 测试正确数 /2318 | 每输入 router / child 调用 | 实际采用 |
|---|---:|---:|---|
| pooled | 530 | 0 /4 | 保留 |
| fixed pooled | 530 | 0 /4 | 参考 |
| random expert | 378 | 0 /4 | 不采用 |
| dense mean | 470 | 0 /20 | 不采用 |
| learned lazy | 512 | 首版4 /4 | 不采用 |
| learned eager | 512 | 首版4 /20 | 不采用 |

lazy/eager 全部60个分数、选定动作摘要和完整日志逐字节一致。未选子头真正
未执行：child 从46,360降到9,272，减少80%。未选分支放置合法但会输出越界
的 head 时，lazy 成功而 eager 失败；选中该分支则正确失败。
learned router 修复 pooled 的2个错误，同时引入20个错误，因此保持 pooled。

第一阶段逐 token 直接写文件；第二阶段采用有界缓冲，然后 flush、同步文件
和目录，再执行 children。lazy 配对 wall 中位数363.096→188.821 ms，
pooled 仍更快且准确率更高。所有原始慢结果保留。

第三阶段合并同一 immutable router 的四次调用，保留各 policy 完整独立
decision。原生包110项通过，实际 router forward 9,272→2,318，child 和
decision 数不变。该阶段 wall 未证明稳定改善：per-policy lazy339.765 ms，
grouped lazy627.008 ms。没有据此宣称完整性能提升。

新的 `CellCircuitRouterGroupV1` 在构造时消费1–32个 policies，检查完整
router 一致性并私有不可变持有。每次 evaluate 仍实际运行 router，不缓存
旧请求输出。118项 release 测试通过、零跳过，覆盖并发、错误绑定拒绝、
未选分支省略及完整决策相等；10,448个源/上下文文件测试后字节未变。

随后固定150次调用全部完成，原先126次保留。在2,318输入规模，内部 route
中位数 lazy5.520→4.806微秒、eager6.823→5.780微秒；构造中位数约
0.751/0.801微秒。用这些样本中位数代入摊销公式，分别需2/1次查询补偿构造
成本。这是条件性实测代入，不是最坏情况保证。

完整 wall 为201.346→176.097 ms和297.489→280.638 ms，但计算未改变的
pooled 也114.812→75.871 ms，小规模还有逆转。因此报告内部改善，保持
“尚无稳健的因果端到端加速结论”。冻结 package 共486个发布文件，保存
728条完整 raw records；全部276次 driver 调用和负结果见
[Circuit记录](round2_circuit/README.md)。本地 pipe/file 字节不称为网络测量。

## 七、组织结构的明确优化目标

令版本化图 G 包含 Cells、表示转换、路由、放置、缓存和执行规则；按独立
任务簇 Z 评价结果 q、实际 CPU、延迟、通信及常驻内存，并明确硬容量、步数、
重试和超时。给定设计 horizon H：

\[
V(G)=H\mathbb E[q_G-\alpha c_G-\beta t_G-\gamma b_G]
-\sum_h\mu_hM_h(G).
\]

系数是明确工程选择，若称市场价格需另外依据。H 不表示已发生 H 次消费。
教师取得、拟合、编译与验证另记非负过渡成本 A(G,G')。若固定分布与成本下，
每次采纳满足 V(G')−V(G)−A(G,G')≥eta>0，且 V 有上界，求和即得：

\[
N\leq\left\lfloor\frac{V_{max}-V(G_0)}{\eta}\right\rfloor.
\]

该结果排除同一完整状态下的改善循环，不保证找到全局最优，也不保证本地
报酬最大化等于全局 NDU 提升。基于旧图的两个并发好更新可能争抢容量或互相
抵消，需串行采纳、联合评估，或证明独立可加并预留组合容量。分布、表示或
价格变化后需新 epoch，不能套用旧固定目标结论。

连续自适应候选按每次验证 look 分配终身错误预算 delta/[t(t+1)]，再分给
本轮候选。候选和样本数必须在新独立任务簇到来前冻结；重复使用暴露 holdout
不能靠缩小 delta 修复。V1–V4不符合该总体采样条件，没有被追认成总体证明。
即便临时假设八个未来模板为 iid 簇，V4描述性收益54/64=.84375仍小于
delta=.05时的示例保守惩罚.86541；还未扣成本和多重比较。实际模板也未建立
iid条件，因此该数字只是解释样本限制，不是V4的置信结论。

完整假设和精确有理数检查见
[组织理论](round2_trajectory/CIRCUIT_ORGANIZATION_THEORY.md)与
[独立数学复核](round2_trajectory/THEORY_REVIEW.md)。152个构造Q24案例、
1,520行恒等式和16,641个小规模截断比较均实际检查，但不是新增 Rust 执行。

进一步的[前瞻样本规模推导](round2_trajectory/PROSPECTIVE_SCALE_REQUIREMENTS.md)
把“用户更多”转成可检验条件：在明确的iid、效用界、错误预算和真实净收益
假设下，计算足以以指定概率接受好更新的独立任务簇数。它也给出零保留失败
仍对应正风险的有限样本界。全部数值是规划示例，没有计入本轮实验或用户数。

## 八、不同 Cell 的表示如何交换

相同维度不代表相同含义。若本地 Xi 与共同表示满足已知线性关系 Zi=XiTi，
可传输统计量：

\[
\widetilde G_i=T_i^TG_iT_i,\qquad \widetilde B_i=T_i^TB_i.
\]

正则项必须同时变换：局部 isotropic ridge 变为 lambda_i Ti^T Ti 度量；
正交或明确重标度的等距情形才能保留简单 isotropic 形式。有限配对锚点秩
不足时，Ti 在行空间外有任意自由度；满秩也不能证明任意两个大模型的非线性
latent 有全局线性映射。

先传输矩与先传输每行再Q24量化一般不交换。原生精确合并要求一致的实际
量化坐标和契约；本轮推导没有冒充已实现任意 encoder transport 或 general-
metric native ridge。工程上优先共享 encoder、结构化消息或单独训练验证的
adapter，并计入检查、序列化、队列、缓存失效及通信成本。

## 九、直接权重编辑能否替代 BP，HIA 能做什么

固定表示的线性 ridge、局部二次问题、给定触发器的精确补丁及可解算子的
系数，可以直接求解或编程。来源统计聚合等于同一全局目标的一次求解，不等于
平均参数。撤回有精确正规方程/块逆公式；本轮补齐正定性、误差和舍入边界。

如果表示未保留需要的信息，增加只看同一 phi 的 Cell 不能消除条件方差项：

\[
\mathbb E\|Y-f(\phi(X))\|^2=
\mathbb E\|Y-\mathbb E[Y\mid\phi(X)]\|^2+
\mathbb E\|\mathbb E[Y\mid\phi(X)]-f(\phi(X))\|^2.
\]

不同且有用的数据改善估计，新 gate/encoder 可能增加可辨信息；用户数和
算力数本身没有这种保证。深层表示、多模态对齐、长时间信用分配、路由学习
和未知神经算子的参数反演仍需明确目标、可识别性与算法。

HIA 对固定整数算子、机器计划、typed transform、条件跳转、稀疏执行和
资源边界有价值，可以承载已推导的计算并优化运行开销；语言本身不决定学习
问题的可解性。既有T3是反向时间伴随，HIA执行宿主给出的梯度乘法/clamp，
不能记为BP已消除。既有真实HIA consumer数值返回也不代替生产 owner 采用。

### 长期补丁不能无限平铺

d_next=2d+m+1。d0=64、m=8时为64、137、283、575、1159、2327、4663，
第六次超过4096输入上限。单步精确构造不是无限持续学习存储方案。
数学上可分解为条件执行：触发运行目标分支，否则运行原分支，避免复制旧
特征；仍需明确重叠优先级、gate搜索、适配、完整绑定、日志和通信成本。
实际因式分解原型另附冻结协议和结果，不改写dense V4的原始证据。

## 十、与最新原始研究的关系

实际核对的来源及实现关系在
[CURRENT_RESEARCH_20261227.md](round2_trajectory/CURRENT_RESEARCH_20261227.md)。

| 来源 | 值得研究的问题 | 不能据此推出 |
|---|---|---|
| [AlphaEdit，ICLR2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html) | 零空间保护范围、编辑残差 | 有限锚点保证全域不退化 |
| [StableEdit，ICML2026](https://proceedings.mlr.press/v306/ma26f.html) | 连续编辑尺度、白化、正则 | 全流程没有value-gradient成本 |
| [MeG，ICLR2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/7926a9c34166da5a6a681cc0fe6d8a28-Abstract-Conference.html) | 条件生成动态参数 | 无已有表示即可生成基础模型 |
| [SPHERE，ICLR2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/f11417063995b5f848e935fefd98bd32-Abstract-Conference.html) | 连续编辑几何稳定性 | 省略长期失败和保留评测 |
| [Decoupled DiLoCo，2026作者报告](https://arxiv.org/abs/2604.21428v1) | 弱连接learner、异步同步、慢节点处理 | 开放用户结算已完成；其central synchronizer仍存在 |

这里未穷尽2026年所有文献。OpenDiLoCo 作者仓库已声明停止维护，不能把历史
状态当作现成生产后端。外部论文性能没有移植为本项目已实现的性能。

## 十一、Chain 验证和发布限制

v13 读者连接来源冻结、完整 head 请求、真实 native subprocess、成对未来/
保留任务、全成本和真实后续 head。53项 native/owned 及73项源码/边界测试
通过；锁定依赖图和格式检查通过。657行来源 roster、10项源码 delta、
1,690项 native inventory 均记录。

精确 M 上的 workspace/all-targets/all-features strict Clippy 两次遇到
trnm-pon-node rustc 被SIGKILL，退出101，没有Rust诊断。第一次两个workers，
第二次一个worker并关闭debug/incremental。日志保留，底层终止原因未确认，
不写成已证明的OOM，也不把gate标通过。仅在明确资源变化后重试，最终结果
另附回执。源码、锁文件、特性和lint要求不放宽。

Chain `AGENTS.md` 要求 assistant 经 ProfHepta 的 HeptaRuntime 本地GitHub
通道写入；七个已知 H alias 均返回 `tunnel_client_not_seen`。这说明共享
隧道不可用，不说明物理设备离线。早期远端stage超时未取得job ID，未用新key
重发未知副作用。先前的跨主机执行结果保留，不算成本轮新远端执行。

Hepta 经已验证ProfHepta connector发布四个原生阶段，随后connector返回
GitHub API限额错误。后续先形成可审核的本地提交与bundle，不绕过限额或
替换账号。具体已发布/待发布划分以最终回执为准。

## 十二、剩余阻塞及闭合标准

机器可读[阻塞清单](ROUND2_BLOCKERS.json)逐项保留证据范围和验收出口，不按
条目比例推算项目完成百分比，也不把局部关闭写成总体目标完成。

| 阻塞 | 本轮进展 | 完成仍需的证据 |
|---|---|---|
| 可见Agent轨迹→样本 | 72个真实请求与严格受理；四代完整执行 | 用户实际Agent的持久exporter、用途范围与真实来源 |
| 无BP局部更新 | ridge、来源账本、约束编辑、精确补丁 | 非线性/多模态/长时序独立质量和完整成本比较 |
| 保留能力 | 保存V1/V2失败；零门结构性精确保留 | 语义gate误差、新任务分布的前瞻验证 |
| 稀疏Circuit | 真省略80%child；共享router、不可变组 | 独立任务超过同预算pooled；控制环境的全成本收益 |
| 长期组织 | 容量、成本、并发与误差预算的定义及证明 | 实际organizer、并发采用、漂移与负载实验 |
| 跨表示通信 | transport/先验/量化条件和反例 | 实际adapter、语义误差、通信成本 |
| useful work | 七份冷进程归档、208次实际后续工具执行 | 独立用户、teacher/encoder完整成本、生产owner与结算 |
| foundation model | 可复核的局部专长与组合基础 | 表示学习、开放任务、跨模态与长程能力 |
| Hepta发布 | 四个远端阶段已核验；后续本地提交 | 限额恢复、远端对象回读、受保护CI |
| Chain资格/发布 | 126测试、固定S/M、可转移bundle | strict Clippy、原private环境、HeptaRuntime通道 |

数值身份、正确任务结果、统计总体增益和有权采用/结算是不同证据。环境
阻塞不改写为理论已解决，延长实验时间也不替代方法改进。

## 十三、交付和复现索引

- [轨迹研究](round2_trajectory/README.md)：七组结果、四代协议与源码。
- [Circuit研究](round2_circuit/README.md)：全部执行、控制、逐次成本与失败。
- [数学复核](round2_trajectory/THEORY_REVIEW.md)：撤回、锚点、截断、局部补丁。
- [组织与传输](round2_trajectory/CIRCUIT_ORGANIZATION_THEORY.md)：假设、证明与检查。
- 轨迹 `evidence_pack/` 保存496个原始文件；六个片段无损恢复。七份Chain
  归档已在另一目录重新回读，原始时间、成本、PID和元数据保持原样。
- 最终Library包保留代码、完整原始证据、失败日志、Git对象和发布回执。
  解包或回读不称为重新训练；二进制、源码、工具链和执行次数分别注明。

实际持续时间由交付起止时间计算。没有把过去实验、暂停、定时任务或一个
长计算作业拼成“连续研究20小时”，也未宣布所有基础模型目标已闭合。
