# 联合训练模型与输出组合时，风险约束也必须进入梯度

## 问题与局部定理

有限完整程序组合已有精确的原始/对偶求解器。训练 encoder、生成器或状态动力学时，模型参数 theta 不仅改变各程序的指数矩 C_k(theta)，也可能改变实际失败风险 r_jk(theta)。更新模型后重新求最优组合，其价值梯度包含风险约束的导数；只反传组合加权的 C_k 会漏项，甚至反转方向。

固定 eta>0、完整程序身份集合、公共初始状态与输入分布。encoder、selector、clock、推理、失败和终止成本均纳入完整收益 R。各程序遵循同一公共历史、共享参数及静态键约束，根部只随机选择一次完整程序身份：

```math
C_k(\theta)=\mathbb E_{P_{\theta,k}}e^{-\eta R_{\theta,k}},\quad
r_{jk}(\theta)=\mathbb E_{P_{\theta,k}}L_{\theta,jk},\quad 0\le L_j\le1,
```

```math
M^*(\theta)=\min_{w\ge0,\ {\bf1}^{\mathsf T}w=1}
C(\theta)^{\mathsf T}w
\quad\text{subject to }r(\theta)w\le b(\theta),\qquad
J^*(\theta)=-\eta^{-1}\log M^*(\theta).
```

假设当前点处于稳定最优基的邻域：C、r、b 可微；支持 I 固定且权重严格为正；活跃风险行 A 固定、对应乘子严格为正；归一化行与活跃风险行组成的支持子矩阵方阵可逆；非活跃约束有严格余量，非支持程序的 reduced cost 严格为正。这保证邻域内基保持最优，并可由可逆线性系统微分得到 w_I。

对任意参数方向 d：

```math
D_dM^*=\sum_k w_k^*\left(D_dC_k+\sum_j\lambda_j^*D_dr_{jk}\right)
-\sum_j\lambda_j^*D_db_j,\qquad
D_dJ^*=-\frac{D_dM^*}{\eta M^*}.
```

非活跃约束取 lambda_j=0。最优权重的导数被最优性条件消去，不表示实际权重保持不变。

**证明。** 归一化和活跃约束的导数满足

```math
{\bf1}^{\mathsf T}D_dw_I=0,\qquad
r_{A,I}D_dw_I=D_db_A-(D_dr_{A,I})w_I.
```

支持上的对偶紧条件为：

```math
C_I+r_{A,I}^{\mathsf T}\lambda_A=t{\bf1}.
```

因此：

```math
D_dM^*=(D_dC_I)^{\mathsf T}w_I+C_I^{\mathsf T}D_dw_I
=(D_dC_I)^{\mathsf T}w_I-\lambda_A^{\mathsf T}r_{A,I}D_dw_I.
```

代入约束导数即得第一式；M*>0 和链式法则给出第二式。全过程的风险均在原概率下计算。

## 逐程序完整模型梯度

在固定基准测度下，若密度可微且允许微分与积分交换：

```math
\nabla C_k=\mathbb E_{P_{\theta,k}}\!\left[
e^{-\eta R_{\theta,k}}
(\nabla\log p_{\theta,k}-\eta\nabla R_{\theta,k})\right],
```

```math
\nabla r_{jk}=\mathbb E_{P_{\theta,k}}\!\left[
L_{\theta,jk}\nabla\log p_{\theta,k}+\nabla L_{\theta,jk}\right].
```

重参数化实现使用相应路径导数，不能把同一分布变化重复计数。参数相关阈值定义的硬风险事件还涉及边界移动，逐样本对指示函数求导通常不能代替概率导数；须采用正确概率微分，或独立验证平滑替代量。

这与同级 entropic_full_gradient 的全路径梯度一致。冻结 encoder、转移核或 decoder 是不同的训练子问题，必须明确当前可变对象。

## 方向反转的精确例子

theta 属于 [-1/10,1/10]，三个完整程序为 a、b、safe，预算恒为 (1/10,1/10)：

