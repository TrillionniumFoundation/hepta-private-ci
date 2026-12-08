# 有限 catalog 的条件 target oracle 与正流 native 接口

本文关闭一个有限、明确的 oracle 定义缺口：当完整数据 law 已冻结、真实公开输入完整保留、生成过程不读取私有 target 且没有 target 相关的外部反馈时，可以精确枚举条件 target law，供 positive-flow harmonic 控制的叶节点独立查询。它不证明一般真实世界 hidden-target posterior 可得，也不把 single-output 偏好效用当 distribution-proper 训练目标。

## 1. Catalog 必须按真实可观察输入分组

冻结有限 catalog `I∈{1,…,N}`，原质量 `w_i>0,Σ_i w_i=1`，target 为 `T_i`，实际 preprocessing 产生公开输入 `x_i=P(T_i,mask_i)`。当前 `q.data_law` 的完整 case 均匀抽样对应 `w_i=1/N`；不能去掉重复 target 后改为均匀抽唯一 target。

令 `C_x={i:x_i=x}`，`p_x=Σ_{i∈C_x}w_i`。精确条件 law 是

\[
P(T\in A\mid x)=\sum_{i\in C_x}\frac{w_i}{p_x}\mathbf1\{T_i\in A\}. \tag{1}
\]

重复 target 可以合并，但只能相加原质量。不同 mask、token 顺序、shape、dtype、长度或其他公开 metadata 均是 x 的组成部分，除非另有明确的观测等价证明。原生实现应记录全部 actual public typed bytes；hash 仅用于索引，碰撞合并前仍比较完整 canonical bytes。不能只用压缩 encoder 状态、tensor 均值、source ID 或近似浮点距离分组。

每个 group 的可观察预算、偏好参数等若不同，也应纳入声明信息状态。私有 case/target index 不得作为隐藏的额外 actor 输入。

## 2. Generated history 不更新这个 posterior 的充分条件

固定模型与 actor 参数，令所有生成、动作和 emission 创新 R 与 I 在给定 x 时独立。整个可观察生成历史满足

\[
\mathcal H_t=F_t(x,R),
\]

允许策略自适应地依赖 x 与此前完整 native state。只要没有其他 target 通道，就有 Markov 关系 `T→x→H_t`，从而

\[
\boxed{P(T\mid x,\mathcal H_t)=P(T\mid x).} \tag{2}
\]

证明：对任意 group 内 i，条件历史的 law `P(H_t∈B|I=i,x)` 都是同一个 `Q_x(B)`。因此联合概率分解为 `w_i Q_x(B)/p_x`；Bayes 后公共因子消去。零概率历史只需选择任意版本，不改变 oracle 的实际 law。

下列情况不在此结论内：

- target 或 group 内 member index 进入 encoder、actor、core、emission、seed、可观察偏好/预算，或进入 actor 可见的 target-dependent elapsed clock。
- 外部反馈、奖励、传感器观测等在给定 x 后仍依赖 target；此时必须更新 posterior，不能沿用式 (1)。
- 只保留压缩状态而丢掉 x；压缩状态一般不能代替 `x,H_t` 的完整信息。

第一 native scope 应固定 unit-credit/horizon metadata，真实耗时只写 planner ledger，不把私有标签处理耗时回流为 actor feature。已记录的 RNG 状态是重放证据，不是策略可查看的未来随机数；数学条件使用独立创新的理想 law，不宣称有限 PRNG 的严格独立性。

## 3. 正确的叶节点：先 reciprocal，再积分

先采用 single-output preference `G(Y,T)=1+k(Y,T)`，冻结 `k∈[0,1]`，故 `G∈[1,2]`。这不是 proper-distribution 目标；选择它只为最小正流接口资格。

给定真实 observed terminal state `s`，其中仍含 x，输出 `Y` 由冻结 generator/emission 的正确条件 law 生成；另独立抽 `T'~P_catalog(T|x)`。使用

