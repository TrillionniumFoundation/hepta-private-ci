# 四模态质量约束下的联合可行方向与候选验收

## 0. 结果与规范边界

本片实现一个小维 Gram 几何层：在固定离散分支、固定外部效用、完整联合梯度已获准入的条件下，求同时满足四个质量及至多四个资源方向约束的方向；用二阶余量核验有限步长；用完整实数值区间接受候选。源只经静读与 AST，没有运行函数、模型、求解器、梯度、FD 或新数据。

这不是旧两标量归一化梯度和的重命名。四个质量法向可以相关、相反，预算和参数边界可以同时活动。本片处理线性可行性、退化活动集、余量不足与离散停止，但不宣称已有 MM4 提供四个完整质量 Jacobian，不把旧 11 块编辑叫作 encoder/decoder 全模型训练。

**J 上升而 H 下降，只否定“最大化这个 J 自动保住这个 H”，不单独否定 NDU 框架。** 若固定外部偏好确实代表用户的成本与风险取舍，这可以是合法结果。只有用户目标明确要求保护某些质量或初始地板时，本文约束才成为规范条件。外部偏好校准、约束是否可行、优化器是否正确，是三个不同问题；hardfloor 不是所有 NDU 模型的普遍公理。原反例、未校准偏好与有限已暴露输入的局限必须保留。

原 hardfloor V1、paired V2、H2、N7、已执行 portable 源与结果均不改。源事实绑定见 metadata/READ_LIST.json。

## 1. 同一目标、四个质量和实际资源

令连续参数为 \(\theta=(\phi,\vartheta,\omega)\)，分别表示 encoder、generator、controller/critic 的实际可训练参数。如果执行器只开放旧 11 块，则 \(\phi\) 及原 23 块固定，参数域就是该子空间；全参数记号不能扩充实际实现。

输入分布 \(\mu\)、标签绑定、外部效用定义 \(\nu_0\)、现金收费规则、可见信息、随机机制及终止规则全部先固定。\(J(\theta)\) 是实际生成图上的递归 NDU。新增四项保护指标选择
\[
H_m(\theta)=-\eta_m^{-1}\log
 \mathbb E_{x\sim\mu,\gamma\sim P_\theta(\cdot\mid x)}
 e^{-\eta_m Q_m^{\rm hard}(x,\gamma;\theta)},\qquad
m\in\{T,I,A,V\},\quad \eta_m=4. \tag{1}
\]
\(Q_m^{\rm hard}\in[0,1]\) 是实际 codec 输出的单模态毛质量。这是新约束定义，不是原联合 external CE 的改名；原联合 hard CE 仍另报。四个 \(H_m\) 不重复扣四份现金费。原现金费在 \(J\) 的原位置扣，实际资源另约束。

默认地板 \(b_m=H_m(\theta_0)\)，也可在新协议中先固定外部地板。训练中不得把下降后的当前值重新定义为初始地板。已见评价只作披露后的观察，不能用于挑方向或步长。

预算至少区分每条实际路径的资源、全部离线 forward/reverse/搜索的研究工作、进入效用的规范现金成本。期望资源或现金惩罚不能替代硬路径预算。已计算整块 candidate 不能按 gain 的比例少收费；gain 趋零但仍 active 也不免成本。失败的已发生工作照记。

## 2. 外部效用、critic 与完整导数

固定的是外部效用定义，不是把可学习 critic 当回报。若 \(\nu_0(s)\) 是固定映射，generator/encoder 改变状态时必须保留
\[
d\nu_0=D_s\nu_0\,ds.
\]
“偏好头权重不变”不能代替这条。若要求每节点 \(\rho,\kappa,A\) 真正不变，必须外生冻结并声明另一种目标语义。

效用参数不能在缺少外部识别和尺度约束时与 actor 同目标任意自增。效用学习需要独立校准任务；不是本文可行方向中的自由坐标。critic 可训练，但其预测影响策略并参与 value 聚合时，两条路径都要反传。

归一化负指数 CE 的微分为
\[
dC=\sum_a w_a\,dq_a+
\eta^{-1}\sum_a(\pi_a-w_a)d\ell_a+
\frac{\mathbb E_wq-C}{\eta}\,d\eta. \tag{2}
\]
固定 \(\eta\) 时最后一项为零；若 \(\ell=\eta m\)，还须累加其链，不能漏掉共享参数路径。这里沿用已独审的联合接口及更正，不重定义旧 raw-log 目标。

对 \(F(Y+c;s,u,h,\nu)=C+hr\)，后置费项是 \(-dc\)，不是 \(-dc/F_y\)；显式步长项是 \((r-F_h)dh/F_y\)，其它变量对 \(h\) 的路径另加一次。连续控制直接进入 \(C/Q\) 时保留 \(Q_a\,da\)。这些是方向输入的义务，小求解器不替代 adjoint。

## 3. 先固定离散 stratum

