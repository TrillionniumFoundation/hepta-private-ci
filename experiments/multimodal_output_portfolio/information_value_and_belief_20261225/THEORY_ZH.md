# Hepta 输出组合：信息价值、计算价值与可验证的 refinement

## 本轮问题与结论

Encoder → Hepta 连续状态 → NDU 控制 → 联合多模态输出可以构成训练和推理框架，但需要明确 refinement 改变了什么。当前已冻结的 visible kernel 根据内部状态产生一个符号，再改变后续动力学；它没有显式接收真实目标。目标 law 在各节点保持同一个初始输入条件分布。因此，这组实验检验的是分配计算如何改变输出，尚未检验购买新信息如何改变目标后验。

下面给出该区别的精确结论、一个有正信息价值的有限例，以及接入 Hepta 状态和账本的最小合同。项目已有 `ndu_promised_risk_20261225` 的静态目标/Bayes 有限原型，以及 `bayes_weighted_interface_20261225` 的 event、belief 与 softmax 完整 VJP；本节针对这些有限算子与 full400 实际路径之间的接线。这里未运行新模型、采样、训练或媒体生成，也没有改动已冻结的外部 CE 恢复实验。

## 1. 从现有源码可确认的条件

本节绑定研究提交 `3f7b3450a43544e44a2bde86a1a76c3eb901e816`。相关源位于 `experiments/multimodal_output_portfolio/weighted_root_control_20261225/`：

| 源 | 已读到的事实 | 对模型的含义 |
| --- | --- | --- |
| `weighted_visible_kernel.py` | `evaluate(features, action)` 仅接受 15 维内部特征与动作，返回有支持下界的符号概率。 | 符号本身没有与真实目标耦合的 observation 参数。 |
| `weighted_control_core.py` | 输入准备后按 actor 与符号概率构造 21 条终止路径；动力学使用符号偏移。 | 内部历史由初始输入、参数和内部随机性生成。 |
| `weighted_control_objective.py` | 所有节点调用同一个 `law` 的 terminal；结果明确 `new_external_target_information_proved=false`。 | 当前合同没有随观测更新目标后验的机制。 |
| `weighted_control_qualification_support.py` | 外部 CE 按完整实际路径质量积分，费用为 `.0005*(4+18*depth)`。 | 外部风险检查使用真实路径概率与费用，不能用递归训练权重代替。 |

对应文件 SHA256 分别为 `2356584a756814e46b5b6f36dfc29ddc7046847e1e780b43a1ad655a06216359`、`4de9c8180cd84c11ac1509e5f70ec6e316f8c357e745aa5444702c7c632efeaf`、`68fea328f8956fe0e46bb4135fe13b2110e9621c719996cc634d23b540dd6450`、`cf0cd789b70c2d245084bd7ae266447b53e61606c742e5125c3dc6dfe0ffa314`。

源码没有外部反馈的事实，不等于动力学不能改善有限能力 decoder 的输出。下面的界限比较的是信息上可达到的最佳直接决策，不假定那个决策能由当前 Emit3 低成本实现。

## 2. 无新信息时的外部熵效用上界

令 X 表示所有已经授权、已提供的初始输入，Y 表示真实联合目标。X 可以同时包含文字、音频、图片与视频。令 R 汇集全部内部随机数，并假设条件独立 `R ⟂ Y | X`。策略可以根据 X 与已产生的内部历史选择动作、停止、终端输出和计算费用，但不获得额外与 Y 耦合的观测。

令 D 是最终联合输出，取值于有限集合 A；有限长度的数字输出满足这一形式。质量 `Q(d,Y)` 有界，费用 C 可由输入与内部历史确定，C 与 c0 均有界，且逐路径 `C ≥ c0(X)`。定义

\[
M_x(d)=\mathbb E[\exp(-\eta Q(d,Y))\mid X=x],\qquad
m_*(x)=\min_{d\in A}M_x(d),\quad \eta>0.
\]

有限集合上以固定索引打破平局，取得可测的 `d_*(x)`。对当前外部评价使用的熵确定性等价，定义

\[
\operatorname{CE}_{\eta}(Q-C)
=-\eta^{-1}\log\mathbb E[\exp(\eta C-\eta Q)].
\]

**命题 1。** 任意上述内部随机、动态停止的策略均满足

