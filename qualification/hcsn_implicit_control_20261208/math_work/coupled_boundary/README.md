# 同一生成元下、只传内生边界的四细胞隐式层

本模块把单细胞解析价值推广到**同一步同时耦合**的层。每个细胞保有
自己的当前 physical active/age law，两个局部通道和内生边界都来自
同一个 Brownian reset/QVI 合同。跨细胞只发送该合同产生的连续边界。
非负 Lipschitz 矩阵给出整个联立层的唯一解和隐式 BP，而非逐细胞冻结
其他输入后声称全层已经求解。

这里的时间语义很具体：当前 law 固定，求同一步的成本控制、价值观察
和边界。随后如何移动物理边界、运输 active 概率与 refractory age，
属于真实状态推进算子；本文件不把固定 law 的联立求解当作那个算子。

## 1. 完整局部合同及同一生成元

细胞 \(i\) 的固定参数为
\((\mu_i,\sigma_i,r_i,q_i,a_i,\tau_i)\)，其中
\(\sigma_i,r_i,q_i,\tau_i>0\)。active log-state 满足

\[
dX_i=\mu_i\,dt+\sigma_i\,dW_i.
\]

每个 event 支付正成本，refractory 期间无 running reward，结束时从
固定 physical reset \(a_i\) 恢复。成本由有界 logit 控制

\[
c_i(u_i)=c_{\min,i}+\operatorname{softplus}(u_i),
\qquad c_{\min,i}>0,\quad |u_i|\leq U_i.
\]

所以这里的 \(u_i\) 是 **cost logit**，不是旧 SG 网络的漂移控制。
基础 reward \(q_iX\) 和该成本的全局单细胞 QVI 给出
\(b_i(c_i)\)、净值 \(U_i^{\mathrm{val}}(x)\)、intervention value
\(I_i=U_i^{\mathrm{val}}(b_i)\)。变量 \(U_i\) 若无上标表示控制范围，
不会用于表示价值。

第一条通道为 continuation advantage

\[
C_i(x)=U_i^{\mathrm{val}}(x)-I_i\geq0.
\]

第二条使用独立求得的、含 running risk reward 的真实 reset value

\[
H_i(x)=e^{-\kappa_i(x-b_i)_+},\quad
\psi_i(x)=2H_i(x)-H_i(x)^2,
\]

\[
R_i(x)=\frac{\psi_i(x)}{1-\delta_i\psi_i(a_i)},
\qquad \delta_i=e^{-r_i\tau_i}.
\]

其 running risk source 是
\((r_i+\sigma_i^2\kappa_i^2)H_i^2/[1-\delta_i\psi_i(a_i)]\)，每个 event
payoff 为一。它是一个声明过的 risk-plus-event contract，不是原金融
put，也不是纯 event count。两个通道均在 \(x=b_i\) 为 \(C^1\)。
共同 scalarized objective 的 QVI 关系见所固定的上游说明：
\(U^{\mathrm{val}}-\lambda R\) 使用 running reward
\(qx-\lambda s_R\) 与 event cost \(c+\lambda\)，保持同一最优边界。
该 reward shaping 明确依赖已构造的边界。

当前 law 包含固定 physical active 支持 \(x_{ik}\) 与 refractory
remaining-time 支持 \(s_{i\ell}\in[0,\tau_i]\)。age 两条价值是

\[
C_{i,\mathrm{age}}(s)=e^{-r_i s}U_i^{\mathrm{val}}(a_i)-I_i,
\qquad R_{i,\mathrm{age}}(s)=e^{-r_i s}R_i(a_i).
\]

\(C_{\mathrm{age}}\) 非负：其两个端点分别为 \(C(a)\geq0\) 与
\(\delta U(a)-I=c>0\)，中间对 \(e^{-rs}\) 线性。将全部 active/age
价值排成 \(F_i(u_i)\in\mathbb R^{n_i\times2}\)，以完整非负单位质量
行向量 \(\rho_i\) 观察

