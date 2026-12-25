# 递归 reach/adjoint 实现契约（SOURCE ONLY）

## 预训练多模态接入所需的接口

本契约不下载或运行模型。backend 必须声明 deterministic live state、离散事件核、真实费用和 recursive preference profile 四个接口；不能把模型返回的某个 confidence 当成已经校准的全局 continuation utility。

1. `state(w, history)`：输入编码、连续 hidden/cache、可微 payload；历史中的实际离散 token、模态选择、STOP 固定。缓存共享只在数学函数与自动微分边完全相同处进行，shared dropout/随机状态必须显式纳入概率空间。
2. `kernel(w, h, legal_menu)`：实际用于采样的概率、稳定 log-prob、完整 state 链；只对合法正概率事件构造 score。零/非有限合法概率、未声明的重新归一化或 support 切换均须失败或另立合同。
3. `aggregate(w, h, q, children)`：显式 profile 与 local partials；提供 leaf direct、local direct、q partial 和 child partial，不把 recursive aggregator 强行换为 terminal quality。
4. `resource(history, chosen_event)`：实际观察/控制、生成、选择、停止成本；单位明确。path budget 按实际 q 路由核对，训练全树/critic/反向及保存开销另列。

## 精确路径 oracle 模式

先在完整有限树计算 exact values 与 local partials，然后反传 λ；另以实际 q 计算 P。每个节点保存 `{history, q, dq, alpha, b, d, lambda, reach}`。三者必须分别输出：聚合器价值、实际到达概率、效用敏感度；不要因 entropic alpha 恰好归一化而将其记成部署概率。

所抽路径每个决策使用 exact W=lambda/reach；对 local surrogate 的 q/child value 槽 detach，对 score 槽的 q/hidden 保持 live；W、b、baseline 的值 detach。叶 direct 保持 live。所有选中节点的梯度求和，不另叠一个祖先整路径 score。

这一模式用完整树作精确参考，有明确可扩展性局限。真正单路径训练若不计算完整子树，就必须引入新的估计器或 critic；不能只删除完整树，再把近似 critic 填入同一公式并继承无偏保证。当前 HIA 资格只涵盖既有计算核，未自动实现 recursive critic/adjoint。

## 本次有限模型的独立参照

树的内部历史为 `()`、`(1,)`、`(1,1)`；叶为 `(0,)`、`(1,0)`、`(1,1,0)`、`(1,1,1)`。前两层事件0终止，最后一层两个结果都强制终止。叶路径的资源费用依次为1、3、6、7（抽象同一资源单位），固定上限7；不是原 digits 的 Linear MAC 计数。

θ,φ分别取1/4、1/2、3/4。输入状态 h_root=θ/4，沿边 h_child=(h+θ+a)/4；内部 P(a=1)=(1+φ+h)/4。该概率对 θ 的导数含真实 encoder/state 链。叶的正函数 t_l=1+h_l+θφ+rank(l)/8；affine/implicit 用 V_l=t_l，entropic 用 V_l=−log t_l。

affine 的局部 r_a=1/8+(h+θφ)/16−f c_a，β_a=[1+(θ+h)/8+φa/16]^{-1}，f=1/32固定。implicit 的 a=1/8+(h+θφ)/16、γ=(φ+h)/16、k=(θ+h)/16及同一固定费用。entropic 固定κ=1，局部无额外奖励/费用；物理费用仍完整记录，但不偷偷混入其另一个目标。三 profile 不互相比质量或J大小。

`finite_oracle.py` 用普通 rational forward-mode dual 在**显式 profile 表达式**上独立求导，并按递推式构造 live h。`check_reach_adjoint.py` 另用 h 的闭式系数、手写 partials、reverse adjoint 与四条物理路径枚举；不调用原项目模型或原 adjoint 实现。entropic 用 exp(−V) 的正有理表示，梯度为 −Dt/t，避免近似 log 被冒充 exact Fraction。

每个主例10条断言：合法概率；物理质量为1；逐路径预算；资源占用/路径期望相同；单调 child partial；dual 与 exact adjoint；零 baseline 路径均值；可预测 baseline 路径均值；baseline 控制项均值为零；profile 特定退化/归一/隐式关系。另12反例各2条，保留期望值与错误方法值，而不是抹掉“失败方法”的负结论。

## 随机近似模式的准入要求

如果 values、lambda、normalizer 或 baseline 来自抽样，额外声明哪些样本被共享，哪些独立于当前选择；证明目标所需的联合条件矩，或给可计算偏差界。单独校准 E[Vhat]、E[lambdahat] 或训练均方误差不足以放行。

至少应在小完整树对照：参数共享/encoder链、不同停止深度、费用参数、q链、implicit root branch、entropic normalization、P很小/零的处理、随机 critic 相关性，以及 mask 固定域。任何失败原件保留；不得以裁剪 W、floor q、平均分支费用、取消 direct 或更换 profile 使资格“通过”。这些处理若有必要，应成为新的、有偏目标/估计器及独立协议。

## 交付范围

当前只提供推导和待审 Fraction 源。执行必须先冻结5科学源、根代理发布并精确回读、绑定解释器和实际外层 wait；第一次失败停机，不修改源自动补跑。没有模型、标签、训练、外部数据或新估计的统计覆盖率。一般 nonlinear recursive utility 的无偏可扩展 critic 仍是开放的实现阻断。
