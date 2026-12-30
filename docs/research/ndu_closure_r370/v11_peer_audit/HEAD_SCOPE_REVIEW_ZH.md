# R370 v1.1：head 子空间与 shared-latent Hessian 的独立范围复核

本件是解析反例与边界审查，不是新科学运行。原 v1.1 菜单、源码和实际结果均不改动。

## 1. shared latent 的二阶项不能删除

对严格正的分量 q_h，令 tau_h=q_h/q、s_h=partial log q_h、T_h=partial² log q_h，则

q''/q = E_tau[T_h+s_h²]
       = E_tau[T_h] + Var_tau(s_h) + (E_tau s_h)²。

因此 mixture 的 log Hessian 包含 posterior score covariance。v1.1 的 C=17c/2 来自分量 T+s² 的绝对界，已覆盖该项；它不是只用 E_tau T，也不需要再错误乘 latent 数 K。

一个完全处于既有十 raw-logit 槽位内的反例：

- gate raw=(0,0)，故两 latent 权重各 1/2；
- 第二输出在两 latent 下 raw=(0,0)；
- 第一输出在 H=0 下 raw=(1/2+t,1)，在 H=1 下 raw=(1/2-t,1)；
- 考察第一输出指定 atom 的概率，另一输出固定 atom 概率只是常数因子。

令 p(t)=[1+(1/2+t)²]/[3+(1/2+t)²]。在 t=0：

p=5/13，p'=32/169，p''=576/2197。
两个分量 score 为 +/-32/65，分量 log Hessian 均为 1856/4225。
posterior score covariance 为 1024/4225，混合 score 为 0。
真实混合 log Hessian=q''/q=576/845。

删除 posterior covariance 会把真实值低估 1024/4225。这个反例是纸面推导，没有添加至冻结实验菜单，也没有运行新候选。

## 2. 90 维 head 界的精确对象

真实 native 源 hcsn_qvi.rs 的 90 个 readout 参数是 feature-major 权重 [76,156) 与 bias [156,166)。body step 只读 [0,76)，因此 head 没有回流到当前 native state。这一源事实由固定 blob 2494aed61430e9b3b712dd669d8b1e8de253cc67 对应完整源码提供；本轮保存审计没有重跑 native。

冻结每个输入的八维 feature f 后，十 logits 是 theta_head 的仿射函数，互不共享 head 参数，各输出块有 A A^T=c I，c=1+sum_j f_j²。对单位 head 方向，共同 latent 的每个 component 使用 gate 一对与两个 decoder 对，共六 raw 坐标，故

S²<=6c，T<=5c/2，|q''/q|<=17c/2。

固定 payoff 范围宽度 1、固定 delta=1、beta=1/8、head 无关费用，给出 L<=c*1173/256。只有另有可靠 c<=9 证书时才可写 10557/256。原生实数不变量中的 feature 范围不自动成为机器 f64 输出的精确证书；边界容差与累加舍入须另接。后继可把同次保存 f64 features 精确二进制实提升后直接计算 c。

该结论不是 166 维全 body Hessian，也不是训练参数经过 anchor/folding 后的 Hessian。若映射 p(theta) 非仿射或不同 head 槽共享参数，必须重新传播完整 Jacobian、二阶项和参数范数，不能沿用 A A^T=cI。

## 3. 冻结 payoff 与冻结 features 是实质前提

固定 q、取 U_theta=-theta²（theta 位于 [-1,1]），则 U 仍在 [-1,0]，但 J''=-2。若只因 q 不变而设 S=C=0，就会错误得出 J''=0。这说明“payoff 处处有界”不能替代“payoff 不依赖更新参数”，更不能删掉 recursive continuation 的导数。

取有界 feature f(theta)=tanh(M theta)，raw logit l(theta)=1+theta f(theta)。在 theta=0 有 l'=0、l''=2M。对 square-positive p(l)=(1+l²)/(3+l²)，p_l'(1)=1/4，故 p_theta''(0)=M/2。即使 feature 有界，忽略其参数反馈仍可任意低估二阶项。

同理，shared latent 的 gate、decoder、payoff、费用或状态使用共同参数时，必须保留全部对应导数；不能先在冻结点用 critic/feature 数值，再把它当整段真实导数。

## 4. 更新方向与目标聚合

固定 direction 的二阶界是对该曲线参数 t 的界；原 whole-curve 菜单中的 p'=1/16 不可直接当单位参数方向的 operator Hessian。转换时必须保留真实 direction 范数或完整更新向量。

六输入的目标若定义为 sum_x rho_x R(q_x,U_x)，rho_x 固定非负、和为 1，可逐输入取 Hessian 上界再加权或取最大值。它不是把输入与输出混合之后再计算一次 NDU；后者的方差含 between-input 均值项。

C04 的 portfolio 结论仅在该固定 law/payoff 合同内成立。beta=0 的不唯一、参数相关可行域、动态选择、STOP 切换、first-passage/reset、encoder 和 law credit 都没有被这次 finite audit 消除。

## 5. 与下一实际 head 更新的接口

后继应先冻结六输入、人工固定 payoff 标签、body 参数与 captured features，再使用实际更新前后 f64 head 参数的精确差。用真实 c_x 形成 operator L，用有理根式区间形成每坐标梯度误差，最后把 native logits 与精确仿射 logits 的两个端点偏差扣除。

这个接口要求单独的完整适用合同与实际保存产物；本件的 726 项通过不提前授予该资格。