\[
v_i(u_i)=\rho_i F_i(u_i)=(\mathbb E C_i,\mathbb E R_i)^T.
\]

这只是一对观察量；完整 \(\rho_i\) 仍是输入，不被两矩替代。
`UPSTREAM_MANIFEST.json` 固定了 QVI 和 smooth-risk 实现的原始字节。
本层没有调用旧 finance-force/SG 价格模块，因此没有混用两个生成元。

## 2. 跨越 moving boundary 的全域一阶界

定义纯事件数在边界的值

\[
J_{b,i}=\frac1{1-\delta_iH_i(a_i)}\leq\frac1{1-\delta_i}.
\]

最优价值的包络关系给出

\[
C_{i,c}(x)=J_{b,i}-J_i(x)=J_{b,i}[1-H_i(x)],
\]

\[
C_{i,\mathrm{age},c}(s)
=J_{b,i}-e^{-r_i s}J_i(a_i).
\]

二者都位于 \([0,(1-\delta_i)^{-1}]\)。该结论包含 active 原子恰在
边界的情形，因为 \(C\) 的一阶导数在两侧一致。

另一方面，\(\psi_b=2\kappa H(1-H)\leq\kappa/2\)。由商法则及
\(1-\delta\psi(a)\geq1-\delta\)，

\[
0\leq R_b\leq\frac{\kappa}{2(1-\delta)^2},\qquad
|b_c|\leq\frac r{q(1-\delta)},
\]

\[
|R_c|\leq\frac{\kappa r}{2q(1-\delta)^3}.
\]

age 延拓只乘一个不超过一的等待折现，保留同一界。
令 \(\ell_i=\operatorname{sigmoid}(U_i)\)，得到 control 方向的常数

\[
H_{C,i}=\frac{\ell_i}{1-\delta_i},\qquad
H_{R,i}=\frac{\ell_i\kappa_i r_i}{2q_i(1-\delta_i)^3},\qquad
B_i=\frac{\ell_i r_i}{q_i(1-\delta_i)}.
\tag{1}
\]

它们分别控制 \(|v_{C,i,u}|\)、\(|v_{R,i,u}|\)、\(|b_{i,u}|\)，对
所有当前完整 law、所有 \(|u_i|\leq U_i\) 成立，不需要在有限控制点
采样最大导数。当前代码选择严格正 \(\tau\)；短 refractory 时这些
界较保守，gain 可行域不等于表示能力已经充足。

## 3. 同一步 boundary-only 联立方程

每个 receiver 只读取自己的 \(v_i\)、自己的 external drive \(d_i\)
以及 sender 的标量 boundary \(b_j\)：

\[
\boxed{
u_i=\Phi_i(u)=U_i\tanh\left[
\frac{d_i+w_{C,i}v_{C,i}(u_i)+w_{R,i}v_{R,i}(u_i)
+\sum_j L_{ij}b_j(c_j(u_j))}{U_i}\right].}
\tag{2}
\]

这里传输的是 log-state 边界坐标 \(b_j\)；对应正值边界是
\(e^{b_j}\)。没有跨细胞的 active/age state、Call 或 risk-value
旁路。所有发送和接收都是**同一步未知量**，允许循环耦合。

由 (1)，Jacobian 逐元素绝对值被非负矩阵

\[
A_{ij}=\mathbf 1_{i=j}
\bigl(|w_{C,i}|H_{C,i}+|w_{R,i}|H_{R,i}\bigr)
+|L_{ij}|B_j
\tag{3}
\]

控制。若 \(\rho(A)<1\)，则可取
\(v=(I-A)^{-1}\mathbf1>0\)，并定义

\[
\|z\|_{v,\infty}=\max_i|z_i|/v_i,\qquad
\kappa_{\mathrm{layer}}=\max_i\frac{(Av)_i}{v_i}<1.
\]

