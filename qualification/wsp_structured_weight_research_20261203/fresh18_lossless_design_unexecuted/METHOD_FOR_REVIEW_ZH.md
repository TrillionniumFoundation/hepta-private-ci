# 18 个固定权重模型的新世界配对比较：执行前设计

## 当前决定

本设计只回答一个新问题：**六个已固定的同目标 head 拟合模型，以及由它们按预先固定正交分解构成的十二个模型，在未用于这轮研究的新 IID/OOD 世界上，固定策略的端到端表现是否仍呈现已有机制？** 它不再给开发图上已有负结果的 patch 调参机会，也不把新图用作下一轮 fitting 数据。

当前执行状态为零：没有抽熵、生成世界、运行模型、计算新图价值、启动云任务或调用 planner。只有原 19 份文件（KEEP+18）的身份读取和可逆压缩打包已经完成，见 `PREPARATION_COST.json`；没有产生新的参数字。统计代码同样尚未执行。

样本量还没有冻结。由于全 seed law 的数值完成性/统一支持界尚未资格，当前推荐 **64 IID + 64 OOD** 作为有界的固定模型归纳机制检验；**128/256 每域只是资源/意义评估项，不是已获准扩大样本**。最终 n 和 CPU/磁盘预算必须在批接口旧图资格之后、任何新熵之前由独立审查写入不可变协议。不能看到新结果后增样、换 seed、删模型或换 CI 方法。

## 1. 固定模型、数据暴露和公平比较

顺序为三个 teacher（FULL_RAW、FIXED_B_RAW、FIXED_B_CALIBRATED）×两种 solver（DIRECT_KKT、PGD_FIXED）×三个 component（FULL、COMMON_ONLY、CONTRAST_ONLY）。加 KEEP，共 19 条策略。`MODEL_MANIFEST.private.json` 列出每一个完整源文件的 SHA、长度以及 Q147 原字；它绑定已完成六臂 RESULT a3470b13… 与构造 RESULT 69cbfd73…。十二个分解来自事先封存的规则，不从新图选方向。

所有模型的 core、trunk、B49、其它非 Q 字段必须与 cce6 原模型逐 typed-word 相同，并满足相对**同一原 cce6 anchor**的原 R0。这是相同可用范数预算，不是所有实际编辑范数相等；common/contrast 分解本来会改变实际范数，不在新数据上把它们重新拉到球面。六臂中 DIRECT/PGD 共享 teacher、训练数据与正则目标；三个 teacher 之间有意改变目标语义，不能把其差异归咎于求解器。

原 16 图和上一轮 128 图全部视为已消费的研究数据；旧负结果、旧回滚和全部训练失败保留。原 ENOSPC 前训练总 CPU 未知，必须继续写 UNKNOWN。新验证费用可精确记录，不得由此声称完整 DIRECT/GD 训练总成本已经相等或全部已知。

本轮 18 个固定模型全部接触相同的新 schedules、相同完整 states、相同 feature profile、相同 mask 与同一价值图。没有一个模型获得额外 test 标签用于拟合。sample unit 是完整 world；一个 world 内的数百状态不当作数百独立样本。

## 2. 归纳评估与验后回滚/规划分离

主结果是每个固定 checkpoint 产生的 **原始策略** 的 exact root value、所有状态 value 差、gross/fees、action flips 与固定规则下的失败。即使它在新图上明显劣化，也照样记录，不先替换成 KEEP 再报告“模型安全”。

可另外报告一个有明确名字的 `ORACLE_GRAPH_GATE_DESCRIPTIVE`：读取整张图的真值后，判断该固定策略是否满足 root/all-state 门，并显示若由这道门选择 KEEP 会怎样。这是额外信息访问下的参考控制，不能作为固定模型的归纳部署性能，更不能计成无损 edit 的成功率。

**本轮不调用 native strict planner、GPI、LP/QP、微分优化器、单点 lookup 修补或任何读图后产生新 Q 的接口。** 那些方法属于针对已知图重新规划参数的 transductive 任务。若将来比较，须另设同数据访问的传统规划/优化基线，另计看图与验证成本，并在新于其规划数据的图上验证泛化；不能插入本轮 18 固定模型表。

## 3. 抽样与失败处理

继续使用原两个有限 public 支持、prior_distance 三值、NumPy2.3.5 PCG64 与已绑定 `public_sampling.seed_for/public_world`。所有方法、模型、profile 和输出 schema 完成资格后，只抽一次 `32×2n` B entropy；按固定块构造全部 schedules，保存每一个原 block、完整 schedule、顺序和 SHA，**先提交全部 schedules 的 manifest，才构造第一张新图**。

执行顺序为 16 IID、16 OOD 交替。重复 schedule 保留原出现次数，不排除和任何旧数据的偶然碰撞，不补抽。新熵表示抽取时点独立于此次固定模型，不声称每个状态与所有历史数据绝无交集。

