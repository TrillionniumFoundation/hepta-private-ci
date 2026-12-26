# 联合轨迹与两步 PEN 递归 NDU 控制
版本1.1；数学与接口交付。没有执行候选、模型、训练、HIA、H、宿主命令或 ref 更新；没有读取 UJI 样本、标签、预测或质量。现有 HEADS、拆分、α、16条回退规则、fixed48与待执行UJI200均不改。并行作者已冻结的两步方案为[S1]；本稿给出其可证明范围及一般递归后继的必要条件。

## 1. 识别问题与现有 teacher 的准确边界

**各stop的边际输出/准确率不足以确定联合终端效用，也不足以确定观察后重选动作的continuation Q。** 一般非线性递归评价还需要内部信息揭示顺序或完整段算子，不能只存endpoint/duration/总费用。

原PEN teacher比边际汇总丰富：[S2]对同一完整输入分别启动stop4/6/8三个新session，核相同common4 words，然后各付一次Emit。[S3]按global digit/pair/stop联结保存。因此，在固定确定性模型/数值profile、准确索引、相同前缀及可分离child条件下，可重建冻结样本上的联合终端表。它不授予Emitted→Ready恢复权限，也不识别未记录的随机故障或completion时延law。

须分三种结论：
1. 固定有限样本的完整同源行可计算一个冻结policy的逐样本联合终端损失，无需输出独立性。
2. 未观察任务的条件价值需要条件样本设计/模型假设、coverage与误差界，fit表和ridge residual本身不足。
3. 真正执行必须从真实Ready session出发，保留全部预算/paid/failure/clock及新计算费用；离线联结不是原生路径验证。

## 2. 最小真实控制图与精确状态

先付两个begin和两路各四个point，到真实Ready的44，paid_mask=0，未提前计算任何decoder。每个宏动作是同一child连续两次原Refine，逐次核view，首错停止。

| 当前决策状态 | 左 | 右 | 不可借用的路径 |
|---|---|---|---|
| 44 | 64 | 46 | 不可免费预算未选支 |
| 64 | 84 | 66_LR | 48不可达 |
| 46 | 66_RL | 48 | 84不可达 |
| 84/66/48 | Emit(0)→若需head0→Emit(1)→若需head1 | 无第三次分配；每步首错停 | 已Emit的child不可重开 |

成功路径均为2begin/12point/2原paidEmit。64与46是不同stage；66_LR/RL不能仅凭计数相等就合并完整state。学习提前Emit不在此目录。

[S1]已固定hybrid decoder：stop4/6保留原paid head后追加冻结PNPSH001新头，stop8用原paid F32。84/48各有1新F64 head，66有2个。feature仍F32(sum/8)+last，不改sum/k。新critic feature224维=32个已知原坐标+两路96个已计算F32状态词，不是旧192维common4。

令h为合法可观察计算历史；状态必须分为权威D与可学习z：

| 字段 | 必须精确 | 可学习范围 |
|---|---|---|
| task/model/decoder/numeric/catalogue | 全身份、外部效用与单位 | 不允许换目标冒充改善 |
| input/encoder context | 完整绑定、已知信息时序 | 付费feature投影；充分性需另证 |
| cursor/mode/stage | 两路point、Ready/Emitted/Failed、active_cell | 不压缩权限 |
| neural state | 原私有voltage/filtered/sum/last、decay/spikes/events | critic可投影，不能覆盖真实state |
| resource | 15维limit/used/remaining/held；额外head/critic/IO账 | 未来核可估计，当前账不可预测替代 |
| paid/completion | paid_mask、output/attempted words、produced/delivered区别 | 内容可投影，存在性/身份精确 |
| timing/history | deadline、paused local clock、LR/RL、未决调用 | 未来时延law需单独识别 |
| risk capital | 每原根权重顶点/每输出承诺 | predictor不能自动当上界 |
| belief | 必要隐藏任务/目标/累计量的条件law | 有明确表示/更新误差才可压缩 |

全部原坐标请求初始已知；[S4][S5]是确定性计算，不存在已实现的内部Brownian。可测性不禁止程序免费计算未来，因此admissible program还须限定Refine/feature/critic/decoder/查表及费用，不能仅靠filtration表述。

更精确地，若数值epoch固定、H_k=F_k(x)确定且初始信息已含完整x，则σ(x,H_k)=σ(x)，所以P(Y|x,H_k)=P(Y|x)。计算出的hidden state并未增加关于标签的统计信息；它改变的是已完成计算、可用读出和有限程序的实现成本。只有明确另有随机返回/时延/输入揭示时才需相应新belief更新。不能把依赖中间feature的有效有限计算策略，说成已经获得新的外生观测或Bayes信息。

原view不是restore API。Emit不推进神经point，但会改变mode、费用及attempted logits；可投影其神经words供离线训练，不能伪造Ready receipt。全局portfolio账也不能直接与单child teacher账比较。

## 3. 四个精确有限反例
这些是解析输入/结论，未生成随机样本、未调用候选。COUNTEREXAMPLES.json给完整有理表。

