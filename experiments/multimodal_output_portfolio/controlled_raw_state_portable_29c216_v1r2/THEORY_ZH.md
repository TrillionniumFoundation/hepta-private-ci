# 可达 raw-state、实际 refinement 与有成本控制

## 独立问题与数据

本包定义全新、有限、任务自有的合成问题，不移植或缩减 full H2，不使用旧两条 development 或七视频的输入、目标、owner、native、codec 或 encoder。四坐标仅是合成输出通道，不是实际 TIAV 质量。本实验检验当前 raw 缺失是否造成可达状态 alias，以及添加该观测能否在相同训练预算下改善实际带成本的控制目标。

输入为全部 16 个 x∈{-1,+1}⁴。目标是复制输入的四字节表示，任务定义完全公开，不读取隐藏答案。raw 从四个零开始；一次 refinement 只更新所选坐标：
\[
r'_m=(r_m+x_m)/2,\qquad r'_j=r_j\ (j\ne m).
\]
六个初态 profile 的 warmup 次数固定为 (0,0,0,0)、(0,1,1,1)、(1,0,1,1)、(1,1,0,1)、(1,1,1,0)、(3,3,3,3)。按模态顺序逐次真实计算这些操作后才得到初态；不是把任意数组当作可达状态。每个输入六行，共 96 行。正号个数为偶数的八个输入全部六行进入训练，共 48 行；奇数的另 48 行只作预声明的训练前与训练后评价，始终不参与更新或菜单选择。拆分、超参、初态及 direction 先冻结，不按评价选择更新。公开有限合成评价不构成自然多模态或人群泛化。

每行另有两次可选 refinement，即 H=2。相同 x 的四个 length-3 warmup 有相同输入、warmup 总量和剩余预算，缺陷却在不同 raw 坐标；这些是构造出的可达 alias 候选。完整原 warmup 动作路径、每次 raw 和 warmup endpoint 的字节输出都保留；不声称逐步生成了中间 hard 字节。策略不能读取 row id 或具体 prefix 次数向量。

## 硬目标、费用与递归目标

\[
q(r_m)=\operatorname{round}_{ties-even}(255(r_m+1)/2),\qquad
G(r,x)=1-\frac1{4\cdot255}\sum_m|q(r_m)-q(x_m)|.
\]
raw 保持 [-1,1]，故字节为 0..255，G∈[0,1]。保存 exact Fraction G、四个原字节和原 raw。actor 参数不改变 refinement；因此本次训练梯度不穿过 round、argmax 或 hard terminal，而是通过平滑策略 law 改变真实硬输出路径的概率。G 就是本新任务的硬目标，不是另一个 proxy/lower terminal。

P=1/2000。warmup 的共同准备费 nP 在行根外扣一次。每条继续动作在 inverse 后付 P，每次实际 actor 决策在 action CE 后付 P。H=0 不调用 actor。直接 Stop baseline 不运行 actor，省去该费；固定 schedule 不调用 actor，但真实 refinement 逐步付费。该统一事前价格不是新硬件成本标定。

