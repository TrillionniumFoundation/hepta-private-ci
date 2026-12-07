# 通信信息、状态压缩与读出函数类：可分离的误差来源

## 1. 范围与冻结源

本文是对现有事件通信实验的独立静态推导。它不修改任何既有 policy、head、normalizer、数据分割或 acceptance gate；没有新数据生成、模型 forward 或 fit。只额外读取了 12 份已封存父体参数，核对文件 SHA256、输入遮罩与递归遮罩。逐文件证据见 **PARENT_MASK_AUDIT.json**。

研究源 commit 为 **4283be78bd4fc7171e48eb23d8f9ad8111f70388**。主要依据：

- [message_policy.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4283be78bd4fc7171e48eb23d8f9ad8111f70388/qualification/decentralized_learning_20261206/event_message_quality/message_policy.py)，Git blob **2b9cab0ea4c0bcfb5e613b48137da0b7b5a69ba8**：真实采样法、step 前发包、事件触发与截止规则。
- [run_study.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4283be78bd4fc7171e48eb23d8f9ad8111f70388/qualification/decentralized_learning_20261206/event_message_quality/run_study.py)，blob **88c5cbabed1b1d70b4d69b43f9c2275fd1c3f761**：两父体、固定参数、逐 policy 校准与封存流程。
- [PROTOCOL.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4283be78bd4fc7171e48eb23d8f9ad8111f70388/qualification/decentralized_learning_20261206/event_message_quality/PROTOCOL.md)，blob **612d644df3e6f97bc54998abd586b83f18323887**。
- [ingress_edit/engine.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4283be78bd4fc7171e48eb23d8f9ad8111f70388/qualification/decentralized_learning_20261206/ingress_edit/engine.py)，blob **83abfc51e1bf145c36f351bd909c1cf78c7fa720**：输入/图遮罩、三维读出、query 分支、FP32 design 与 Ridge。

参数核对覆盖六个 seed 的 frozen 与 program16_11，共 12 个已存在 NPZ。它们都匹配父 fit 的 CANDIDATES.json（SHA256 **69a6526c0616442a11f01ecf8e311919a1c9fc56c58922b65c9a59b2c1a6c0ed**）；所有遮罩外输入/递归系数均为数值零，sink 的两个 source-value 直接输入系数均为零。只允许 source0 接 A/markerA、source1 接 B/markerB、sink7 接 query；源各自只有局部 self-feedback，跨 Cell 边只有 source0/1→sink7。该核对不把 NPZ 中的非通信全局诊断量开放给 decoder。

## 2. 当前网络有多处不可逆压缩

设固定父体参数为 \(\Theta\)，本地查询为 \(Q\)。对一个样本，实际信息路径是：

\[
\text{源本地输入历史}
\longrightarrow \mathcal T
\longrightarrow U_{0:39}
\longrightarrow H_{40}
\longrightarrow Z
\longrightarrow \widehat Y.
\]

这里：

- \(\mathcal T\) 是截止前**实际收到**的有序三坐标包及接收端已知的 source port、接收 logical tick、缺包/重复包事实。它不包含未发出的源状态、原始 source value、未来 onset/width 或 evaluator 的 target。
- \(U_t\) 是原实现本次实际传给 sink 单元更新算子的**一个标量 drive**，即原顺序完成跨源归约、self-feedback、bias/query 与 tanh 后的值。必须直接记录原计算结果，不能重新分组浮点加法后假装逐 bit 相同。若要进一步分开线性归约与饱和，可另记录原计算中的实际中间标量，使用更细的确定性链。
- \(H_{40}\) 是 sink 最后的 28 维状态。
- \(Z=H_{40}F\) 是最后三维固定投影；实际 FP32 标准化和 query 分支还会生成八列 design。
- 当前 head 是每个 query 三个 slope 加一个 intercept，合计八个参数；其训练在 FP64 做正则 Ridge，部署时用 FP32 权重及运算。

因此，包送到并且引起 full-state 扰动，并不等于最终三维特征能恢复目标；最终三维特征有信息，也不等于 affine head 能有效利用它。每次压缩、有限精度和数据分布变化都必须分别识别。

## 3. 条件风险分解

固定同一个部署分布，所有风险均条件于同一 \(\Theta,Q\)，并假定二阶矩有限。记

\[
R^*(V)=\inf_g \mathbb E[(Y-g(V,\Theta,Q))^2]
      =\mathbb E[\operatorname{Var}(Y\mid V,\Theta,Q)].
\]