每个抽中的 world 必须保留一个状态记录：COMPLETE、具体技术失败，或者全局停止后 NOT_EXECUTED。超 cap、非有限、归一化/audit、存储 schema、原件绑定、profile、预算与进程错误均有原始记录。任何一项使整批 incomplete；不能把完成前缀升级为完整比较，不能删除失败 seed 再做总体 CI。未知远端提交只按同 request/job 只读核对，不换新请求重发。

## 4. 共享计算与原件去重

每世界只生成一次完整原 graph 和 X85；只执行一次固定 trunk 得 H49；只计算一次 B49 logit/sigmoid 与 terminal scores。每个固定 Q147 用原 source49 reduction 做三条 readout，合法 mask 与 first-index tie 完全一致。上界为每状态 **58 条 source49 readout**：共享 B 一条，以及 19×3 条 Q；不是把 19 次完整 four-head 调用误记为一次 B。

固定动作向量完全相同的模型，可以按动作原字内容缓存一次 exact policy value，再为每个模型保留独立别名/身份收据。哈希命中后必须比较完整字节，不能仅信哈希；计数同时报告 19 个 logical policies 与实际 physical unique-policy evaluations。原 Q147 完全相同也可按同样办法复用 readout。worst-case 成本一律假设 19 条都不同，不用已有质量结果猜测新图上会相同。

当前 HeptaRuntime 没有“一次 H/B、19 Q、全策略 exact values”的公共批入口。拟议小适配器只复用已有 `full_network_hidden::evaluate_hidden`、source49 readout 与 `Graph::evaluate` 的原算术次序，并增加显式 B 缓存/多固定 Q 调度；不复制优化器。它须另交完整源码/ELF/profile 审查。仅 `head_actions` 循环 19 次仍会重复 B，因此不能冒充已实现这项去重。

适配器资格只用已经消费的 IID003、OOD006 原件，所有 18 模型均验证完整 H/B/Q words、mask/tie、原动作与 exact values/trace，和旧六臂/十二投影结果逐字一致。验收标准是数值/身份一致，不是 NDU 好坏；旧负收益模型不能因质量差而从资格清单中删掉。先资格、后决定资源与 n、最后抽熵。

### 已完成的可逆模型载荷

19 个完整 JSON 的原件身份全部保留。实际已经制成：一份原 KEEP **384628 B**、十八份原 b2/w2 JSON 字节片段与末尾字节的补丁 **84023 B**，以及审计 manifest **17285 B**。每个候选用原 prefix/middle 加原片段恢复后，完整 bytes 与原完整模型逐字相等，原 SHA 完全一致。没有靠重新序列化浮点数或重新生成旧候选来压载荷。

另有 19×147×8=**22344 B** 的原 Q147 little-endian words 视图，用于批接口。远端必须先机械恢复完整模型并核原完整 SHA，再核这份 word 视图与已验证原件相同；不能把一个小 Q 包的自报完整 SHA 当作已检查完整 checkpoint。

新输入载荷约 **508280 B**（四个核心文件相加），还需加入代码、profile 和资格收据；明显小于把十九份完整 JSON 各传一次。全部是私有 Hepta 数据，只能沿已授权私有入口，不进入公开 Kaggle data/notebook。这里没有进行任何新上传或 provider 操作。

## 5. 固定指标和配对比较族

所有 root 值、G/C、差值、全状态下降/持平/改善计数、动作/费用结果以 exact stored-word algebra 计算，显示为小数时只作显示，符号与门使用精确数。

固定均值比较族共 **66 项**：每域 18 模型减 KEEP（36），三个 teacher×三种 component 的 DIRECT−PGD（18），六个 teacher/solver 单元的 FULL−COMMON−CONTRAST+KEEP 四格交互（12）。IID/OOD 分开，不能事后只挑较好域，不能把世界总体均值与 state 平均混淆。

另有 **72 个尾部比例端点**：18模型×2域×两条阈值，分别为根差<0、根差<−1/20。原 root/all-state负例完整保留；all-state 下降只是每个完整图上的精确诊断，不借节点数扩大统计样本量。

提前定义实质效应：相对 KEEP 的 mean improvement>**1/20**；DIRECT/PGD 的实际等价区间为 **±1/100**；严重根损失为差值<−1/20，研究用严重损失率目标为≤**5%**。这些不是经济货币单位，更不是自动部署门。所有正负结果都会报告，不能因为一次实质效应门没过就续抽样。

## 6. 统计层默认禁用总体 CI

**当前 `population_inference_enabled=false`。** 原 128 图只提供 admitted 样本范围，尚不能证明全部 seed law 数值完成且所有 root 差全域有界。即使新一批全成功，也不能补成这个缺失定理。

只有在抽熵之前已经独立审查并绑定全 law 数值完成性、统一范围、i.i.d. 抽样前提，才可在最终冻结协议中启用下面固定公式。否则只报告完整固定样本精确统计，并把总体区间留 null；不对 admitted 子样本或技术失败指示随意套二项独立模型。

