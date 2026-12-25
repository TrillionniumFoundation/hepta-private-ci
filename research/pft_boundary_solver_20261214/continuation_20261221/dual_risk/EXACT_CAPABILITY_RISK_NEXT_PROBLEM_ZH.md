# 联合充分风险预算分离后：直接能力约束的下一问题

## 1. 需要改为研究的具体问题

上一轮在固定特征、28 个可写输出列、完整教师路径和保护条件下，为旧面板与已暴露 64 行的联合二次风险给出了远高于 `5e-5` 的下界。这分离了“两个风险各不超过 `2.5e-5`”这一组统一 Lipschitz 质量充分预算，未判定直接平均 `ΔNLL≤.01` 不可行。

下一项具体诊断是：保留原路径概率、旧风险预算与保护条件，直接约束这 64 行的完整词表平均 NLL 变化，并最小化原参数能量。本文给出精确压缩表达、梯度、HVP 和最优性条件，不求解、不拟合候选、不改既有候选包或验收门。

这 64 行已经暴露。将其用于后续诊断或优化，属于已知数据上的适应；即使未来求得可行点，也不能把同一面板重新称为未见泛化验收。

## 2. 固定特征与完整冻结词表的记号

设可写 token 集合为 $\mathcal W$，$q=|\mathcal W|=28$，其余 token 为 $\mathcal F$。对当前面板第 $i$ 行：

- $s_i\in\mathbb R^{128}$ 为同一父模型的固定特征；$U\in\mathbb R^{128\times28}$ 为唯一允许更新的权重子块。
- $z^0_{i,\mathcal W}$ 为原可写 logits，$b_i=\log\sum_{j\in\mathcal F}\exp(z^0_{ij})$ 为完整冻结词表质量。
- $\delta_i=s_iU$ 为可写 logits 改变量；冻结 logits 改变量为 0。
- $y_i$ 为原词表真标签。$e_{i,\mathcal W}$ 在 $y_i\in\mathcal W$ 时为相应 one-hot，在 $y_i\in\mathcal F$ 时为全零向量。

定义完整配分函数及父配分函数

$$Z_i(U)=\exp(b_i)+\sum_{j\in\mathcal W}\exp(z^0_{ij}+\delta_{ij}),\qquad Z_i^0=Z_i(0),$$

以及可写部分的当前与父概率

$$p_{i,\mathcal W}(U)=\exp(z^0_{i,\mathcal W}+\delta_i-\log Z_i(U)),\qquad p^0_{i,\mathcal W}=\exp(z^0_{i,\mathcal W}-\log Z_i^0).$$

这里所有归一化都包含完整冻结质量；可写概率之和通常小于 1。实际计算应用 max-shift/log-sum-exp 或等价稳定归约；不能把 28 列重新单独归一化。

## 3. 精确 ΔNLL 与 forward KL

完整词表 NLL 为

$$\ell_i(U)=\log Z_i(U)-z^0_{iy_i}-e_{i,\mathcal W}^T\delta_i.$$

因此其变化精确等于

$$D_i(U):=\Delta\mathrm{NLL}_i(U)=\log Z_i(U)-\log Z_i^0-e_{i,\mathcal W}^T\delta_i.$$

forward KL 的方向在本文固定为“父分布到更新后分布”：

$$K_i(U):=\mathrm{KL}(p_i^0\|p_i(U)).$$

对所有原词表 token，有 $\log p_i^0(j)-\log p_i(U)(j)=\log Z_i(U)-\log Z_i^0-\delta_{ij}$，冻结 token 的 $\delta_{ij}=0$。按父概率求和即得

$$\boxed{K_i(U)=\log Z_i(U)-\log Z_i^0-p^0_{i,\mathcal W}\cdot\delta_i.}$$

由此

$$\boxed{D_i(U)=K_i(U)+(p^0_{i,\mathcal W}-e_{i,\mathcal W})\cdot\delta_i.}$$

冻结集合内部的条件分布不变，所以以上 KL 也等于将冻结集合精确聚合为一个桶后的 KL；没有遗漏冻结 token 的概率重缩放。

**两者不能混同。**KL 在实数中非负，且衡量整个父分布的变化；$D_i$ 衡量指定真标签的损失变化，可以为负。两者相差一个依赖真标签和父概率的线性项。平均 KL 上界不能直接替代注册的平均 ΔNLL 门，反之也不成立。普通浮点出现的微小负 KL 应保留为数值残差，不能通过裁零掩盖计算口径差异。

### 极小解析核对

两类父 logits 均为 0，仅类 1 可写，真标签为冻结类 0。令可写改变量 $\delta=-\log3$，真类概率由 $1/2$ 升至 $3/4$。则