\[
\operatorname{CE}_{\eta}(Q(D,Y)-C)
\le -\eta^{-1}\log\mathbb E[\exp(\eta c_0(X))m_*(X)]. \tag{1}
\]

**证明。** 给定 X 与 R，D 和 C 已确定，而 Y 的条件分布保持初始分布。因此

\[
\mathbb E[e^{\eta C-\eta Q(D,Y)}\mid X]
=\mathbb E_R[e^{\eta C}M_X(D)\mid X]
\ge e^{\eta c_0(X)}m_*(X).
\]

再对 X 积分并应用单调递减函数 `-log(·)/η`，得到 (1)。证明包含所有已实现的随机动作、符号、停止时间和联合输出；没有把路径随机性当成目标后验变化。证毕。

**严格费用差。** 设 `Q≤qmax`、`c0≥cmin`，且有正概率事件 `C-c0≥δ>0`。两者指数矩的差至少为

\[
e^{\eta c_{\min}-\eta q_{\max}}(e^{\eta\delta}-1)
\Pr(C-c_0\ge\delta)>0. \tag{2}
\]

这是由 `M_X(D)≥m_*(X)≥exp(-η qmax)` 逐项得到的。因而相对于能实现 `d_*` 且仅付 `c0` 的信息上界，额外费用造成严格差距。

### 此命题如何用于本项目

它支持三个实际判断。第一，内部符号可改变计算轨迹，但不能仅凭符号有随机性就声称获得了真实目标的新信息。第二，必须把更长计算带来的逼近收益与购买外部证据带来的后验收益分开评价。第三，当前冻结 Emit3 未被证明实现 `d_*`，所以 (1) 不能证明现有模型不可能超过 Emit3，也不能取代冻结输出头的可达集界。

命题针对明确写出的外部熵 CE。项目的加权隐式递归 NDU 含其他生成元结构；没有证明它等于此 CE 时，不能将 (1) 直接当作其全局最优性定理。外部 CE 在这里仍作为独立的质量与风险约束。

## 3. Encoder 初值必须携带充分的控制状态

仅有 `s0=E(X)` 的维度或表达能力，不能推出受控过程是 Markov 的。一个简单反例是 `X∈{0,1}`、`Y=X` 而 `E(X)` 为常量：不再读取 X 的后续系统接收相同初值和独立随机数，不能同时对两个输入给出正确目标。

训练所需的状态充分性条件应写成：给定当前状态 S_t 与下一动作 a，下一真实观测、动力学与目标相关量的条件分布，不再依赖状态未保存的过去。可用于下一版的状态为

\[
S_t=(h_t,\ z_t,\ d_t,\ \beta_t,\ B_t,\ C_t,\ t,\ \ell_t), \tag{3}
\]

其中 h 为完整 Hepta 连续状态，z 为仍需访问的输入编码，d 为已产生的跨模态草稿与对齐信息，β 为目标后验，B 为剩余硬预算，C 为已付费用，ℓ 为法则、源与版本身份。递归 NDU 或风险约束若还依赖 continuation promise，需要把相应承诺状态一起携带。这个列表是待实现合同，不表示当前 Rust/HIA 已具有全部字段。

部分可观测控制中，以后验作为历史摘要并据此选择行动，是已有的标准构造；Kaelbling、Littman 与 Cassandra 的正式期刊论文第 3 节给出了该框架与状态估计递推。此处将其用于 Hepta 的状态和已付账本，后续结论均由下面的明确概率模型推导。[参考文献 1]

## 4. 真正的信息获取需要联合 observation law

若动作 a 请求与目标有关的测量 O，必须声明

\[
K_a(o\mid y,S_t),\qquad
\bar K_a(o\mid S_t)=\sum_y \beta_t(y)K_a(o\mid y,S_t).
\]

在可能观测上，正确后验为

\[
\beta_{t+1}(y)
=\frac{\beta_t(y)K_a(o\mid y,S_t)}{\bar K_a(o\mid S_t)}. \tag{4}
\]

若分母为 0，返回的是该模型认为不可能的观测，必须单列模型失配；不能令后验归零后继续当作合法路径。若 `K_a(o|y,S)` 对 y 不变，(4) 恰好退化为 `β_{t+1}=β_t`。

