# 初值场的前置成本与全局 NDU 比较

## 1. 代码绑定与问题

本说明对应已发布的真实 N2/C0 树实现：提交
[67639379061c8f3ccb9f734e958a76583f17e34a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/67639379061c8f3ccb9f734e958a76583f17e34a/experiments/multimodal_output_portfolio/native_c0_real_tree_qualification_20261226)
中的 `source/vendor_c0/research/natural400_objective_native.py`。
其 `_evaluate` 将内部递归价值 `values[()]` 减去每个 context 的固定前置费 `row_fixed`，再由 `_context` 以等权 entropic certainty equivalent 聚合，固定 \(\eta=4\)。原固定费含初始化、setup 与可见输入复制；不同深度的 refine 和 emit 费用已经在各自递归步骤中计入。

新增 dense 或 Walsh 初值场改变了实际计算。其算子与导数通过资格，不等于原初始化费仍覆盖新增工作。以下只讨论**给定输入后、输出路径选择前已经确定、且只支付一次的新增前置成本**。训练过程总开销、每层随机续行工作和不同路径的成本需要分别记账。

## 2. 精确比较恒等式

固定同一批 context、同一外部效用规则和权重 \(w_i>0\)、\(\sum_iw_i=1\)。基线已扣原有前置费后的值为 \(v_i\)。候选改变初值和控制后、扣除相同原有费用但尚未扣新增初始化费的值为 \(v_i+\delta_i\)。新增费为 \(c_i\ge0\)，单位与效用一致。

定义
\[
 J(v)=-\eta^{-1}\log\sum_iw_i e^{-\eta v_i},\qquad
 \rho_i=\frac{w_ie^{-\eta v_i}}{\sum_jw_je^{-\eta v_j}}.
\]
则候选相对基线的净改变量严格等于
\[
 \boxed{\Delta J=
 -\eta^{-1}\log\sum_i\rho_i
       e^{-\eta(\delta_i-c_i)}}. \tag{1}
\]
证明直接将候选指数和分解为基线指数和与其归一化剩余因子的乘积。这里的 \(\rho\) 是**基线 context 风险倾斜权重**，不是普通 context 权重，也不是物理路径 reach。

由(1)立即得到：

1. 若所有 \(c_i=c\)，候选的原始聚合改善必须至少为 \(c\)，才能净不退化；统一前置费恰好平移根价值 \(-c\)。
2. 对不等费，令 \(J_{\rm raw}=J(v+\delta)\)，有
   \[
   J_{\rm raw}-J(v)-\max_i c_i
   \le \Delta J\le
   J_{\rm raw}-J(v)-\min_i c_i.
   \]
   这是有界前置费的比较界，不是用平均费用替代精确聚合。
3. 每个 \(\delta_i-c_i\ge0\) 足以保证全局不退化；允许跨 context 权衡时，应直接计算(1)。
4. 若所有 \(\delta_i\le c_i\)，且某个严格不等式对应正权重，实数算术下 \(\Delta J<0\)。

新增初值场的收益必须与它实际改变的候选路径一起评价。不能把原来的 \(\delta_i\) 当成更换初值后仍有效的旧策略优势。

## 3. 风险折扣的二阶结构与有限界

令 \(d_i=\delta_i-c_i\)。对同一固定 \(\rho\)，沿缩放路径
\[
 F(t)=-\eta^{-1}\log\sum_i\rho_i e^{-\eta t d_i}
\]
有
\[
 F'(t)=\mathbb E_{\rho_t}d,\qquad
 F''(t)=-\eta\operatorname{Var}_{\rho_t}(d)\le0,
 \quad
 \rho_{t,i}\propto\rho_i e^{-\eta t d_i}.
\]
因此
\[
 \Delta J
 =\mathbb E_\rho d
 -\eta\int_0^1(1-t)\operatorname{Var}_{\rho_t}(d)\,dt. \tag{2}
\]
这给出本有限 context 合同的“组合”含义：风险调整后的增益由基线风险权重下的平均净改善减去整条重倾斜路径上的离散度组成。它没有把输出模态误当成可直接相加的可交易资产。

