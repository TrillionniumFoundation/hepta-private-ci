# 有限枚举质量上的可观测后验与控制商

本说明展开本目录 `RUST_MODEL_LAW_SEAM_ZH.md` §3–4 与 `ENUMERATED_LAW_ZH.md` §4–5。原 `neural_media_tree.oracle` 已按公开根／子历史分组，并使用 `成员数/(2×根组成员数)` 权重；这里补充该权重成立的条件、一般有理质量接口及可执行控制的边界。不是新的最优性定理或训练结果，没有修改冻结模块、读取真实 bank／outcome 或执行神经程序。[1][2]

## 1. 概率空间与信息范围

固定 generator checkpoint、phase／decoder／codec、奖励合约和有限 cohort。context 为 \(I\in\{1,\ldots,n\}\)，先验质量 \(w_i>0\)、\(\sum_iw_i=1\)，均为精确有理数。当前每批 \(n=8,w_i=1/8\)，至多两次精修，每次给定动作后的创新 \(S\in\{-1,+1\}\) 等权。这是已声明有限模型的概率质量；八行不因此成为 iid 样本，也不产生总体后验置信区间。

微观来源 occurrence \(\omega\) 保存 context 与已发生的创新序列，用于追溯目标和 reward，不是策略可见状态。控制历史 \(h\) 只含实际可见的内部状态、mask、已选动作、已序列化输出和预算。当前公开根为完整 \((h_0\text{ F32 words},mask\text{ F32 words})\)，子历史为根、首动作和实际输出 bytes。\(h_1\) 由这些量经过固定 `advance` 得到；四份初始输出由同一 \(h_0\)、固定 head 和创新 0 确定。所以在这个固定程序内，完整公开历史同时确定当前输出缓存；不能进一步只保留一个未证明充分的 \(h_1\)。[1][3]

未来条件模型的来源身份还须绑定 cohort／先验、目标来源和奖励版本。相同 checkpoint 与公开字节，在不同先验或目标 cohort 下可能对应不同 reward law。这些来源字段不自动成为 actor 输入，不能借更细的来源标签让策略获得额外观察。

## 2. Actor 概率何时可以从后验中约去

要求 \(\pi(a_t\mid\omega,h_t)=\pi(a_t\mid h_t)\)，且 \(h_t\) 保留每一步的公开观察与动作。定义不含 actor 因子的来源质量

\[
\mu_{h_t}(\omega)=w_{I(\omega)}\prod_{j<t}\nu(s_{j+1}\mid\omega_j,a_j)
\mathbf1\{\operatorname{obs}(\omega)=h_t\}.
\]

实际路径概率另外乘 \(\prod_{j<t}\pi(a_j\mid h_j)\)。同一完整公开历史中的这些动作和观察相同，该乘积是所有相容 occurrence 的共同因子。对正质量历史，

\[
b_{h_t}(\omega)=\Pr(\omega\mid h_t)
=\frac{\mu_{h_t}(\omega)}{\sum_{\bar\omega}\mu_{h_t}(\bar\omega)}.
\tag{1}
\]

给定下一动作时，\(\pi(a\mid h_t)\) 同样约去。因此可由固定物理核、先验与完整公开历史构造后验，不必把旧 actor 概率混进新的条件核。当前五动作均至少 \(1/16\)，正物理质量分支均被覆盖；若未来允许零概率动作，未到达历史须另行定义 counterfactual kernel，不能将零分母条件概率冒充已观察事实。

若仅因两个末端 latent 相同就合并不同的过去动作／观察序列，actor 概率乘积可能不同，成员权重可能依赖旧 policy。没有新的充分性或 lumpability 证明，就不能把这种合并当成 policy 不变的 Markov 状态。把隐藏 context／sign 加入 actor 特征也不是合法补救。

## 3. 精确更新与非二进制质量

给定 \((h,a,\omega)\) 的物理分支 \(j\) 有质量 \(p_j(\omega,a)\)，产生公开后继 \(H(\omega,a,j)\) 及来源 \(F(\omega,a,j)\)。于是

