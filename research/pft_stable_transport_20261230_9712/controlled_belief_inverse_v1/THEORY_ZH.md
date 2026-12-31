# 连续 belief Cell：从停止边界与期望时长反编译参数

## 固定对象

本稿对应 hepta-private-ci@118762f1ce142d7b20e46d75e4a69f7a3bc25b55 的 tools/hcsn/controlled_belief_20261231/model.py，blob d3e6761ef888f3d8b758759818eae2d2596ec1af。Root 已全文读取该源码。它在给定二元观察律和成本下求解速率与停止控制；本增量是该明确模型的代数逆编译，不是任意 LLM 历史权重恢复。

已知 \(\mu,\sigma>0\)，\(k=2\mu/\sigma\)，belief 动力学为
\[
dp_t=k\sqrt{u_t}\,p_t(1-p_t)dI_t,\qquad
u_t\in[\underline u,\overline u].
\]
停止奖励为 \(\max(p,1-p)\)，物理时间成本为
\(C(u)=\eta+cu+ru^2/2\)。固定 \(c\ge0\)，把 \(\eta,r>0\) 作为两个可编辑设计坐标。若这些量代表不可改的真实外部成本，就必须保持为输入，不能为获得想要的行为而改写。

## 前向关系

定义
\[
h(p)=(2p-1)\log\frac{p}{1-p},\quad
h'(p)=2\log\frac{p}{1-p}-1/p+1/(1-p),\quad
h''(p)=1/[p^2(1-p)^2].
\]
单位信息成本为
\(\kappa(u)=c+\eta/u+ru/2\)。
内部最优速率 \(u_*=\sqrt{2\eta/r}\)，
\(\kappa_*=c+\sqrt{2\eta r}\)。令 \(\alpha=2\kappa_*/k^2\)，对称停止边界 \(b\in(1/2,1)\) 满足
\(\alpha h'(b)=1\)。

若当前先验 \(1-b<p<b\)，则期望 effort 与物理时间为
\[
E(b,p)=2[h(b)-h(p)]/k^2>0,\qquad
\mathbb E\tau=E(b,p)/u_*.
\]
以上是原前向实现的关系，本稿不重新认领常数最优速率或信号控制停止问题的先行理论。

## 唯一内部逆解

给定设计边界 \(b\)、当前先验 \(p\) 及设计的**期望**物理时长 \(T>0\)，记
\[
\kappa_b=k^2/[2h'(b)],\qquad
d_b=\kappa_b-c,\qquad
u_b=E(b,p)/T.
\]
存在达到这些目标、最优速率严格处于控制区间内部的正参数，当且仅当
\[
d_b>0,\qquad \underline u<u_b<\overline u.
\]
该参数对唯一：
\[
\boxed{\eta=d_bu_b/2,\qquad r=d_b/u_b.}
\]

证明：内部一阶条件给 \(2\eta=ru_b^2\)。边界给
\(\eta/u_b+ru_b/2=d_b\)，所以 \(r=d_b/u_b,\eta=d_bu_b/2\)。
反之这组正参数满足 \(u_* =u_b,\kappa_*=\kappa_b\)。因为 \(h'\) 在
\((1/2,1)\) 上严格递增，原边界方程返回同一 \(b\)，且期望时间为 \(E/u_b=T\)。
这同时证明存在性与唯一性。

因此在已知观察律、指定成本形式和两个独立设计目标下，可以直接编写两个参数，无须对它们做梯度搜索。目标是选择一个满足合同的控制 Cell，不是识别一个未观察过的历史模型。

## 为什么初态和一个终点仍不足

若只给 \(p,b\)，没有 \(T\) 或内部速率，所有
\[
(\eta(u),r(u))=(d_bu/2,d_b/u),\qquad
u\in(\underline u,\overline u)
\]
都产生同一停止边界，而期望时长为 \(E/u\)。一次输出正确或错误也不等于提供了 \(b\) 或 \(\mathbb E\tau\)。

当最优速率在正下界 \(u=\underline u\) 时，仅需
\(\eta\le ru^2/2\)；在上界 \(u=\overline u\) 时，仅需
\(\eta\ge ru^2/2\)。与 \(\eta/u+ru/2=d_b\) 联立通常留下参数族。
本接口限定严格内部，避免把边界上的人为选择误称为唯一识别。
未知的 \(\mu/\sigma\)、观察律和 encoder 校准还需要额外信息。

## 可达性和局部灵敏度

若 \(c>0\)，要求 \(h'(b)<k^2/(2c)\)；置信度不能任意逼近1。
时长满足 \(E/\overline u<T<E/\underline u\)，下界速率为0时右端解释为无穷。
若原先验已经在停止区，原模型立即停止，不适用正时长逆编译。
实现不得在目标不可达时夹紧速率后仍报告达到原目标。

成功概率、期望成本和值分别为 \(b,\kappa_bE,b-\kappa_bE\)。
缩短 \(T\) 增大 \(\eta\) 并减小 \(r\)，同时保持 \(\kappa_b\)；这是改变设计成本坐标的结果，不能宣称真实设备费用下降。

内部域的局部导数为
\[
d_b'=-k^2h''(b)/(2[h'(b)]^2),\quad
\partial_bu_b=2h'(b)/(k^2T),\quad \partial_Tu_b=-u_b/T,
\]
\[
\partial_br=d_b'/u_b-d_b(\partial_bu_b)/u_b^2,\quad
\partial_b\eta=(d_b'u_b+d_b\partial_bu_b)/2,\quad
\partial_Tr=r/T,\quad \partial_T\eta=-\eta/T.
\]
这些公式不能越过正性、继续域或控制区间边界继续使用。

## 实现与验证范围

候选编译器使用二进制64运算，返回原 Parameters 可消费的完整参数字典。有限验证应调用固定原 BeliefPlan.solve().evaluate()，回读边界、速率、期望时间、值及成本，保留全部事前案例与失败；不能只把逆公式重新代回自身充当独立前向验证。本理论稿未声称 round trip 已执行。

独立观察律、独立可编辑成本和独立目标下可逐 Cell 编译；共享资源、耦合动力学、未知任务收益需要联合问题。有限 round trip 不会证明 F32/native 性能、自然多模态语义或多运营商端到端训练。
