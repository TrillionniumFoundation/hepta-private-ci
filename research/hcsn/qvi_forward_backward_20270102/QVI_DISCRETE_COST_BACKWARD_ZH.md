# HCSNQ001 的费用合同、49 状态反向价值与误差预算

日期：2027-01-02，America/New_York。性质：固定源码的静态审阅与数学推导；没有新运行。

基线为 TrillionniumFoundation/hepta-private-ci@33b3d2757b91f142b76acc3d07b2e3d780238778。实际前向源为 codex-rs/hepta-neuron/src/hcsn_qvi.rs，blob 2494aed61430e9b3b712dd669d8b1e8de253cc67。最新相关 NDU 文档只读补充固定在 5a7c2c67425dd30b5f916b57b8cec56b7e1325c8；不把该后继提交合并成原科学基线。

本文接续 QVI_FORWARD_BACKWARD_AUDIT_ZH.md（blob bc327c81e5cfa123521d5f9b1ff066f90c4fe29b），保留该初始报告的条件和历史。精确读集与范围见 QVI_COST_SOURCE_MANIFEST.json。科学执行、Rust 测试、生产源码修改、远端新任务、owner 写入均为 0；R2 count/probability 仍为准备完成、0 测试。

## 1. 结论

固定 boundary/velocity 路径后，旧 law_step 的 40 active + 8 FIFO age + escape 是一个 49 状态的时变 Markov 转移。用同一转移的转置可以严格建立有限时域成本价值；不需要先改写成一个新的连续 FBSDE。这是同源离散代数，不是新获得的生产运行资格。

需要补的是费用与读出的明确对应，而不是重新发明已有的导数模块：

- 原分类用 Call/Risk、166 参数与旧 checkpoint 应保留原语义。旧解析特征没有承诺逐项求解当前 FIFO/B3/Euler 的成本 Bellman 方程。
- 原 QVI 年龄 Risk 没有等待占用的加性源项。与其相容的冻结连续费用解释包含活动期正源与击中时的一次费用；后继 fixed-H temporal 已明确采用等待期源，二者不能混同。
- 同源成本接口必须独立声明活动/等待/escape 阶段费用、事件费用、支付时钟、终端读出。不能事后从特征残差反造费用，再说原业务成本已经被求解。
- escape 质量守恒与有限时域事件上界可以提供明确误差项；它们不自动覆盖改变完整 law 后的速度反馈、mean/final boundary 特征或 logits。
- 沿一条实际概率律路径冻结出的矩阵链，是该环境下的条件评价。它不是完整 law 状态上的 feedback Bellman，也不是控制最优性或全模态能力提升证据。

## 2. 原 Risk 是否有等待占用费用

### 2.1 先读实际旧函数

为避免源码常数 R 与 reset 混淆，本文用 \(\rho\) 表示折现率，用 \(x_{\rm reset}\) 表示 reset。旧常数的声明实数值为

\[
\rho=\tfrac12,\quad \mu=-\tfrac12,\quad \sigma=\tfrac14,\quad
D=\sigma^2/2=\tfrac1{32},\quad
x_{\rm reset}=\tfrac15,\quad \tau=\tfrac1{10},
\quad \Delta=\tfrac1{80},\quad h=\tfrac1{20}.
\]

空间长度 \(L=2\)，\(b\in[-9/20,-1/20]\)，\(g=x_{\rm reset}-b\in[1/4,13/20]\)。记

\[
\kappa=4\sqrt5-8,\quad H(y)=e^{-\kappa y},\quad
\psi(y)=2H(y)-H(y)^2,\quad \delta=e^{-\rho\tau},
\quad A_b=\frac{1-\delta}{1-\delta\psi(g)}.
\]

旧 phase_observations 的 Risk 系数逐项为

\[
q_b(A_j)=A_b\psi(y_j),\quad y_j=(j+\tfrac12)h,
\]
\[
q_b(Q_k)=e^{-\rho(k+1/2)\Delta}A_b\psi(g),
\quad k=0,\ldots,7,\qquad q_b(E)=0.
\tag{1}
\]

Risk 是这些系数与当前 active/age 质量的点积。没有 \(1-e^{-\rho s}\) 项，也没有一个独立声明业务 running cost 的参数对象。函数返回的是 phase observations。[QVI]

