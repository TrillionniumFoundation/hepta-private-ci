# 分层 HCSN 的整网增量稳定性：条件、证明与实现边界

本文件审查同目录 model.py 的现有计算图，不修改模型、运行时、旧数学说明或 manifest。
所审查 model.py 的 SHA256 为
9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b。

**结论：有限层 renewal 核的理想实数映射，在一个模型相关的加权 max 范数下严格收缩。**
证明利用层间单向依赖，无需要求每条交叉连接在普通 max 范数下都很小。
Theta 可在外部时长有统一正下界时并入逐事件收缩；只要求累计物理时间发散时，则得到渐近遗忘。
这些结论不包含 exact receipt、元数据、环境反馈、任意无界自我编辑或实际 F64 的严格逐步收缩。

## 1. 证明对象与状态域

固定有限层数 $L$、宽度 $d\ge4$ 和有限个 theta 模式。
所有存储权重视为固定实数；本节至第 8 节先讨论源码方程的理想实数求值。
配置满足 $0<\tau_{\min}\le\tau_{\max}<\infty$、$\eta_{\rm rms}>0$。
源码的残差比例 $r={\rm effective\_residual\_scale}>0$ 且有限；所有差分界仍写成 $|r|$。
输入为同一个外部事件序列 $x_n\in[-1,1]^{32}$；两条轨迹也接收相同的外部时长 $\Delta t_n$。
比较的状态是

$$
Z=(Z_1,\ldots,Z_L),\qquad Z_i=(b_i,a_i)\in[0,1]^{2d},
\qquad Q\in[0,1]^{4m}.
$$

每个层块使用普通无穷范数；不把 b、a 两组坐标误说成各自独立的标量对角系统。
exact_receipt 取 False；或者只投影到不受该离散槽反馈的连续子系统。
cursor、physical_time、core_id、模型身份和 receipt 游标都不属于所证明收缩的向量。
若两条轨迹的初始计数或累计时间不同，这些元数据差异一般不会自动消失。
源码的有限游标上限、非有限值拒绝和 F64 容差另在第 9 节讨论。

## 2. 实际计算图为什么是层块下三角

令 $H_1=W_{\rm in}x+\beta_{\rm in}$ 为第一层的输入 hidden。
对第 $i$ 层，代码先计算

$$
U_i=R(H_i)=\frac{H_i}{\sqrt{\|H_i\|_2^2/d+\eta_{\rm rms}}},
\quad
D_i=W_i^dU_i+\beta_i^d,\quad
T_i^{\rm pre}=W_i^tU_i+\beta_i^t,\quad
G_i=W_i^gU_i+\beta_i^g.
$$

再由 $D_i,T_i^{\rm pre}$ 生成门值与内部时长，更新自己的旧状态 $Z_i$，
随后更新

$$
H_{i+1}=H_i+r\left[
 W_i^o\{6(b_i^+-3/8)\,\widetilde\sigma(G_i)\}+\beta_i^o
\right],
$$

其中 $\widetilde\sigma(v)=\sigma(\operatorname{clip}(v,-700,700))$。
乘法和激活按坐标执行；$W_i^o$ 可以是任意有限稠密矩阵。
H_i 只依赖 x 和旧层状态 $Z_1,\ldots,Z_{i-1}$，不依赖自己的旧 $Z_i$ 或更高层状态。
于是 $Z_i^+=F_i(x,Z_1,\ldots,Z_i)$；不存在从高层旧状态向低层更新的边。
Theta 在全部 renewal 层之后读取最后一层的四个新 b 通道，且不反馈给 hidden 或门值。
readout 也没有反馈边。

特别要区分：两条轨迹的低层状态不同时，它们的内部时长可能不同。
下文对自身块的对角界固定低层输入；对交叉项的界则同时计入门值和内部时长的变化。
因此整网证明不额外假设两条轨迹的全部内部时钟已经相同。

## 3. 门值的全局 Lipschitz 界与不变域

源码取 $y=\max(0,0.825-D)$、$z=e^{-y}$、$g=1-z$，并将 call 裁剪到 $[0,1]$。
写

$$
\alpha=\frac{469}{2474},\quad \beta=\frac{2944}{11133},
\quad \gamma=\frac{640}{3711},\quad
P(z)=\alpha(2+z)+\beta(3+2z+z^2),
$$