\[
P(h'\mid h,a)=\sum_{\omega,j}b_h(\omega)p_j(\omega,a)
\mathbf1\{H(\omega,a,j)=h'\},
\tag{2}
\]

\[
b_{h'}(\omega')=\frac{\sum_{\omega,j}b_h(\omega)p_j(\omega,a)
\mathbf1\{H(\omega,a,j)=h',F(\omega,a,j)=\omega'\}}{P(h'\mid h,a)}.
\tag{3}
\]

这些有限有理数乘、加、除仍产生有理数，但条件分母不必是 2 的幂。未知动作、来源不完整或正质量分母为零应拒绝；不能重新归一化一个被截断的子集。

均匀 cohort 中，同一公开根含 \(m\) 个 context，根成员质量为 \(1/m\)。给定首动作后 \(2m\) 个 context/sign 成员各为 \(1/(2m)\)。某子历史由其中 \(M\) 个成员产生，则

\[
P(h'\mid h,a)=M/(2m),\qquad b_{h'}(i,s)=1/M.
\tag{4}
\]

当前 `head(h,mode,innovation)` 没有 context／目标参数。若按该确定性源映射解释，同根、同动作的子组只由两个 sign 的输出碰撞划分，因此非空组 \(M=m\) 或 \(2m\)，观察转移为 \(1/2\) 或 1。但隐藏后验仍可能为非二进制质量：\(m=3\) 时是 \(1/3\) 或 \(1/6\)。这是源级条件推论，不是独立神经执行重放；不能用这个更窄性质代替通用式 (4) 或记录核验。[1][3]

本八 context profile 的局部条件原子上界分别为：根 STOP 8、根精修 16、子 STOP 16、子精修 32。在均匀／等权前提下，局部共同分母至多 32。这不是任意新先验／创新 law／深度的上界。新 profile 应精确计算共同分母并核声明整数范围，不能静默截为 1024 或重新舍入到 16／Q32 格。

## 4. 条件联合律必须保留 reward 与 successor 的配对

令原净 reward 为 \(r(\omega,a,j)\)，条件联合律为

\[
K_h^a(r,h',\omega')=\sum_{\omega,j}b_h(\omega)p_j(\omega,a)
\mathbf1\{(r(\omega,a,j),H(\omega,a,j),F(\omega,a,j))=(r,h',\omega')\}.
\tag{5}
\]

只有 reward、successor 和所需后验来源等价时才可合并原子，并须保留全部来源定位。不能分别平均 reward 与 next state，也不能因公开输出相同而删掉目标相关 reward 的异质性。

当前合约为：所有非终端 refinement 的 \(r=0\)；STOP 或预算用尽时支付完整 \(G-\mathrm{fee}(d)\)；终端 continuation=0。各条路径的 fee 保留在对应终端 reward 内。物理剩余预算另行记录，STOP 不凭空花掉未使用预算。[1][2]

目标可用于评价者的 reward 来源表，不能进入策略观察。对 held-out 清洁目标表直接求最优，即使 key 只含公开信息，仍是 target-informed 诊断。对于新输入，若没有覆盖它的条件模型、可验证先验或已训练 continuation，不能直接将这个有限表称为已部署控制器。

## 5. 当前零中间奖励允许普通后验的 entropic 递推

固定 \(\kappa>0\)，记

\[
M^\pi(h)=\mathbb E^\pi[e^{-\kappa R_{\rm terminal}}\mid h],
\qquad V^\pi(h)=-\kappa^{-1}\log M^\pi(h).
\]

当前在终端以物理后验对完整净 reward 求指数矩，非终端按式 (2) 混合后续矩。令吸收终端 \(M=1\)，则

\[
q_a(h)=\sum_{r,h'}K_h^a(r,h')e^{-\kappa r}M^\pi(h'),
\qquad M^\pi(h)=\sum_a\pi(a\mid h)q_a(h).
\tag{6}
\]

非终端边 \(r=0\)，终端 reward 后没有随机续值，所以不存在把未知中间 reward 的风险倾斜藏进普通后验的问题。令 \(Q_a=-\kappa^{-1}\log q_a\)，固定 actor 的 CE 为

\[
V^\pi(h)=-\kappa^{-1}\log\sum_a\pi(a\mid h)e^{-\kappa Q_a(h)},
\tag{7}
\]

不是 \(\sum_a\pi(a\mid h)Q_a(h)\)。这些是有限求和恒等式，不是新的 exp/log 浮点误差保证；实际接受门仍使用既有独立区间程序。

## 6. 隐藏中间 reward 的推广需要另一种信息状态

式 (6) 不能不加条件地推广到所有部分可观测 NDU。若中间 reward 未被观察且与后续 hidden state／reward 相关，普通后验通常不足以把已经发生的指数权重与后续价值分开。

纯代数反例：两个隐藏成员等权，后继公开观察相同；中间 reward 为 \(+1,-1\)，后续 reward 也分别为 \(+1,-1\)。真实总指数矩为 \(\cosh(2\kappa)\)；分别按普通后验求两个矩再相乘却为 \(\cosh^2\kappa\)，对 \(\kappa>0\) 不相等。这只是说明条件化错误，不是质量实验。

一般情形须保留足够的已观测 reward 历史，或采用带累计指数 reward 权重的未归一化风险信息态，例如

\[
\xi_h(\omega)=\sum_{\text{相容隐藏路径至 }\omega}
w_i\prod p_j\;\exp\!\left(-\kappa\sum_{j<t}r_j\right).
\tag{8}
\]

其更新包含 `物理核 × exp(−κr)`。当前 terminal-net 合约在所有决策前有累计 \(r_j=0\)，所以 \(\xi\) 与普通来源质量 \(\mu\) 相同。若改变费用位置、允许未观测中间质量收益或采用更一般递归 NDU，应另审信息态与时间一致性，不能自动继承当前结论。

## 7. 与原 8192 质量的逐路径恒等

固定 actor 的根／子动作质量分别为 \(k_a/16,\ell_b/16\)。对一个根组、一个公开子组及其中一个具体来源成员，两次精修终端原子的完整批质量为

\[
\underbrace{\frac m8}_{\rm root\ group}
\underbrace{\frac{k_a}{16}}_{\rm actor}
\underbrace{\frac M{2m}}_{\rm observation}
\underbrace{\frac{\ell_b}{16}}_{\rm actor}
\underbrace{\frac1M}_{\rm posterior}
\underbrace{\frac12}_{\rm innovation}
=\frac{k_a\ell_b}{8192}.
\tag{9}
\]

一次精修后 STOP 同理为 \(2k_a\ell_{\rm STOP}/8192\)，根 STOP 为 \(64k_{\rm STOP}/8192\)。这与原八树叶质量逐项一致，包含 paired reward／路径，而不只是均值一致。中间的非二进制条件分母会在完整路径中正确约去，预先舍入会破坏恒等。证明没有将概率分子展开成任何伪 iid 样本。

## 8. 公开状态 Bellman 仍不等于共享 neural model 最优

若将策略类扩大为每个公开历史独立选择 \(k_a\in\mathbb Z_{\ge1},\sum_{a=1}^5k_a=16\)，给定动作矩 \(q_a\)，有

\[
\min_k\sum_a(k_a/16)q_a
=\bigl(\sum_aq_a+11\min_aq_a\bigr)/16.
\tag{10}
\]

证明只需先给每动作一单位，再把余下十一单位给最小矩动作；并列时可在并列最小动作间分配。这是原 `oracle` 的 `t16`。它排除了隐藏 occurrence 自由选动作，却仍可能比共享 neural actor 的可实现策略类大。[1]

当前 actor 受共同参数、特征、F32 执行及整数化的联合约束。原 `softmax(1.5*tanh(logit))` 在理想实数映射下单项概率小于 \(e^3/(e^3+4)<10/11\)。最大余数分配只能在 \(\lfloor11p_a\rfloor\) 上再加至多一单位，因此不能产生局部极点 \((12,1,1,1,1)/16\)。式 (10) 在唯一最优动作时恰取该极点，已显示自由公开表与该解析 actor 的区别。这里不把解析界当成 Torch 全部 IEEE 指令的误差证明；实际 F32 words／整数 law 仍须按原契约核验。[3]

即使一个节点的目标 law 单独可实现，也不证明同一组共享参数能同时实现所有节点。改变 encoder／phase／head 还会改变 \(h_0\)、观察碰撞、输出和 reward 表；旧 checkpoint 的后验商不是新 checkpoint 的物理模型。只改变 actor 参数时，可以在数学上研究固定物理核上的另一个公开策略，但这属于显式 counterfactual 控制问题，不会自动成为原完整 checkpoint 已执行的策略。

因此公开商补的是信息约束与条件模型接口，不能替代 joint generator training 或证明共享参数的全局最优性。原始 observation 若在八个 context 中各不相同，有限表也可能逐个区分它们；这既不等于直接把 target 输入 actor，也不产生未见输入上的泛化保证。

## 9. 最小可实施接口

可以在**新的**研究模块中增加以下不可变对象，原 occurrence graph 和冻结模块保持不变：

|对象|保存内容与约束|
|---|---|
|`CohortPrior`|完整八个原 law digest、固定有理先验、全部原 artifact/checkpoint/批次身份；不是观察计数|
|`PublicDecisionState`|模型作用域、原完整公开历史、实际 actor observation、剩余预算；不含 context／目标／隐藏 sign|
|`PosteriorMember`|私有来源 occurrence 与精确条件质量，只供模型核／评价，不给 actor|
|`PublicConditionalLaw`|每个状态全部五动作、joint reward/successor/来源质量；非终端 reward=0，终端完整净 reward且 continuation=0|
|`FixedActorProjection`|原共同整数 actor law；展开后与八树全部 584 原叶逐项匹配，保持 Q32 reward 与完整路径|

最小 constructor 只接同批八个已审 typed laws 和先验，不读 bank、不调用 decoder／神经模型。先验证原图、版本及公开组，再按式 (1)–(5) 构造后验与联合核；检查所有条件质量精确归一、全部合法动作存在、每条原来源只按物理分支规则进入对应条件核，最后按式 (9) 检查固定 actor 的完整展开。对于当前均匀先验可以明确局部质量上界；未来支持一般先验时须单独扩展合同。

终端可采用不再决策的吸收 public state，同时保留各 terminal source 的完整输出缓存／剩余预算／原叶位置。多个隐藏成员有不同 reward 时不得仅因同一吸收态而平均 reward。可执行控制器只可按 `PublicDecisionState` 取动作；按 `PosteriorMember` 自由取动作仍是隐藏信息 relaxation。

此接口尚未实现、未在真实原件上运行，也未接入 Rust consumer。本说明不改变当前 driver 的有限资格：它只保留完整 occurrence 图、固定 actor 的无损重构和公开组一致性。后验 constructor 的源码／功能资格须另行冻结，不继承一次原件转换的成功结论。

## 源码依据

1. [原 neural_media_tree.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_tree.py)：冻结 21 源 snapshot 的 `upstream/neural_media_tree.py`，SHA256 `ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179`；仅阅读源字节。
2. 本目录 `RUST_MODEL_LAW_SEAM_ZH.md`、`ENUMERATED_LAW_ZH.md`；转换器闭包 `5eb39b93ad50763872155fff4e702c4c944e817891ce225bd6c35644d48323b0`。精确质量、公开组及 terminal-net 不是本补充的新发明。
3. [原 neural_media_model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_model.py) 的 `initial/policy/head/advance`，及冻结 `model_bridge.py` 的委托接口；core snapshot SHA256 `cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64`。没有导入或执行 Torch。
