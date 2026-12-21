# 从 62 个有限实例到真实学习 critic：接线清单

状态：SOURCE ONLY。本文只根据已冻结理论及保存结果整理后继实施条件，没有读取新模型、权重、数据或执行训练。62 个实例、366 项原数学检查和保存结果复核已闭合；自然输入、多模态预训练模型及更新邻域的统一残差/曲率覆盖尚未建立。有限资格保留了 9 个真实负增益和 6 个正增益却被保守拒绝的更新，不能把“检查通过”写成“所有更新有收益”。见[实际结果](../recursive_critic_qualification_results_20261221/RESULTS_ZH.md)。

## 1. 先固定要保证的对象

每个拟实施版本先绑定一个合同：生成器及 encoder/controller 参数 \(w\)、critic 快照 \(\psi\)、公开历史/隐藏状态/cache、合法动作支持、STOP 与完成责任、终端评分、递归算子、折扣和费用单位。如果先只更新 adapter 或 controller，就把 \(w\) 明确定义为这组参数；保证不自动扩展到冻结骨干的未计算导数。原仿射 NDU 与 entropic/implicit 偏好继续使用不同 profile，不能在接入模型时静默替换目标。

终端评分若来自 reward model，首先保证的是这个已声明代理目标；真实质量与 reward model 的误差必须另列，不能由 critic 对代理目标拟合准确推出真实质量改进。压缩状态也须另查信息充分性；critic 运行时不得读取隐藏答案来补足状态。

## 2. 每个节点实际需要输出什么

令 \(F_n(w,v)=A_n(w,h_n(w),q_n(w),v)\)。下表对应原理论 C1–C7；此处没有另造训练目标。

| 接口输出 | 实际采集或计算内容 | 不能用什么代替 |
|---|---|---|
| state_contract | 历史、encoder/cache 身份、当前 \(w,\psi\)、预算、合法子分支和支持域 | 只记录一个未证明充分的 embedding |
| local_chain | \(q,D_wq\)、\(k_n=D_wF_n\)（子值槽固定）、\(\alpha_{ni}=\partial_{v_i}F_n\)；保留 live encoder、状态、费用和概率链 | 对状态 detach 后的局部 actor 梯度 |
| critic_pair | \(\widehat V_n,\widehat g_n\) 及来源；值头求导或独立梯度头二选一并明确 | 把 critic 的值预测自动当作可靠梯度 |
| residual_pair | \(r_n=\widehat V_n-F_n(w,\widehat v_n)\) 与 \(\rho_n=\widehat g_n-k_n(\widehat v_n)-\sum_i\alpha_{ni}(\widehat v_n)\widehat g_i\)；叶另外对照 \(G_n,D_wG_n\) | 只有 minibatch value MSE |
| bound_provenance | \(R_n\ge\lvert r_n\rvert,\ S_n\ge\lVert\rho_n\rVert_2\)、有效域、数值包络、覆盖来源、版本 | 把观测最大值称作未访问域的统一上界 |
| operator_bounds | \(\kappa_n,L_{k,n},L_{\alpha,n}\)、子梯度范数；隐式根还需分支唯一性和分母余量 | 一个点的 Jacobian/Hessian 数值 |
| update_contract | 候选位移、完整参数线段、根目标 \(L\)、预算准入和新增成本 | 仅凭损失下降或训练步数相同批准更新 |

\(\widehat g=D_w\widehat V_\psi\) 的路线在求 \(w\) 导数时固定 \(\psi\)，并通常使 critic 训练涉及混合导数；不得把这项费用漏掉。独立梯度头则必须单独拟合、检查 \(\rho\)，并报告与值头导数的一致性。只检查几个 JVP 方向只能报告这些方向的证据，不能转成完整 Euclidean 梯度误差界。停止 child target 的 \(\psi\) 梯度与停止 live \(h,q,w\) 链是不同操作，源码须分别标明。

## 3. 真正尚缺的是覆盖来源

最先可落地的是受控有限树/明确有限全集：把所有合法节点、叶、分支和非均匀深度实际覆盖，分别获得值、梯度残差的数值包络。若后继只采样历史，则记录菜单、预算、模态状态、稀有分支的覆盖缺口；缺失界返回 unavailable，不填 0。一个样本平均误差或已访问节点的最大误差，不能给出未访问历史的确定最坏界。

对连续输入、隐藏状态或参数更新邻域，须增加具有证明依据的函数界/区间扩展，或另行给出带完整假设的同时概率保证；否则只能发布经验误差。训练、校准和封闭评估各自冻结，已反复用于研究选择的输入不得重新称作未见样本。改变 \(w\)、critic 或生成核后，旧覆盖证据需重新绑定，不能沿用旧 checkpoint 的残差。

