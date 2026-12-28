# 同一步隐式反馈的有限裕度流：定义、证明与实现边界

本子任务基于 `327ee8c1a40f8a02caccb9924782c0b7b7e0873c`，仅新增本目录。它实现一个确定性的有限维单步映射：下一状态、下一边界及驱动在同一步自洽。**没有解决完整非平稳联合随机 QVI**，也没有实现未知初态的统计辨识。

复用来源是 [dynamic 有限模型](../qvi_dynamic_v1/qvi_dynamic.py)、[标量 QVI 原语](../qvi_boundary_layer.py)及其已有守恒流依赖。已阅读 [meanfield v2](../qvi_meanfield_v2/README_ZH.md) 和 [理论与范围](../THEORY_AND_SCOPE_20261221_ZH.md)：meanfield v2 是固定绝对 reset 的 Brownian 历史积分方程及有限 collocation；本实现使用设计的裕度网格转移，二者不是同一个离散化。

## 1. 固定物理量与标量边界

对每个 cell，固定漂移 \(\mu\)、扩散 \(\sigma>0\)、贴现 \(\rho>0\)、不应期 \(\tau>0\)、绝对 reset 参数 \(r_*\)、奖励斜率 \(a>0\) 和事件成本 \(K>0\)。定义

\[
\lambda=\frac{\mu+\sqrt{\mu^2+2\sigma^2\rho}}{\sigma^2},\quad
\gamma=e^{-\rho\tau},\quad \epsilon=1-\gamma,
\quad \delta(c)=\epsilon[1+\lambda(r_*-c+\mu/\rho)]+\lambda\rho K/a.
\]

计算采用已有原语的稳定等价式；要求其有限数值域成立，特别是 \(\epsilon\ge10^{-8}\)。令 \(y_+=\max(y,0)\)，局部 stationary 根由

\[
\epsilon y+\gamma(e^{-y_+}-1+y_+)=\delta(c),\qquad B(c)=r_*-y/\lambda
\]

定义。左侧连续、严格递增、两端趋于正负无穷，故每个实中心有唯一根。其导数为 \(\epsilon+\gamma(1-e^{-y_+})>0\)，因此

\[
B'(c)=\frac{\epsilon}{\epsilon+\gamma(1-e^{-y_+})}\in[\epsilon,1].
\]