固定 eta=4、rho=1/20、kappa=1/32：
\[
F(y)=(1+\rho)y+\kappa y^3.
\]
可形式上取 A=3/16 的两原子 C0，但此新确定性转移的两个孩子相同，Z=0，风险项恒零。这里只实现这一明确 restriction，不声称覆盖原 H2 随机事件、psi、全盒偏导或 native。
\[
V(r,0)=G,\quad
Q_0=G,\quad Q_{m+1}=F^{-1}(V(r'_m,H-1))-P,\quad
V(r,H)=C_4(\pi,Q)-P .
\]
每行根减 nP 后，再作训练或评价集合各自的均匀 context 规范化负指数 CE。准备费虽然没有参数导数，却影响 context posterior，不能从训练前向中省掉。

另外单列 external_hard_net_CE：完整 terminal path law 的 G 减 warmup/refinement/actor 累计现金费，再作共同 context/path CE。这个指标没有 F 的非线性耗散，不能与 recursive_training_NDU 互换。二者、hard G、完整路径与预期次数均报告，排名不利也保留。

## 两臂的同容量训练与完整反向

两臂均有 5×22 权重与 5 偏置，共 115 个新合成参数，同零起点，盒 [-4,4]。特征为四个输入、四个当前槽 (1-x_m r_m)/2、remaining/2、warmup/12、十二个零。coarse 将四 raw 槽遮蔽成零，raw-aware 保留。两臂均先计算再遮蔽，affine/sigmoid 数量相同；不另给 coarse 更便宜的推理价格。

head 为 -0.35+1.35 sigmoid(raw)，logits 为 4×head。两臂独立固定执行 16 步：各自完整训练目标梯度，weight/bias 两块分别 L2 归一，步长 1/16，上升后投影到 [-4,4]。零梯度保持零；不搜索方向、步长或 epoch。原梯度、norm、方向、投影前后参数和 clipping 全留存。

令 prior=p、负指数 posterior=beta。CE 对 Q 的 bar 为 beta，对 logits 为 (p-beta)/eta；故 raw bar 为 seed*(p-beta)*1.35 sigmoid'(raw)。继续 child seed 再乘 1/F'(y)。同一参数在各层的 actor 直接路径与 child-value 路径均累加，context posterior 最后合并各行梯度。不能冻结后继策略后称完整梯度。

仅两个预声明中央差分检查：每臂初始零参数处一个。110 weight direction 为 ((index mod 7)-3)/64；bias direction 为 (1,-1/4,-1/4,-1/4,-1/4)。h=2^-12，atol=2^-20，rtol=2^-10。四个 endpoint objective 完整保留。该经验门只检查实际训练的光滑链，不证明所有方向、全 IEEE 精度或硬 argmax 的导数；不加最小 signal 的相对精度主张。

## 对照、oracle 与 alias 推论

对照包括：入口直接 Stop；两学习臂的初始与固定第 16 次更新后策略；训练 48 行从全部长度 0、1、2 的 21 条固定 schedule 中一次选定的菜单；同两步上限且同 actor 决策费的全状态 DP oracle。菜单只按训练 recursive 目标选择，相等按固定枚举顺序；随后不按评价重新选择。它是强事前 schedule 对照，不称为独立训练 decoder。

DP 对每个 F inverse 用 Fraction 固定 64 次二分，逐 lower/upper endpoint 保存最终 F 不等式。max 区间为各行动 lower 的最大值和 upper 的最大值；重叠时记录全部可能最优动作，不能伪造唯一 winner。actor 训练与评价使用明确 F64 近似、固定 64 次 bisection 和已有 normalized CE，保留端点/残差；不能把 F64 actor 值自动视作严格 oracle 区间。

在固定动作值下，CE 对概率的最大值是最大动作值，因此确定性 Bellman DP 是全状态参照。它不代表可免费部署的 target oracle、新生成器能力或已经采用的权重。真实 endpoint 和收费都不因 oracle 改变。

若某 same-observation 组四行从严格区间确认不同的唯一最佳继续动作，且最小 gap>0，任意共同 coarse 概率至少有一行给其最佳动作不超过 1/4。CE<=均值给该行固定表 regret>=3gap/4。coarse 后继值若不超过 oracle 后继值，单调性使这个有利 oracle 表继续给上界。程序必须从原严格返回验这些前提，不硬编码 alias_gate=true。源中 raw 槽遗漏本身不是实测错误结果。

本问题含真正的继续/停止选择：冷初态 refinement 改变字节质量；高 warmup 的新增质量可能不足付耗散与费用。程序不要求任何臂必胜，不把 oracle 上界改善说成生成器提升。actor 生成的完整有限路径表才是实际策略结果。

## 固定计算与资源

每个 row forward 21 raw 节点、20 refinement 边、5 actor 节点。每臂 16×48 个有 reverse 的 row，before 评价 48、两个 FD 端点 96、after 全 96，共 240 个无 reverse row。总计 2016 row forward、40320 枚举 refinement、10080 actor forward、7680 actor reverse、32 更新。所有枚举是离线真实计算成本；不能冒称一次单路径部署的最多两步。

schedule 与 oracle 另账：训练 schedule 21×48=1008 行，固定 winner 后 96 行；oracle 96 行、1920 条边、3840 个 inverse endpoint，各固定 64 个 Fraction bisection。数据 warmup 384 次。没有随机采样或自适应矩阵。

标准库、单进程、无 private manifest、无网络/模型/native。数学 wall480，封口读回另60，全局540秒；CPU500/540，AS512MiB。正式 public profile600 与实际 task-owned allocation 仍由根准入。原 records 硬上限27MiB，全部原件29MiB，完整 ZIP_STORED 上限30MiB，receipt/result各不超过0.5MiB，三个artifact合计不超过31MiB。超门真实失败保留前缀，不能删除原返回或减步重跑。

本实验只训练 policy，固定 refinement 不是 11 块或 encoder/decoder 学习。它检验可达状态观测与有成本控制的一项真实缺口；不改变 H2、N7、paired 的原定义、价格或结果。
