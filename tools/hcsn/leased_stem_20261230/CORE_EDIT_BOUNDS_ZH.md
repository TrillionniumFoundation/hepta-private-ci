# 固定结构 HCSN 核心编辑的显式单步状态差异界

本文件将 [NETWORK_STABILITY_ZH.md](NETWORK_STABILITY_ZH.md) 中抽象的单步模型差异 D，
展开为实际 core 矩阵和偏置差的显式上界，不修改模型或已发布证明。
对应 model.py SHA256：
9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b。
首先讨论理想实数算术；普通 F64 评估和实际前向必须另行验证。

## 1. 两版模型与共同旧状态

用上标 0、1 表示基准和候选，定义 $\Delta W=W^1-W^0$、$\Delta\beta=\beta^1-\beta^0$。
只改变 input_projection 及各层 drive/time/gate/out 的矩阵和偏置。
两版的 schema、有限层数 L、宽度 $d\ge4$、编码器、核心公式、r、rms_eps、dt 区间、
theta rates/混合权重、exact-receipt 规则及读出相同。
所有 core 参数与残差比例 r 有限，$r>0$、$\eta={\rm rms\_eps}>0$，
$0<\tau_{\min}\le\tau_{\max}<\infty$；theta 模式数有限且每个速率有限、严格为正。
参数差必须使用实际存储的两版数值，不能用量化前拟议增量代替。

共同外部事件记作 $\xi=(x,\Delta t)$，其中
$x\in[-1,1]^{32}$、$0\le\Delta t\le E_{\max}$；当前接口 $E_{\max}=10^6$。
启用 exact receipt 时还遵守 $x_0\in\{-1,0,+1\}$。
主定理使用共同旧连续状态

$$
Z_i=(b_i,a_i)\in[0,1]^{2d},\qquad Q\in[0,1]^{4m}.
$$

比较的是两版从同一个旧坐标状态出发的一步更新，不是假定它们的运行轨迹已经相同。
身份字段不属于这个向量范数，不同版本的实际 core_id 仍然不同。
给定同一组正权重 $w_i$，renewal 单步预算定义为

$$
D_Z(w)=\sup_{\xi,Z}\max_i
w_i\|F_i^1(\xi,Z)-F_i^0(\xi,Z)\|_\infty.
$$

不能使用两个模型各自不同的权重范数计算共同预算。
Theta、离散槽和续接协议将在后文分别处理。

## 2. 基本界与输入投影

向量用无穷范数，矩阵用最大绝对行和范数。
记 $R_*=\sqrt d/\sqrt\eta$、$s=\tau_{\max}-\tau_{\min}\ge0$。
已有实数证明给出