这一层还要区分实际到达概率 \(P_n\) 与伴随敏感性 \(\lambda_n\)。非线性递归值/伴随如果由随机 critic 替换，乘积或比率的偏差不会因单个估计无偏而消失；62 个确定实例不提供新的随机无偏性保证。如果全部子分支不能访问，须先给出相应估计合同及误差/成本，不能把真实执行器暗中改成全树枚举器。

## 4. 防止 value 小、gradient 大

原理论已有确定反例：\(\widehat J(w)=J(w)-\varepsilon\sin(w/\varepsilon^2)\) 的值误差至多 \(\varepsilon\)，但在 0 处梯度差为 \(1/\varepsilon\)；因此 value MSE 很小并不能批准参数更新。第一版真实 critic 应同时保存 \(r,\rho\) 的分布、最大观测值、覆盖来源，以及独立参照下的根梯度误差，而不只保存 value loss。

局部账本按实际树递推
\[
\bar e_n=R_n+\kappa_n\max_i\bar e_i,\qquad
\bar E_n=S_n+\kappa_n\max_i\bar E_i+B_n\max_i\bar e_i,\quad
B_n=L_{k,n}+L_{\alpha,n}\max_i\|\widehat g_i\|_2 .
\]
叶分别初始化 \(R_n,S_n\)，保留每项来源。最后的 \(B_n\bar e\) 不可删：即使叶梯度误差为零，叶值误差仍会改变非线性算子的直接概率链和伴随系数。

固定风险 entropic profile 的 \(L_\alpha\le\tau\)、\(L_k\le\operatorname{diam}\{D_w\log q_i\}/2\) 是对子值变化的局部常数；不是完整根目标 \(\nabla_wJ\) 的光滑常数。另须给出更新线段上的根 \(L\)，并处理支持、argmax、STOP、预算边界或模型非光滑点。局部有限差分/幂迭代只有数值诊断含义，不能冒充整个线段的曲率上界；合法概率下溢到零也不能通过事后 floor 静默改目标。

## 5. 更新门与成本一起接入

只有同一目标、当前点根梯度误差 \(\bar E_{\rm root}\)、完整线段的根 \(L\) 和执行合同均有效，才使用原 C11：
\[
\mathrm{lower\_gain}(d)=
\widehat g_{\rm root}^{\top}d-\bar E_{\rm root}\|d\|_2-\tfrac12L\|d\|_2^2 .
\]
用向外包住的算术判断是否达到预声明门槛；保留零更新、所有负结果与保守拒绝。前提缺失时不能发出有保证的改进结论。保留旧参数也不会撤销已经发生的 critic/审核费用。

成本接口至少分列 critic 前向、JVP/VJP/混合导数、子树展开、质量评分、根求解、误差上界验证、selector、回退和重新校准。MAC、墙钟、内存各用自身单位；付出时间不意味着必然付出同数值的 Linear MAC。共享 prefix 只计一次，实际执行的全部分支都计费；用于估计一次请求效用的 Monte Carlo continuation，与部署时同时执行多分支再联合选择，是不同执行合同。

## 6. 下一批可审阅的具体交付

1. 一个绑定当前真实模型接口的 local_chain/residual_pair 适配层，及只读取公开历史的 critic；输出上表字段和缺失原因，先不承诺全域界。
2. 一个明确有限、可独立计算完整目标/梯度的接线参照，检查 encoder、概率和费用链是否完整；另行冻结其输入/预算，不重复既有 62 个解析实例充当真实模型资格。
3. 一份覆盖与曲率来源表，逐域区分已证明界、数值包络、经验观察和未知；没有来源的 \(\bar E,L\) 不进入保证型更新门。
4. 一份同目标、同资源合同的学习与部署协议，记录每次 critic 快照、根参照偏差、全部拒绝与真实额外成本；明确模型内保证、真实质量和吞吐结论的不同范围。

这些是尚待实现/验证的接线任务。本清单没有新增训练臂、数据集、科学执行预算或实际模型通过结论。

## 依据与固定版本

本清单依据固定 [THEORY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c058e2c883ff812033c11906bb9da19ba60e62c6/research/ndu_completion_20261219/recursive_critic_bounds_20261221/THEORY_ZH.md) 的 C1–C7/C11、[IMPLEMENTATION_CONTRACT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c058e2c883ff812033c11906bb9da19ba60e62c6/research/ndu_completion_20261219/recursive_critic_bounds_20261221/IMPLEMENTATION_CONTRACT_ZH.md) 及 [PROFILE_CONSTANTS_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c058e2c883ff812033c11906bb9da19ba60e62c6/research/ndu_completion_20261219/recursive_critic_bounds_20261221/PROFILE_CONSTANTS_ZH.md)。读入 SHA256 依次为 481cbffef99f8662ba386e30c43e02c863e99de59492b8239a4d0c122786a6c5、95c9502b9f26732e858568e6a59124d881d213d71c350785cfaae0e02ba69b8a、6e64ccc926e098006a5f98fd75d3e258eba276bd074d5dc72e2562a1488c8f8b；本清单没有修改这三份原文。
