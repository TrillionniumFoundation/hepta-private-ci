# PRICE 权重编辑如何传到 ACT：可证明的保护条件

## 1. 绑定实际计算图

本推导绑定 Laya `common.py` 的 SHA256 `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f`，以及 Pocket4 `resident_model.py` 的 `5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb`。前者在 PRICE logits 后执行 softmax，再把四项统计拼到固定 pooled 表示；后者的 ACT2 是冻结 base linear 加一个只作用于前 64 个输入的 rank-one 更新。此次只是源码与数学推导，没有读取新样本、拟合参数或重新执行模型。

原 72 行的七个选项都合法。因此固定 n=k=7，pooled、ACT0、ACT2 及全部 bias 不变，只研究 PRICE 编辑的传播。四项统计为

\[
f(p)=(p_{(1)},p_{(1)}-p_{(2)},H_\epsilon(p)/\log7,7/255),
\quad H_\epsilon(p)=-\sum_{i=1}^7p_i\log\max(p_i,\epsilon).
\]

括号下标表示降序统计。epsilon 是源码 `1e-9` 的固定标量解释；字面实数及其 F32 原字都满足 `2^-30 <= epsilon < exp(-1)`。实际 ROCm 运算误差必须另行绑定。`logits.detach()` 阻断反向梯度，**不会阻断前向依赖**；旧 `act2_input` 不是 PRICE 编辑后的不变量。