$$D=\log(2/3)<0,\qquad K=\log(2/3)+\tfrac12\log3=\tfrac12\log(4/3)>0.$$

公式 $D=K+\tfrac12\delta$ 精确成立。这个手算例足以说明 NLL 改善与正 KL 可以同时发生，无需新模型或候选实验。

## 4. 44/64 个真标签处于冻结集合时

本轮已记录的 64 行中，44 行真标签位于 $\mathcal F$，20 行位于 $\mathcal W$。对前 44 行，$e_{i,\mathcal W}=0$，所以

$$D_i(U)=\log Z_i(U)-\log Z_i^0,\qquad\nabla_{\delta_i}D_i=p_{i,\mathcal W}(U).$$

它们的真类 logit 虽未写入，NLL 仍会通过分母变化而改变。不能删除这些行，也不能只对 20 个可写真标签重新求平均；注册门的分母仍为 64。

若仅计算 ΔNLL，冻结真标签 logit 在相减中抵消，配分函数与可写真标签掩码足够。若报告绝对 NLL，则仍必须使用真实 $z^0_{iy_i}$；不能用冻结桶的 $b_i$ 替代它。冻结桶代表整个集合，不能冒充集合中某一个真标签。

## 5. 均值、凸约束、梯度与 HVP

记 $S$ 为此面板特征矩阵，$n=64$；$\Pi(U)$ 的第 $i$ 行为 $p_{i,\mathcal W}(U)$，$\Pi_0=\Pi(0)$，$Y_{\mathcal W}$ 的第 $i$ 行为 $e_{i,\mathcal W}$。定义

$$\bar D_S(U)=\frac1n\sum_iD_i(U),\qquad\bar K_S(U)=\frac1n\sum_iK_i(U).$$

log-sum-exp 与仿射映射复合为凸函数；减去常数或线性项不改变凸性。故 $\bar D_S\le.01$ 是凸约束；若另行预先指定 $\kappa$，$\bar K_S\le\kappa$ 也是凸约束。本文不擅自增加 KL 门限。

原坐标梯度为

$$\boxed{\nabla_U\bar D_S=\frac1nS^T(\Pi(U)-Y_{\mathcal W}),\qquad\nabla_U\bar K_S=\frac1nS^T(\Pi(U)-\Pi_0).}$$

两者的一阶线性项不同，二阶导数相同。对任意方向 $V\in\mathbb R^{128\times28}$，令 $A=SV$、$c_i=\sum_j\Pi_{ij}(U)A_{ij}$，则

$$\boxed{\nabla^2\bar D_S[V]=\nabla^2\bar K_S[V]=\frac1nS^T\{\Pi(U)\odot[A-c\mathbf1^T]\}.}$$

逐行 logit Hessian 为 $\operatorname{diag}(p_{i,\mathcal W})-p_{i,\mathcal W}p_{i,\mathcal W}^T$。将方向在冻结词表补零后，该二次型就是完整概率分布下的方差，因此半正定。有限 logits 且冻结质量非零时，该 q 维 logit Hessian 实际正定；映射回参数空间后仍可能因 $S$ 的核而退化。

完整教师路径损失 $L_T$ 使用 33 行条件损失的**和**；这里的面板能力约束使用 64 行的**均值**。两种缩放不能互换。

## 6. 保持原能量与旧约束的具体诊断问题

将旧风险定义保持为

$$R_{\rm old}(U)=\frac{\|R_{96}U\|_F^2}{2\cdot96}=\tfrac12\|F_{\rm old}U\|_F^2,$$

原能量为 $E_0(U)=\tfrac12\operatorname{tr}(U^TQ_0U)$，本轮既定 $Q_0=I$。下一问题是

$$\boxed{\begin{aligned}
\min_U\quad &E_0(U)\\
\mathrm{s.t.}\quad &L_T(U)\le-\log(.95),\\
&PU=0,\\
&R_{\rm old}(U)\le2.5\times10^{-5},\\
&\bar D_S(U)\le.01.
\end{aligned}}$$

这里没有要求新面板二次风险 $R_S\le2.5e-5$，也没有把目标改成联合风险或 KL。新约束精确对应已记录的直接平均 ΔNLL 门。保留旧风险预算仍给出旧 96 行上的统一 Lipschitz 充分控制；新的直接均值约束允许行间、以及 KL 与标签线性项之间的抵消。

这不是对已经执行的实验修改门限：它是以原阈值定义一个尚未求解的回顾性诊断问题。现有候选保持冻结；本文件不选择或产生新候选。