```math
C_a=\frac{11}{5}-\theta,\quad C_b=\frac{11}{5},\quad C_s=4;\qquad
r_a=\left(\frac25+\theta,0\right),\
r_b=\left(0,\frac25\right),\
r_s=(0,0).
```

最优解为：

```math
w_a=\frac{1}{4+10\theta},\quad w_b=\frac14,\quad
w_s=\frac34-\frac{1}{4+10\theta},
```

```math
\lambda_1=\frac{9/5+\theta}{2/5+\theta},\quad
\lambda_2=\frac92,\quad t=4,
```

```math
M^*(\theta)=\frac{31}{10}+\frac{7\theta}{8+20\theta},\qquad
\frac{dM^*}{d\theta}=\frac{14}{(4+10\theta)^2}>0.
```

所有权重严格为正、两风险约束触顶且乘子为正；支持矩阵行列式为 (2/5+theta)*(2/5)>0，故在给定区间内保持稳定最优基。

在 theta=0：

```math
\sum_k w_k^*C_k'=-\frac14,\qquad
\sum_{j,k}\lambda_j^*w_k^*r_{jk}'=\frac98,\qquad
(M^*)'=\frac78.
```

直接收益项建议增大 theta；加入原概率风险的代价后，最优指数矩上升，NDU 下降：

```math
(J^*)'(0)=-\frac{35}{124\eta},\qquad
\text{漏掉风险导数所得方向}=\frac{5}{62\eta}.
```

本例可由有限原概率模型实现：程序 a 的风险事件概率为2/5+theta，完整收益确定为 -log(11/5-theta)/eta；其余程序类似。收益与风险作为两个不同评估量同时存在，所有概率与收益在给定区间合法。这是算法反例，不是自然生成模型的经验结果。

| theta | 最优矩 | w_a | lambda_1 | 解析矩导数 |
| --- | --- | --- | --- | --- |
| -1/10 | 179/60 | 1/3 | 17/3 | 14/9 |
| -1/20 | 61/20 | 2/7 | 5 | 8/7 |
| 0 | 31/10 | 1/4 | 9/2 | 7/8 |
| 1/20 | 113/36 | 2/9 | 37/9 | 56/81 |
| 1/10 | 317/100 | 1/5 | 19/5 | 14/25 |

## 模型更新后的旧组合可能失去可行性

从 theta=0 更新到1/10，却继续使用旧权重 w_a=1/4，第一风险变为1/8，超过预算1/10。重求后 w_a=1/5 才使该风险恢复为1/10；新最优矩317/100也大于原值31/10。

因此模型训练和直接权重编辑都有同一接合要求：更新生成过程或概率模型后，重新计算或保守界定原概率风险，并同步重求控制组合。旧模型的风险余量与最优权重不能直接作为新模型的依据。

## 实现接合与适用边界

1. 为当前冻结模型和状态生成合法完整程序候选，估计 C_k、r_jk 及其完整模型梯度。
2. 在同一候选身份与成本定义下求 w、lambda、最优矩、活跃集合。
3. 稳定基内按本定理构造模型梯度；预算恒定时预算导数项为零。
4. 更新执行前验证新模型、候选合法性、原概率风险和实际硬成本，保持原 owner 的状态与扣费契约。
5. 基切换、退化点或候选菜单改变处，不把前一基导数当作全局可微公式。精确重求和单侧变化分析仍可用；普适非光滑训练方案需独立验证。
6. 精确 LP 不消除真实矩和风险的估计误差。可信区间或保守上界必须进入候选选择和可行性判断。

固定归一化常数 a 的 L=exp(eta*a)M 保持优化方向，各矩和相应对偶乘子按同一正因子缩放。若 a 随当前参数变化，必须在 J=a-log(L)/eta 中计入并抵消归一化变化，不能利用归一化本身制造改进。

本文件创建时仅完成推导。后续精确检查调用已发布的两风险求解器，对上述有理参数点核验权重、风险、矩、对偶价格和解析导数。有限差分不替代这里的解析证明。