\[
X=\frac1{1+k(Y,T')}\in[1/2,1],\qquad B\mid(Y,T')\sim\operatorname{Bernoulli}(X).
\]

于是 `E[B|s]=C_H(s)=E[1/G(Y,T)|s]`。每次 oracle 调用都需 fresh target、fresh emission 和 fresh acceptance innovation，在同一个不可变 s 上查询。可以缓存确定性的 model outputs/类权重，但不能缓存某次 target、媒体、text 或接受 coin 来替代独立重复查询。

若对 text 做 Rao–Blackwell，必须计算 `E_text[1/(1+k)]`。`1/(1+E_text k)` 是不同 utility。首版直接采样真实 canonical 四媒体、再计算其 k 最容易审查；所有 codec、target draw 和 kernel 工作计入叶 primitive。

形式上可把隐藏 target/最终 emission 的评价放在交付后的终端 revelation 步，此步没有可优化动作、没有正即时流。观察到 s 后的 boundary utility 是 `(E[1/G|s])^-1`。这避免把尚未观察的 T 错写成此前 filtration 中已知的状态。

不能复用根开始时抽到的那个私有 T：即使每次查询的无条件边缘正确，给定 s 的多次 suffix 会因共享 T 相关，递归或直到成功的非线性操作因此换目标。每个假想 continuation 必须是一份正确的独立条件世界。

## 4. 内容层正流与虚拟 data root

对固定 policy φ、固定 horizon、五内容动作，内容层设 `i=β=1/2`。记 `C_t=1/U_t`，

\[
q_t(s)=E_{\pi_\phi K}[C_{t+1}(S')|s],\qquad
C_t(s)=\frac{2q_t(s)}{1+q_t(s)}. \tag{3}
\]

由 `C_H∈[1/2,1]` 反向归纳，所有 C 仍在该区间。已有 fair-failure Bernoulli oracle 在这里适用，但其条件子查询必须满足第 3 节定义。

训练初态的全数据 harmonic aggregation 应单独声明为

\[
C_*=\sum_xp_x C_0(s_0(x)),\qquad U_*=1/C_*.
\]

可用一个**虚拟、不可控制的 data root** 实现：`i=0,β=1`，按 `p_x` 抽公开类并进入其初态。它只表达训练目标的外层数据平均，不是让部署模型重新挑选用户输入。它也不是 `Σ_xp_x U_0(x)`。

一般 `i=1-β` 的 reciprocal 递推是 `C=q/[β+(1-β)q]`。其 Bernoulli factory：查询一个正确 child；child=1 返回 1；child=0 时以概率 β 返回 0，否则重试。`β=1` 的虚拟根恰好只查询一次 child，因此得到 `E_x C_0`。若仍把旧 `β=1/2` fair rule 用在 data root，就会多加一次正流变换，换掉全局目标。

现有 fixed-half engine **尚不因本文而支持 β=1**。必须另建明确 root node type 或泛化 β 接口并独立核 trace。对组合 tilted actor engine，data root 的 race 活跃概率参数为 1，进入 x 的条件 law 为 `p_x C_0(x)/C_*`，其 actor token 为零。接受一次用于检验 continuation 的 child oracle 后，应返回最初提议的 immutable `s_0(x)`，随后用 fresh outer future；不能复用内层已接受的未来轨迹。

内容层仍使用原 tilted law，返回的 score 只来自接受的 outer actor edges；所有内部反事实 policy scores 只作审计。若 β 是声明 state flag 的固定函数，它不产生 actor 参数的直接导数；若让 actor 学 β、即时流或可行边界，则已超出该公式。

全局 root 多了真实类别查询及内部叶工作，不能无说明继承旧 fixed-half engine 的精确成本常数。总 primitive cap 必须覆盖虚拟根、所有内循环、leaf target/codec 和失败树；其数学 cap 与 provider/数值失败分开。任何新的 bias/cost 常数应随新 engine 复核。

## 5. 面向原生实现的最小契约

| 接口 | 可读取的数据 | 必须返回/保存 |
|---|---|---|
| `freeze_catalog(law)` | 完整冻结 cases、原 source 与 preprocessing | 全 target/public bytes、每 case 原质量、class membership、posterior exact weights、完整 provenance |
| `sample_public_root` | class masses 与独立 data RNG | public x、不可变 encode 初态、虚拟 node flag；无私有 member/target；actor token 零 |
| `transition(s)` | public x、完整 core/content/slots、预算、固定模型、fresh actor/core RNG | 原 parent 不变、下一 state、选择动作及 actor score token、实际 transition receipt |
| `terminal_coin(s)` | 当前 state 的输出 law；仅评分器读取 class posterior | fresh posterior member、完整真实媒体、canonical k、reciprocal X、独立 coin、全部费用与原件 |
| `oracle/outer engine` | node β、固定 STOP horizon、上述 callbacks | 全查询树、原 state clone 身份、cap/失败分类、outer-only 梯度、全部 planner ledger |

首次 scope 明确：无 verify/外部 feedback、generator/encoder/emission 固定、policy 只读公开 state、五内容动作、固定 horizon、single-output `1+k`、原生 no-grad core H-score 保持 None。精确输出 token/媒体 law 与实际 codec 必须沿既有已审接口。

相同 public 下的生成 seeds 应绑定公开身份/独立 query ID，不得绑定选中的 private target/member 或 target-only 改动的 digest。不同 child 查询不能只复制同一 RNG 状态后重放相同噪声来冒称 iid。共享的是 prefix state，未来创新必须新鲜。

native qualification 至少要实际枚举整个 catalog，报告真实 public 碰撞与重复 target 的质量，核所有分组权重与 byte equality；不能预设每个 x 唯一。若实际数据无碰撞，就如实报告该事实，而非宣称 native 已覆盖混合 posterior 分支。数学参考可以独立覆盖该分支，但不能替代真实 input/provenance qualification。

## 6. proper-pair 扩展的另外两条边界

后续若换回 `G=6/(5-S_pair)`，内容 state 必须包含两条输出路径的完整状态或一个明确的顺序 pair 生成模型。给定公开 x，两路径 law 和动作组织要另行声明。忠实沿用原 packet 的一个 terminal pair 共享同一个 fresh posterior T。

该 pair 的 reciprocal `X=(5-S_pair)/6` 对 score 线性，因此 full-text RB 可以直接作用于 X；这与 single `1+k` 的倒数积分顺序不同。同一个线性特例也意味着：若两条 target 项改用各自独立、正确且不影响 generation 的 posterior T1/T2，`E[X|pair state]` 仍相同，Bernoulli 条件 mean 并不因此出错。它改变共享 target 的 augmentation、方差及原 packet 身份，必须另行声明，不能冒称旧路径逐字节等价；一般非线性 utility 没有此保证。即便 terminal proper，正流递归也不会自动保持 distribution propriety，既有递归反例仍有效；本 oracle 修复只保证声明 filtration 下的目标计算正确。

## 7. 独立有限参考

`finite_catalog_conditional_oracle_reference.py` 使用四个均匀 case：同一个 public 有三个成员，其中两个 target 重复，posterior 为 `2/3,1/3`；另一个 public 的 target 为点质量。策略依赖 public 与当前状态，两个生成步都有独立噪声。

实际 Fraction 全枚举 64 个 case/history outcome，在全部 32 个 observed complete-history 节点验证 posterior 不变；再反向计算两层正流及虚拟 β1 根。参考同时严格证伪：删除重复 target 质量、复用私有 root target、把 data root 错设 β1/2、先平均 kernel 再取 reciprocal，以及 target 相关动作泄漏。原生 catalog / 碰撞 / 媒体并未在这个纯数学脚本中执行。