则裁剪前的 call 为 $C_0(y)=g^2P(z)+\gamma(ye^{-4y}-g)$。
对 $y\ge0$，

$$
C_0'(y)=2gzP(z)-g^2zP'(z)
       +\gamma\{(1-4y)e^{-4y}-z\}.
$$

用 $2gz\le1/2$、$g^2z\le4/27$、
$P(z)\le3\alpha+6\beta$、$P'(z)\le\alpha+4\beta$，
以及 $|(1-4y)e^{-4y}|\le1$，可得

$$
|C_0'|\le
\frac{3\alpha+6\beta}{2}+
\frac4{27}(\alpha+4\beta)+2\gamma<2.
$$

max 和区间 clip 都是 1-Lipschitz，因此实际 call 对 drive 的 Lipschitz 常数可取 2。
put 为 $(1+3y)e^{-3y}$，导数绝对值 $9ye^{-3y}\le3/e<2$，故常数也可取 2。
hit 在距离 $s\ge0$ 时为 $(5/8+s/2)e^{-2s}$，在 $s<0$ 时为 $1-(3/8)e^{2s}$。
两段在 0 处连续；导数绝对值都不超过 $3/4$，因此全局常数为 $3/4$。
这些结论使用 Lipschitz 性，不要求在 clip 接缝处存在经典导数。
三个门值均在 $[0,1]$。

冻结门值 $c,p,h$ 后，每个通道的原始方程为

$$
\dot a=\frac12-\left(\frac12+h\right)a,\qquad
\dot b=\frac34\left(\frac{3c+9p}{16}+\frac14ha-b\right).
$$

在 $a=0,1$ 处，向量场分别为 $1/2,-h$；
在 $b=0$ 处非负，在 $b=1$ 处不超过
$(3/4)(3/16+9/16+1/4-1)=0$。
故 $[0,1]^2$ 正不变；所有层和通道的直积也正不变。

## 4. 单层流的自身状态界、drive 界和时长界

对同一冻结门值，状态差分矩阵为

$$
J_h=
\begin{pmatrix}
-3/4&3h/16\\
0&-(1/2+h)
\end{pmatrix}.
$$

其无穷范数对数范数为

$$
\mu_\infty(J_h)=
\max(-3/4+3h/16,-1/2-h)\le-1/2.
$$

因此时间 $\tau$ 的流 $\Phi_{D,\tau}$ 满足

$$
\|\Phi_{D,\tau}(z)-\Phi_{D,\tau}(\bar z)\|_\infty
\le e^{-\tau/2}\|z-\bar z\|_\infty.
$$

每个通道的时长至少为 $\tau_{\min}$，所以整层自身状态的对角常数统一为
$\rho=e^{-\tau_{\min}/2}<1$。

对相同状态 $z\in[0,1]^2$ 和两个 drive，上一节的门值界给出

$$
\|f_D(z)-f_{\bar D}(z)\|_\infty
\le
\max\left\{\frac34\left(\frac{3\cdot2+9\cdot2}{16}
                         +\frac14\frac34\right),\frac34\right\}
|D-\bar D|
=\frac{81}{64}|D-\bar D|.
$$

对差分方程使用上述对数范数界和变常数估计，得到

$$
\|\Phi_{D,\tau}(z)-\Phi_{\bar D,\tau}(z)\|_\infty
\le\frac{81}{32}(1-e^{-\tau/2})|D-\bar D|
\le\frac{81}{32}|D-\bar D|.
$$

这里可以直接用差分不等式
$D^+\|\delta z\|_\infty\le-\|\delta z\|_\infty/2+(81/64)|D-\bar D|$
积分；不依赖门值在接缝处可微。
另外，不变域内 $|\dot b|\le3/4$、$|\dot a|\le1$，
故同一 drive 的两个时长满足
$\|\Phi_{D,\tau}(z)-\Phi_{D,\bar\tau}(z)\|_\infty\le|\tau-\bar\tau|$。
这也证明近重根处的流依赖连续；不存在由解析式分母引起的真实奇点。

## 5. 可由现有权重计算的交叉层上界

RMS 映射的欧氏 Jacobian 特征值绝对值不超过 $1/\sqrt{\eta_{\rm rms}}$，
从 $\|v\|_2\le\sqrt d\|v\|_\infty$ 得到