来源：[固定 Laya 源码](https://github.com/NandhaKishorM/laya/blob/a4a8921afebfd852bba0000475cfb6ab737a124c/laya/common.py)。Pocket4 的源码身份、适配器版本与 tap 边界另见已发布 `wsp_laya_module_mapping_20261225_7b12`；本推导不把它映射为 E6 的 Call/Put 模型。

## 2. 消去共同 logit 平移

设编辑前后 logits 为 z、z'，delta=z'-z，定义

\[
\omega=\max_i\delta_i-\min_i\delta_i\ge0.
\]

实数 softmax 对共同平移不变；任意大但完全相同的平移对应 omega=0。

**命题 1。** 对 p=softmax(z)、q=softmax(z')，

\[
T=\tfrac12\|p-q\|_1\le\tanh(\omega/4)\le\min(1,\omega/4).
\]

第一条是该振幅类的锐界。令 `r_i=exp(delta_i-min(delta))`、R=exp(omega)、Z=sum(p_i r_i)，则 `1<=r_i<=R` 且 `q_i=p_i r_i/Z`。对固定 Z，凸函数 `abs(r-Z)` 位于两端弦线之下，故

\[
\mathbb E_p|r-Z|\le {2(R-Z)(Z-1)\over R-1},\qquad
T\le{(R-Z)(Z-1)\over Z(R-1)}.
\]

右边在 Z=sqrt(R) 最大，值为 `(sqrt(R)-1)/(sqrt(R)+1)`。令 r 只取 1、R，并赋予使均值等于 sqrt(R) 的两组概率即可达到。R=1 时直接 T=0；再用 `tanh(x)<=x` 得线性界。

保存的 F32 logits 可按原字的精确有理数计算 omega。这只把原字作为下游实数函数的输入，不自动证明机器 softmax 误差为零。

## 3. 置信统计的扰动

令 t=tanh(omega/4)。单坐标概率差不超过总变差 T；排序后的第 j 个数对无穷范数是 1-Lipschitz。因此

\[
|\Delta f_0|\le t,\quad |\Delta f_1|\le\min(1,2t),\quad \Delta f_3=0.
\]

对未截断的 Shannon 熵 H，取边缘为 p、q 的最大耦合 X、Y，满足 `Pr(X!=Y)=T`。用错误指示分解条件熵得

\[
H(X)-H(Y)\le H(X|Y)\le h_2(T)+T\log6.
\]

交换 X、Y 得绝对值界。只知道 T<=t 时，令 `t_*=min(t,6/7)`，取 `h_2(t_*)+t_*log6`；该函数在 [0,6/7] 单调递增，最大为 log7。

源码 clamp 带来的误差为

\[
E(p)=H(p)-H_\epsilon(p)
=\sum_{p_i<\epsilon}p_i\log(\epsilon/p_i),\quad 0\le E(p)\le7\epsilon/e.
\]

每项在 `p_i=epsilon/e` 达到最大。两次误差位于同一区间，故其差的绝对值至多 `7 epsilon/e`，无需再乘 2。分段函数 `-x log(max(x,epsilon))` 的两侧导数绝对值均不超过 `-log(epsilon)`。于是

\[
|\Delta f_2|\le e(\omega):=
\min\left\{1,
{h_2(t_*)+t_*\log6+7\epsilon/e\over\log7},
{-2\log\epsilon\over\log7}t\right\}.
\]

末项使 omega=0 时的界精确为零。epsilon>=2^-30、log2<7/10 给 `-log(epsilon)<21`，而 log7>1。因此以下完全有理的上界也成立：

\[
B_0=\min(1,\omega/4),\quad B_1=\min(1,\omega/2),
\quad B_2=\min(1,21\omega/2),\quad B_3=0.
\]

`log2<7/10` 可由 exp(7/10) 的前六个正 Taylor 项之和大于 2 证明；`log7>1` 来自 e<3<7。这个界较松，但不依赖宿主 exp、log、sqrt 的数值精度，适合整数 HIA 预筛选。

## 4. ACT 动作间隔

把 ACT0 写为 `a=U_pool pooled+U_conf f+b0`，GELU 为 `g(x)=x Phi(x)`。固定 ACT2 两行的实数有效差向量为 v、bias 差为 b，则

\[
m=f_{ACT}(z)_0-f_{ACT}(z)_1=v^Tg(a)+b,
\quad v_i=W_{base,0i}-W_{base,1i}+\mathbf1_{i<64}(B_0-B_1)A_i.
\]

此处 ACT2 因子 B 的分量与前节统计界 B_j 是不同对象。代码按独立命名保存。有效差使用 base 与两个因子的原字实数含义，不用已舍入 `full_effective_weight()` 代替未合并前向的全部算术。

由于 `g'(x)=Phi(x)+x phi(x)`，且 `abs(x phi(x))<=1/sqrt(2 pi e)<1/4`，GELU 在实数上为 5/4-Lipschitz。后一个严格界来自 pi>3、e>8/3，无需拟合导数最大值。定义

\[
c_j=\sum_{i=1}^{256}|v_i U_{conf,ij}|\quad(j=0,1,2),
\]

逐层应用三角不等式得到

\[
|m'-m|\le {5\over4}(c_0B_0+c_1B_1+c_2B_2)=:D(\omega).
\]

若 `abs(m)>D(omega)`，原 ACT/ESCALATE 严格胜者保持；等号或零间隔不给严格保持结论。也可用更紧的 t、e 替换有理界，但须对额外数值计算作向外误差控制。

若同时修改 ACT2，还须增加

\[
\sum_i|\Delta v_i|\left(|g(a_i)|+{5\over4}|\Delta a_i|\right)+|\Delta b|.
\]

不加这一项便不能把 PRICE-only 结论用于六个因子同时修改。ACT0、pooled 或 mask 变化也超出该冻结范围。

### 实数命题与实际后端

保存的机器间隔为 m_bar、m'_bar；实数函数从对应机器 PRICE logits 出发得到 m、m'。只有另有可靠界 `abs(m_bar-m)<=eta0`、`abs(m'_bar-m')<=eta1` 时，才能由

\[
|\bar m|>D(\omega)+\eta_0+\eta_1
\]

推出机器严格胜者保持。原 no-op 的 432 个逐字相等检查，不能替代编辑候选的 eta 界；几次经验误差的最大值也不是全输入误差证明。缺少 eta 时，代码明确保持“机器稳定性未建立”，仍需原 ROCm 完整头实测。误差数值由调用者提供，不意味着其来源已由本函数验证。

## 5. 预测类别保持不足：结构反例

取七个合法 logits `z=(log6,0,0,0,0,0,0)`，改为 `z'=2z`。PRICE 严格胜者都是第一个选项，但最大概率从 1/2 变为 6/7。在相同 ACT 结构中，仅让一个隐藏单元读取 top1、bias=-2/3，输出 `(GELU(top1-2/3),0)`。GELU 与输入同号，所以编辑前是 ESCALATE、编辑后是 ACT。

这是解析结构反例，不是 Pocket4 参数的测量，没有修改其标签。它证明 PRICE argmax 保持、PRICE 分布保持、ACT argmax 保持是三个不同性质；第一个性质的软保护不蕴含后两个。

## 6. 保护子空间与父中心预算

固定 scorer3 的输入、bias 和 B，只修改有效行 w。对每条受保护输入选择固定参考选项 r，把六个 `h_j-h_r` 叠为矩阵 P。若相对 current 实数行的修改 delta 满足 `P delta=0`，七个 logits 只发生共同平移，故实数 softmax、置信统计与冻结 ACT 尾部都保持。

40 条保护输入至多给出 240 行，所以 768 维末层行空间的精确 nullspace 至少 528 维。这只是维数事实，不保证目标修复或原预算内可行。

设 N 为这个 nullspace 的正交投影，d=w_current-w_parent，父中心预算为 `norm(d+delta)<=R`。对 delta 属于 range(N)，

\[
\|d+\delta\|^2=\|(I-N)d\|^2+\|Nd+\delta\|^2.
\]

因此保护域与父预算球相交，当且仅当 `R^2>=norm((I-N)d)^2`。可用 `v=Nd+delta`，在 nullspace 中对半径平方 `R^2-norm((I-N)d)^2` 求同一凸二次问题，再重构 delta。父中心没有换成 current；若条件不成立，应记录此域不可行。

这可支撑无梯度线性求解与同约束强投影梯度的比较。数值秩、近似投影、F32 存储、未合并 ROCm 运算仍会产生残差；用向外 omega 界及完整头实测验证，不把近似 `P delta≈0` 写成概率逐字保持。当前 matched 实验仍使用已约定的单一 soft-protection LS 目标和共同硬验收；本推导不新增候选菜单。

## 7. 交付状态

`real_bound.py` 提供纯 Fraction 的有理界、实数 rank-one 系数和后端误差入口。它不执行模型、修改权重或调用求解器，不把条件结论直接升级为运行权限。此版本没有实际 checkpoint 系数测量、质量结果或 HIA native 执行结果；这些工作须在具体 source/input/factor 身份绑定后另行冻结。