\(\Phi\) 把紧的控制盒映射回自身，且在此加权范数为收缩。因此整个
联立层有且只有一个解，fixed-point iteration 从任意盒内起点收敛。
对于任意候选 \(\widehat u\)，

\[
\|\widehat u-u^*\|_{v,\infty}
\leq\frac{\|\widehat u-\Phi(\widehat u)\|_{v,\infty}}
{1-\kappa_{\mathrm{layer}}}.
\tag{4}
\]

实现实际检查正权重及 \(\max Av/v<1\)，并记录 eigenvalue 仅作诊断。
未通过这个充分条件时会拒绝该可验证域；这不等于已证明该参数组多解。

此处的 contraction 对象是同一步有限维代数层。active/age 时间演化、
moving wall 以及多个时刻的控制反馈尚未包含在 \(A\) 里，因此 (3)
不能作为无限时域神经状态网络稳定性的论证。

## 4. 完整隐式 Jacobian 与 adjoint

记 \(s_i=1-(u_i/U_i)^2\)，\(S=\operatorname{diag}(s_i)\)。令
\(v_{i,u}=\rho_iF_{i,u}\)，\(b_u=(b_{j,u})\)。则

\[
J_\Phi=S\left[
\operatorname{diag}(w_i^Tv_{i,u})+L\operatorname{diag}(b_u)
\right],\qquad M=I-J_\Phi.
\]

加权范数下 \(\|J_\Phi\|\leq\kappa_{\mathrm{layer}}<1\)，所以 \(M\)
可逆且 \(\|M^{-1}\|\leq(1-\kappa_{\mathrm{layer}})^{-1}\)。无需反向
展开 root iterations，只须解一次转置线性系统。

这个逆矩阵界使用所声明的加权范数。换回普通无穷范数，会多出
\(\max_i v_i/\min_i v_i\) 的因子；如果权重比很大，梯度仍可病态。
该层条件不证明任意深度或无限时间组合都无梯度放大。

对 control、boundary、own values 的 cotangents
\((\bar u,\bar b,\bar v)\)，先将直接输出依赖合成

\[
z_i=\bar u_i+\bar b_i b_{i,u}+\bar v_i^Tv_{i,u},\quad
M^T\lambda=z,\quad p=S\lambda.
\]

API 返回的 VJP 为

\[
\bar d=p,\qquad
\bar w_i=p_iv_i,\qquad
\bar L_{ij}=p_i b_j,
\]

\[
\bar\rho_i=F_i(p_iw_i+\bar v_i),
\]

\[
\overline{c_{\min,i}}
=p_iw_i^Tv_{i,c}
+b_{i,c}\bigl[(L^Tp)_i+\bar b_i\bigr]
+\bar v_i^Tv_{i,c}.
\]

最后一式保留了成本同时改变本细胞 C/R 和传出 boundary 的两条路径。
只对 cross-boundary 项求导会漏掉本细胞价值随成本变化的项。
law VJP 在真实概率状态上用于总质量为零的切向扰动；physical 支持位置
在这个接口中固定。

## 5. 边界通路与切断验证

源方程 (2) 中任意其他细胞影响 receiver 的唯一入口是 \(L_{ij}b_j\)。
固定输入与本地 law 后，对同一步唯一解的所有跨细胞影响都沿这些边传播。
若一个 receiver 子集没有来自另一子集的 boundary 入口，它的联立子系统
由自己的参数唯一确定，与另一子集的输入无关。

数值原型另外声明了 strict 2+2 拓扑：只有下层接受被改变的 drive；上层
可读取下层边界及自身边界，没有 raw-input 或 value 旁路。切断四条
下层到上层边界 links 后，上层 boundary 在三个下层输入上的 spread 为
`9.76996e−15`，相应 lower-drive adjoint 为精确 `0`。未切断时 spread
为 `.046267943`。误差量级与联立 root 停止容差一致。