$$
\|R(H)-R(\bar H)\|_\infty\le
R_*\|H-\bar H\|_\infty,\qquad
R_*=\frac{\sqrt d}{\sqrt{\eta_{\rm rms}}}.
$$

记 $\|W\|_\infty=\max_j\sum_k|W_{jk}|$。
裁剪 sigmoid 的 Lipschitz 常数不超过 $1/4$，所以第 i 层可取

$$
A_i=R_*\left[
\frac{81}{32}\|W_i^d\|_\infty+
\frac{\tau_{\max}-\tau_{\min}}4\|W_i^t\|_\infty
\right],\qquad
B_i=\frac{15}{16}R_*\|W_i^g\|_\infty.
$$

令 $\delta_i=\|Z_i-\bar Z_i\|_\infty$、
$e_i=\|Z_i^+-\bar Z_i^+\|_\infty$、
$h_i=\|H_i-\bar H_i\|_\infty$。拆成“同 hidden 改旧状态”和“同旧状态改 hidden”两项，

$$
e_i\le\rho\delta_i+A_i h_i.
$$

对 mix，$|b-3/8|\le5/8$、$|\widetilde\sigma|\le1$，所以

$$
\|\delta{\rm mix}_i\|_\infty\le6e_i+B_i h_i.
$$

相同外部输入使 $h_1=0$，并且

$$
h_{i+1}\le T_i h_i+V_i\delta_i,\quad
T_i=1+|r|\|W_i^o\|_\infty(B_i+6A_i),\quad
V_i=6|r|\|W_i^o\|_\infty\rho.
$$

逐层展开，得到对所有合法输入和状态都成立的界

$$
e_i\le\rho\delta_i+\sum_{j<i}L_{ij}\delta_j,\qquad
L_{ij}=A_iV_j\prod_{j<k<i}T_k.
$$

空乘积取 1。所有常数都是有限值，且不依赖某条测试轨迹。
偏置虽影响实际轨迹，但在上述差分界中消去；RMS 和门值的全局界避免了对偏置位置的依赖。
简单的存在性证明也可使用紧域上的分段光滑/Lipschitz 复合，但这里已经给出可计算的保守上界。

## 6. 整个 renewal 核的加权收缩定理

取 $K=\max_i\sum_{j<i}L_{ij}$。
若 $K=0$，取 $\epsilon=1$；若 $K>0$，任取

$$
0<\epsilon\le\min\left(1,\frac{1-\rho}{2K}\right).
$$

定义

$$
w_i=\epsilon^{i-1},\qquad
\|Z\|_w=\max_{1\le i\le L}w_i\|Z_i\|_\infty.
$$

**这里是乘权重。** 若采用 $\max_i\|Z_i\|_\infty/w_i$ 的约定，权重必须改成倒数；
用同一递减序列去除会放大交叉项，不能得到下述结论。
由 $w_i/w_j=\epsilon^{i-j}\le\epsilon$（$j<i$），

$$
w_i e_i\le
\left(\rho+\sum_{j<i}\epsilon^{i-j}L_{ij}\right)
\|Z-\bar Z\|_w
\le(\rho+\epsilon K)\|Z-\bar Z\|_w.
$$

于是统一单步常数可以取

$$
q=\rho+\epsilon K\le(1+\rho)/2<1
$$

（$K=0$ 时取 $q=\rho$）。
对任意相同的外部输入序列，逐步复合得到

$$
\|Z_n-\bar Z_n\|_w\le q^n\|Z_0-\bar Z_0\|_w.
$$

这是对初始状态的增量稳定和遗忘，不是“任意变化输入下都收敛到一个常数状态”。
输入持续变化时，两条轨迹彼此接近，但共同响应仍可以持续变化。

## 7. Theta：统一正时长与累计时间发散是两个不同结论

令模式速率为 $\nu_j>0$，$\nu_{\min}=\min_j\nu_j>0$，新驱动
$u_n$ 为最后一层新 b 的四个选定通道。
实际低通方程是

$$
Q_{j,n}=e^{-\nu_j\Delta t_n}Q_{j,n-1}
       +(1-e^{-\nu_j\Delta t_n})u_n.
$$

### 7.1 外部时长有统一正下界

