# 条件 GELU 电路的直接写入与保护误差

本轮锁定 WeightCode 仓库 `1f44b6601aeb2d0ec9925ca657f2b51bed5e1c0b`，核验 Git blob 后执行 ViT-Lite 模板原 `_gelu` 片段。该实现采用 tanh 近似 GELU，内部 F64、最终 logits 转 F32；原机制分析门高 K=3。来源：[论文 v2](https://arxiv.org/html/2611.25476v2)、[机制分析](https://github.com/Gen-Verse/Weight-Intelligence/blob/1f44b6601aeb2d0ec9925ca657f2b51bed5e1c0b/scripts/e11/e11_mech.py)、[前向模板](https://github.com/Gen-Verse/Weight-Intelligence/blob/1f44b6601aeb2d0ec9925ca657f2b51bed5e1c0b/weightcode/models/templates/forward_vitlite.py.tmpl)。

这是合成电路机制复现，没有执行作者 checkpoint、ImageNet 或完整 gate3_lower 程序，不复现论文准确率。另以 erf GELU 区分对照。

## 观察结果

27,001 个固定标量网格点的归一化门观测范围如下；它不是全局极值证明。

| 激活 | 最小值 | 最大值 |
|---|---:|---:|
| 作者 tanh GELU | −0.05660827 | 1.05660827 |
| erf GELU | −0.05654785 | 1.05654785 |

因此两 GELU 之差不是严格 [0,1] 开关。作者经验收益不要求它严格等于开关，但保护输入上的小激活不能等同输出逐字不变。

两种激活各构造一个 5→8→3 MLP，各用64个保护输入与64个受影响输入，并作F32回放。共12次批量完整前向、768条合成求值；训练更新、实际checkpoint调用均为0。下式的F64回放差最大1.11e−16；两例均保留64/64保护赢家并通过间隔界。这是机制资格，不是泛化率。

## 完整写入残差

设 F(z)=W₂G(W₁z+b₁)+b₂，选择两个旧单元I。令 a=k(dᵀz−t)，两行W₁写为kd，两个b₁为−kt、−kt−K，两列W₂为−v/K、v/K。再将b₂加上旧W₂,I μ，μ为保护输入的旧激活均值。则

\[
g(a)=G(a)-G(a-K),\qquad
F_{new}-F_{old}=-W_{2,I}(h_I-\mu)-v g(a)/K.
\]

第一项是腾出旧单元的代价。均值补偿只使该项在计算μ的样本上平均为零，不消除逐输入残差，也不保证后续非线性后的均值不变。

## 实数尾界及推导

对erf GELU，Mills不等式给 xΦ(−x)≤φ(x)。若a≤−m或a≥K+m，m≥1，则分别有 |g(a)|≤Bₑ、|g(a)−K|≤Bₑ，其中

\[
B_e(m,K)=\phi(m)+\phi(m+K).
\]

对tanh近似，令c=√(2/π)、b=.044715。x≥0时

\[
|G(-x)|=x/[1+e^{2c(x+bx^3)}]\le x e^{-2c(x+bx^3)}.
\]

右侧对数导数1/x−2c(1+3bx²)在x≥1为负，故同样区域可用

\[
B_t(m,K)=m e^{-2c(m+bm^3)}+(m+K)e^{-2c(m+K+b(m+K)^3)}.
\]

右尾还利用G(x)=x+G(−x)。K=3时：

| m | Bₜ | Bₑ |
|---:|---:|---:|
| 1 | .1888595 | .2421046 |
| 2 | .04645716 | .05399245 |
| 4 | .00007024718 | .0001338302 |
| 6 | 8.439647e−11 | 6.075883e−9 |

尚未除K。上述是实数界。网格检查不替代证明；F64比较容差4e−14。m=6的tanh观测比浮点计算的界大约2.28e−17，保留为舍入差，不能称严格浮点包络。两例F32/F64保护输出最大差约3.17e−8、2.96e−8。

## 决策保留及适用范围

保护区域每个输出j的实数扰动上界是

\[
\epsilon_j(z)=\sum_{i\in I}|W_{2,ji}|\,|h_i(z)-\mu_i|+|v_j|B(m,K)/K.
\]

若这就是最终logits，父赢家间隔M(z)>2maxⱼεⱼ足以保留赢家；逐对可用εwinner+εcompetitor。存在后续网络时必须继续传播误差或走完整原路径。作者tanh合成例保护最大扰动9.50e−6、最大界1.36e−5；erf例约9.44e−6、1.77e−5。此处只对给定输入成立。

有限GELU/tanh网络在实数域解析；连通域上非零解析改动不能在非空开区域严格为零而另一处非零。有限保护点、只保留argmax、浮点饱和零、离散mask分段域不等于这个前提。它不阻止决策保护，但限定“精确不变”的范围。

Pocket4目前只开放受mask/rank约束的A/B因子，不能直接执行此构造的b₁、b₂修改。两个行增量秩至多二；与须保留的原四行LoRA更新合并后仍需检查完整适配矩阵的秩。斜率也消耗范数：合成例W₁相对修改约4.82、W₂约.158，少量单元不等于小范数；这些数不估计Pocket4所需预算。

使用已有偏置差、常数特征或扩大参数域均需新合同和消融。HIA应显式登记激活类型、可编辑偏置、完整rank、误差传播与原后端验收，不能因公式成立跳过准入。

复跑（输出须不存在）：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python qualify_gelu_gate.py \
  --author-template PATH_TO_PINNED/weightcode/models/templates/forward_vitlite.py.tmpl \
  --output NEW_RESULT.json
```

全部源身份、点值、范数与界在 `GELU_GATE_MECHANISM.json`。本轮不提供真实模型质量提升结论。