当 \(\delta\le0\) 时 \(y=\delta/\epsilon\)、\(B'=1\)；另一侧为正 gap 分支。边界在接缝处仍为 \(C^1\)。这里仅使用边界的一阶导数；没有调用随机路径事件时间或接缝处的事件计数导数。

## 2. 单步概率流与精确隐式方程

cell \(i\) 有 \(N_i\ge2\) 个活跃节点 \(s_{ik}=k h_i\) 和 \(R_i\ge1\) 个不应期队列节点。旧状态为 \(x_i=(p_i,\eta_i)\ge0\)，总和为 1。步长 \(\Delta>0\) 全网一致，\(\tau_i=R_i\Delta\)。固定 reset 分布 \(r_i\ge0\)、\(\mathbf1^T r_i=1\)。它是在裕度网格上的分布，与标量 QVI 的绝对 reset 参数不能混同。

固定通道为

\[
C_{ik}=\frac{a_i}{\rho_i\lambda_i}(e^{-\lambda_i s_{ik}}-1+\lambda_i s_{ik}),\qquad
P_{ik}=(1+\lambda_i s_{ik})e^{-\lambda_i s_{ik}}.
\]

令 \(\ell\) 为 logistic 函数，\(w_{i,C},w_{i,P}\ge0\)，并设

\[
v_{ik}(d_i)=v_{i,\min}+(v_{i,\max}-v_{i,\min})\ell(d_i+w_{i,P}P_{ik}-w_{i,C}C_{ik}),
\]
\[
\alpha_{ik}=\frac{\sigma_i^2}{2h_i^2}+\frac{v_{ik}}{h_i}
 +\mathbf1_{k=N_i}\frac{\sigma_i^2}{2h_i^2},\qquad
\upsilon_{ik}=\mathbf1_{k<N_i}\frac{\sigma_i^2}{2h_i^2}.
\]

上端使用已有 Neumann ghost 率，无向外通道。一次有限更新 \(x_i^+=T_i(d_i,w_i)x_i\) 为

\[
p_{ik}^+=[1-\Delta(\alpha_{ik}+\upsilon_{ik})]p_{ik}
 +\mathbf1_{k<N_i}\Delta\alpha_{i,k+1}p_{i,k+1}
 +\mathbf1_{k>1}\Delta\upsilon_{i,k-1}p_{i,k-1}+r_{ik}\eta_{i1},
\]
\[
e_i=\Delta\alpha_{i1}p_{i1},\qquad
\eta_i^+=(\eta_{i2},\ldots,\eta_{iR_i},e_i).
\]

释放的 \(\eta_{i1}\) 本步只注入，不能再次流动；\(e_i\) 记在时刻 \(t+\Delta\)。队列长度为 1 时上述式子仍成立。

全网令 \(T=\operatorname{diag}(T_i)\)。本实现求解的方程精确为

\[
\boxed{x^+=T(d,w)x,\quad m=Lx^+,\quad c=\beta+Hm,\quad
b=B(c),\quad d=u+Wb+Zm.}
\]

\(L\) 每行只读一个 cell；\(H,Z\) 每行只用本 cell 的读出；只有 \(W\) 跨 cell。右侧使用本步 \(x^+,b,d\)，不存在上一时刻边界输入。它不同于 dynamic v1 的 \(m=Lx^n\)、\(d=u+Wb^n+Zm\)。物理量、网格及 \(L\) 固定；支持对 \(u,x,W,Z,H,\beta,w\) 求导。裕度节点是本有限模型直接定义的状态标签；边界变化不触发额外网格平移，因此不能把这里的更新当作绝对坐标 Brownian 系统的移动边界推导。

## 3. 定义域、质量与存在唯一性

**概率域。** 要求有限输入及上面的正性/归一化条件，且

\[
\Delta(\sigma_i^2/h_i^2+v_{i,\max}/h_i)\le1.
\]

该上界不依赖驱动，因此所有固定点试探都有非负转移系数。活跃质量改变为 \(-e_i+\eta_{i1}\)，队列质量改变为 \(+e_i-\eta_{i1}\)，两者抵消；故 \(T_i\) 为列随机矩阵。代码不裁剪、投影或重新归一化输出。实数证明以精确归一化为前提；浮点初态/reset 归一化准入误差为 \(10^{-12}\)，单步质量诊断阈值为 \(2\times10^{-12}\)，不能把它们称为精确舍入保证。

**中心域。** 写 \(a_i=(HL)_{i,\text{cell }i}\)。在整个概率单纯形上，中心属于
\([\beta_i+\min a_i,\beta_i+\max a_i]\)。代码预先要求整段落在 \([-c_{\max},c_{\max}]\)，其中 \(0<c_{\max}\le20\)，并逐次重新检查实际中心；不只检查初始试探点。

**全局收缩证书。** 对活跃节点 \(k\)，令 \(E_i\) 的第 \(k\) 列从该节点减去 1，并在其下行目的地加上 1；节点 1 的目的地是新事件队列槽。令

\[
Q_i=\Delta E_i\operatorname{diag}(p_i),\qquad
R_{ri}=\frac{v_{i,\max}-v_{i,\min}}{4h_i}
 \sum_k |(L_{:,\text{cell }i}Q_i)_{rk}|.
\]

因为 \(0\le\ell'\le1/4\)，任意驱动下都有 \(|\partial m_r/\partial d_i|\le R_{ri}\)。这是利用质量搬运目的地与来源读出之差的界；例如常数总质量读出的导数界恰为零。定义

\[
\Phi(d)=u+WB(\beta+HLT(d,w)x)+ZLT(d,w)x,
\quad \kappa=\|(|W||H|+|Z|)R\|_\infty.
\]

由逐分量绝对值界和 \(B'\le1\)，有 \(\|D\Phi(d)\|_\infty\le\kappa\) 对所有实驱动成立。若 \(\kappa<1\)，\(\Phi:\mathbb R^n\to\mathbb R^n\) 是完备空间上的全局压缩映射，存在唯一固定点；任意有限初猜的精确 Picard 迭代收敛，并有后验界

\[
\|d-d_*\|_\infty\le\|\Phi(d)-d\|_\infty/(1-\kappa).
\]

收缩界依赖本步旧活跃质量；下一步要重新计算。\(\kappa\ge1\) 只表示此充分条件无法准入，不是无根、多根或不稳定的证明。实现直接拒绝，不改换缺乏上述保证的求解方法。

## 4. 隐式 JVP 与 VJP

以下矩阵在接受的根处计算。令 \(D=\operatorname{diag}(B'(c))\)、\(G=\partial x^+/\partial d\)、\(V=\partial x^+/\partial w\)，并定义

\[
S=(WDH+Z)L,\qquad A=I-SG.
\]

\(G_i=Q_i\partial_{d_i}\alpha_i\)、\(V_i=Q_i\partial_{w_i}\alpha_i\)，由已有 rate 的解析导数组装；固定驱动下的初态导数正是 \(T\)。因为 \(\|SG\|_\infty\le\kappa<1\)，Neumann 级数证明 \(A\) 可逆且 \(\|A^{-1}\|_\infty\le(1-\kappa)^{-1}\)。在参数的严格准入邻域内，隐函数定理给出一阶导数。

给定方向，令 \(v=T\dot x+V\dot w\)、\(a=\dot\beta+\dot Hm\)。JVP 解

\[
A\dot d=\dot u+\dot Wb+\dot Zm+WDa+Sv,
\quad \dot x^+=v+G\dot d,
\quad \dot b=D(a+HL\dot x^+),\quad \dot e=J_e\dot x^+.
\]

\(J_e\) 选择各 cell 最后的队列槽。初态方向必须逐 cell 零和；在单纯形边界，公式是平滑环境延拓的导数，真正的概率扰动还须保持可行。双向差分测试只在内点做。非负通道权重边界同理；局部 mask 外的 \(\dot H,\dot Z\) 被拒绝。

对于输出余切 \((\bar x^+,\bar b,\bar e,\bar d)\)，令

\[
g=\bar x^++J_e^T\bar e+L^TH^TD\bar b,\qquad
A^Tz=\bar d+G^Tg,\qquad h=g+S^Tz,\qquad a_*=D(\bar b+W^Tz).
\]

则 VJP 为

\[
\bar u=z,\quad\bar x=T^Th,\quad\bar w=V^Th,
\quad\bar W=zb^T,\quad\bar Z=zm^T,\quad\bar H=a_*m^T,\quad\bar\beta=a_*.
\]

\(H,Z\) 梯度投回既定局部参数空间。\(\bar x\) 是环境空间代表；在单纯形切空间上，逐 cell 加常数不改变配对。JVP 和 VJP 分别解 \(A\) 与 \(A^T\)，不展开 Picard 历史，也不借 JVP 枚举坐标来制造 VJP。

## 5. 数值接受和拒绝

对每个标量根取诊断 \(\eta_{B,i}=\max(\text{scaled residual},\text{bracket width})/\lambda_i\)，标量残差与 bracket 必须通过原语自己的 tolerance。总诊断为

\[
\widehat E=\frac{\|\Phi_{\rm num}(d)-d\|_\infty+\||W|\eta_B\|_\infty}{1-\kappa}.
\]

默认要求 \(\widehat E\le10^{-12}\) 且 \(\max\eta_B\le10^{-12}\)。该 tolerance 约束驱动与标量根的诊断，并非所有输出的统一误差限：在精确运算下，驱动误差 \(E_d\) 导致 cell 状态的一范数误差至多 \(\Delta(v_{\max}-v_{\min})(\sum_kp_k)E_d/(2h)\)，边界误差逐分量至多 \(\eta_B+|H|R\mathbf1 E_d\)。缩放残差/区间宽度来自普通 binary64 计算；它们不是经过定向舍入的包围区间，\(\widehat E\) 不是包含全部舍入误差的严格数值证明。理论后验界对精确映射成立。

最多 200 次残差评估，超限抛出带残差诊断的异常，不返回可求导的部分 tape。最终还必须满足最小奇异值大于 `singular_floor=1e-10`，二范数条件数不超过 `condition_limit=1e10`。导数求解重新检查系统，并检查线性方程计算残差；没有伪逆回退。非有限量、CFL、locality、质量、物理参数一致性、全单纯形中心范围、收缩证书或 scalar root 检查失败均拒绝。奇异系统在精确收缩域中本已被排除，额外 SVD 门用于数值退化及损坏 tape 的防御。

导数针对理想有限方程，在数值接受点计算；不是浮点分支/停止规则的逐指令导数，也没有给出导数误差的全域上界。tape 应视为只读；修改配置后须重新 `solve`。

## 6. API、零反馈与验证

入口为 `solve(config, inputs, initial)`、`jvp(trace, directions)`、`vjp(trace, cotangents)`。输出余切和切向键为 `state/boundary/events/drive`；参数键为 `inputs/initial/W/Z/H/beta/channels`，后者每行依次是 Call、risk 权重。此版本是单步 API，可反复调用组合轨迹；没有轨迹优化器或学习收益声明。采用稠密矩阵与 SVD，适用于小规模验证，不宣称大网络效率。

当 \(W=Z=0\) 时，\(d=u\)、\(x^+=T(u,w)x\)、\(b=B(\beta+HLx^+)\)，无需隐式迭代，默认初猜一次评估即接受。进一步令 \(H=0\)，与 dynamic v1 的零反馈一步输出完全一致。

运行命令（仓库根目录，`-B` 避免在旧目录生成 bytecode）：

```bash
python3 -B -m unittest discover -s research/hcsn_boundary_only_20261219/qvi_implicit_coupling_v1 -p test_implicit_coupling.py -v
```

本地 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0；[原始测试输出](TEST_RESULTS.txt)记录 6 个测试方法全部通过。oracle 独立组装概率转移，用 Brent 标量根和 SciPy 多变量 root 求解，不调用本实现的 finite step、fixed-point 求解器或导数。两套合成内点覆盖正 gap 和混合分支；7 个参数组及联合方向、两种差分步长，共 32 次中心差分比较；随机种子固定为 684203。

| 实测诊断 | 最大绝对误差 |
| --- | ---: |
| 独立前向 oracle | 1.8696155734687636e-13 |
| JVP 与独立中心差分 | 3.463905692228236e-11 |
| VJP 方向配对与独立中心差分 | 1.5099649124366427e-11 |
| JVP/VJP 对偶配对 | 5.551115123125783e-17 |
| 80 步复合的单位质量偏差 | 5.551115123125783e-16 |

还检查非负状态、队列移位/事件槽、不同初猜、真实同一步输出与旧滞后映射的差异、零反馈显式极限，以及不收缩、未收敛、标量坏根、中心越界、非法局部连接、初态质量/负值、CFL、物理不一致、病态/奇异/非有限线性系统的拒绝。所有数据均是本目录合成单元 fixture；没有读取、调参或重跑旧 qualification 数据。

这些结果支持本有限映射的实现检查，不关闭原理论文档中的非平稳联合 QVI、移动边界/绝对 reset 一致性、连续极限误差、随机路径发放导数、全局控制最优性或真实任务训练优势问题。