若 \(d_i\in[a,b]\)，加权有限分布的方差满足
\(\operatorname{Var}_{\rho_t}(d)\le(b-a)^2/4\)。从(2)得到
\[
 \mathbb E_\rho d-\frac{\eta(b-a)^2}{8}
 \le\Delta J\le\mathbb E_\rho d. \tag{3}
\]
方差界可由 \((d-a)(b-d)\ge0\) 推出
\(\operatorname{Var}(d)\le(\mathbb Ed-a)(b-\mathbb Ed)\le(b-a)^2/4\)。
所以(3)是有限步的非渐近界，不依赖省略高阶项。它可能保守；本来就能计算有限指数和时，精确式(1)应优先。

## 4. 正确的训练梯度

对候选参数 \(\theta\)，令候选净值
\(u_i(\theta)=v_i^{\rm candidate}(\theta)-c_i(\theta)\)，则
\[
 \nabla_\theta J
 =\sum_i\widehat\rho_i
   [\nabla_\theta v_i^{\rm candidate}-\nabla_\theta c_i],
 \qquad
 \widehat\rho_i=
 \frac{w_i e^{-\eta u_i}}{\sum_jw_je^{-\eta u_j}}. \tag{4}
\]
若新增前置费在这个实现 profile 内固定，不依赖可训练参数，其梯度为零；但它仍改变不同 context 的风险权重，不能在候选评分里忽略。若该费还对所有 context 相同，它只平移目标，不改变该候选内的梯度。

“实际耗时”不是默认可微函数。对硬件测量所得阶梯或随机耗时，不应伪造 \(\nabla c\)；应固定可审查的价格与工作模型，或另行设计带误差说明的成本估计器。全流程评价需另保留训练、数据准备、搜索失败和运行控制成本。

## 5. 与已有递归安全改进理论的关系

主分支
[26eb2d635916be55600fdd1c47cc4d07d24e2805](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/research/wsp_continuation_20261226_e044/root_theory/RECURSIVE_NDU_SAFE_EDITING.zh.md)
证明了固定、保持序的有限递归动作算子下，覆盖全部可达支持的非负基线动作优势可推出全局不退化。

新增初值映射会改变状态、后继动力学和可用表示。仅在旧树上发现安全动作，不足以证明新初值树安全；必须重新建立对应关系或直接计算新树。式(1)在已得到每个候选 context 真实递归值后适用，无需假定候选与基线具有相同内部状态，但要求输出评价规则、context 及外部权重可比。

若额外费用随随机 continuation 变化，应在对应动作/后继的递归算子内计入。一般含 \(y,z\) 的非线性 NDU driver 不自动满足逐层现金可加性，故不能把所有路径费用简单取均值后搬到根部。这里的统一平移性质只来自当前明确采用的**根 context entropic 聚合**。

## 6. 实现与实验出口

- 初值场 profile 显式登记算法、参数、输入形状、固定/动态运行模式、额外一次性工作以及成本来源。dense、Walsh 和原始初值分别计量。
- `legacy_exact` 与可训练 \(\lambda=0\) 不自动具有相同成本：后者可能仍计算新投影、softmax 和混合导数。按实际执行路径收费。
- 离线数学资格中的精确秩判定、全返回值保全和独立审计成本，不自动等于部署每次推理都必须支付的操作；是否纳入在线 profile 必须明示。缓存只在输入字、固定投影和所声明的秩裕量仍相同时复用。
- 首次校准使用同一主机、相同输入、相同计时边界，区分冷启动、预热后初始化、完整树前向和反向。原资格耗时含大量保存/读取工作，不能直接相减作为新算子的生产费用。
- 固定价格换算后，新增费用仅写入候选自己的 root 前置项一次；保持原 refine/emit 费用，防止重复扣费。
- 端到端结果同时报告原始递归改善、各 context 新增费、按(1)计算的净改善、实际计算量和硬输出质量。强静态基线应拥有同样可见输入、相同新增初值选择与同等资源条件。

本说明新增的是成本与比较的数学接口。它不声明已完成硬件校准、dense/Walsh 完整树 NDU 资格、自然数据训练、未见质量改善或全 HIA 后端。