在“sink 无额外 source-value 通道、接收 transcript 足够重放其实际递归”的前提下，\(U\)、\(H\)、\(Z\) 依次是上一层及已知上下文的确定性函数，因此

\[
R^*(\mathcal T)\le R^*(U)\le R^*(H)\le R^*(Z).
\]

令 \(\mathcal F\) 为固定标准化、固定部署算术下允许的 head 函数集合，\(\widehat f\in\mathcal F\) 是实际选出的 head，\(R_{\mathcal F}=\inf_{f\in\mathcal F}R(f)\)。则有精确分解：

\[
\begin{aligned}
R(\widehat f)= {}&
R^*(\mathcal T)\\
&+[R^*(U)-R^*(\mathcal T)]\\
&+[R^*(H)-R^*(U)]\\
&+[R^*(Z)-R^*(H)]\\
&+[R_{\mathcal F}-R^*(Z)]\\
&+[R(\widehat f)-R_{\mathcal F}].
\end{aligned}
\]

六项分别是：接收信息的不可约风险、变成实际标量驱动流时的损失（含归约与饱和）、时序状态压缩损失、三维投影损失、函数类近似误差，以及训练/正则化/选择/部署造成的 excess risk。最后两项不能仅凭某次 Ridge 的 stationarity certificate 分开。该证书验证的是有限训练集上的正则目标求解，不是部署分布中的最优未正则 MSE，更不是所有非线性 decoder 的最优风险。

若严格讨论“affine class”，应在同一实际 design 上用精确点积定义该类；FP32 点积的逐项舍入不是完全相同的数学函数。也可直接把 \(\mathcal F\) 定义为实际可部署的 FP32 head 函数族，上面的 infimum 风险差分仍然非负。不能混用两种定义后把舍入误差默认设为零。

这个分解不是可直接从单次失败估计出的六个数。一个成功 decoder 给该观测的最优风险提供上界；一个失败 decoder 通常不给下界。

## 4. 当前 source timing 的确定性 cutoff 下界

### 4.1 共同前提

下界依赖以下条件，不能省略：

1. 当前两个父体遵守上述 input/graph 遮罩，特别是 sink 的 input[7] 没有 A/B value 直接项；没有绕过两条消息边的隐藏路径。
2. source 的更新是因果的；时刻 \(t\) 发出的 summary 在处理 \(x_t\) **之前**读取。因此 source onset 为 \(s\) 时，最早可能含该 value 的包是 \(s+1\)。
3. 接收端更新只进行 \(t=0,\ldots,39\)。时刻 40 或更晚的事件不送到本次读出的观察窗口。
4. source value 独立于 onset、width、marker、query、另一源的 value 及其时序。query 两分支平衡。时序、缺包模式也不得通过额外隐蔽 metadata 编码 value。
5. decoder 仅使用截止前可见信息；不能读 evaluator 的 onsets/widths/values 数组、全体 Cell 的原始状态、全局诊断、样本 seed/行号到 target 的映射，或按样本选择 head。
6. 方差针对**实际经 FP32 舍入后送入源的值**，不是未经舍入的理想实数。

定义
\[
\sigma_w^2=\operatorname{Var}(\operatorname{FP32}(\mathrm{Uniform}[-1,1])),
\quad
\sigma_\ell^2=\operatorname{Var}(\operatorname{FP32}(\mathrm{Uniform}[-1.5,1.5])).
\]
在对称理想生成律下均值为零。两者分别接近 \(1/3\) 和 \(3/4\)，但本文的严格式子保留 \(\sigma^2\)。

令 \(E\) 表示“被查询源在 deadline 前没有任何含其 value 的消息抵达”。在 \(E\) 上，完整接收信息仍与该 value 独立。即使向 decoder 额外告知这个事件 \(E\)，最佳均方误差仍为该 value 的方差。因此任何原 decoder 满足

\[
R\ge \Pr(E)\sigma^2.
\]

该证明允许 \(E\) 本身在原接收端不可判定：给 decoder 更多信息不会提高最小风险，所以通过这个额外条件化得到的下界仍有效。

### 4.2 periodic8

periodic8 只在 0、8、16、24、32 发送。若 \(s\ge32\)，最后的 t32 包尚未处理该源的第一条 value；其余更早包同样不含 value。

