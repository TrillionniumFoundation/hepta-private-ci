# 联合观测法则、后验与 Hepta 全局目标的完整回传

## 本节解决的接缝

已有 finite promised-risk 原型使用同一个静态目标、真实联合 signal law 和 Bayes 更新；`bayes_weighted_interface_20261225/joint_adjoint.py` 也已实现 event、belief、固定支持与 softmax 的完整 VJP。当前 full400 `weighted-visible-control` 实际动力学树使用依赖内部特征的符号核，终端处保持初始条件目标法则。当前工作是把已有有限算子接入带后验状态的 full400 动力学。本节整理具体微分合同，并用不需要数值实验的严格抵消例检查接线时的漏项。

这些是有限支持、内部正概率和可微条件下的实数等式。零概率边界、浮点下溢和实际观测源仍需独立实现与验证。源码绑定沿用 `THEORY_ZH.md` 的提交 `3f7b3450a43544e44a2bde86a1a76c3eb901e816`；本节没有运行新模型、求解器或训练。

## 1. 联合概率与 Bayes 更新的微分

有限联合目标为 y，已保存历史为 H，先验为 β_y，已选动作的观测条件分布为 K_o(y)。省略动作与历史下标，定义

\[
w_{oy}=\beta_yK_o(y),\qquad p_o=\sum_yw_{oy},\qquad \beta^o_y=w_{oy}/p_o. \tag{1}
\]

微分可以来自先验估计、物理状态或真实可微观测机制。它不允许训练程序任意改变评估世界：若 K 是冻结环境或传感器 law，其参数梯度为零；若动作或可训练测量器确实改变 channel，应由物理调用合同定义该变化和费用。仅修改评分用的预测 law，不等于提高真实生成质量。

对 p_o>0，乘法与商法则给出

\[
dw_{oy}=K_o(y)d\beta_y+\beta_y dK_o(y),\quad dp_o=\sum_y dw_{oy},\quad
d\beta^o_y=\frac{dw_{oy}-\beta^o_y dp_o}{p_o}. \tag{2}
\]

因此 \(\sum_y d\beta^o_y=0\)。全部参与项严格为正时，也有中心化 score 形式

\[
d\beta^o_y=\beta^o_y\left(d\log w_{oy}-\sum_j\beta^o_jd\log w_{oj}\right). \tag{3}
\]

极小 p_o 会影响显式商式的数值稳定性；原有 rare-tail 支持没有自动保证新后验回传的稳定性。p_o=0 的分支不能构造虚假的后验或梯度。

### VJP

设下游分别给出概率余切 \(\bar p_o\) 与后验余切 \(\bar\beta^o_y\)。将 (2) 代入全微分即可得到

\[
\bar w_{oy}=\bar p_o+\frac{\bar\beta^o_y-\sum_j\bar\beta^o_j\beta^o_j}{p_o},\quad
\bar\beta_y=\sum_o\bar w_{oy}K_o(y),\quad \bar K_o(y)=\bar w_{oy}\beta_y. \tag{4}
\]

这是对未约束坐标的余切。β、K 若来自 logits 或受约束参数化，还须接上其 VJP；环境 K 的余切不能直接当作可自由训练的传感器参数。

## 2. 接入原有二元隐式 NDU

令 p 为 plus 概率，q=1-p，分支 continuation 为 v_-、v_+，它们依赖更新后的 Hepta 状态与后验。当前冻结二元核的实数形式是

\[
(1+\rho)u+\kappa u^3=qv_-+pv_+-A\tanh^2(z),\qquad z=\sqrt{pq}(v_+-v_-). \tag{5}
\]

此处 κ 是 driver 的 cubic 系数，与主文二元质量例中的 `1-exp(-η)` 无关。当前动作费用按原合同在 u 之外扣除。

令 D=1+ρ+3κu²、Δ=v_+−v_-、s=√(pq)、t=tanh(z)。0<p<1 时，隐函数求导给出

\[
Ddu=q\,dv_-+p\,dv_++\Delta\,dp-u\,d\rho-u^3d\kappa-t^2dA-2At(1-t^2)\,dz, \tag{6}
\]

\[
dz=s(dv_+-dv_-)+\frac{q-p}{2s}\Delta\,dp. \tag{7}
\]

现有 `weighted_implicit_feedback.py` 已有固定子值与系数时的概率偏导，以及子值和系数偏导。真正后验接线还必须包含

\[
dv_o=\nabla_hV_o\cdot dh_o+\nabla_{\beta}V_o\cdot d\beta^o
+\text{其余控制状态与共享参数项}. \tag{8}
\]

将 (2)/(4) 与 (6)–(8) 链式相接才是完整回传。原核的 `probability_derivative` 固定子值，仅调用该字段不覆盖后验变化；只通过后验反传也遗漏真实分支质量变化。费用、动作概率、编码器及共享参数各计一次，不重复乘 reach 或同一概率。

## 3. 外部风险矩的完整回传

对同一静态 Y 的完整净收益，节点的外部指数矩满足