这里的条件独立与数据所有权必须同时成立：学习器可在训练评分时使用真实目标；部署控制器只能接收动作真正取得的观测。训练代码不能把 Y 或完整 β 的未来变化免费塞入 encoder，再将结果标为信息获取能力。语言验证器、额外传感器、检索、工具返回与跨模态补充输入，各自都需要实际来源、费用和可观测性合同。

## 5. 一个存在严格正信息价值的完整有限例

这个例子只含两个目标和一个可选测量，用来证明思想上的可行性，不作为自然多模态模型结果。

令 `Y∈{0,1}`、先验 `P(Y=1)=p`，输出 d 为 0 或 1，质量 `Q=1{d=Y}`。测量 O 通过准确率 `q∈[1/2,1]` 的二元对称通道产生，即 `P(O=Y|Y)=q`。一次测量相对直接输出的**全部增量费用**为 c，包含控制与终端路径差异。记

\[
p_0=\max(p,1-p),\qquad \kappa=1-e^{-\eta}.
\]

无测量时最佳正确率为 `p0`，指数矩为 `M0=1-κp0`。给定观测再做最佳终端决策时，联合正确概率恰好为

\[
\begin{aligned}
S(p,q)
&=\max\{pq,(1-p)(1-q)\}
  +\max\{p(1-q),(1-p)q\}\\
&=\max\{p_0,q\}. \tag{5}
\end{aligned}
\]

**证明。** 第一项是在 O=1 时两个联合目标事件中选较大者，第二项在 O=0 时同理。若 `p≥q`，两次均选 1，和为 p；若 `p≤1-q`，两次均选 0，和为 `1-p`；若 `1-q≤p≤q`，分别跟随观测，和为 q。三段在端点相接，得到 (5)。证毕。

测量后的外部指数矩为 `M1=exp(ηc)[1-κS(p,q)]`。因此在这个完整动作集合中，测量严格优于直接输出当且仅当

\[
c<c_*(p,q,\eta)
=\eta^{-1}\log\frac{1-\kappa p_0}
 {1-\kappa\max(p_0,q)}. \tag{6}
\]

等号时持平，高于阈值时直接输出更好。`p0≥q` 时 `c*=0`，任何正费用测量都不值得；`p0<q` 时 `c*>0`。阈值依赖当前信念，说明同一通道也需要动态分配资源。

例如 `p=1/2,q=3/4,η=4` 时

\[
c_*=\tfrac14\log\frac{2(1+e^{-4})}{1+3e^{-4}}>\frac{15}{136}>\frac{19}{2000}. \tag{7}
\]

此处不需要浮点试算：由指数级数得 `e^4>16`，故比值大于 `34/19`；再用 `log(1+x)>x/(1+x)`（x>0）得到第一处下界。`19/2000` 仅说明即使采用原示例 22 与 3 单位路径差、每单位 `1/2000` 的增量记账，这个新信息模型也可以具有正价值。它不证明旧 visible kernel 达到了该通道，不沿用旧数据的结果，也不表示实际硬件费用已测得。

这个有限例同时给出必要负例：`q=1/2` 时 O 与 Y 独立，(6) 的阈值恒为 0；没有正费用策略能从这种测量本身获得信息收益。

## 6. 从单步例到动态输出组合

以下限于有限步、完整已知 observation law、固定终端输出集合，且 β 与 B 已充分描述未来的模型。令 W_k(β,B) 为至多 k 次后续测量、预算 B 下最小的未来外部指数矩，已付且可观测的历史费用在外层提取。若神经状态也影响后续动作效果或输出能力，必须将其加入 W 的状态参数。终端项是

\[
G(\beta)=\min_d\sum_y\beta(y)e^{-\eta Q(d,y)}.
\]

若动作 a 的已知增量费用为 c_a、硬工作量为 w_a，合法动作必须保留终端输出预算。其未来项为

\[
e^{\eta c_a}\sum_o\bar K_a(o\mid\beta)
 W_{k-1}(\beta^{a,o},B-w_a). \tag{8}
\]

在允许直接输出及合法动作的有限集合中取最小，就给出此有限模型的递推。若终端输出自身还有依赖状态的费用，必须把它放入 G；不能在 (8) 又重复扣相同费用。隐藏的历史损失或费用不由 β 与 B 充分描述时，需要增广状态，不能继续套用这一式子。