$$
\|R(H)\|_\infty\le\sqrt d,\qquad
\|R(H)-R(H')\|_\infty\le R_*\|H-H'\|_\infty.
$$

单元流对 drive 的 Lipschitz 常数可取 $81/32$，对内部时长可取 1；
裁剪 sigmoid 的常数不超过 $1/4$，值域位于 $[0,1]$。
这些界不要求 clip/max 接缝处存在经典导数。

输入投影为 $H_1^v=W_{\rm in}^vx+\beta_{\rm in}^v$，因此

$$
h_1=\|\Delta W_{\rm in}\|_\infty+\|\Delta\beta_{\rm in}\|_\infty
$$

满足 $\|H_1^1-H_1^0\|_\infty\le h_1$。
以下递推量只依赖两版参数和公共配置，不依赖某个具体测试输入或状态。

## 3. 每层的显式截断递推

若 $\|H_i^1-H_i^0\|_\infty\le h_i$，取

$$
u_i=\min(R_*h_i,2\sqrt d).
$$

对站点 $a\in\{d,t,g\}$（drive/time/gate），定义

$$
n_i^a=\min(\|W_i^{a,0}\|_\infty,\|W_i^{a,1}\|_\infty),
$$

$$
\Gamma_i^a=\sqrt d\,\|\Delta W_i^a\|_\infty+
\|\Delta\beta_i^a\|_\infty,\qquad
p_i^a=n_i^a u_i+\Gamma_i^a.
$$

这个 $p_i^a$ 是两版 preactivation 差的统一上界。
可使用两个原矩阵范数的较小者，是因为两种分解都成立：

$$
W^1U^1-W^0U^0
=W^1(U^1-U^0)+\Delta W\,U^0
=W^0(U^1-U^0)+\Delta W\,U^1.
$$

两种分解的参数差项都由 $\sqrt d\|\Delta W\|_\infty$ 控制；
因此每个站点独立选择较小范数有效，不要求所有站点选择同一个版本。

内部时长差、gate 值差与新状态差分别可取

$$
t_i=s\min(1,p_i^t/4),\qquad
g_i=\min(1,p_i^g/4),\qquad
e_i=\min\left(1,\frac{81}{32}p_i^d+t_i\right).
$$

于是 $\|Z_i^{1,+}-Z_i^{0,+}\|_\infty\le e_i$。
因为本层旧 $Z_i$ 相同，没有再加自身旧状态差项；
低层变化已经通过 $h_i$ 进入 drive/time。
min(1,·) 来自两个新状态均在单位盒内，不是修改运行时或把误差人为清零。

实际 mix 为 $6(b_i^+-3/8)\widetilde\sigma(G_i)$，坐标范围为 $[-9/4,15/4]$。
两版 mix 的差可取

$$
m_i=\min\left(6,6e_i+\frac{15}{4}g_i\right).
$$

最后令 $n_i^o=\min(\|W_i^{o,0}\|_\infty,\|W_i^{o,1}\|_\infty)$，递推

$$
h_{i+1}=h_i+|r|\left[
n_i^o m_i+\frac{15}{4}\|\Delta W_i^o\|_\infty+
\|\Delta\beta_i^o\|_\infty\right].
$$

证明同样利用两种 out 差分分解。
必须保留残差恒等支路 $h_i$、out 矩阵差作用于旧/新 mix 的项，以及 out bias 差。

## 4. 显式单步 D 定理

按第 2–3 节从 $h_1$ 递推全部 $e_i$，则

$$
D_Z(w)\le\overline D_Z=\max_iw_i e_i.
$$

证明按层归纳：输入投影给出 $h_1$；RMS 和投影给出 preactivation/时钟界；
相同旧单元状态的流差给出 $e_i$；mix 和残差差分再给出 $h_{i+1}$。
每一步常数都对允许输入和旧状态统一有效，因此可在最后取全域 supremum。

不使用所有值域 min 的版本也给出合法但通常更松的上界；两者应分别报告。
若 $w_1=1$、$0<w_i\le1$，状态盒本身已给出 $D_Z\le1$；
当 $\overline D_Z$ 饱和为 1 时，这个预算可能只剩盒直径信息。
不能把一个有效但无信息的界称为精确编辑控制。
所有参数相同时，递推严格给出 $h_i=p_i=e_i=m_i=0$，故 $\overline D_Z=0$。

## 5. 两版共用的 rho、K、w 与 q

第 3 节较小矩阵范数服务于参数差传播；公共收缩范数要另外覆盖两个模型，
不能把较小范数误用为公共动力学上界。
令 $\rho=e^{-\tau_{\min}/2}<1$。
对版本 $v\in\{0,1\}$，记 $N_i^{a,v}=\|W_i^{a,v}\|_\infty$，按已有整网证明计算

$$
A_i^v=R_*\left[\frac{81}{32}N_i^{d,v}+\frac{s}{4}N_i^{t,v}\right],
\qquad B_i^v=\frac{15}{16}R_*N_i^{g,v},
$$

$$
T_i^v=1+|r|N_i^{o,v}(B_i^v+6A_i^v),\qquad
V_i^v=6|r|N_i^{o,v}\rho,
$$

$$
L_{ij}^v=A_i^vV_j^v\prod_{j<k<i}T_k^v\quad(j<i).
$$

取逐项公共界 $L^*_{ij}=\max(L^0_{ij},L^1_{ij})$，以及
$K^*=\max_i\sum_{j<i}L^*_{ij}$。
若 $K^*=0$，取 $\epsilon=1,q=\rho$；否则取

$$
0<\epsilon\le\min\left(1,\frac{1-\rho}{2K^*}\right),
\quad w_i=\epsilon^{i-1},
\quad q=\rho+\epsilon K^*\le\frac{1+\rho}{2}<1.
$$

两个模型都在同一个乘权范数 $\max_iw_i\|Z_i\|_\infty$ 下以 q 收缩。
将这一组 w 代入第 4 节，才得到可用于多步比较的 $\overline D_Z$。
也可先把各站点矩阵范数取两版最大值再构造公共 L，得到通常更松但有效的界。

## 6. 同谱 theta 的单步差与时钟条件

两版使用相同的速率 $\nu_j>0$、相同旧 Q 和相同 $\Delta t$。
每个模式的旧状态项完全抵消，所以

$$
\Delta Q_j^+=(1-e^{-\nu_j\Delta t})\,\Delta u,
$$

其中 u 是末层新 b 的四个选定通道，故 $\|\Delta u\|_\infty\le e_L$。于是

$$
e_\theta(\Delta t)\le\gamma(\Delta t)e_L,\qquad
\gamma(\Delta t)=\max_j(1-e^{-\nu_j\Delta t})\le1.
$$

当前允许时长区间上的显式统一增益为
$\overline\gamma=1-e^{-\nu_{\max}E_{\max}}\le1$。
给 theta 块权重 $w_\theta$ 后，完整连续状态的一步差满足

$$
\overline D_S=
\max(\overline D_Z,w_\theta\overline\gamma e_L).
$$

若本次共同权重满足 $w_\theta\le w_L$，则 $\overline D_S\le\overline D_Z$，
因为 $\overline D_Z$ 已包含 $w_Le_L$。
几何递减权重附加 theta 块时满足此条件。

单步 D 有界不需要外部时长有正下界。
但要把完整连续状态用于统一逐事件几何收缩，还必须限制 $\Delta t\ge\delta>0$。
此时 $\rho_\theta=e^{-\nu_{\min}\delta}<1$；
给公共下三角界追加一行：旧 renewal 层 $j<L$ 的界取 $L^*_{Lj}$，末层取 $\rho$，
再以 $\max(\rho,\rho_\theta)$ 和扩展矩阵的最大行和重新选择共同 $\epsilon,w,q$。
必须在这一组新的共同权重下重算 D，不能沿用别的范数中的数值预算。

若仍允许 $\Delta t=0$，theta 的旧状态方向是恒等映射，不能声称完整连续状态具有统一 $q<1$。
此时可保留 renewal 的几何界，并分别使用 theta 的精确卷积/累计物理时间结论。

**本定理不覆盖主重放示例中 rates×1.3 的修改。**
该示例改变 theta 谱，不满足这里的同谱前提，旧 Q 的衰减项不再抵消。
不能把本 D 当作那个 rates 编辑案例的理论依据；
它需要另行控制衰减系数变化并独立验证。

## 7. Exact receipt、元数据与当前迁移协议

若 exact-receipt 规则不变、旧离散状态及计数元数据相同、外部事件相同，
两版 receipt 和 receipt_cursor 的新值完全相同。
共同旧 cursor 是必要条件，因为非零回执会把旧 cursor 写入 receipt_cursor。
这些槽对同旧状态的参数编辑单步差贡献为零。

这不意味着离散槽对任意不同旧状态严格收缩：持续零回执会保留原有符号差异。
联合多步结论要么不包含这些槽，要么明确两条轨迹始终处于相同离散特征分支。

相同旧计数/累计时间与相同事件也不会因 core 矩阵编辑而产生新的元数据差，
但 core_id 等版本标签不同。
数学比较使用共同坐标空间，不授权给旧 State 更换身份。
当前 Owner 对核心变更仍要求完整 replay 或另行证明的迁移；
这个 D 界不替代身份、历史完整性、事务或独立验收。

## 8. 多步核心编辑预算与 PFT 条件判据

设两个固定核心从同域中的状态出发，之后接收相同外部事件序列，
并使用第 5 节（或满足正时长条件的第 6 节）的同一范数和 q。
将第 4/6 节的显式 $\overline D$ 代入三角不等式，得到

$$
d_{n+1}\le qd_n+\overline D,\qquad
d_n\le q^nd_0+\frac{1-q^n}{1-q}\overline D.
$$

共同初态相同时 $d_0=0$；给定加权状态预算 B，一个充分条件是
$\overline D\le(1-q)B$。
若目标是原始 max 范数预算 $B_\infty$，则一个更保守的充分条件是
$\overline D\le(1-q)w_{\min}B_\infty$，其中 $w_{\min}$ 是本次共同范数的最小权重。
极小 $w_{\min}$ 会使判据非常苛刻，不能隐去它后宣传实际编辑容限。

多个版本或在线编辑只有在整个相关版本族预先共用同一组 w、q 时，
才可写 $\sum_kq^{n-k}\overline D_k$。
逐轮重新计算 $\epsilon_k$ 后，各 $\overline D_k$ 已处于不同范数，
不能直接代入同一个几何卷积。
若必须换范数，还需显式处理

$$
\|z\|_{w_{\rm new}}\le
\max_i\left(\frac{w_{{\rm new},i}}{w_{{\rm old},i}}\right)
\|z\|_{w_{\rm old}}
$$

的转换因子。

这个判据仅是连续状态漂移的充分条件，不推出编辑的语义收益、设备动作正确、
开放任务泛化或所有旧任务保持；有限样本保护仍需自己的验收证据。

一个直接的结构例子说明区别：
只改最后一层 out 矩阵、out bias 或 gate，前面各层状态不变，
最后层 drive/time 也不变，因此所有 $e_i=0$、连续状态 $\overline D=0$，theta 也不变。
但最后 hidden 可以变化，固定 readout 的输出也可能变化。
这是状态与输出范围不同的结果，不是 D 推导漏项；
最终 hidden 不反馈下一事件的 renewal 状态。
当前 core_id 仍会变化，现有 Owner 协议仍适用。

## 9. 实现容差域的推广

min(1,e) 只对应理想单位盒；源码允许约 $10^{-12}$ 的状态容差，不能悄悄将两域等同。
对 $\zeta\ge0$ 的共同域 $[-\zeta,1+\zeta]$，已有证明给出正不变性以及

$$
C_\zeta=\max\left(\frac{81}{64}+\frac{9\zeta}{64},
                  \frac{3(1+\zeta)}4\right),
\qquad L_{{\rm time},\zeta}=1+\frac{3\zeta}{2}.
$$

将第 3 节改为

$$
e_i=\min(1+2\zeta,\,2C_\zeta p_i^d+L_{{\rm time},\zeta}t_i),
\qquad M_\zeta=\frac{15}{4}+6\zeta,
$$

$$
m_i=\min(6+12\zeta,\,6e_i+M_\zeta g_i),
$$

$$
h_{i+1}=h_i+|r|\left[
n_i^o m_i+M_\zeta\|\Delta W_i^o\|_\infty+
\|\Delta\beta_i^o\|_\infty\right].
$$

RMS 和各 preactivation 界不变。
公共收缩常数也要在同一扩展域计算：

$$
A_i^v=R_*\left[2C_\zeta N_i^{d,v}
+\frac{L_{{\rm time},\zeta}s}{4}N_i^{t,v}\right],
\qquad B_i^v=\frac{M_\zeta}{4}R_*N_i^{g,v}.
$$

T、V、公共 L 与权重按原形式构造；自身旧状态对角常数 $\rho$ 不变。
Theta 同旧状态差仍由 $\gamma e_L$ 控制。

## 10. 数值与证据边界

上述是理想实数公式。
存储权重对应的精确矩阵范数、平方根和指数界若仅用普通 F64 求值，
结果不自动构成向外舍入的全域数值界。
必须分别标明符号证明、近似公式评估和有限实际前向验证；
有限采样没有证明全域 D，松界也不能被写成实践收敛速度。

若另有两版实现的统一单步误差界 $\eta_0,\eta_1$，
且相关数值轨迹留在已验证共同域，则实现间单步差可界为
$\overline D+\eta_0+\eta_1$，多步相应使用这个合计误差预算。
没有给定并认证 $\eta$ 时只能保留条件式，
不能从 HIA/NumPy 逐位一致或少量测试推出 IEEE 全域保证。
发生非有限值拒绝时，该调用不是已定义的一步状态转移。

**本轮新增数值状态：已执行有限面板，未建立向外舍入的全域数值界。**
实际代码见 [core_edit_bounds.py](core_edit_bounds.py)，原始结果见
[CORE_EDIT_BOUNDS.json](CORE_EDIT_BOUNDS.json)。在 desktop 的隔离 r1 目录中，
CPU job `1a2c9d0f3d5-13a23-2c4` 返回 succeeded、exit 0；
Python 3.12.3、NumPy 1.26.4、SciPy 1.17.0，50 次真实 forward 构成 25 对比较，
记录耗时 0.10912686999654397 秒。未使用 GPU 或优化训练。
四组 profile 各覆盖六个共同旧状态/输入/elapsed，末层输出负对照覆盖一对；
elapsed 包括 0、0.001、0.25、1、1000。
五项汇总检查均通过，有限样本比较的容差为 $10^{-11}$。

下面每一行的 D 和样本最大差都采用该参数对的同一公共 renewal 加权范数；
不同行可能使用不同权重，不能直接据其大小推断编辑方法的相对质量。

| 核心编辑 profile | 带域上限的 D 公式值 | 样本最大加权 renewal 差 |
| --- | ---: | ---: |
| 不改变核心 | 0 | 0 |
| `micro_1e_minus_8` | 0.0009556163591550818 | 5.987189649614422e-8 |
| `micro_1e_minus_6` | 0.07669371347940591 | 5.9869047511762474e-6 |
| `authored_seed_core_only` | 1 | 0.30501454405165784 |
| 仅改变末层 out.bias | 0 | 0 |

两个微小编辑的第二层 $e_i$ 都达到域上限 1；
未取域上限的值分别为 1.283309995091303 和 103.01886850164415。
其普通 max 范数长期表达式分别约为 7963.58 和 639123.66，远大于单位盒直径。
authored 核心的 D 达到 1，未取域上限的两层值分别约为 58.7858 和 76597.3874。
这些结果应读成保守性诊断；它们没有给出实用的小漂移预算或恢复时长。

末层 out.bias 负对照的连续状态差为 0，最终 hidden 差为
0.08838834764831845，readout 差为 0.014513150063803939，
直接说明状态 D 为零不蕴含输出保持。
零 elapsed 样本中的 theta 差为零来自共同旧 theta 与相同谱；
它没有验证含 theta 的统一逐事件严格收缩，也不是 Owner 核心迁移许可。

结果文件 SHA-256 为
`84489f0d1730c4f81f66baee449b58f28a9d6a324128024ad352e1630226c269`，
脚本 SHA-256 为
`caf2ccd5c5582d5af56124e9167dac494f315d64e4e15668951b2671d9719c87`。
结果记录的模型源码 SHA-256 仍为
`9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b`；
实际 runtime_id 为
`bbb2c364cfd59bd5c2943387a8b9c80496a61577617849f0220a7d57d3903506`，
基准 model_id 为
`94682b1ca318d7478693736781bbe53e66cece471ca3b3a57002ab3568871c23`。
此面板单独记录其运行身份，不借用此前 NETWORK_STABILITY 或 NATIVE_F64 的运行结果。
结果中的符号正文引用绑定更新本节前的文档 SHA-256
`3e8e9c38a4ef6ed42342c779898ff3d2a4c85c1faec0d2650668157656441908`；
本次只更新证据状态与术语，前面公式及适用范围保持不变。