启用时，66 均值端点分别用 Hoeffding 与 Maurer–Pontil empirical Bernstein 两个区间的交集。每端点错误预算分别为 1/6600 和 1/3300；72 个尾部端点用一侧 exact binomial inversion，每端点预算 1/3600。总族错误上界恰为 **1/20**，不要求各模型之间独立。

对范围 [a,b]、W=b−a、n worlds、无偏 sample variance s²，源码使用固定 ln 上包 L=10：

\[
h_H=W\sqrt{10/(2n)},\qquad
h_{EB}=\sqrt{20s^2/n}+70W/[3(n-1)].
\]

`sum_{k=0}^{32}10^k/k!>13200` 给出不依赖浮点 log 的证明。平方根向外到 2^-96；二项上界用 80 次 exact dyadic bisection，返回保守上端。所有比较原 rational 值，不用小数下溢判断符号。`paired_statistics.py` 当前没有执行。

参考为 Maurer & Pontil (COLT2009/arXiv0907.3740v1) Theorems1/4 和有限族 union bound；已打开论文原文。更复杂的 betting 区间可能更紧，但本轮不会在见到样本后切换到它，也不会把窄区间当成补全 law 支持的替代。Waudby-Smith & Ramdas arXiv2010.09686v7 仅作为另一个明确未采用的设计背景。

## 7. 样本量的意义和资源门

新信息是固定模型的归纳行为，当前目标不要求所有模型变好。全 dev 已有不合格结果，不能为了让其翻盘而增加 test 次数。

若启用严格区间，n=64 时，即使某个尾端点零事件，72项族下的一侧上界仍不能保证≤5%；n=128也不够，n=256才可让零事件通过该5%阈值。要验证1%尾率，需要更大样本，当前不作这个承诺。

均值方面更严格：即使 n=256 且 sample variance=0，预定 EB 半宽中的线性项仍是 **112/153≈0.732**（W=8）。本设计不能宣称拥有识别0.05微小均值提升的能力。最坏分布的 Hoeffding 半宽≤0.05需要 n≥128000/域；固定 EB 仅消掉其线性项到0.05也需至少3735/域，且这不是完整功效保证。因此当前默认 CI 不合格时，多花四倍计算从64到256，不会自动闭合统计泛化 blocker。

完整 state/存储界在新版配套文稿。旧2^-64网格admission撤回且从未执行：任意有限F64深度6的V/G/C采用可变长canonical dyadic，通用每scalar≤1847B，不舍入或筛seed。原producer完整JSON/wire及全部原始输出保留远端；每world按64MiB原件+64MiB归档副本、另1GiB全局开销预留。64/128/256每域需17/33/65GiB，压缩节省不用于降低准入；本地仅拉小清单/统计。源schema及新批接口仍待完整资格，最终n与CPU/wall预算未定。

当前已有的20.502678 CPU/28.631631 wall只对应旧128世界、两模型及当时重复验证，不能简单乘模型数当保证，也不能说18模型仍只花20秒。新批适配器旧图资格须报告每阶段耗时、状态/边/乘加/DP/Bellman检查数及产物 bytes。由 worst-case1317 states/1316 edges和不假设策略相同的19模型上界，给出保守运行预算；CPU与wall硬门仍只保证超预算失败，不证明一定能完成。

待议 n=64/domain 的起点预算为：资格≤20CPU/45wall、抽取≤5CPU/20wall、完整评价≤120CPU/180wall、聚合≤10CPU/30wall，另有完整外层180CPU/300wall门覆盖 setup/hash/archive；不是现在的执行授权。n=128/256不能自动继承这份预算，必须先提交真实完整储存/算术量/资格成本方案再冻结。

## 8. 全成本与停止条件

报告分开列：历史原训练 UNKNOWN；已知原恢复/构造/验证成本；本次 metadata-only 原件打包；新代码/编译/旧图资格；一次熵与schedule；每图 producer、trunk、B、所有Q、unique-policy DP、完整localBellman检查、root occupancy G/C；统计；临时文件、哈希、归档、传输和 owner。共同成本只计一次，同时提供每模型边际工作量，不能把共享特征标成免费。

任何预条件、byte/profile parity、模型保护/R0、存储范围、完整计数或预算失败都停止并保留原件，不换目标，不放宽门，不补抽样。当前待闭合的执行条件是 **批接口+数值资格、完整可逆储存schema资格、最终n/预算/合法资源入口**；总体CI还另缺全law支持/完成性证明。

本设计结束后新 batch 也成为已消费研究数据。任何后续修改参数的研究必须明确使用的是 development 数据，不能在同一批上再称 fresh 验证。


## 预执行修订记录

v2只撤回未执行的粗网格存储门与80B state压缩要求，改任意finiteF64的无损变长值和完整原件远端留存。18模型、两域支持、逐世界配对、66/72统计端点、预声明效应、原半径、所有未选样本数/禁用CI及训练费用UNKNOWN均未改变。没有导入/调用dyadic_transport或paired_statistics模块，没有新seed、图、NN、DP或参数编辑。