因此，对“原 Risk 是否包含等待占用阶段费用”的直接答案是：**旧 HCSNQ001 的年龄系数没有这项；不能从名称 Risk 或幅值中的 \(1-\delta\) 推断年龄态还需支付相同费用。** 这不意味着整个 Risk 没有 running source，也不意味着所有后继 HCSN 都采用这一约定。

### 2.2 与旧公式相容的冻结连续解释

这部分是对旧公式的验证性重述，不把一个未独立声明的业务目标补写进生产接口。冻结 \(b\)，在半线上使用生成元
\(\mathcal L=\mu\partial_y+D\partial_{yy}\)，则

\[
(\rho-\mathcal L)H=0,\qquad
(\rho-\mathcal L)\psi
=\rho H^2+2D(H')^2
=(\rho+2D\kappa^2)H^2>0.
\]

于是 \(P_b=A_b\psi\) 满足

\[
(\rho-\mathcal L)P_b=f_b(y),
\quad f_b(y)=A_b(\rho+2D\kappa^2)e^{-2\kappa y},
\]
\[
P_b(0)=(1-\delta)+\delta P_b(g).
\tag{2}
\]

一套相容费用是：活动期累积 \(f_b\)，每次 lower hit 即时支付 \(K_{\rm hit}=1-\delta\)，等待期不再支付新的源，等待结束后在 \(g\) 继续。剩余等待时间 \(s\) 的条件值就是
\(Q_b(s)=e^{-\rho s}P_b(g)\)。击中费用已经支付，不能在该条件值里再收一次。

固定基线的独立 reflecting-upper profile 已显式写出同样的 source/hit-cost 区分：其 \(H\) 改为反射域的 hitting transform，但 \((\rho-\mathcal L)\psi=\rho H^2+2D(H')^2\)、hit cost \(1-\delta\)、refractory 值 \(e^{-\rho s}P_b(g)\) 都有明文说明。[REFLECT]、[REFLECT_PROTOCOL] 它是另一边界模型，不能把其反射资格转借给旧吸收 escape 模型。

这也解释了为什么 \(P_b\) 不是“只有首次击中的概率”。\(\psi=2H-H^2\) 本身有非零活动源；只检验 harmonic hitting 方程会检验错对象。

### 2.3 后继 waiting-source 合同已经存在，不能重造

fixed_upper_temporal 的原 THEORY §5 明确采用

\[
\widetilde Q_b(s)=1-e^{-\rho s}+e^{-\rho s}P_b(g),
\qquad
(\rho+\partial_s)\widetilde Q_b=\rho.
\tag{3}
\]

这是等待期连续源 \(\rho\) 的约定。在完整等待 \(\tau\) 上，其支付现值为 \(1-\delta\)。若不另收同一 hit cost，它与 (2) 的活动边界匹配相同，但在已经进入等待的条件状态上

\[
\widetilde Q_b(s)-Q_b(s)=1-e^{-\rho s}.
\tag{4}
\]

所以仅看活动场或边界匹配，无法决定费用应在 hit 时收取还是在等待中累积。后继模型还使用 \(s=(k+1)\Delta\) 的 FIFO 时钟、固定物理上墙、SG/BE 转移；不能将其年龄系数直接粘到旧 QVI 并声称旧 checkpoint 等价。[TEMPORAL]、[FIXED_COST]

现有 stationary verification 只验证其明确的 Call delayed-impulse 目标，并明确 Risk 仍需自己定义目标；它不为旧移动网络提供全局最优性。[STATIONARY]

## 3. 从原 law_step 得到精确的 49 状态矩阵

以下结论针对源码所声明的实数模型。binary64 常数表示、运算顺序与舍入误差须另行资格验证；本文没有执行浮点矩阵检查。

状态顺序固定为
\(A_0,\ldots,A_{39},Q_0,\ldots,Q_7,E\)。
质量为列向量 \(p_n\)。给定一条合法路径
\(b_{n+1}=b_n+\Delta v_n\)，定义

\[
r_n^+=D/h^2+(\mu-v_n)/(2h),\qquad
r_n^-=D/h^2-(\mu-v_n)/(2h),\qquad
k_\partial=2D/h^2=25.
\]

旧 law_step 的矩阵 \(T_n\) 按“目标行、来源列”定义：

| 来源 | 目标及概率 |
| --- | --- |
| \(A_j,\ 1\le j\le38\) | \(A_j:1-\Delta(r_n^++r_n^-)\)，\(A_{j+1}:\Delta r_n^+\)，\(A_{j-1}:\Delta r_n^-\) |
| \(A_0\) | \(A_0:1-\Delta(r_n^++k_\partial)\)，\(A_1:\Delta r_n^+\)，\(Q_7:\Delta k_\partial\) |
| \(A_{39}\) | \(A_{39}:1-\Delta(r_n^-+k_\partial)\)，\(A_{38}:\Delta r_n^-\)，\(E:\Delta k_\partial\) |
| \(Q_k,\ 1\le k\le7\) | \(Q_{k-1}:1\) |
| \(Q_0\) | \(A_j:w_j(b_{n+1})\)，其中 \(w\) 为原 normalized B3 deposit |
| \(E\) | \(E:1\) |

其余项为零，故

\[
p_{n+1}=T_np_n,\qquad
d_n=\Delta k_\partial\,p_n(A_0),\qquad
\ell_n=\Delta k_\partial\,p_n(A_{39}),\qquad
e_{n+1}=e_n+\ell_n.
\tag{5}
\]

\(d_n\) 是一步 lower-event 的期望次数增量；\(\ell_n\) 是这一步首次进入 cemetery 的概率流。释放使用的是 \(b_{n+1}\)，不是 \(b_n\)。释放质量不在同一步再次扩散；新 hit 也不在同一步释放。[QVI]

在原有效域，各项非负、每列和为 1，所以
\(\|T_n\|_1=\|T_n^\top\|_\infty=1\)。
原 continuum note 已证明固定网格不变域，并给出当前常数的率与 CFL 界；本报告不把这些旧结果算作新实验。[CONTINUUM]

这里的49维只计单 cell 概率。boundary 是额外状态；8 cell 的完整网络是 8 个 boundary 加 8×49 个概率量，共400个数值分量，而非49维全网络控制状态。

## 4. 同源离散 backward：费用必须先于解固定

### 4.1 一个足够小的成本合同

固定 horizon \(N\)，折现 \(\beta=e^{-\rho\Delta}\)，终端向量 \(g_N\in\mathbb R^{49}\)。声明 \(c_n(s)\) 为从时刻 \(n\) 看的一步运行费用现值；其单位和在步内如何累计都已固定。另声明步末 lower-hit 费用 \(K_n^-\) 与步末 escape-entry 费用 \(K_n^E\)。这些量允许为有号费用，但必须给有限界。

例如，等待期连续源 \(\rho\) 在整个一格中保持时，可取 \(c_n(Q_k)=1-\beta\)；hit-lump 合同则取 \(c_n(Q_k)=0\) 并在 hit 边上收 \(K_n^-\)。二者不应同时收同一笔 \(1-\delta\)。对具体活动源，取 \(\Delta f(s)\) 是一个明确离散合同；它不是自动等于连续步内积分。

定义

\[
u_N=g_N,
\]
\[
u_n=c_n+\beta T_n^\top u_{n+1}
+\beta\Delta k_\partial
 \left(K_n^-\,\mathbf e_{A_0}+K_n^E\,\mathbf e_{A_{39}}\right).
\tag{6}
\]

该递推唯一，不需要求不动点。它的分量包括

\[
u_n(Q_k)=c_n(Q_k)+\beta u_{n+1}(Q_{k-1}),\quad k\ge1,
\]
\[
u_n(Q_0)=c_n(Q_0)+\beta\sum_jw_j(b_{n+1})u_{n+1}(A_j),
\]
\[
u_n(E)=c_n(E)+\beta u_{n+1}(E),
\tag{7}
\]

以及

\[
u_n(A_0)=c_n(A_0)+\beta\left[
(1-\Delta(r_n^++k_\partial))u_{n+1}(A_0)
+\Delta r_n^+u_{n+1}(A_1)
+\Delta k_\partial\{u_{n+1}(Q_7)+K_n^-\}\right],
\]
\[
u_n(A_{39})=c_n(A_{39})+\beta\left[
(1-\Delta(r_n^-+k_\partial))u_{n+1}(A_{39})
+\Delta r_n^-u_{n+1}(A_{38})
+\Delta k_\partial\{u_{n+1}(E)+K_n^E\}\right].
\tag{8}
\]

内部 active 的公式直接使用表中的三项。没有丢失 age、B3、escape 或事件支付的通道。

### 4.2 对偶恒等式及其证明

\[
p_0^\top u_0
=\sum_{n=0}^{N-1}\beta^n p_n^\top c_n
+\sum_{n=0}^{N-1}\beta^{n+1}(K_n^-d_n+K_n^E\ell_n)
+\beta^Np_N^\top g_N.
\tag{9}
\]

证明：将 (6) 左乘 \(p_n^\top\)，使用 \(p_n^\top T_n^\top=p_{n+1}^\top\)，再乘 \(\beta^n\) 对 \(n\) 求和；中间的 value 项望远镜消去。这是代数恒等式，不需要将前向改成另一 PDE。

取 \(\rho=0,c=0,K^-=1,K^E=0,g_N=0\)，便得到原 lower-event 总量 \(\sum d_n\) 的 backward 读出。取 \(c=K^-=K^E=0,g_N=\mathbf e_E\)，便得到 horizon 内 escape 概率。一般成本与旧分类特征分别返回，不改旧 Model::forward。

当 \(b\) 恒定、\(v=0\)、\(T,c,K\) 不随时间且 \(0<\beta<1\) 时，还可写
\(u=(I-\beta T^\top)^{-1}\bar c\)，其中 \(\bar c\) 已合并步末费用。Neumann 级数因 \(\|\beta T^\top\|_\infty=\beta<1\) 收敛，给出唯一有界解。这只解决固定有限链的指定成本，不证明改变 \(b\) 的控制最优性。

### 4.3 与已有 reverse 的关系

原 REVERSE_DERIVATION 已把同一 law_step 的质量部分拉回为 \(T_n^\top\)，同时保留 \(P'(v)\)、新边界 deposit 导数、boundary/drive、输入、初始 deposit 和 readout 的全部链式项。[ADJOINT]、[DERIVATION_REVIEW]

式 (6) 是带声明费用的条件价值，不等于参数 VJP。已存在的完整敏感度不能删去；也不能把成本 backward 的一个向量称为全部参数梯度。旧 continuum note 还指向一个先前的全反馈连续梯度条件论证及前提链；本报告没有独立重证该链，不声称项目从未有过该结果。[CONTINUUM]

## 5. 保留原特征时，一个可复核的严格不配对例

本例使用旧年龄系数所相容的“hit 费已支付、等待中没有新源”合同。不是擅自删去后继 fixed-H 的等待源，也不是否定 phase_observations 作为特征的合法性。

冻结 \(b=-1/4,v=0\)，令当前单 cell 的单位质量位于 \(Q_0\)。则 \(g=9/20\)。下一步没有新 lower hit、没有 escape，单位质量释放到

\[
(y_j,w_j)=
(3/8,1/48),(17/40,23/48),(19/40,23/48),(21/40,1/48).
\tag{10}
\]

其均值恰为 \(9/20\)。下一步的完整49项终端向量取式 (1) 的旧 Risk 系数，即 \(g_1=q_b\)；下一步可达状态只有 active。则无年龄运行/释放费用的正确一步值为

\[
u_0(Q_0)=e^{-1/160}A_b
\frac{\psi(3/8)+23\psi(17/40)+23\psi(19/40)+\psi(21/40)}{48}.
\tag{11}
\]

旧观测却是

\[
q_b(Q_0)=e^{-1/320}A_b\psi(9/20).
\tag{12}
\]

两者严格不同，无需依靠小数近似：

\[
0<\kappa=4\sqrt5-8<1,\qquad
21/40<2/3<\log2,
\]
\[
\psi''(y)=2\kappa^2e^{-\kappa y}(1-2e^{-\kappa y})<0
\quad\text{在四点的凸包上}.
\]

这里 \(\log2>2/3\) 可由 \(1/t\) 在 \([1,2]\) 上的严格凸性与积分中点下界得到。严格 Jensen 不等式给
\(\sum_jw_j\psi(y_j)<\psi(g)\)，而
\(e^{-1/320}>e^{-1/160}\)，所以

\[
q_b(Q_0)-u_0(Q_0)
=A_b\left[
(e^{-1/320}-e^{-1/160})\psi(g)
+e^{-1/160}\{\psi(g)-\sum_jw_j\psi(y_j)\}\right]>0.
\tag{13}
\]

两个正项分别定位年龄半格观测时钟与 B3 平滑。即使去掉 B3 平滑，半格年龄系数也不等于“一步后释放”的端点条件值；即使改成端点年龄折现，B3 与点 reset 的读出仍有有限网格差异。

这是一条同源离散价值身份的反例，不是一个新科学运行。它支持建立独立成本 value 的必要性，不支持更改已训练分类系数后继续沿用旧精度。后继 waiting-source 模型已有 (3)，应按自己的源项和转移另外配对，不能拿 (13) 当它的缺陷。

任给一组特征，也能事后定义
\(c_n=q_n-\beta T_n^\top q_{n+1}\)（再扣声明事件费），使其“恰好是 value”。这种残差定义只证明代数可表示性；它可能有负源、依赖未来路径，且没有证明原业务费用。验收应先固定费用，再检验 value。

## 6. escape 的明确读出与误差预算

### 6.1 质量守恒不能代替 escape 门

原转移的逃逸增量是 (5)。对 \(p_0(A_{39})=1,v=0\) 的合法单 cell 基向量，

\[
e_1-e_0=\Delta k_\partial=\tfrac5{16},
\tag{14}
\]

同时总 active+age+escape 仍为1。这个数是声明实数模型的代数值，非本轮 binary64 运行结果。可见“mass 近1”并不单独约束 escape。

escape 全为1的状态也满足质量合同；因为原 Call/Risk 的 escape 系数为0，它们均为0。零读出是原特征定义，不等于尚未声明的业务 escape 损失一定为0。[QVI]

### 6.2 只遗漏 terminal escape 读出时

保持同一 \(T_n,p_0\) 与所有其它费用，只把 terminal 的 \(g_N(E)\) 设为0，则差异恰为

\[
J-J_{\rm zeroE}=\beta^N e_N g_N(E).
\tag{15}
\]

若 \(|g_N(E)|\le M_E\)，误差不超过
\(\beta^N M_E e_N\)。
有初始 escaped 质量时，\(e_N=e_0+\sum_n\ell_n\)，不能只统计新增 escape。旧 Risk 的全部概率系数在 \([0,1]\)，因此对一个事先声明且同样有界的终端 Risk payload 可取 \(M_E=1\)；这不赋予旧 E=0 以真实业务风险的含义。

如果还漏掉 escape 中的阶段费用或入 E 费用，正确界应包括

\[
\sum_{n=0}^{N-1}\beta^n C_{E,n} e_n
+\sum_{n=0}^{N-1}\beta^{n+1}K_{E,n}^{\max}\ell_n
+\beta^N M_Ee_N,
\tag{16}
\]

其中分别约束 \(|c_n(E)|\)、\(|K_n^E|\) 和终端项。不能只留下最后一项。

### 6.3 用 cemetery 替代域外 continuation 时

只有在两模型能耦合到首次 upper exit、前 exit 的信息与 \(b,v\) 路径相同，并已证明时刻 \(n+1\) 域外 continuation 与 cemetery continuation 的差至多 \(B_{n+1}\) 时，才有

\[
|J_{\rm full}-J_{\rm killed}|
\le B_0e_0+\sum_{n=0}^{N-1}\beta^{n+1}B_{n+1}\ell_n.
\tag{17}
\]

\(B\) 必须包含剩余阶段、事件与终端费用。全局 \(B\) 可进一步给出
\(B(e_0+\sum\ell_n)\) 的粗界。若缺域外续值界，escape 小也不足以给数值完整性证书；未声明的 \(B\) 不能记作0。

旧 continuum note 已给出初始/reset 点态、连续目标模型的短时 escape 上界，并明确不属于当前 B3/Euler 网格或非线性输出误差。[CONTINUUM] 本文不将那个连续上界搬来替代 \(\ell_n\) 的实际离散值，也不把不同 upper-boundary 模型的资格混用。

尤其是旧连续 Call 的未归一化场
\(C(y)=\frac{Q}{\rho}[y+(e^{-\kappa y}-1)/\kappa]\)
随 \(y\) 线性增长；在无限连续域上没有可直接借用的统一 sup norm。对域外终端 Call，一般需要例如 \(E[\beta^N(1+Y_N)\mathbf1_{\{\text{已 escape}\}}]\) 的尾矩，以及相应阶段奖励的尾积分控制。若另行证明各首次出口条件续值有统一有限界，仍可使用 (17)；有限网格的 Call 归一化上界不能替代该证明。小 escape 概率与每路径最多7事件都不能单独关闭连续物理 Call 的误差。

## 7. FIFO 的有限时域事件尾界

### 7.1 按原步末时钟数清最小间隔

将一次 lower event 记在转移 \(n\to n+1\) 的末时刻。此时位于 \(Q_7\)。之后七步到 \(Q_0\)，第八步才释放到 active；释放发生在步末，不能同一步再次 hit。因此仅用 FIFO，下一次 event 至少再需一步，事件时间戳之差至少为9步，而不是8步。

原 B3 与 reset corridor 还能加强这个界。令
\(a=\lfloor g/h-1/2\rfloor\)，其非零支撑包含在 \(a-1,\ldots,a+2\)。因为 \(g\ge1/4\)，有 \(a\ge4\)，所以 reset 质量的最低可能 active index 为3。每个 active 步至多左移一个格，且 lower hit 只能从 \(A_0\) 出发；从 \(A_3\) 释放后至少四个 active 步才可 hit。因此

\[
n_{r+1}-n_r\ge 8+4=12.
\tag{18}
\]

这对所有合法的离散 boundary/velocity 路径成立；改变相对漂移只改变概率，不允许一次跨越多个 active 格。把 FIFO 细分或换 BE 等时间积分后必须重新计算，不能沿用12。

对任意合法初态，第一个事件最早为第1步。因此 \(N\ge1\) 时

\[
N_{\rm event}(N)\le
1+\left\lfloor\frac{N-1}{12}\right\rfloor.
\tag{19}
\]

对原 initial B3 reset，第一事件最早为第4步，故 \(N<4\) 时为0，\(N\ge4\) 时为

\[
N_{\rm event}(N)\le
1+\left\lfloor\frac{N-4}{12}\right\rfloor.
\tag{20}
\]

escape 只能停止未来事件，不会增加此上界。80步时两式都给每条 cell 路径最多7次 lower event，因此单 cell 的期望 event 总量也不超过7；这是静态上界，不是该开发任务的观测事件数。8 cell 的期望总量可由线性性上界为56，不需要假设各 cell 独立，也不由此获得联合事件 law。

该上界是固定网格/FIFO/B3 的结论。连续 Brownian 首达可以在正时间内跨过任意距离；不能将额外四个 active 步当成新的物理不应期。旧连续 \(\tau\) 时钟的界应单列。

### 7.2 截断事件次数的可验收预算

设第一事件的统一最早步为 \(a\)（通用初态取1，原 reset 初态取4），间隔 \(d=12\)，有限时域上界为

\[
L_N=
\begin{cases}
0,&N<a,\\
1+\lfloor(N-a)/d\rfloor,&N\ge a.
\end{cases}
\]

本文将 \(\operatorname{Tail}_K\) 明确定义为期望费用 \(E[\sum_{r=K+1}^{N_{\rm event}(N)}\beta^{n_r}K_r]\)，其中 \(n_r\) 是第 \(r\) 次事件的随机步末时间，费用可依历史。只保留前 \(K\) 个事件，且路径上每次费用的绝对值不超过 \(K_{\max}\)，则

\[
|\operatorname{Tail}_K|
\le K_{\max}\sum_{r=K+1}^{L_N}\beta^{a+(r-1)d}.
\tag{21}
\]

若 \(0<\beta<1,K<L_N\)，右侧等于

\[
K_{\max}\beta^{a+Kd}
\frac{1-\beta^{d(L_N-K)}}{1-\beta^d}.
\tag{22}
\]

无折现时为 \(K_{\max}(L_N-K)_+\)。若另有同源、有效的
\(q_{K+1}\ge\Pr\{N_{\rm event}(N)\ge K+1\}\)，可将 (21) 的右侧再乘 \(q_{K+1}\)：每个更晚事件的概率不超过该尾概率。这个乘数用于期望费用界，不是每条已发生路径的尾费用界。这里没有声称本轮已计算该 \(q\)；若未知，只能取1。

当 \(K\ge L_N\)，事件次数尾为严格0，但仍可能有阶段费、终端费或空间误差。对 pair cost、非线性 count payoff 或跨 cell 资源事件，不能直接拿“单次费用上界”覆盖全部目标；必须另外给完整未计 continuation 的界，或显式保留计数/联合状态。前向只是有限边际状态，不自动携带这些联合费用所需的信息。

## 8. 一条矩阵路径不能替代真正的 feedback Bellman

旧 Model::step 从完整当前 law 算 local Call/Risk，结合旧 boundary 与输入生成目标边界，再用速度
\(v_i=\lambda(\operatorname{target}_i-b_i)\)。因此完整网络状态
\(x=(b_1,\ldots,b_8,p_1,\ldots,p_8)\) 的映射是非线性 \(x^+=F_n(x)\)。[QVI]

对某个初态算出的路径固定 \(T_n=T_n[x_0]\) 后，(6) 对该环境确实成立。但从另一个初态出发，会产生另一组速度和矩阵。不能把旧路径的 \(u_n\) 当成所有 \(x\) 上不变的价值系数；对初态或参数求导还会有 \(dT_n\)、\(db_n\) 和控制器项。原 JVP/VJP 正是在处理这些项。

若将动作 \(a\) 真正加入，最优控制需要在足够的整体状态上写

\[
\mathcal V_n(x)=
\inf_{a\in\mathcal A_n(x)}
\left\{C_n(x,a)+\beta\,
\mathcal V_{n+1}(F_n(x,a))\right\}
\tag{23}
\]

或在存在真实随机观察时，对后继整体状态取条件期望。信息过滤、隐藏参数后验、共同资源、已付费事件和可见历史必须属于状态或其充分统计；不能任意把 (23) 缩成49个数。对 reward 最大化则一致地改为 sup，不能混换成本方向。

单粒子状态 \(S_n\) 在已冻结环境下也可写一个离散 backward stochastic 关系：
\(Y_n=u_n(S_n)\)，以
\(u_{n+1}(S_{n+1})-E[u_{n+1}(S_{n+1})\mid S_n]\)
为 martingale increment。这只是 (6) 的条件期望表示；FIFO、分支和 cemetery 的创新不自动等于单个 Brownian \(Z\,dW\)。

如果新 controller 依赖 backward value 或梯度，那是新的耦合模型，需证明存在性、唯一性、信息适应性及成本对应，不能继续沿用原 checkpoint 语义。解析局部场、有限矩阵乘积或固定链逆矩阵都没有给任意非线性反馈网络一个全局闭式解。

## 9. 保持分类接口的最小增量与验收门

建议新增一个独立的研究成本适配层，而非修改原 phase_observations。下列是接口合同建议，没有实现或执行：

| 内容 | 必须绑定的实际语义 |
| --- | --- |
| kernel identity | 原 QVI 源 blob、40/8/escape 次序、CFL/rate 域、新边界 deposit、舍入 profile |
| forward path | 同一 initial law、每步 boundary/velocity、inputs/model identity 与 horizon；不能跨不同状态路径复用 |
| cost definition | 活动/age/escape 的一步运行费用、单位、步内积分规则、lower/escape event 费与步末时钟 |
| value definition | terminal 49向量、折现、signed cost 或 reward 方向、各项上界；不把 logits 当 value |
| output | 声明成本的 \(p_0^\top u_0\)、49维条件 value、事件/escape 账与误差项；旧 logits 仍由原接口给出 |
| scope | 条件固定路径、固定策略或完整 feedback 三者之一；只有前两项已由本篇离散代数处理 |

可以复用原离散伴随的 transport transpose 与校验思想；不要复制一份率公式后逐渐脱离原 law_step。后续真正实现时，至少应在同一源上比较全部49个 basis columns、FIFO release、新 boundary B3、两个出口、(9) 的双向配对与费用时钟。上述是待做的新增价值接口验收，不把旧训练或旧导数面板再跑一遍当作新闭合。

对一个已经实现的近似 backward，令每步残差为

\[
r_n=\widehat u_n-c_n-\beta T_n^\top\widehat u_{n+1}
-\beta\Delta k_\partial(K_n^-\mathbf e_{A_0}+K_n^E\mathbf e_{A_{39}}),
\quad r_N=\widehat u_N-g_N.
\]

由随机矩阵的 \(\infty\)-范数界可得

\[
|p_0^\top(\widehat u_0-u_0)|
\le \sum_{n=0}^{N-1}\beta^n\|r_n\|_\infty
+\beta^N\|r_N\|_\infty.
\tag{24}
\]

这是可复核的固定路径算术预算。只有当同一个目标下各误差项已有独立有效上界，才可把 (24)、escape continuation、事件尾等按三角不等式相加；模型不一致、未知费用或非线性反馈误差不能当0。旧 logits 的完整误差需要另外使用已有反馈敏感度/稳定性框架，本文没有证明该保证。

## 10. 与 5a7c2c67 NDU 接续的直接关系

最新 NDU delta 记录真实输出族的方向结论、非负组合的限制、Copy5 原实现复用与有限目录归约，明确生成器、条件 law/critic、全局策略与外部质量锚仍须分别建立。[NDU_DELTA] 本文只引用这些已保存结论的范围，不重跑或复核其科学数字。

固定 NDU/Rust 接口审计也已区分 QVI 完整概率状态与实际 action-conditional joint output law；F64 mass 诊断不是 P256 outward 证书，CellHead 标量不是 NDU Q 区间，现有 probability_revision 与 native event bridge 已有可复用源。[NDU_INTERFACE] 该审计自己的源码基线是06bd3a6b，本文读取它在5a7c2c67保存的报告，不将其38源审阅算成本轮38源重读。

这些既有材料意味着：不应再造 owner 或权限框架，也不应把这个49状态成本适配层改名为生产采用。新增范围是给旧 HCSNQ001 的特征/成本界限、同源价值递推和误差项一个精确合同。表示能力、真实 law 校准、持续状态、外部训练质量、手机整图资源和全局优化仍按 canonical blockers 的原范围验收。

## 11. 本轮交付与未做事项

本文完成了原费用溯源、同源离散 backward 证明、严格年龄反例、escape 与事件尾预算，以及保持原分类特征的最小成本接口建议。只有报告文件创建与报告 Git blobs 保全获准并执行。

没有新科学样本、测试通过数、Rust/native/Colab/Kaggle 执行、训练、生产 patch 或 branch/main 写入。原 R1/HIA193、旧失败、R2 准备身份及其它并发工作保持其原事实。后续测试和代码实现须作为新身份单独核验，不从本文推导其已完成。

## 固定来源

[QVI]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/codex-rs/hepta-neuron/src/hcsn_qvi.rs "blob 2494aed61430e9b3b712dd669d8b1e8de253cc67"
[REFLECT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/research/hcsn_audit_20261221/REFLECTING_UPPER_PROFILE.md "blob 485f2a89d3cc0f73ace9505c73a3f10566bc35bb"
[REFLECT_PROTOCOL]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/tools/hcsn/reflected_boundary_20261221/PROTOCOL.json "blob 5aaefab846a2b91d15a62271a403455ef04619cf"
[STATIONARY]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/tools/hcsn/reflected_network_20261221/STATIONARY_VERIFICATION.md "blob de40037a9ebff0cc26dc003469ae026d3343b4fb"
[TEMPORAL]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/tools/hcsn/fixed_upper_temporal_20261222/THEORY.md "blob 9d0beaf416544c863a75b53ecf9dd614effe05a6"
[FIXED_COST]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/tools/hcsn/fixed_upper_cost_20261222/README.md "blob da17f6ef199e681909656680795c687bd1f9ca0b"
[CONTINUUM]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/tools/hcsn/qvi_sensitivity_20261221/CONTINUUM_AND_TRAINABILITY.md "blob a9ff0be0e4783233d733f5e3a69de434a98c1ac5"
[ADJOINT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/tools/hcsn/qvi_sensitivity_20261221/REVERSE_DERIVATION.md "blob 5a5e5d7b5a533517eb4bfc381b48165fe67834b4"
[DERIVATION_REVIEW]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33b3d2757b91f142b76acc3d07b2e3d780238778/tools/hcsn/qvi_sensitivity_20261221/DERIVATION_REVIEW.md "blob b3c8b40194c0b07d809b9822987d12739fc689fa"
[NDU_DELTA]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a7c2c67425dd30b5f916b57b8cec56b7e1325c8/research/ndu_portfolio_continuation_20261229/RESEARCH_DELTA_20270102_288D085A_ZH.md "blob 973b38e0dc0843d106c28b465084f19f588e5666"
[NDU_INTERFACE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a7c2c67425dd30b5f916b57b8cec56b7e1325c8/research/ndu_portfolio_continuation_20261229/rust_ndu_neuron_active_interface_audit_v1/RUST_NDU_NEURON_ACTIVE_INTERFACE_AUDIT_V1_ZH.md "blob b0d11e6e5f9ccc77dbf068bf24074e865b1c011c"
