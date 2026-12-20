# 固定 profile 的一般节点 running-reward adjoint

## 0. 范围与基线

本设计增加节点 running reward 的一阶导数。原 recursive_ndu_adjoint.py 保持8,999 B / SHA256 25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71；桥 Git9ec11c09d1b2016801296f6d8518a77df92aaa7b 只实现 zero-interior-reward。ROOT 已报告该桥8 tests、6 passed、2 Torch skip；这不表示本奖励扩展已执行。

本稿仅给独立解析证明、严格接口和固定13项菜单。无科学执行、AST/compile/import、模型训练、learnable profile 或新 Torch 执行。原 κ/guards、上下界和已有实现不改。

## 1. 定义与单位

固定每个非终端节点的 profile：
\[
h_n\ge0,\quad\alpha_n\in[0,1/2],\quad
a_n=1+h_n\beta_n\ge1,\quad b_n=h_n\eta_n\ge0.
\]
输入 \(r_n\) 是当前节点条件信息下确定的、可以有符号的效用速率；它可由同一 θ 产生。已积分阶段效用为 \(\rho_n=h_nr_n\)。raw weights 满足 \(w_{n,i}\ge0,\ Z_n=\sum_iw_{n,i}>0,\ p_{n,i}=w_{n,i}/Z_n\)。定义
\[
\mu_n=\sum_i p_{n,i}x_i,\quad \sigma_n^2=\sum_i p_{n,i}(x_i-\mu_n)^2,
\]
\[
F_n(U_n)=a_nU_n+b_nU_n^3
=h_nr_n+\mu_n-\alpha_n\sigma_n^2. \tag{1}
\]
接口名必须区分 rate r 和已经乘过 h 的 integrated utility，不能重复乘 h。


h、α、β、η 固定，不对其求 θ 导数。纯聚合/公共分组节点若不消耗新的物理时间，不能重复添加同一阶段奖励。本接口不证明图层数等于真实 elapsed time。

预算状态耗费与效用成本不同：r 中的成本可以与预算转移同时存在；仅禁止同一 utility cost 在阶段项和终端净 payoff 中重复记账。参见成本说明 Git7cd0f8038e769e910cbc1da1ed9fde439f73827a。

## 2. 合法值域与可微域