若每步 $\Delta t_n\ge\delta>0$，Theta 对自身旧状态的常数不超过
$\rho_\theta=e^{-\nu_{\min}\delta}<1$。
把所有 theta 模式作为第 $L+1$ 个下游块即可：
对 renewal 旧层 j 的交叉界可取 $L_{Lj}$（$j<L$）及 $\rho$（$j=L$），
因为投影与 $(1-e^{-\nu_j\Delta t_n})$ 的范数都不超过 1。
因此可以用

$$
\bar\rho=\max(\rho,\rho_\theta)<1,\qquad
\bar K=\max\left(K,\rho+\sum_{j<L}L_{Lj}\right)
$$

重新选择 $\epsilon$，对 $L+1$ 个块使用第 6 节同一证明。
这里要求有限模式数、同一记忆谱、相同外部时长。
记忆混合权重不参与 Q 的递推；源码要求它们为正且和与 1 相差不超过 $10^{-12}$，从而另保证有限读出增益。

### 7.2 允许零时长时的否证与渐近结论

现有接口允许 $\Delta t_n=0$。
若只改变旧 theta 状态而保持全部 renewal 状态相同，则零时长的一步完整保留该差异。
这否证了完整连续状态在任何范数下、对全部允许事件的统一严格逐步收缩。
即使每一步都正但可任意接近 0，也不能从速率公式获得统一 $q<1$。

不过，令 $\mathcal T_n=\sum_{k=1}^n\Delta t_k$。
若 $\mathcal T_n\to\infty$，renewal 的第 6 节结论又保证
$\|u_n-\bar u_n\|_\infty\to0$，则每个 theta 模式也渐近遗忘初值。
证明来自精确差分公式：

$$
\delta Q_{j,n}=e^{-\nu_j\mathcal T_n}\delta Q_{j,0}
+\sum_{k=1}^n e^{-\nu_j(\mathcal T_n-\mathcal T_k)}
 (1-e^{-\nu_j\Delta t_k})\delta u_k.
$$

求和中的非负权重总和为 $1-e^{-\nu_j\mathcal T_n}\le1$。
给定任意 $\varepsilon_0>0$，选 N 使 k>N 时 $\|\delta u_k\|_\infty\le\varepsilon_0$。
有限个早期项及初始项因 $\mathcal T_n\to\infty$ 全部趋零；晚期项之和不超过 $\varepsilon_0$。
再令 $\varepsilon_0\downarrow0$，即得 $\delta Q_{j,n}\to0$。
模式数有限，所以整个 Q 的无穷范数也趋零。
若累计时间有限，则一般不能遗忘：取相同 renewal 初态与不同 Q 初态，
可得 $\delta Q_{j,n}=e^{-\nu_j\mathcal T_n}\delta Q_{j,0}$，极限仍可能非零。
固定相同 readout 时，最后 hidden 的有限 Lipschitz 界与固定有限的记忆混合，
还使对应连续输出分数渐近接近；这仅是同输入下分数对初态的遗忘，不是任务正确性结论。
若要把结论用于包含离散槽的完整 readout，还必须有 exact_receipt=False，
或两条轨迹的 receipt 等离散特征相同；只投影连续子系统不足以保证完整输出接近。

## 8. 参数编辑族的统一性与条件性状态漂移预算

每个固定模型都存在某个权重范数，并不表示无限编辑共用同一个范数或收缩率。
一组简单充分的统一条件是：层数/宽度/模式维数固定，状态域相同，
$\tau_{\min}\ge\tau_*>0$、$\eta_{\rm rms}\ge\eta_*>0$，
$\tau_{\max}-\tau_{\min}$、$|r|$ 和各 drive/time/gate/out 矩阵行和范数有统一上界。
这些条件给出统一 $\rho_*<1$ 与有限交叉上界 $L^*_{ij}$，从而可共用同一个 $\epsilon,w,q<1$。
若加入 theta 的逐事件结论，还需统一 $\nu_{\min}\ge\nu_*>0$ 与 $\Delta t_n\ge\delta_*>0$。
对固定输入盒的统一浮点/输出预算，还需控制输入适配器、偏置和读出幅度等额外量。
上述是方便核验的充分条件，并非每项都是纯状态收缩的必要条件。