一个 stratum 固定 active mask、support、已展开状态图、可训练块、事件次序及 ordinary codec 分支。固定参数从坐标去掉；线性等式先用切空间坐标，度量在该坐标上正定。

光滑步长定理要求 \(J,H_m\) 及需微分的资源函数在整段邻域 \(C^2\)，或具备等价方向余项界。hard floor/round/argmax/长度/终止切换通常不满足，不能默认为零梯度后调用光滑结论。

不同 mask 是不同有成本图。mask 选择须另作有限枚举或已定义的离散策略；不能对 mask ID 求连续导数。inactive raw 与 output 是独立 carry 边，numeric 不能用重算 tanh 代替 output carry；text 的 \(R=O\) 则约束合法扰动。

## 4. 多约束方向与小 Gram QP

当前点记 \(g=\nabla J\)。\(A\) 前四行是四质量梯度，其余至多四行是光滑资源/边界法向，方向统一为“越大越可行”。固定 \(M\succ0\)，考虑
\[
\min_d \frac12d^TMd-g^Td,\qquad Ad\ge b. \tag{3}
\]
默认 \(b=0\)；正 \(b_i\) 仅用于预声明的向内或恢复要求。保护所有四行是保守选择，不宣称最大可行步。

令
\[
K=[g;A]M^{-1}[g;A]^T=
\begin{pmatrix}k_{00}&q^T\\q&G\end{pmatrix}. \tag{4}
\]
对活动集 \(I\)，若 \(G_{II}\) 非奇异，令
\[
\lambda_I=G_{II}^{-1}(b_I-q_I),\quad
\lambda_{I^c}=0,\quad d=M^{-1}(g+A^T\lambda). \tag{5}
\]
若 \(\lambda\ge0,\ q+G\lambda\ge b\) 且互补，则这是 (3) 唯一 primal 最优方向。

**证明。** 拉格朗日函数取负的约束项 \(-\lambda^T(Ad-b)\)，故驻点是 \(Md-g-A^T\lambda=0\)。给定条件就是凸 QP 的 KKT。正定 \(M\) 给严格凸性，因而 primal 唯一。这里的全局性只针对当前线性化 QP，不是神经训练或 mask 全局最优。证毕。

源码枚举至多 \(2^8=256\) 个活动集，基数/字典序固定，逐个保留完整结果，首次 KKT 即停。Gram 必须精确对称 PSD；零 Schur 对角要求其剩余行全零，不用 jitter 改问题。

LICQ 不是 primal 存在的必要条件。重复质量行可使乘子不唯一。非空闭 polyhedron 上的严格凸 coercive 二次目标有解；其 normal cone 提供非负活动乘子，删去 conic 表示中的依赖可选独立活动子集。因此无算术门拒绝时，完整枚举有覆盖依据。源码仍把未找到 KKT 报为 HOLD；报告线性不可行另要求显式 witness，不把位数/资源失败当不可行。

## 5. Farkas、停点与稳定 face

若
\[
z\ge0,\qquad A^Tz=0,\qquad z^Tb>0, \tag{6}
\]
则 \(Ad\ge b\) 无解：左乘 \(z^T\) 得 \(0\ge z^Tb>0\)。正定度量下，\(A^Tz=0\) 等价于 \(z^TGz=0\)。源码实现此 witness。它只否定该线性系统，不否定曲线可行路径、其它 mask 或初始化。

当 \(b=0\)，互补与驻点给
\[
g^Td=d^TMd. \tag{7}
\]
故非零方向严格一阶提升 \(J\)，零方向仅是**当前所选保护锥**的一阶停点。只有 A 恰好列出真实活动不等式及合法边界法向时，才可称原光滑约束问题的一阶停点；把正 slack 的质量也保护会额外保守。等价条件 \(g=-A^T\lambda,\lambda\ge0\) 更不是全局神经最优证明。

要求所有活动质量也严格上升更强。Gordan alternative：对 \(B=[g;A_{\rm active}]\)，存在 \(Bd>0\) 当且仅当不存在非零 \(z\ge0\) 使 \(B^Tz=0\)。原两向量不反向条件不能直接推广成四向量必有共同方向。

若活动集固定、\(G_{II}\succ0\)、活动乘子严格正且其它约束有严格 slack，则
\[
d\lambda_I=G_{II}^{-1}(db_I-dq_I-dG_{II}\lambda_I), \tag{8}
\]
\[
dd=M^{-1}(dg+dA_I^T\lambda_I+A_I^Td\lambda_I-dM\,d). \tag{9}
\]
它们需要数据的相应光滑性；切换、退化或零乘子处不承诺普通导数。当前源不做 optimizer 的 meta-gradient。

## 6. 误差、二阶余量与有限步长

真实梯度与已算梯度的 \(M^{-1}\) 范数误差若不超过 \(\epsilon_i\)，有理 \(R\ge\|d\|_M\) 给
\[
Df_i[d]\ge\widehat{\nabla f_i}^{\,T}d-\epsilon_iR=:a_i. \tag{10}
\]
源码检查 \(R^2\ge d^TMd\)，不用 libm sqrt。误差界须来自完整 adjoint/严格求值等证明；F64 gradient word 本身不是误差界。