### 3.1 相同两输出边际，不同联合moment
错误e_L,e_R∈{0,1}，r=1−(e_L+e_R)/2，a=exp(−η/2)，η>0。
law C：P(00)=P(11)=1/2；law A：P(01)=P(10)=1/2。
两law的q_L=q_R=1/2，但
\[
 M_C=(1+a^2)/2,\quad M_A=a,\quad M_C-M_A=(1-a)^2/2>0. \tag{J1}
\]
有理示例a=1/2给5/8与1/2；它不是η=5的实际指数，也没有新exp计算。
一般二元错误有
\[
 M=a^2+a(1-a)(q_L+q_R)+(1-a)^2p_{11},\quad
 \max(0,q_L+q_R-1)\le p_{11}\le\min(q_L,q_R).            \tag{J2}
\]
固定η下，一致的M/q_L/q_R可恢复该特定终端2×2表；独立clip分数不保证一致。恢复此表仍不恢复中间观察、时延、failure或一般多模态joint law。

### 3.2 每个固定动作的联合终端表相同，条件最优动作相反
付费动作后可见O∈{0,1}均匀，再选L/R；两个输出correctness均等于b。
world P：b_L=O、b_R=1−O；world Q：b_L=1−O、b_R=O。
两world的O边际和每个固定L/R的联合终端表均相同。policy在O=1选L、O=0选R，则P中r≡1，Q中r≡0；moment分别a²与1，O=1的最优suffix也相反。缺失的是O与动作返回/assessment的条件联合关系，不是更多优化步骤。

### 3.3 相同terminal/duration/总费用，不同内部揭示顺序
令X∈{0,1}均匀，固定有限y-only flow
\[
 \phi(y)=(y+y^2)/2=y+f(y),\quad f(y)=(y^2-y)/2,\quad y\in[0,1].
\]
它保序、Lip≤3/2且盒不变。Early图先揭示X再flow，Late图先flow再揭示X；均有一个同费用flow及一个同费用reveal、同terminal X，但
\[
 V_{\rm early}=E\phi(X)=1/2,\qquad
 V_{\rm late}=\phi(EX)=3/8.                              \tag{J3}
\]
这是两个明确有限递归图，不是PEN新增随机机制或连续NDU解析解。内部filtration不能从endpoint joint law补造。

### 3.4 原根权重族不允许逐节点换最坏law
四个等权根样本，A={1,2}、B={3,4}，损失d=(1,0,1,0)，
\(U_\epsilon=\{(1-\epsilon)U_4+\epsilon\nu:\nu\in\Delta_4\}\)，0<ε<1。
原根最坏损失为(1+ε)/2。若根用均匀law给A/B各1/2，A内用偏重样本1的条件law，B内用偏重样本3的另一个条件law，得到
\[
 {1+3\epsilon\over2+2\epsilon}>{1+\epsilon\over2},
 \quad\text{差}={\epsilon(1-\epsilon)\over2(1+\epsilon)}. \tag{J4}
\]
ε=1/512时为515/1026、513/1024，差511/525312。拼接出的分布不在原U中；局部worst-case Bellman已改变问题。

## 4. 最小联合记录与识别定理

### 4.1 需要的条件核，不要求全部反事实联合分布
对每个合法可达h,a，需完整联合row
\[
 K_{h,a}(o,h',\delta t,\delta w,\mathrm{status},
         \mathrm{paid/output},\mathrm{internal\ marks}). \tag{J5}
\]
同一atom绑定所有字段，不能把output/duration/failure/费用的边际任意相乘。h'由真实可见o及权威执行state构成；仅在隐藏标签上不同的atoms必须共享同一可观察child及资本，不能让atom ID变成额外观察。terminal G、逐输出assessment和完整B/microstep driver也须固定。

不必观察所有互斥动作的反事实joint law。对单一policy的递归值，覆盖合法history-action的条件联合核与顺序连接即足够。只有声明pathwise paired identity、共同seed、anchor/fallback等耦合性质时，才需附加相应coupling合同。同一条实际执行路径内的跨输出/跨时耦合则不能省略。

从行为策略轨迹估计K，还需条件可交换性/无未控制混杂、action coverage及明确采样设计；任意自适应轨迹不自动满足固定独立条件抽样。离线标签仅用于固定assessment/fit，不进入actor或样本ID查表旁路。

**识别定理。** 有限可观察history tree上，两模型有相同terminal、完整B、联合K、合法菜单及信息/费用合同，则任意相同合法history policy的递归值、风险与failure/费用分布相同。
**证明。** 终端相同。逆拓扑归纳：policy在相同可见history选同action；相同B作用于相同child值，风险/分布以相同K组合。逐层至根。不使用输出独立性或B的线性性；pasting按可观察child，不按隐藏atom。J1–J3说明若删掉不同必需部分结论会失败。□

### 4.2 原teacher可连接的具体范围
[S2][S3][S6]的行键是phase/global_digit/input，pair=i对应digits2i/2i+1，stop顺序4/6/8。A=pair[0,256)训练已冻HEADS；B=pair[256,512)拟合新suffix/root。B首对为global512/513，即teacher_06零基32/33行。risk_training_head_outputs的局部digit0不能当global0；后继必须显式保存slice起点。

final_view保存96神经词、进度/mode/费用，但它是post-Emit。offline projection保留此来源类型，只取允许神经words，不构造假Ready receipt。若固定确定性模型下相同prefix、无跨child数值副作用且真实continuation/顺序资格覆盖所需域，可按同pair联结44/64/46及终端的神经words和同一decoder输出。现有有限live资格不能自动扩为全部输入的故障/时延或数值保证。

这种联结识别冻结有限样本的数值部分，仍需真实程序提供full15账、LR/RL时序、故障、deadline和新增head/critic费用。没有观测的failure law不设0。对“只存边际”的反例不能倒称原teacher也只存了边际；真正应拒绝的是丢掉pair/trajectory key后的汇总，或把联结后的表误当可执行session/总体条件law。
