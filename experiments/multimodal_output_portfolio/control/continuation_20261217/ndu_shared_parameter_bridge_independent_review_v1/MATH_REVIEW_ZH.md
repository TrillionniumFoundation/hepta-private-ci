# 有限 DAG 递归 NDU 的共享参数梯度：独立静态公式核对

状态：纯数学/接口范围审阅，尚未读取 ROOT 新 neural_ndu_bridge.py 的完整字节，不是该源码的验收结论。环境离线期间不执行模型、NumPy、Torch、AST、compile 或候选 import；没有新科学结果。

## 1. 局部递推与两个不同输入导数

固定拓扑、节点 profile 和节点/边的输出排列。某节点的实际非负 raw weights 为 \(w_i\)，\(Z=\sum_iw_i>0,\ p_i=w_i/Z\)，child 值为 \(x_i\)。令
\[
\mu=\sum_i p_i x_i,\quad s^2=\sum_i p_i(x_i-\mu)^2,\quad
F(U)=aU+bU^3=\mu-\alpha s^2,\quad D=a+3bU^2>0.
\]
则
\[
\frac{\partial U}{\partial x_i}
=\frac{p_i[1-2\alpha(x_i-\mu)]}{D},
\qquad
\frac{\partial U}{\partial w_i}
=\frac{A_i}{ZD},
\]
\[
A_i=(x_i-\mu)-\alpha[(x_i-\mu)^2-s^2].
\tag{1}
\]
证明：在 probability simplex 上取 mean–variance 的微分，随后乘 normalization Jacobian
\(\partial p_j/\partial w_i=(\delta_{ij}-p_j)/Z\)，并除以 F'(U)。中心化恒等式 \(\sum_i p_iA_i=0\) 直接给出 (1)。

若普通 logits z 满足 \(p=\mathrm{softmax}(z)\)，则
\[
\partial U/\partial z_i=p_iA_i/D.
\]
但 raw-weight 梯度与 logit 梯度不是同一数组：前者含 \(1/Z\)，后者含 \(p_i\)。接口名和返回排列必须明确，避免在第二次链式相乘时再次或漏掉 normalization。

## 2. floor-mixture 不能直接套普通 logit 公式

设 K 动作，\(\epsilon\ge0,\ c=1-K\epsilon>0\)，实际分布
\(q_i=\epsilon+c p_i,\ p=\mathrm{softmax}(z)\)。
mean/variance 和 \(A_i^q\) 必须用实际 q 计算。其 logits 导数为
\[
\frac{\partial U}{\partial z_i}
=\frac{c p_i}{D}\left(A_i^q-\sum_jp_jA_j^q\right).
\tag{2}
\]
\(\sum_jq_jA_j^q=0\) 不推出 \(\sum_jp_jA_j^q=0\)。因此 \(q_iA_i^q/D\) 和 \(cp_iA_i^q/D\) 一般都错误。安全接口是返回相对于真实 raw q 的梯度，然后把 q 对同一 θ 的 Jacobian 一次性收缩。若 q 的和严格为1，raw normalization 的 Z=1，但仍须走实际 q(θ) 的导数。

原五动作 \(q_i=(1+11p_i)/16\) 对应 \(\epsilon=1/16,\ c=11/16\)。如果上游还有 \(z=1.5\tanh(\ell_\theta)\)，另乘 \(1.5[1-\tanh^2(\ell_\theta)]\) 和真实共享 affine/encoder Jacobian；不能用 q ratio 替代这些链。

## 3. 全 DAG 的共享 θ 收缩

令 \(\lambda_n=\partial J/\partial U_n\) 为按所有父路径累加后的节点 adjoint。每条边的 raw-weight cotangent 为
\(\lambda_n A_{n,i}/(Z_nD_n)\)，child cotangent 按 (1) 第一式累加。相同 child 有多个父节点或同一父节点的多条边时，所有项必须相加，不能后写覆盖。

若全部参数依赖只通过 terminal outputs \(t_j(\theta)\) 和 raw weights \(w_e(\theta)\)，拓扑及 profiles 固定，则
\[
\nabla_\theta J
=\sum_j\frac{\partial J}{\partial t_j}\nabla_\theta t_j
+\sum_e\frac{\partial J}{\partial w_e}\nabla_\theta w_e.
\tag{3}
\]
两类 Jacobian 的列必须是同一 θ 的同一排列；不同节点不能各自拥有未声明的参数副本。encoder 初值、flow 状态、decoder 和 policy 若共同生成这些 outputs，其依赖都应已在该原计算图的 Jacobian/VJP 中。这个收缩不证明上游 Jacobian 真实正确，也不证明状态/目录充分性。

若 \(\alpha,a,b,r\) 或其他 profile/reward 参数依赖 θ，仅输出 terminal/weight 两类梯度会漏项；要么明确这些参数固定，要么也传入对应 cotangent/Jacobian。固定 dataset 样本或节点标签不等于所有 θ 依赖已覆盖。

## 4. 适用域、零权重和拓扑

固定 \(Z>0,D>0\) 时上述局部解析函数可微。若某 \(w_i=0\)，对该 child value 的导数为0，但该 raw weight 的导数一般非零：增加一个此前零概率分支可以改变值。它在非负可行域边界上是右方向导数；双侧有限差分若跨负权重并被 validator 拒绝，不是导数公式失败，应使用正确单侧或邻近内部验证。

全零权重、归一分母为0、非法 inverse 支或超出约定 profile 域不在接口内。若 mask/top-k/STOP/dropout/量化改变拓扑或离散边集合，固定 DAG 的导数不能自动解释跨切换点的 derivative。若通过平滑固定维度概率表达这些动作，应把真实 probability/weight chain 纳入 (3)。

DAG 合并还要求节点确实表示同一个 continuation law 与 profile；不同公共历史只因数值相同而临时合并，可能改变原模型的条件分组语义。梯度代数正确不验证该建图映射。

## 5. 一阶 Torch wrapper 的限制

若 forward 经 NumPy/CPU 求值，backward 返回缓存的 terminal/weight cotangents 乘上游 scalar seed，可提供这两个输入的第一阶 VJP。forward detach 本身不阻止自定义 backward 的一阶链，但缓存数值一般没有建立梯度的梯度图。

应显式拒绝或标注 double backward、Hessian、JVP/vmap/动态图拓扑等未实现能力；不能仅因一次 torch.autograd.grad 成功而声称高阶正确。若支持多个 dtype/device/shape，需要分别保持输出、两个输入 cotangent 的 dtype/device/shape，并说明数值内核的精度。未安装 Torch 时 wrapper 必须保留未执行状态。

## 6. 诊断与训练结论的距离

固定24参数合成 fixture、多个独立参数 seed 的中心差分，可核 (3) 的排序/收缩和一阶数值正确性；DAG alias、零边界与 floor-mixture 错误链的反证有助于暴露接口误用。这些是功能诊断，不是多模态 benchmark、共享115参数实际训练、F32 deployment 或全局最优证书。

本记录只确认上述公式和必需的接口边界。实际源码的 shape、alias、dtype、profile 固定性、特殊情况和测试覆盖仍须在取得正常完整字节后逐条审阅。