- **wide**：被查询源的 onset 在 0..35 均匀；盲区是 32,33,34,35。两源有相同生成律，查询哪一源不改变计数，因此 \(\rho_w=4/36=1/9\)，不是把两路概率再相加。总体风险
  \[
  R_{\mathrm{periodic8,wide}}\ge \sigma_w^2/9\approx 1/27.
  \]
- **late**：A onset 为 35 或 36，总是晚于最后有效发包。Q=A 的质量是 1/2；B onset16..18不属于这个 cutoff 事件。因此
  \[
  R_{\mathrm{periodic8,late}}\ge \sigma_\ell^2/2\approx 0.375,
  \]
  且单独 A 分支的最优风险至少 \(\sigma_\ell^2\approx0.75\)。

这两个结论对更强 decoder、更多训练样本、不同 head 求解器和任何只改 sink 后端的权重编辑都成立。它们不能追回从未进入其观察窗口的 value。

### 4.3 rise4 与 fall1

当前 rise-d 的额外发包时间是 \(s+d\)，因为在 \(s+1\) 才根据上一时刻 marker 检测到上升沿。fall1 的额外发包时间是 \(s+w+1\)，其中 \(w\) 是实际脉宽；若脉冲一直延伸到 deadline，下降沿同样来不及发送。

| policy / 分布 | 完全未送到 queried value 的事件 | 质量 \(\rho\) | 总体 MSE 下界 |
| --- | --- | ---: | --- |
| periodic8 / wide | queried onset 属于 32..35 | \(1/9\) | \(\sigma_w^2/9\) |
| periodic8 / late | query=A | \(1/2\) | \(\sigma_\ell^2/2\) |
| rise4 / late | query=A 且 A onset=36，额外包在40 | \(1/4\) | \(\sigma_\ell^2/4\approx0.1875\) |
| fall1 / late | query=A、A onset=36、A width=3，额外包在40 | \(1/8\) | \(\sigma_\ell^2/8\approx0.09375\) |
| fall1 / wide | queried (onset,width) 为 (34,5)、(35,4)、(35,5) | \(3/(36\cdot4)=1/48\) | \(\sigma_w^2/48\approx1/144\) |

这些计数只使用固定 policy 与生成律。rise1/2/3 在所述两个分布中没有这一“首个含 value 的包未送到”的 cutoff 下界；不代表其三坐标 payload 一定保留 value，更不代表最终状态或 affine head 可恢复它。wide 的 rise4 也不会因这一个截止机制失包，因为 \(35+4=39\)。

这些是生成分布风险下界，不是任何有限 holdout 恰好应达到的经验均值。报告具体 holdout 时应另给该盲区样本数量与实际 target 的二阶矩，不能把有限样本差异当作定理失败，也不能删除盲区行来宣布总体任务完成。

## 5. dense 不是信息下界，也未必是 sparse transcript 的信息超集

零常数本身就在当前带 intercept 的 affine 类中。在均值为零的两个对称理想生成律中，它的总体风险分别为 \(\sigma_w^2,\sigma_\ell^2\)；一般分布应写成 \(\mathbb E[Y^2]=\operatorname{Var}(Y)+(\mathbb E Y)^2\)。有限 holdout 必须直接计算其 mean(target²)，不能用总体常数代替。若某个已训练 dense head 的 MSE 明显高于同一 split 的零常数参考，首先说明该拟合/分布/部署组合存在 excess risk。它不能证明信息不可达，也不能证明 affine 类的最佳值那么差。当前 dense head 在 wide 训练，而 late 同时改变幅值与时序；其 OOD 失败尤其不能只归因于线性表达能力。

还应区分两层非单调性：

1. 即使 dense transcript 包含所有 sparse 的 payload，更多更新也可能改变固定非线性 sink 的最终状态；不能推出 dense 的终点三维特征包含 sparse 终点的信息。
2. 当前 event gate 读取源本地 marker。稀疏包的**到达时刻**因此可能传递 onset/width 信息，而 dense 的固定到达时刻没有该含义。除非 event schedule 可以从 dense 收到的 payload 重建，或 dense 同样携带该 event metadata，否则不能默认 \(\mathcal T_{\text{sparse}}\) 是 \(\mathcal T_{\text{dense}}\) 的确定性函数。

如果想建立严格的信息嵌套比较，应明确一个同时含 full source summaries 与相同可观测 event 标记的诊断上界 transcript，并诚实计入新增 metadata。它不是现有 dense arm 的原始合同。

## 6. 两个严格反例与一个充分条件

### 已到达的信息在融合时丢失

