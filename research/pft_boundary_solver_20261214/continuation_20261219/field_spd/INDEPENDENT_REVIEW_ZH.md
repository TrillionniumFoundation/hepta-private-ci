# Field-space SPD 数值桥独立审阅

日期：2026-12-19（America/New_York）

## 结论与审阅范围

本轮审阅认为，冻结版本在明确的有限维二次控制问题，以及现有 exact_tree 的 E=I、恒定 target 回放范围内，数学结构与数值接受逻辑一致，可以进行冻结云端确认。审阅发现并复现的一项实质问题已修复：有限输入可能使 backward value 溢出，但旧实现仍返回带 accepted 诊断的设计。修复后两个独立复现均正确拒绝。

本结论针对 Python/NumPy 参考实现。它不构成 HIA 原生执行、真实多机通信、端到端模型训练提速或新模型质量改进的结果。runner 已明确这些范围。

## 冻结身份

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| field_spd.py | 9940 | 8560bc632667061bf0fcd309a0179568d7c5809496a7f33def31f46a1c8a7bcc |
| run_archive.py | 8351 | 4be7e03c8970d2de649b2a48726aa6552b1102346e606413e72dc1bb431a5aa4 |
| test_field_spd.py | 6257 | 31862f91665a0df03b565d78d3f033368d72462a5ffd01c3ebb91e21a8e8e6f4 |

上述身份由审阅者直接读取本地文件计算，并与父任务冻结身份一致。审阅者未修改实现或测试文件。

## 1. 核心动作公式

原问题为
\[
\min_u\ \tfrac a2\|u\|^2+q^\top Du+\tfrac12(Du)^\top P(Du),
\qquad a>0,\quad P\succeq0.
\]
设所有 owner 的列块拼为 \(D\)，
\[
DD^\top=U\Lambda U^\top,\quad
R=U\Lambda^{1/2},\quad X=U\Lambda^{-1/2},\quad V=D^\top X.
\]
若保留全部正特征方向，则 \(V^\top V=I\)。动作写为 \(u=Vt+w\)，\(w\in\ker D\)；最优 \(w=0\)。因此
\[
S=aI+R^\top PR\succ0,\qquad
u^*=-D^\top X S^{-1}R^\top q.
\]
field_actions 实现此式：各节点 Gram 求和、对称小系统 Cholesky 求解，再返回局部动作。它允许 singular P 和任意 q，包括 \(q=Pc+\ell\) 中 \(\ell\) 不在 Range(P) 的情形。

独立手算/执行核对：

- P=0、D=[2]、q=[3]、a=0.3，返回 u=-20，符合原一阶条件。
- P=diag(1,0)、D=(1,1)ᵀ、q=(0,3)ᵀ、a=0.5，返回 u=-2；零曲率方向的线性项没有被丢掉。
- 对 D=diag(1,1e-8) 的重要截断方向，原方程 residual 使候选正确拒绝。

## 2. 截断与每个 RHS 的接受条件

实现未把谱截断视为自动正确，而是使用未截断 owner blocks 重新计算
\[
g=a\widetilde u+D^\top(q+PD\widetilde u).
\]
它同时要求每个 RHS 的相对梯度误差与动作误差界通过，避免一个大 RHS 掩盖另一列。

对精确 PSD P，Hessian 下界为 a。代码对容差内的小负曲率使用
\[
\underline\lambda=a+\min(0,\lambda_{\min}(P))\lambda_{\max}(DD^\top)
\]
并要求其为正。由
\[
g=(aI+D^\top PD)(\widetilde u-u^*)
\]
得到
\[
\|\widetilde u-u^*\|\le\|g\|/\underline\lambda,\qquad
f(\widetilde u)-f(u^*)\le\|g\|^2/(2\underline\lambda).
\]
这与诊断计算一致。特征值及 residual 均由浮点计算得到；实现已明确其为数值诊断，不是区间算术包围界。

relative_action_error_bound 的分母是候选范数 \(\|\widetilde u\|\)。若该指标不超过 \(\varepsilon<1\)，则相对于真解的误差至多 \(\varepsilon/(1-\varepsilon)\)。最终报告应保持这个归一化含义。

_column_norm 使用每列最大绝对值缩放后计算范数，避免直接平方造成的常见下溢。独立核对 zero、(1e-200,1e-200) 和 (1e308,0) 三列，返回 0、1.414213562373095e-200 和 1e308，符合稳定参考。真正超出可表示范围的范数会触发有限性拒绝。

