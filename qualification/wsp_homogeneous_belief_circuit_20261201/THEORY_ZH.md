# 解析 Belief 与 NDU 的齐次权重电路：待验证推导

状态：SOURCE-REVIEWED DRAFT；没有运行新模型、生成世界、执行编译器或改变任何现有候选。本文提出另一项可验证方法，不赋予部署资格。

## 1. 从已经存在的解析策略继续推进

原代码已经有基于 checkpoint 自身转移表和 confusion 的完整 Bellman 表编译器。该策略使用实际 supplied own law；它没有从权重自动识别未知真实环境，也不是本轮新发现。当前工作要研究的是能否把这个既有解析结构编译为显式神经权重电路，覆盖该固定模型下的一族 belief，而不再把局部 Q 拟合损失当作最终 NDU。

源绑定为 hepta-private-ci 的 def96748960a30eaf917bd43a368cfddddfd547f：

- [joint_task.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_task.py) 固定 deadline=target_tick=6，READ 在完成边界观测当前符号。REPAIR 仅修复 sensor broken 状态，未重置隐藏物理过程。
- [planning.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/planning.py) 已有 OwnTableLaw、compile_own 和 structural J/P 路径。J 编译与运行成本单列。
- [value_graph.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/vendor/value_graph.py) 保存完整状态、合法动作、概率与费用；每条费用在分支概率的乘法之内。保存 F64 矩阵不保证行和作为精确实数恰为1。