若两条轨迹每步使用相同的、满足这些条件的核心版本，则相同加权收缩率可逐步复合。
若它们各自根据状态选择不同的新权重，单模型收缩本身不够；必须另控制编辑策略和模型差异。
head-only 编辑不改变连续转移；core 编辑在当前 Owner 中仍需有效重放或另行证明的迁移。
此数学结论不允许跳过 core_id 的一致性检查，也不证明旧状态可直接重新贴上新标签。

更具体地，记共同外部事件 $\xi=(x,\Delta t)$。
状态 $S$ 可以取 renewal 状态 Z，或在第 7.1 节条件下取联合状态 $(Z,Q)$；
使用联合状态时，事件域也必须包含对应的统一正时长限制。
设同维同域的两个核心 F、G 共用加权范数与收缩常数 $q<1$，
并且同一事件下有经过证明的统一单步模型差异

$$
\sup_{\xi,S}\|F_\xi(S)-G_\xi(S)\|_w\le D.
$$

则其轨迹差 $d_n=\|S_n-\bar S_n\|_w$ 满足

$$
d_{n+1}\le qd_n+D,\qquad
d_n\le q^n d_0+\frac{1-q^n}{1-q}D.
$$

证明只需加入并减去 $F_{\xi_n}(\bar S_n)$ 后用三角不等式，再展开递推。
若模型差异预算随时间变化，则将第二项替换为
$\sum_{k=1}^nq^{n-k}D_k$。
因此可把 D 作为 Parameter Field 核心编辑的条件性状态漂移预算。
有限参数改动、有限保护样本或更新范数小，本身都不等于已经证明全域 D 小。
这个预算也不推出语义收益、动作正确、分布外泛化或所有旧任务保持。
无限无界编辑、趋零的内部时长下界或失控的交叉范数不满足统一结论的条件。
这里“无界族”是放宽统一尺度、配置或维度条件的数学族，
不是声称当前固定 F32 参数槽可以取无限大的值。
固定 schema、配置及有限数据类型的允许集合可以形式上具有统一有限界，
但由极端数值范围推出的范数可能完全不适合实际预算，也不能消除浮点舍入反例。

## 9. 数值容差、浮点执行与结论不能扩大的范围

源码验证器允许 $[-10^{-12},1+10^{-12}]$ 的小容差。
对 $\zeta\ge0$，若把实数定理扩展到 $[-\zeta,1+\zeta]$，该域也正不变；
在 a 的两个边界，导数分别为 $1/2+(1/2+h)\zeta$ 和 $-h-(1/2+h)\zeta$。
在 b 的下、上边界，导数分别不小于 $(3/4)\zeta(1-h/4)$、
不大于 $-(3/4)\zeta(1-h/4)$，所以仍指向域内。
单层自身差分矩阵不变，但涉及状态幅度的交叉常数必须相应放大。
例如向量场对 drive 可取
$C_\zeta=\max(81/64+9\zeta/64,3(1+\zeta)/4)$，
对时长可取 $1+3\zeta/2$，直接 gate 项把 $15/16$ 改为 $15/16+3\zeta/2$。
令 $A_i=R_*[2C_\zeta\|W_i^d\|_\infty
+(1+3\zeta/2)(\tau_{\max}-\tau_{\min})\|W_i^t\|_\infty/4]$，
再重复第 5–6 节即可。容差域定理仍然是实数定理。

实际 F64 包含舍入、指数库误差、存储转换、下溢和可能的拒绝执行。
精确实数流的严格收缩不能自动传递给舍入后的离散映射；
相邻可表示数可能成为两个不同的舍入固定点。
本轮独立审阅已经找到这种首层相邻 F64 固定点反例，因此不能声称真实 F64 的无限步严格遗忘。
具体地，固定零输入下的同一 a 值 $0.7112441666525984$，
可与相邻 b 值 $0.27755944233037777$、$0.2775594423303778$ 分别构成舍入固定点；
二者差为 $2^{-54}$，真实 NumPy 与已编译 HIA 仿射核都保留该差。
逐位数据、输入、模型/原生源码指纹及独立执行归属见
[NETWORK_STABILITY_CHECK.json](NETWORK_STABILITY_CHECK.json) 的浮点反例与原生证据字段。
另有可独立重跑的 [native_f64_witness.py](native_f64_witness.py) 和
[NATIVE_F64_WITNESS.json](NATIVE_F64_WITNESS.json)：两轨迹各 100 步、共 400 次原生导出调用。
该原生证据执行首层一个通道的仿射算术；整模型的其余 NumPy 部分不因此成为全原生实现。