假设两个有源身份的包分别携带 a、b，但后端只保留 \(u=a+b\)。两个世界 (a,b)=(1,0) 和 (0,1) 的完整包可区分，融合后全部后续状态却相同。令 query=A，则目标为1或0。两世界等权时，任何后续 decoder 的最小 MSE 为 \(1/4\)。这里没有通信缺包，瓶颈发生在融合。它是结构反例，不是声称当前随机 HCSN 参数恰好等于这个特殊模型。

### 信息完整但 affine 函数类不足

令 \(A\sim\mathrm{Uniform}[-1,1]\)，观察 \(Z=A^3\)，目标 \(Y=A\)。Z 是可逆编码，所以任意可测 decoder 的最优风险为0。最佳 affine predictor 的 intercept 为0，slope为

\[
\frac{\mathbb E[A^4]}{\mathbb E[A^6]}=\frac75,
\]
其 MSE 为
\[
\frac13-\frac{(1/5)^2}{1/7}=\frac4{75}.
\]

所以只扩大训练集或把同一 affine 头求解得更精确，仍不能达到零误差。这个反例并未证明实际三维 HCSN 特征可逆。

### 收到 summary 后可恢复的条件证书

设合法已知时间上下文为 \(\tau\)，实际源 summary 编码为 \(G_\tau(a)\)。若在整个声明输入域上满足