式 (8) 是一个明确、可检验的外部风险控制子问题。要实现用户提出的“最大化全局 NDU 且满足动态 output portfolio choice”，仍应保留原 NDU 为目标，把外部风险/质量与硬预算作为约束或承诺状态；除非已证明两者等价，不把 W 的最小化改名为原非熵 NDU 的最优解。

同样，输出组合应表示共享状态上的动作与联合终端输出，不能把不同模态的像素、token、音频值直接当作可交易资产做数值加权。分配权重可以控制计算、生成速度、模态分支、采样或验证强度；最终质量 Q 则应对联合产物及对齐关系评分。

## 7. 下一项实现的可验收合同

下一版具有信息的 refinement 应与当前独立符号 profile 分开编号，保持当前实验的源、价格、目标 law 和结果不变。最小实现需要完成以下接口。

1. **世界与学习器分离。** 环境持有 Y，只向调用者返回已选择动作对应的 O；初始输入、环境状态与评分目标逐项记录。
2. **后验与状态一起递交。** 依据实际联合 law 更新 β，与 Hepta 连续状态、剩余预算、原 request 和 source 身份绑定，拒绝把另一历史的后验接到当前状态。
3. **所有分支有明确成本。** 包含查询前的 controller、真实 observation 调用、动力学、两头解码及失败前缀。HIA→Rust 已通过的计费机制可复用其实现思想，不能复用它的结果来宣称新信息机制已经通过。
4. **分别比较信息和计算。** 在相同编码器、终端输出能力及预算下，保留直接输出、独立噪声 refinement、有信息 refinement、固定次数 refinement、动态控制。有限例的解析最优值是正确性参考，不是无代价的大模型基线。
5. **保持原始联合目标。** 多模态联合质量、费用、外部 CE 与递归 NDU 全部保留；不以提高内部代理指标替代端到端收益。真实训练、选择与最终评价分离。

HIA 在这里的作用是使信念与连续状态的所有权、动作调用、费用和恢复语义进入可检查执行接口。当前合格链仍是 HIA 整数控制器加 Rust F64 动力学；后验估计、全部模态 encoder/decoder 与 F64 运算的 HIA 原生实现尚需各自实现和资格。本推导不以语言更换代替这些统计和模型能力条件。

## 参考文献与源码

既有有限后验算子：[完整 Bayes VJP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a6496026fdb5b650ba55086c20037faa4754260/experiments/multimodal_output_portfolio/bayes_weighted_interface_20261225/joint_adjoint.py)；该实现的 SHA256 为 `f18b7c79b5f7f241df6dda6c26e2e8d71c6b28f442d403ba2aba66656212ce53`。本节关于 full400 接线的范围应与这些已实现的有限算子一并阅读。

1. L. P. Kaelbling, M. L. Littman, A. R. Cassandra. *Planning and Acting in Partially Observable Stochastic Domains*. Artificial Intelligence 101 (1998), 99–134. DOI: [10.1016/S0004-3702(98)00023-X](https://doi.org/10.1016/S0004-3702(98)00023-X)。已查正式刊出 PDF 的第 3 节：[大学托管的刊出版本](https://people.smp.uq.edu.au/YoniNazarathy/Control4406_2014/resources/KaelblingLittmanCassandra1998.pdf)。该文用于后验状态框架的背景归属；本节熵界、费用界与二元阈值由文中显示的概率计算逐步导出。
2. [被冻结的 visible kernel](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f7b3450a43544e44a2bde86a1a76c3eb901e816/experiments/multimodal_output_portfolio/weighted_root_control_20261225/weighted_visible_kernel.py)、[完整动力学树](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f7b3450a43544e44a2bde86a1a76c3eb901e816/experiments/multimodal_output_portfolio/weighted_root_control_20261225/weighted_control_core.py)、[递归目标与边界声明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f7b3450a43544e44a2bde86a1a76c3eb901e816/experiments/multimodal_output_portfolio/weighted_root_control_20261225/weighted_control_objective.py)、[完整路径外部评价](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f7b3450a43544e44a2bde86a1a76c3eb901e816/experiments/multimodal_output_portfolio/weighted_root_control_20261225/weighted_control_qualification_support.py)。