若 \(\sigma_i\le f_i(\theta)-b_i\) 且整段满足
\[
|f_i(\theta+td)-f_i(\theta)-tDf_i[d]|\le B_it^2/2,
\]
则
\[
f_i(\theta+td)-b_i\ge\sigma_i+t a_i-B_it^2/2. \tag{11}
\]
\(J\) 改善至少 \(ta_J-B_Jt^2/2\)。若 Hessian 的 \(M\)-算子范数上界为 \(L_i\)，可取 \(B_i=L_i\|d\|_M^2\)；不能把未乘方向平方的 \(L_i\) 填入源字段。

预先固定最多八个正递减步长；每项核 segment、四质量/资源下界和严格正的 \(J\) 增益，完整保留后按预定顺序选首个充分项。若 \(\sigma_i=a_i=0,B_i>0\)，此通用界不给正步。一阶可行不能抹去二阶向外弯曲。若 \(\sigma_i<0\) 只是区间宽，缩步未必更易通过。

若切向方向在某活动约束上 \(a_i^Td=0\)，可研究曲线 \(\theta(t)=\theta+td+t^2e/2\)。其二阶可行条件是 \(a_i^Te+d^T\nabla^2f_i d>0\)。在 \(C^2\) 与严格余量下，Taylor 的 \(o(t^2)\) 给局部正步存在；若要给可执行固定步长，还须有该余项的定量上界。求 e 的线性约束可复用 (3) 的几何核，但本包没有 Hessian/第三阶余项 producer，也不把仅有存在性当实际步长准入。实际曲线位移仍走 displacement_check。

H50/J90 只覆盖旧固定终端、固定生成动力学的 policy-only 光滑参考，不覆盖新增 encoder/generator 方向、hard 切换或原 IEEE 全域导数误差。本片不导入这些常数。

## 7. 实际位移、投影和硬 codec

提交的是保存的 owner 字节。令 \(\Delta=\theta_{\rm afterword}-\theta_{\rm beforeword}\)。旧逐坐标裁剪一般使 \(\Delta\ne td\)，可能破坏所有方向约束；必须针对实际 \(\Delta\) 重给线性下界、余项和 segment。displacement_check 只消费实际位移证据，不把旧证明搬给裁剪后 owner。

每块独立归一化也可能改变质量方向符号。应预先把 block 尺度纳入 \(M\)，或共同正缩放并重算所有界；\(b>0\) 时说明 rhs 是否同步缩放。

hard codec 范围要分开：

- 固定分支时，generator 到硬字节局部导数常为零；策略概率仍可变，故 \(H_m\) 不必常数。
- 跨 round/floor/argmax/长度分支时，普通导数不定义有限变化，smooth lower 只能提案。
- 完整新输出应重新序列化和评分。非零连续梯度不替代真实硬对照。

## 8. 跨政策与实数区间接受

同一候选的 lower/hard 只有在同一实际策略/事件 law、费用、系数和共同单调盒下，才可逐叶向根传播 sandwich。若 actor 随替换 values 重算，不能自动沿用；固定策略非扩张也不约束完整 actor–value Jacobian。

不同候选可以有不同策略与生成状态；相同的是外部定义、输入分布和收费规则。每个候选分别完整 forward、准入其 law、输出和状态域。

完整实数区间的充分条件是
\[
\underline J(\theta')>\overline J(\theta),\qquad
\underline H_m(\theta')\ge\overline H_m(\theta_0)\quad(\forall m), \tag{12}
\]
并通过全部实际路径资源门。accept_reference 条件消费独立准入原件，不把 F64 点比较、lower 上升或预计通过变成实数保证。

一般根值误差为 \(e',e\) 时，改进下界为 \(\widehat J'-\widehat J-e'-e\)。若有真正单侧 lower，可直接比新 lower 与旧 hard upper。后置费误差系数为 1；其它误差按实际递归传播，不能重复乘 inverse 灵敏度，不能免费跨参考 law。

## 9. 实现与停止出口

区分：Farkas 否定当前线性系统；当前所选保护锥停点；二阶余量不足；梯度误差过宽；codec/事件边界未准入；实际预算不满足；同 key launch UNKNOWN；资源/位数拒绝。任何 HOLD 都不是全模型不可改善。

已新增：Gram QP/KKT、Farkas、误差到方向下界、固定步长、实际位移、四质量实数区间接受、诚实 exploratory 注册检查。尚缺且不能填 passed：四个 \(H_m\) 的全图 Jacobian、相应余项、generator-changing 严格值桥、encoder tapes/adjoint、新 owner 全硬输出与全路径资源原件。

下一实验的科学目的应先声明为“在认可外部效用的同时满足用户明确的质量保护要求”。若约束不可行，报告取舍与边界；不能据此把效用理论、用户偏好和优化器一并判错。