终端及可达 continuation 继续要求在 [0,1]。虽然 \(0\le\mu-\alpha\sigma^2\le1\)，有符号 r 并不自动保持此域。每个可达节点必须核
\[
0\le z_n:=h_nr_n+\mu_n-\alpha_n\sigma_n^2
\le F_n(1)=a_n+b_n. \tag{2}
\]
\(F'_n(v)=a_n+3b_nv^2\ge a_n>0\)，所以 (2) 当且仅当唯一真实 inverse 在 [0,1]。越域应拒绝；不能裁剪后沿用未裁剪梯度。

严格不等式给开放可微邻域。z=0 或 F(1) 时，下文为光滑延拓导数，在限制域内只沿可行方向解释/验证。h=0 时 rho=0、对有限 r 的导数为0，不应除以 h。

(2) 是实际图准入条件。若要求对所有 [0,1] child values 的统一不变域，一个更强充分条件是 \(0\le r_n\le\beta_n+\eta_n\)；它会排除一些实际合法的负奖励。不能把该充分条件误写成必要条件，或悄悄缩小原允许奖励类。

所有提供的 scalar 必须有限，各分支 raw mass 正且有限；只对 root 可达节点求值及核 (2)。不可达 inputs 的梯度为0。可达图须无环；复用节点必须代表相同 continuation、profile 与 r。


## 3. 局部 reward/child/weight 导数及证明

省略 n，记 \(D=a+3bU^2>0\)，
\[
A_i=(x_i-\mu)-\alpha[(x_i-\mu)^2-\sigma^2].
\]
固定 profile 下，
\[
\frac{\partial U}{\partial r}=\frac hD,\qquad
\frac{\partial U}{\partial \rho}=\frac1D,\qquad
\frac{\partial U}{\partial x_i}=\frac{p_i[1-2\alpha(x_i-\mu)]}{D},\qquad
\frac{\partial U}{\partial w_i}=\frac{A_i}{ZD}. \tag{3}
\]
rho 梯度仅解释单位关系；本次接口只接受 rate r，不能把两者同时当独立收费输入。

证明：对 (1) 隐式微分，左边为 D dU，奖励贡献为 h dr。mean–variance 对 child 的微分为
\(\sum_i p_i[1-2\alpha(x_i-\mu)]dx_i\)。对 weight，先用
\(\partial p_j/\partial w_i=(\delta_{ij}-p_j)/Z\)，再中心化，
得到 A_i/Z；除以 D 即为 (3)。阶段奖励不改变 A 的分子，但它改变 U，从而改变 D。不能沿用 zero-reward 处的 D。

\(\sum_ip_iA_i=0\)，所以 \(\sum_iw_i\,\partial U/\partial w_i=0\)：raw weight 的共同缩放不改变 law。在合法 [0,1] 域内 child 导数与 reward 导数非负，child 导数总和1/D。

对相同 weights/profile、两组合法输入，CE 的 sup 范数非扩张与 inverse 的1/a界给
\[
|U(x,r)-U(\tilde x,\tilde r)|
\le \frac{\|x-\tilde x\|_\infty+h|r-\tilde r|}{a}. \tag{4}
\]
这不是任何 θ 变化都保持可行域的保证；weights/profile 的变化不能漏项。

## 4. 全 DAG 与同一个共享 θ

定义 \(\lambda_n=\partial J/\partial U_n\)，root seed 为1。反向拓扑遍历时，所有父路径的 child adjoint 累加。对节点 n 的 reward rate，
\[
g^r_n=\lambda_n h_n/D_n. \tag{5}
\]
同一 child 的重复边先累加 lambda，再使用 (5)，不能每个父路径覆盖前一个值。

如果所有 θ 依赖只经 terminal t、raw weights w、node rates r 三类 outputs，则
\[
\nabla_\theta J
=\sum_j g^t_j\nabla_\theta t_j
+\sum_e g^w_e\nabla_\theta w_e
+\sum_n g^r_n\nabla_\theta r_n. \tag{6}
\]
三类 Jacobian 的列必须为同一 θ 顺序；r 与 terminal/weights 共享 encoder/flow/policy 时都保留其链。对局部偏导把 r 视为独立输入，不意味着在全参数链中假定 r 不依赖这些参数。

floor mixture 继续从真实 raw-weight cotangent 走上游 Jacobian；奖励输入不把 q 变成普通 softmax。固定 θ 的 evaluation 与逐节点任意优化仍不同。

本次不返回或学习 profile 导数，也不把原 core 基于 zero-reward 的 profile_gradient 转发为新算子的已认证 profile 梯度。新接口应省去该字段或明确不可用，所有 profile 继续固定。


## 5. 严格接口提议

保留现有两输入桥及原 core 原字节，新建独立接口：

\[
\texttt{evaluate\_with\_reward\_rates(spec, terminals, raw\_weights, node\_reward\_rates)}.
\]

返回单独的 RewardBoundValue：value、terminal_gradient、edge_weight_gradient、reward_rate_gradient、max_implicit_residual。不包含可误用的 profile_gradient。terminal 排列沿 spec.terminals；edge 排列沿 spec.branches 后 child 顺序；rate 排列严格沿 spec.branches，包括不可达节点的有限占位值，其梯度为0。

三 Jacobian 收缩入口同时接收 terminal、weight、rate 行；其行数分别匹配上述三类输出，列数和 θ 顺序一致。不要用不同节点的私有参数块代替共享 θ。小型 dense reference 应沿用有限 cotangent、乘积、fsum、最终值检查，溢出明确拒绝；大模型应使用真实原图 VJP，不构造巨型 dense Jacobian。

实现需先从原 child values 计算 mean/variance，再加 h*r 并解 inverse。不能把每个 child 简单加 h*r 后调用旧 [0,1] checker：即使局部 CE 具有平移性质，被平移的 child 也可能越域，而 (2) 对真实 U 仍合法。不能把 rate 直接加到旧输出 U 上；一般 \(F^{-1}(C+h r)\ne F^{-1}(C)+h r\)。

数值实现分别核 h*r、RHS、inverse、梯度/累加的有限性，保存实际 implicit residual。二分可用真实单调范围 [0,1]；不允许负 RHS/超 F(1) 后静默裁剪。binary64 近似 residual 不是精确实数域证书；近边界的保守拒绝不得标为真实数学不可行。

若后续添加 Torch 三输入 wrapper，forward/backward 必须分别接收/返回第三个 rate tensor；沿用同 dtype/device、一阶 once_differentiable 及目标 dtype/scaled VJP finite 门。该 wrapper 不在本次可执行菜单中，当前不声称已实现或测试。

## 6. 节点确定奖励不等于随机 edge 奖励

若奖励 R 随随机 branch/mark 变化，真实下一步风险对象是 \(X+hR\)。精确恒等式为
\[
C_\alpha(X+hR)=C_\alpha(X)+hER
-2\alpha h\,Cov(X,R)-\alpha h^2 Var(R).
\tag{7}
\]
仅令节点 rate 为 ER 会漏协方差和奖励方差。它不能自动代表随机即时奖惩。随机成本/奖励需同一联合 law、适当的 payoff 域和额外 edge-reward 接口，本次明确不扩大到该模型。

r 可以依赖当前观测状态、控制和 θ；“当前条件下确定”不等于“对 θ 固定”。输入函数是否非预见、是否把终端质量信息提前泄漏进当前奖励，须由实际建图/数据合同保证，梯度接口不能独自证明。

## 7. 固定小菜单与结论界限

FIXED_MENU.json 冻结8个准入案例、5个拒绝案例，以及仅对共享单参数案例的2个预先规定中心差分 probe。没有训练步骤、搜索、随机 seed、profile 学习或旧实验重跑。共15个图请求；计数是后续实现应满足的菜单，当前没有实际调用。

正案例包括 rate=0/正/负、一个可精确设根的 cubic 节点、带重复 child 与不可达 reward 的 DAG、h=0、上下域边界。拒绝案例包括低/高 RHS、NaN、+Infinity 和 rate 行数错误。解析期望不是观察结果；其中 θ 中心差分只检查函数实现的一阶诊断，不提供全局训练保证。

该扩展补全“固定图里节点奖励可依赖同一 θ”的梯度接口，不证明真实多模态模型、连续时间一致性、quality constraints、实际 HIA 执行或全局最优。后续若实现，必须另冻结源、实际 budget/输入与唯一 ROOT 启动合同。