## 6. 独立数值结果

`oracle.py` 不导入候选层或上游模型。它以 scalar root 求 boundary，
不用 Lambert-W；用单周期线性 reward potential 及 **真实 first-hit**
renewal 分母独立建立 C 与 R；其 vector root 不采用候选的 Jacobian。
这也检查 smooth risk 的 source normalization 没有被误当成新的 hit law。

| 预定检验 | 结果 |
|---|---:|
| 四 cell 耦合合同 | 6 |
| 参数方向 × 差分步 | 180 |
| 独立 oracle 最大 primal 误差 | 8.16014e−14 |
| 完整 adjoint 最大方向误差 | 3.50233e−8 |
| 普通最大行和界 | 1.42517749 |
| 正权重范数 contraction | .738271084 |
| \(A\) 的 spectral-radius 诊断 | .492803923 |
| 每次同时 fixed-point 求值次数 | 9–12 |

因此该例子的普通行和条件失败，而严格的正权重条件通过。四个权重约为
`[3.820747, 1.643063, 1.871888, 1.665342]`。

对恰好位于当前 boundary 的 active 原子，C/R 对控制的有限差分误差从
步长 `1e−3` 时的 `4.22525e−5` 降到 `1e−6` 时的 `4.24188e−8`。
跨越分片二阶导数时这种一阶差分误差收敛符合 \(C^1\) 的正则性；没有
通过从测试中删除 threshold 原子来掩盖它。

当前六个联立 case 的固定点均处于 positive-gap 分支；独立的上游 QVI
验证还覆盖了 release-into-stopping 分支。全域定理覆盖两个区域，但
不将上游测试计入本层的六个新数值 case。

`PROTOCOL.md` 于运行前固定了例子与阈值；`RESULTS.json` 保留所有
directions、step sizes、source hashes、mass-law 支持和失败域拒绝。
本轮小型 CPU 验证 wall time 为 1.28 秒，属于机制与梯度核验。

## 7. 对内部权重编译的直接关系

给定目标 \(u^*\)、当前 law 和明确的局部合同，将 (2) 写为

\[
U_i\operatorname{atanh}(u_i^*/U_i)
=d_i+w_i^Tv_i(u_i^*)+\sum_jL_{ij}b_j(u_j^*).
\]

此时未知的 drive coefficients、own-value gains 与 boundary links
进入线性方程。若固定正权重 \(v\)，约束

\[
|w_{C,i}|H_{C,i}+|w_{R,i}|H_{R,i}
+\sum_j|L_{ij}|B_j\frac{v_j}{v_i}\leq\kappa_*<1
\]

给出凸的逐行 gain 域。精确满足这些目标方程时，目标就是自主联立层
的唯一解；有残差时可用 (4) 给误差界。这是可编译的结构性子问题。
本目录实现和验证的是联立求解与 VJP，未将该关系包装成已经完成
任意 task targets 的无 BP 学习。

## 8. 下一层组合需要处理的内容

将本层接到真实连续网络时，至少要明确 boundary 的时间路径和调度，
并计算同一 Brownian generator 的 active probability transport、
fixed physical reset 和 refractory age 运输。候选 boundary 跨过当前
active 原子时，即使价值函数一阶连续，实际质量仍需按 event/reset
规则转移。smooth value 不是省略状态运输的理由。

未来控制将继续变化，所以当前 C/R 是当前冻结合同的局部政策价值。
若要把它们称作整网未来策略的总值，需要相应的全状态 Bellman/QVI。
当前结果关闭的是**同一 generator 的 boundary-only 同步联立与可训练
隐式接口**。

复现：在本目录执行 `python qualify.py`；保留既有结果后再开启新的
输出目录。依赖为 NumPy、SciPy、mpmath。两个固定上游 model 均随目录
提供，且加载时验证哈希。