固定特征下，可行集合是闭凸集合。$Q_0\succ0$ 时原能量连续、强凸且强制有界化其子水平集；**如果可行集合非空，最优点存在且唯一。**这只是明确定义的连续参数子问题的最优选择，不是历史权重可识别性，也不是当前已证明可行。旧联合风险下界不决定此新可行集合是否为空。

## 7. 最优性条件与精确导数接口

对教师路径、旧风险和直接能力约束分别引入 $\lambda_T,\eta,\nu\ge0$，对保护引入 $\Xi$。Lagrangian 为

$$\mathcal L=E_0+\lambda_T(L_T-\alpha)+\eta(R_{\rm old}-b)+\nu(\bar D_S-.01)+\langle\Xi,PU\rangle.$$

其原坐标驻点条件为

$$Q_0U+\lambda_T\nabla L_T+\eta F_{\rm old}^TF_{\rm old}U+\nu\nabla\bar D_S+P^T\Xi=0,$$

并需满足原始可行性、乘子非负和三项互补条件。对方向 $V$ 的 Lagrangian HVP 为

$$Q_0V+\lambda_T\nabla^2L_T[V]+\eta F_{\rm old}^TF_{\rm old}V+\nu\nabla^2\bar D_S[V].$$

在适用的相对 Slater/约束资格条件下，KKT 是必要且充分条件并有强对偶；未证明这个新交集有严格可行点，不能沿用旧问题的 Slater 结论。对于该凸问题，任何真正满足 KKT 的点仍给出充分最优性条件。一个优化器的失败状态本身不证明不可行。

因为 $Q_0\succ0$ 且不等式乘子非负，固定乘子下的 Lagrangian Hessian 至少为 $Q_0$。现有原坐标梯度/HVP和下界框架有明确扩展位置，但本文未实现或运行新的求解器。

连续解的唯一性和凸性也不自动覆盖 F32 舍入。若以后实际执行，仍须按原父权重一次舍入、回读，并在完整安装后的输出上重新检查原概率、风险、保护和直接能力门。

## 8. 与同一共享 softmax/HVP 节点协议对应

### 观测行分片

每片使用同一父版本、U、方向、标签映射和全局面板大小 n。返回本片 $D_i$ 或 $K_i$ 的和及相应梯度/HVP贡献，最后统一除以 64；不能平均不等长片的均值。父概率 $\Pi_0$ 固定到同一父模型，不能随 U 迭代更新。

### 输出列分片

各输出块仍必须共同归约完整 softmax 分母：所有 28 个当前可写 logits 加一次冻结桶。直接 ΔNLL 还需要共同的标签改变量

$$\delta_{iy_i}=\sum_s e_{i,J_s}^T\delta_{i,J_s};$$

forward KL 则需要共同父概率加权改变量 $\sum_s p^0_{i,J_s}\cdot\delta_{i,J_s}$。两者都能作为按行标量归约，不能在各 ≤16 输出块分别重新归一化。

HVP 同样归约 $c_i=\sum_sp_{i,J_s}(U)\cdot(SV)_{i,J_s}$，然后各块形成完整耦合的 HVP 列。对 64 行，每条 F64 按行向量为 512 B；这是逻辑数组尺寸，不是实测网络流量。共同 max、质量、标签改变量、可选 KL 加权改变量和 HVP均值的语义必须分别明确。

**目标所有权规则需要按面板区分。**33 行教师路径的目标都可写，每行必须恰有一个可写目标所有者。新 64 行的 20 个可写标签行也恰有一个；其余 44 行必须有零个可写目标所有者，并明确标记标签位于冻结集合。不能把教师接口的“每行恰有一个可写目标”断言直接施加到能力面板。绝对 NLL 需要保留原真标签 logit；ΔNLL 的冻结标签目标改变量则精确为 0。

风险和保护仍按既有协议归约，保持同一个旧风险预算、同一乘子和同一更新 epoch。这里不改写已冻结的节点契约文件；以上是未来直接能力算术块需要增加的面板语义。

## 9. 数据与结论边界

当前面板的压缩依据是同一父模型的固定特征、可写 logits、完整冻结 logsumexp、原配分函数、真标签及真标签 logit。若 backbone、父模型、tokenizer 或冻结输出本身改变，这些统计量不能继续冒充同一目标。

这 64 行已用于实际评价并暴露结果，之后的直接约束诊断必须明确登记这一事实。未来若产生新的候选，应先冻结候选、协议和阈值，再使用另外准备的未见验收数据；不能再次用这 64 行宣称泛化成功。

本文只闭合“联合二次充分预算矛盾之后应求哪个精确问题”的定义与推导。该问题是否可行、最小原能量是多少、F32 实际安装是否通过，以及新未见数据是否保持能力，均尚未由本文决定。没有新模型调用、候选拟合或额外批量测试。