\[
\|G_\tau(a)-G_\tau(a')\|\ge c|a-a'|,\quad c>0,
\]

且接收到的 summary 距真实编码至多 \(\eta\)，选择一个残差不超过真实值残差的逆解 \(\widetilde a\) 可保证

\[
|\widetilde a-a|\le 2\eta/c.
\]

若一个可部署近似 decoder 再增加最多 \(\delta\) 的误差，则上界为 \(2\eta/c+\delta\)。这解释了为什么 source-local 的合法时间信息与 codec 误差必须写入合同。仅有某处非零 Jacobian 只说明局部可辨识，不能代替全域下界 c；跨不同 onset/width 的编码重叠也必须纳入。本文未证明当前 HCSN 的这个 c 存在。

此外，两个完全相同的合法接收 transcript 若对应两个不同目标 \(y_0,y_1\)，等权条件 MSE 下界为 \((y_1-y_0)^2/4\)。只有当这类碰撞在声明分布具有质量 m 时，才可把它作为全局风险贡献 \(m(y_1-y_0)^2/4\)。单个有限反例不是整项任务的平均误差；近似碰撞也不能未经数值/噪声假设当作精确碰撞。

## 7. typed transcript：既有观察与新消息合同必须分开

### V0：只记录现有 receiver 本来能观察到的内容

建议以一个固定版本的 HCSN received-summary 类型记录下列字段，并在首次生成新实验数据前冻结 schema、packing、hash domain 与 feature whitelist。

| 字段 | 作用与约束 | 能否作为预测特征 |
| --- | --- | --- |
| schema / semantic profile | 固定三坐标 basis、单位、模型版本、codec和deadline规则 | 作为固定解释上下文；不能把digest转成数值特征 |
| episode binding / parent generation | 防止跨任务、跨父体拼接 | 仅验证；不得让样本ID/seed成为查表target通道 |
| source port | 固定A或B这两个有语义的有序来源 | 可以 |
| receiver logical tick / receipt order | 实际交付发生时记录，截止后包不进入本次输入 | 可以 |
| payload bytes | 本次实际交付的3个FP32或3个signed-i32 Q24值 | 可以 |
| missing/duplicate facts | 只由接收端的真实收包行为构造，不补造未来包 | 可以 |
| codec overflow / malformed packet | 明确拒绝，保留失败；不能悄悄丢弃样本后评分 | 作为拒绝状态报告 |
| teacher target / evaluator source values / future widths | 训练标签或评估真值 | 绝不进入接收特征 |

V0 不得顺手添加 source marker、真实 onset、event-kind 或“最后一次见到输入的时间”：现有包中没有这些字段。特别是 event 与 periodic 恰好同一 tick 时，单个包的 sent mask 不能揭示额外 event 是否同时发生。增加 event-kind 会增加信息，不能当作无成本观测记录。

当前模拟器返回全体8个Cell状态、invariants等调试输出。一个“received transcript decoder”必须在明确的 receiver 局部数据结构内构造，不能读取这些全局返回值；它们在 cutoff 样本上可能包含尚未通信的 A。

### V1：若新增源时间上下文，作为另一个已计费的消息协议

可单独定义“源在本地已经观察到的首次 marker 时间、产生 summary 的 logical cut、递增序号、事件类型”等字段。它们必须在真正 sender 的因果观察路径产生，并由接收端验证父体、来源与时序，不能从生成器的 onsets/widths 数组抄取。

上升沿后的第一份 summary 不需要知道未来 pulse width；不应把未来下降时间塞进 rise 包。WAN 部署还必须明确源时钟与接收时钟的关系、允许偏差与迟到处理；模拟器共享40步时钟不是网络同步证明。

V1 所有 header、timestamp、frame、认证、重传和等待成本均按实际编码记录。旧实验的12字节仅是三个坐标的逻辑 payload；不能用它给升级后的实际包总字节背书。

发送源原始 a/b 并在 sink 按 query 直接返回，确实是这个“数值记忆”任务的一个运输控制，但因目标本身就是被查询的源值，它不能证明 representation learning、Neural Circuit 学习或通用 agent 能力。若设这种控制，应隔离标记为 privileged/raw-observation transport ceiling，不能混入主模型质量或PoUW收益结论。主诊断优先使用现有三坐标实际消息。

## 8. 下一项最小诊断的可证伪设计

这不是已执行的新实验，也不授权改动已封存 holdout。建议先冻结如下比较，再使用全新的开发/验证/holdout 标识：

1. **固定通信与父体，只变观察和读出。** 在同一次 causal receiver trace 上记录四个视图：原三维Z；sink完整H；原执行的标量drive历史U；V0实际收包历史T。所有视图继续拥有同一合法query和固定模型上下文。保持原policy、hidden参数、输入数据与传播路径不变。
2. **每个视图只用少量预声明 decoder。** 保留affine参考，加一个明确有容量上限的非线性类，例如预固定二次/样条/RBF basis后用同样闭式Ridge。是否使用BP、basis的选择/拟合成本、参数量和全部候选验证成本必须单列。观测维数不同，不假称相同计算或相同统计复杂度。
3. **先在相同生成律中归因。** 下一项若要解释函数类，train与主holdout应覆盖同一声明的onset/width/amplitude支持，再单独保留OOD分层。不能继续用wide训练、late同时移时序和幅值的失败，直接判定读出类不足。新支持范围的选择必须先冻结，不能读取新holdout后扩展。
4. **receiver-only回放守卫。** 记录原包bits、source、实际receipt tick后，独立只用T和固定本地上下文重放sink；应重现原H/Z/预测。守卫失败说明transcript不完整或存在旁路，暂时不能解释任何信息分解。
5. **保留全局误差与所有失败。** 预声明按query、onset、width、到达剩余步数、是否存在截止前post-onset包分层，但分层真值仅供evaluator。所有样本仍进入原总体分母；不得移除cutoff、codec失败或难例。
6. **样本量与秩匹配。** 理想28维概率状态在坐标和为1的单纯形上，intercept具有理论冗余；实际FP32数组可能仅近似满足，须报告数值rank与奇异值，不应未经核对就声称实际矩阵精确rank27。高维完整packet历史若特征数超过训练支持，Ridge正则有唯一解也不等于已辨识。固定basis数/维度与训练量应预先说明。
7. **解释标准先写清楚。** 同一Z上非线性类改善独立holdout，支持当前affine方案不足，但不证明已达到Bayes最优；H改善而Z失败支持终点投影损失；U历史改善而H失败支持记忆/状态压缩损失；T改善而U失败支持汇合成实际标量驱动流时的损失；如未增加中间视图，不能进一步只归因于线性求和而排除tanh饱和。以上都是在声明分布与有限类内的证据。任何一层所有试过decoder都失败，仍应记为未判定，不能当信息不可能证明。
8. **不可约性用等价观察或条件证明。** cutoff定理已给出一类严格下界，无需再重复旧probe。其它下界需要完整可见T的精确碰撞、可证伪的噪声假设或可验证的编码不可辨识性。单个输出“有响应”、一个很小的feature差值、唯一训练样本索引、或一个失败MLP都不够。

通过固定basis扩大读出类仍可使用解析求解，它回答的是“当前表示中已有的信息能否被更合适的函数读取”。它不证明表示学习已被免除，也不能用来推导所有权重编辑可替代BP。HIA若承载这里的typed语义、顺序、codec和deadline，可以帮助编译与验证消息程序；它不能恢复未收到的信息，也不能自行证明任意网络会形成有用的神经组织。