\[
M=\sum_o p_o e^{\eta c_o}M_o,\qquad
dM=\sum_o e^{\eta c_o}\left[M_o dp_o+p_o dM_o+\eta p_oM_o dc_o\right]. \tag{9}
\]

c_o 是该边实际发生且尚未计入 M_o 的费用。若费用还依赖未观测 y，应在联合目标状态上积分或增广状态，不能用只依赖 o 的费用代替。M_o 的后验微分仍使用 (2)。外层 `CE=-log(M)/η` 得 `dCE=-dM/(ηM)`；原非熵 NDU 目标仍使用 (5)–(8)。

## 4. 必须满足的精确抵消恒等式

若最终输出 d 不依赖观测，费用在所有分支相同且不依赖 channel 参数，物理状态也不随观测改变，则令 \(L_y=e^{-\eta Q(d,y)}\)、\(M_o=\sum_y\beta^o_yL_y\)，由 \(\sum_oK_o(y)=1\) 得

\[
\sum_o p_oM_o=\sum_y\beta_yL_y. \tag{10}
\]

固定 β、L 后，右侧与 K 无关；保持 channel 归一化的任意可微变化必须给零梯度。概率项和后验项通常分别非零，只是恰好抵消。

取 `P(Y=1)=1/2`，`K(plus|0)=1/4`，`K(plus|1)=b`，在 b=3/4 求导。输出始终为 1，正确质量为 1、错误为 0，令 χ=1-exp(-η)>0。此时

\[
p_+=p_-=\tfrac12,\quad \beta^+_1=\tfrac34,\quad \beta^-_1=\tfrac14,\quad
M_+=1-\tfrac34\chi,\quad M_-=1-\tfrac14\chi.
\]

直接求导得到 `p_+'=1/2`、`p_-'=-1/2`、`(β_1^+)'=1/4`、`(β_1^-)'=-3/4`，故

\[
\underbrace{\sum_o p_o'M_o}_{\text{概率项}}=-\frac\chi4,\qquad
\underbrace{\sum_o p_oM_o'}_{\text{后验项}}=+\frac\chi4,\qquad M'=0. \tag{11}
\]

漏掉任一项，就会在固定输出、真实收益未变化的例子中制造非零“改进方向”。η=4 与当前外部 CE 一致；结论是符号恒等式，不依赖浮点容差。它针对外部净收益矩，不能要求带非线性偏好、折扣或额外隐式步骤的 NDU 在任意信息重分组下都满足同一 tower identity。

## 5. 接入 full400 的实现顺序

1. 将每节点 β、目标 support identity、实际观察 o 与同一 request/history 绑定；原 `weighted-visible-control` 保留为独立噪声对照。
2. 以冻结联合 world law 构造概率与后验。训练评分器可读 Y，部署动作只能暴露真实观察 o。
3. 新 `JointObservation` 接口返回 p、β' 和完整 pullback；节点同时持有连续状态与后验，终端评价使用该节点后验。
4. 先验证归一化、零事件拒绝、历史串接拒绝和 (11) 的正负对照，再验证完整 Hepta 根 NDU 与外部 CE 的方向导数。新增物理调用与失败前缀全部记账。
5. 使用直接输出、固定次数与自适应选择的同输入、同 decoder、同收费对照。实际传感或检索源仍需验证，有限 law 不是自然多模态环境已成立的证据。

这落实了现有两条原型间的接缝，没有解冻本轮恢复实验的输出头、价格或 actor，也不把 32 次未可行训练改写为成功。

## 源码依据

- 已有完整有限 Bayes VJP：[joint_adjoint.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7a6496026fdb5b650ba55086c20037faa4754260/experiments/multimodal_output_portfolio/bayes_weighted_interface_20261225/joint_adjoint.py)，SHA256 `f18b7c79b5f7f241df6dda6c26e2e8d71c6b28f442d403ba2aba66656212ce53`；其源清单 SHA256 `fe375dfd334f0f030de15de82150c95a0083659ff821efdaf2a75e11c2d0ec45`。该实现已包含 event 与 belief 两项、固定目标支持和 softmax 回传。
- 当前 full400：[weighted_control_core.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f7b3450a43544e44a2bde86a1a76c3eb901e816/experiments/multimodal_output_portfolio/weighted_root_control_20261225/weighted_control_core.py)、[weighted_control_objective.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f7b3450a43544e44a2bde86a1a76c3eb901e816/experiments/multimodal_output_portfolio/weighted_root_control_20261225/weighted_control_objective.py)。
- 已有 finite promised-risk：[qualification_laws.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f7b3450a43544e44a2bde86a1a76c3eb901e816/experiments/multimodal_output_portfolio/ndu_promised_risk_20261225/qualification_laws.py)，包括同一 Y 的原子 oracle、Bayes 更新、无信息和稀有事件对照。
- 冻结核：[weighted_implicit_feedback.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f7b3450a43544e44a2bde86a1a76c3eb901e816/experiments/multimodal_output_portfolio/ndu_promised_risk_20261225/upstream/weighted_implicit_feedback.py)，SHA256 `12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd`。其 pullback 已要求接上 Bayes 与状态转移；本节给出具体公式和抵消反例。