有限时域 POMDP 的分段线性凸价值函数有经典基础，见 [Smallwood 与 Sondik，1973](https://pubsonline.informs.org/doi/abs/10.1287/opre.21.5.1071)。[Cassandra、Littman 与 Zhang，UAI 1997；arXiv 2013 存档](https://arxiv.org/abs/1302.1525)研究增量剪枝计算这一表示。本提案不把该经典结论称为新的 WSP 论文结果；它将其用作当前解析模型的编译依据，另行处理本代码的失败分支、费用位置和有限字语义。

## 2. 明确数学对象

固定一个 public world、checkpoint 自身的有限非负转移矩阵 \(T_t\)、非负 emission 列 \(e_{t,y}\)，以及 decoder confusion。采用列向量 \(m\in\mathbb R_{\ge0}^{d}\)，源代码的行向量乘法 \(pT_t\) 对应 \(T_t^\top m\)。

固定有限无环的公开 controller state \(u\)。它至少包括 tick、budget、broken、pending request 的 source/due tick，以及决定合法性和费用的全部 bookkeeping。不得先删除 charge prefix 后声称保留了原 F64 差分费用：若两条历史的表示费用不同，必须保留相应状态或边费用。每个 continuation 的子状态与各分支费用 \(c_{u,a,o}\) 都是已认证的常量。只讨论源代码允许的有限动作及非负分支权重。

以下首先是**实数算术的明确递推**。可以把已保存的有限矩阵字读为精确实数，但这不等于逐位复现原浮点过滤、归一、费用差分和 DP。实际 source 的 parenthesization 与舍入误差另见第7节。新的 controller circuit 不受原48-tanh/Q147球的同一表示约束；比较时必须报告这个研究域变化。

## 3. 保留独立常数坐标

引入 \(z=(m,b)\)，其中 \(b>0\) 是路径尺度；原状态查询用 \(b=1\)。允许 \(m\) 的元素和不等于 \(b\)。\(b\) 不是由 \(\mathbf1^\top m\) 重新计算的物理总质量。

定义齐次扩展

\[
F_u(m,b)=b\,V_u(m/b),\qquad F_u(0,0)=0.
\]

适用锥为 \(\mathcal C=\{(m,b):m\ge0,b>0\}\cup\{(0,0)\}\)。下面的映射必须保持这个锥；不允许一个分支最后坐标为0而质量向量非零。非负 \(T,e\) 与显式映射保证该性质。

这一额外坐标很关键。源代码在无 observation 的 WAIT 中使用单一权重1，在 observation failure 中使用固定概率 \(f\)。若把它们误替换成当前质量和，便改变了原递推；不能借“概率理论应当归一”删除这个差别。

## 4. 三种分支映射

令 \(B_{t,y}=\operatorname{diag}(e_{t,y})T_t^\top\)，\(f\in[0,1]\) 为当前 public failure probability。

无 due completion 时，唯一子分支使用

\[
A_t(m,b)=(T_t^\top m,b).
\]

若本步有 due completion，failure 分支使用

\[
D_{t,\mathrm{fail}}(m,b)=(fT_t^\top m,fb).
\]

二元 successful observation 分别使用

\[
D_{t,y}(m,b)=
\big((1-f)B_{t,y}m,\;(1-f)\mathbf1^\top B_{t,y}m\big),
\quad y\in\{0,1\}.
\]

证明 success 映射：令 \(\beta=m/b\)、\(s_y=\mathbf1^\top B_{t,y}\beta\)。该分支原权重是 \((1-f)s_y\)，后验是 \(B_{t,y}\beta/s_y\)。乘回当前尺度 \(b\) 后，归一分母正好消去，得到上式。若 \(s_y=0\)，非负性说明全部分支质量为0；用 \(F(0)=0\) 对应原代码跳过0概率分支，不能执行0/0。

failure 的后验只推进 \(T_t\)，不加入成功 observation；REPAIR 没有任何隐藏质量重置项。delay=2 的请求在 request tick 不应用 \(e_y\)，在真正 due tick 才应用。这些规则直接决定编译权重中的矩阵乘积顺序。

## 5. NDU 递推与 terminal 双通道

令 \(g_u\) 为从当前 tick 推进至固定 deadline 后落入 positive mask 的线性列。因此在给定质量参数上的 terminal scores 是

\[
L_{u,0}(z)=0,\quad
L_{u,4}(z)=b-2g_u^\top m,\quad
L_{u,5}(z)=2g_u^\top m-b .
\]

这里 action4/5 是原任务的二元 submit 通道；此公式没有引入金融期权定价语义。早提交也继续预测 deadline-six 的符号，不能把 \(g_u\) 换成当前 tick 的 positive mask。

对任意 legal continuation，令 \(M_{u,a,o}\) 为上节对应分支映射，\(u'\) 为确定的 child controller state，\(b_o\) 是 \(M_{u,a,o}z\) 的最后坐标。定义

\[
Q_{u,a}(z)=\sum_o
\left[F_{u'}(M_{u,a,o}z)-c_{u,a,o}\,b_o\right],
\qquad
F_u(z)=\max_{a\in\mathcal A(u)}Q_{u,a}(z).
\]

terminal 的 Q 使用对应 L。费用乘的是该分支的 \(b_o\)；即使全部分支权重和不恰为1，也不能把费用移到 sum 外。无 due 与 failure 分支尤其必须保留独立 \(b\)。

**条件结论。** 在上述固定有限 controller 图、非负映射及完整合法动作前提下，F 等于该实数递推的最优价值；每个 F 都是有限、正齐次、分段线性凸函数。

证明按剩余 tick 归纳。terminal 是线性函数的有限最大值。已知 child 值正确时，success 归一的消去恒等式与 failure/no-due 映射逐分支重现原权重乘 child value，减去原位置的费用；对全部 legal actions 取 max 即为 Bellman 递推。任何其他允许策略在 child 的值不大于最优值，非负分支权重保序，故其当前值也不大于 F。分段线性凸性由线性复合、有限求和、线性费用以及有限 max 封闭性得到；无环性保证有限展开终止。

这是 supplied own-law 的值最优性，不是未知市场定律、最小参数量、最小修改范数或固定 Q147 可实现性。它允许改变 terminal 决策，和已完成 fixed-B 研究是不同策略族。

## 6. 编译成可编辑权重，而非只保存一张状态查表

可用以下精确实数恒等式构造只含线性映射与 ReLU 的电路：

\[
\max(x,y)=x+\operatorname{ReLU}(y-x).
\]

将 terminal 线性行、三类分支矩阵、费用行与每个 legal-action max 按有限 DAG 展开，即得到 F 和六个 action outputs 的显式参数。没有归一除法、神经反向传播或代理回归。最终 action 选择仍保留原动作索引与最低索引 tie 规则，不能从 max 值反推唯一动作。

实现需要独立记录：原 checkpoint/table/world 身份、controller state/edge 身份、张量语义、每个矩阵块来源、legal mask、各层权重、执行算序、编译/前向原语成本和修改逆变换。AI Agent 可选择并解释程序；确定性编译器执行权重生成，是必须保留的基线。

不能把同一 child 函数的多个不同输入当作同一 activation 缓存。共享参数或函数定义不自动消除这些实际前向；完整展开规模最坏仍可能随时域指数增长。α-vector 剪枝或共享电路优化若加入，必须另计优化成本并证明没有删除最优分支；目前不实施剪枝，也不宣称高效规模界。

## 7. 四条不可省略的实际验证边界

1. **表示域。** 这个新电路接收显式质量和公开 controller state。它不证明旧 tanh encoder 中存在同样线性可读的电路。不能将架构扩展记为原固定半径内的权重修复。
2. **浮点语义。** 原程序的矩阵乘法、归一、sigmoid/tanh、收费差分与乘加顺序都有具体F64语义。代数等价不保证word parity；特别是合并矩阵和 ReLU max 的减法可能发生额外舍入或溢出。须用有界精确算术，或独立 outward error intervals 给出动作 margin 证书。不能用“误差很小”处理接近tie的权重编辑。
3. **模型有效性。** OwnTableLaw 使用 checkpoint tables 和 confusion，不是评估 true law。对同一 public world 逐次编译也不等于一个跨世界冻结head。与 KEEP/GD 比较时必须使用同一声明信息集，计入解析编译与执行成本；不得读 evaluator 的隐藏 true-law 参数。
4. **实验资格。** public exact小例只能检验编译机制。实际 checkpoint、32旧世界、新独立世界、非劣阈值和交易未来结果均需要独立证据。当前数值资格/Fresh5/原Qwen失败诊断继续按其既有身份推进，不借此提案改写结果或重采样。

## 8. 下一项最小可审实验草案

拟实现独立Rust checked-rational affine/ReLU DAG，只编译两个公开有限小控制模型；不读取模型/市场文件、不生成随机世界、不构造新Hepta候选。一个控制用独立有限策略枚举核对全部预定 prior、terminal双通道、READ失败和费用；另一控制针对delay完成时间、保留常数坐标、zero-probability以及溢出/预算拒绝。具体固定fixtures、完整census、源码和一次执行上限必须先写入协议并审查。当前这些控制尚未实现或执行。

模型质量比较优先完成正在推进的固定五头独立实验；新电路若通过public资格，再单独冻结实际研究，明确其新增表示/解析模型能力及与既有DP编译器的关系。