## 3. 完整 backward value 与原 noise 常数

令 \(u=-Ky+v\)、\(A_c=F-DK\)、\(b_c=c+Dv\)，当前实现使用已实现策略的闭环 value 递推：
\[
P_k=hI+A_c^\top P_{k+1}A_c+h\lambda K^\top K,
\]
\[
\ell_k=-ht+A_c^\top(P_{k+1}b_c+\ell_{k+1})-h\lambda K^\top v,
\]
\[
\gamma_k=\gamma_{k+1}+\tfrac h2\|t\|^2+
\tfrac12b_c^\top P_{k+1}b_c+\ell_{k+1}^\top b_c+
\tfrac12\operatorname{tr}(P_{k+1}Q_k)+
\tfrac{h\lambda}{2}\|v\|^2.
\]

这些等式来自把策略代入单步 Bellman expectation，包含 drift、affine value 和原来的 noise trace 常数。即使小系统给出有限容差内的近似 gain，这些递推仍评估实际采用的策略；无需错误地假设每个近似 gain 都严格满足全空间最优条件。精确最优时，它们与 canonical Schur-complement 递推一致。

当前 API 支持全状态跟踪 E=I 和恒定 target，足够本轮 field2 archive。原论文 momentum field4 的 observed selector E=[I,0] 及 time-varying target 不属于当前 API 覆盖范围。

## 4. 发现并闭合的问题

旧版本没有检查最终 backward arrays 的有限性。独立复现均采用 n=r=m=1、D=0、h=lambda=1：

| 输入 | 旧行为 | 冻结版本 |
|---|---|---|
| F=0，target=1e308 | constant 含 inf，仍返回 accepted stage | NumericalRejection：nonfinite terminal value |
| F=1e155，target=0 | P 含 inf，仍返回 accepted stage | NumericalRejection：nonfinite backward value at step 0 |

冻结版本增加 terminal value 和每个完整 backward step 的 P/ell/constant/K/v 有限性检查；审阅者重新执行两个原复现，确认均拒绝。新增测试也覆盖这两项。父任务另报告冻结九项 unittest 全部通过；审阅者未重复整套执行，以免把重复检查计为额外独立实验。

## 5. Canonical B lift 的严格等价

对 exact_tree 每一步，
\[
B=J_{k+1}^\top(J_{k+1}J_{k+1}^\top)^{-1/2},\qquad B^\top B=I_2,
\]
\[
D_{\rm small}=h(J_{k+1}J_{k+1}^\top)^{1/2},
\quad
D_{\rm full}=D_{\rm small}B^\top=hJ_{k+1}.
\]
全 116 维动作分解为 \(Ba+u_\perp\)。正交分量不影响场，并增加努力，因此全空间最优为
\[
K_{\rm full}=BK_{\rm small},\qquad
v_{\rm full}=Bv_{\rm small}.
\]
P、ell 和 constant 完全相同。各步 B 改变不影响此论证，因为每一步动作分别选择。

run_archive 先检查 \(B^\top B\approx I\) 和 \(D_{\rm small}B^\top\approx hJ\)，再与保存的 lifted policy 及独立 116-square dense recursion 比较。该构造没有把 116 参数实验冒称全预训练 backbone 训练。

## 6. Runner 与来源绑定

已读最新 runner，确认：

- 主入口先校验整个数组 payload 的固定字节身份，再逐数组校验 shape、dtype 解码后的 C-order 字节身份和有限性。
- 锁定 manuscript commit、step、effort、horizon 和 target。
- 所有 difference 比较先要求 shape 相同，避免广播掩盖错配。
- 结果包含 protocol SHA 和三份本次实现/测试源 SHA；paper source commit 与本轮 solver 身份明确区分。
- 两个数据案例、五步、四种 owner partitions 对应 40 个 stage solve、每步三个 RHS；这是十个独立 archive stage 的重复分片验证，不是 40 条训练路径。
- timings 标为单次观察，scope 不作训练提速、真实多节点执行或模型质量提升声明。
- 原始私有数组不进入公开汇总结果。

本次独立审阅没有执行云端确认，也未重新运行模型训练；云端结果须绑定上述冻结版本后单独验收。

