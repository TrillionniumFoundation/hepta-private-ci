# Distinct-index 多项式均值及梯度估计核

该 NumPy/CPU/float64 工程核处理固定多项式 `psi(mu)=sum(c[k]*mu**k)`，其中 `mu=E[Y]`。
它返回 `psi(E[Y])` 的无偏估计及相应均值梯度估计，不是 `E[psi(Y)]`。
它不是新 Bellman solver，不读取已有科学 cohort，不运行训练或随机抽样。

## 条件与构造

输入是 M 个跨索引 IID 的 pair `(Y_i,G_i)`，`Y_i` 为标量，`G_i` 为 P 维向量，满足
`E[G_i]=gradient_theta E[Y_i]`。同一 pair 内 Y 和 G 可以相关。
代码不能检验 IID、条件独立或无偏性；这些是调用者必须满足的统计条件。
固定 d 阶要求 `M>=max(1,d)`；coefficients 包括零阶项，末尾零仍计入声明阶数。

令 `E_k=sum_{|I|=k} product_{i in I} Y_i`，
`D_k=sum_{|I|=k} sum_{j in I} G_j product_{i in I,j!=i}Y_i`。
每一项没有同索引的 `Y_j*G_j`，所以跨 pair 独立即可推出
`E[E_k/C(M,k)]=mu**k`、`E[D_k/C(M,k)]=k*mu**(k-1)*E[G]`。
各自一阶绝对矩有限足够上述期望存在；各自二阶矩有限保证固定阶 kernel 方差有限。

实现采用等价的已归一递推，以免先构造巨大二项式系数。加入第 n 个 pair 时，降序更新 k：

```text
U_k <- ((n-k)/n)*U_k + (k/n)*Y_n*U_{k-1}
H_k <- ((n-k)/n)*H_k + (k/n)*(G_n*U_{k-1}+Y_n*H_{k-1})
```

实际代码先更新 H 再更新 U，且 k 降序，读取的 k-1 均为前 n-1 状态。
初值 U_0=1、H_0=0，其余为零；最终 value=sum(c_k U_k)、gradient=sum(c_k H_k)。
时间 O(M d P)、额外工作内存 O(d P)。返回各阶 moments 和 moment_gradients。
系数若依赖参数，调用方还须加上 `sum(gradient c_k * U_k)`；当前 API 不包含该项。

## 使用边界

无偏性是上述前提下的精确算术结论；实际 float64 有舍入误差，检测到的溢出、下溢及非有限值明确拒绝。
拒绝一个 batch 不允许静默丢弃后重采样并继续声称无偏；此时应重新评估数值域和统计协议。
高阶、重尾、极小有效样本量都可能造成高方差；本核没有提供置信区间或方差下降保证。
以固定多项式近似非多项式 NDU aggregator 时仍有多项式近似误差。

若输入 G 自身来自有限样本有偏的 entropic ratio，该偏差不会被本核自动消除。
`E[psi(V_child)]` 的嵌套求值只能在所需的 **conditional child-mean** 层使用本构造；
各 child pair/branch 必须满足给定父状态后的条件 IID，不能复用同一随机分支冒充独立样本。
本核不会把 `E psi` 和 `psi E` 互换，也没有证明任意多步自适应生成过程的全局无偏性。

## 工程验证

```bash
python -B verify_polynomial_moments.py --output verification.json
```

验证包括二/三阶 Bernoulli 完整有限枚举和同 pair 相关的 score 梯度，独立的 ordered-permutation
有理数 oracle，三个参数的完整概率枚举，常数/仿射/单 pair，shape/非有限/阶数准入，及浮点范围拒绝。
统计枚举权重为 Fraction 精确概率，kernel 是真实 float64 运行；二者误差明确记录。
只有成功运行后的 verification.json 及其两份源 SHA256 才构成工程通过证据。
其中 scientific_trial=false、training_updates=0、random_draws=0；不构成多模态质量、OOD 或科学训练成果。
