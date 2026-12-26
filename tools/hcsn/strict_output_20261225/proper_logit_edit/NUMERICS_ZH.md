# Newton 损失差与实际数值核查

开发检查暴露了一个实际失败：在接近内层最优解时，Newton要求的下降约为 $10^{-18}$，而损失本身约为1。直接用两个FP64损失相减，会把下降舍入为0或错误符号，使Armijo回溯耗尽。仅停止这类小步虽然避免报错，却让外层目标gap停在预定精度之上。两次失败源码和日志保存在 `evidence/development_*`。

最终实现计算实际损失差。令系数增量为 $E$，logits增量为 $D=SE$，当前 $q=\operatorname{softmax}(Z)$。真实数下

$$G(A+E;p)-G(A;p)
=\langle\nabla G(A;p),E\rangle+\lambda\|E\|_F^2/2+
\sum_i\left[\log\sum_jq_{ij}e^{D_{ij}}-\sum_jq_{ij}D_{ij}\right].$$

为避免括号内一阶项相消，定义

$$a_i=\sum_jq_{ij}(\operatorname{expm1}(D_{ij})-D_{ij}),\qquad
u_i=\sum_jq_{ij}D_{ij}+a_i.$$

则括号为 $a_i+[\log(1+u_i)-u_i]$。两个余项在绝对值小于 $10^{-4}$ 时采用六阶展开，在其余小步区间使用 `expm1` / `log1p`。较大logits变化使用通常的稳定log-sum-exp差。Armijo仍比较实际目标变化与 $10^{-4}\alpha\langle g,d\rangle$，未放宽原验收gap。

`check_stable.py` 用80位计算独立核查 $10^{-3},10^{-6},10^{-9},10^{-12}$ 四个步长。最后一个步长的参考损失差为约 $4.998058\times10^{-25}$；稳定公式误差 $7.12\times10^{-30}$，直接损失相减的误差约 $4.44\times10^{-16}$。这是声明数值样本的核查，不是所有FP64输入的误差定理。

`check.py` 另外完成8个独立全权重空间epigraph/SLSQP问题比较，最优目标最大差 $3.49\times10^{-9}$。解析梯度和Hessian与五点有限差分最大误差分别为 $2.27\times10^{-12}$ 与 $1.26\times10^{-12}$；测试Hessian最小特征值为0.4，与ridge一致。还覆盖完全保护时零可达秩、明确外层预算耗尽，以及执行了真实oracle计算后故意报错时的成本保留。

独立稳定性检查曾错误要求“有限精度近似驻点上的微小步必然上升且普通相减必然等于0”。该断言已改为与高精度真实差值比较；原断言错误记录在 `STABLE_CHECKS.json`。数值gap可能出现机器舍入量级的微小负值，原值如实保存，不把它包装为严格区间上下界。