可成立的替代命题是条件性的：
假设相关求值都被接受，轨迹留在已验证的共同域，理想映射在该域以 q 收缩，
且单步实现误差有统一上界
$\|\widehat F_\xi(S)-F_\xi(S)\|_w\le\eta$，其中 S 与事件域采用第 8 节的相同约定。
则浮点轨迹与理想轨迹的差满足

$$
d_n\le q^n d_0+\frac{1-q^n}{1-q}\eta.
$$

比较两条均有此误差预算的浮点轨迹时，右端误差项可取 $2\eta$。
这是一条带外部误差的增量稳定性界，不是已完成的 IEEE 全域证明；
本文件没有给出经过认证的 $\eta$。
有限差分、随机轨迹和 HIA/NumPy 逐位一致检查，都不能单独给出全域 $\eta$ 或最坏交叉常数。
若中间量溢出并被拒绝，则该次求值不是定理中的已定义状态转移，不能把拒绝当作收缩。
同样，$n\to\infty$ 是这些方程的数学延拓；
实际接口的有限游标、累计时间表示范围和资源预算不因此变成无限可执行协议。

此外，exact receipt 遇到零回执时保留旧离散值；不同旧值可永久不同，不能纳入严格收缩。
若环境反馈使两条轨迹获得不同观测，则本定理的“相同外部输入”前提失效，
必须额外分析控制器、环境和感知反馈，或给出输入扰动项与相应的小增益条件。

## 10. 范数病态性与证据分级

有限维范数等价给出

$$
\epsilon^{L-1}\|Z\|_\infty\le\|Z\|_w\le\|Z\|_\infty,
\qquad
\|Z_n-\bar Z_n\|_\infty
\le\epsilon^{-(L-1)}q^n\|Z_0-\bar Z_0\|_\infty.
$$

追加 theta 块时指数变成 L。
交叉界中的乘积、很小的 RMS 下界和较大权重都可能使 K 巨大、$\epsilon$ 极小；
即使 q 尚可，普通范数的前置常数也可能极差。
因此这个定理允许普通 max 范数的瞬时放大，并不宣称可用的实际误差预算、抗噪能力或长层数性能。
概念性权重甚至可能在 F64 表示中下溢；本证明不要求在运行时按这些权重执行计算。

把上述公式代入两种实际的两层、64 通道模型，得到以下普通 F64 评估值：

| 配置 | K | epsilon | q | 普通范数前置因子 |
| --- | ---: | ---: | ---: | ---: |
| default smoke | 1270.01888984 | 9.72036250e-6 | 0.9876549560 | 102876.82 |
| authored seed | 1397.58749048 | 8.83310996e-6 | 0.9876549560 | 113210.41 |

即使只有两层，这组可计算上界也已经很保守。
数值、权重范数、每层 A/B/T/V 及模型指纹保存在
[NETWORK_STABILITY_BOUNDS.json](NETWORK_STABILITY_BOUNDS.json)，由
[network_stability_bounds.py](network_stability_bounds.py) 生成。
它们是符号公式的普通 F64 评估，不是向外舍入的区间认证，更不是实测恢复时间。

独立的有限 CPU 诊断见 [NETWORK_STABILITY_CHECK.json](NETWORK_STABILITY_CHECK.json)。
其中人工放大下层 out 权重并补偿基准偏置的 stress 配置，实际首步普通 max 差放大约 2.5954 倍，
轨迹峰值约为初差的 2.9530 倍；该配置与默认权重分别记录。
零 elapsed 的 theta 初差保持不变，正但可求和的时长也保留非零差异；
这些是时钟限制和范数限制的具体对照，有限结果不替代本文件的全域实数推导。

本文件给出的是实际单向计算图的实数定理及条件性编辑/舍入推论。
独立数值诊断应分别记录模型版本、默认与人工 stress 配置、输入和有限轨迹结果，
既不能用一个局部 Jacobian 代替全域证明，也不能把真实瞬时放大误报为推翻本加权定理。
这项闭合建立了“有限层、固定或统一受限版本、共同驱动”的连续核稳定性；
它没有闭合全模态语义能力、设备任务成功、任意环境闭环或无限自我编辑的 RSI 目标。
