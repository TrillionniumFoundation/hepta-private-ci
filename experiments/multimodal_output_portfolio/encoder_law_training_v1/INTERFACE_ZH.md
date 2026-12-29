# 训练接合接口：固定语义、待绑定 solver

## 交付状态

本件是 SOURCE_ONLY 数学与局部 VJP 接口。moment_partials.py 只做 AST 读取，未导入、未调用；没有新 Torch 层、控制求解器、自然数据读取或执行 owner。现有 seven-parameter VJP、101/102 原失败、37/37 seam 补充和 one-hot 资格原件均保持不变。

proper_scores.py 同样仅 SOURCE_ONLY，给外部已经观测事件的 log score 与向量 Brier loss/partial。调用者先封存预测与公开历史，再接事件；函数本身没有读取事件、改变 law 或执行优化器的能力。

multi-target + nonzero-z 的 solver 由 repository_audit_v3 的独立候选提供，完整 freeze 尚未收到。本件不给它编造 Git SHA；也不把接口草案当已部署能力。Root 在收到实际源码后统一绑定与资格。

## 一次请求的公开边界

公开结构至少保存 observation/history schema、生成状态 z、真实剩余预算/时钟/合法 mask、固定效用 profile、当前 world-model 版本。profile 可以包含公开的条件 law 或其冻结预测；预测必须带角色标记，不能默认为真实已知 law。

早期控制不能读实际晚期 j；可以知道全部可能 j 的任务表和条件概率，以形成合法 contingent policy。晚期只有在真实反馈公开 j 后才选对应 y_j。若 j 之后仍有隐藏目标不确定性，必须为该条件历史再建完整后继 law；不能逐 hidden row 选 y，也不能把非线性递归偷偷替换成对目标取均值。

所有成本、decoder、输出和更新属于一个实际请求。初态 z 不是新增预算；encoder 本身的物理计算不能从端到端成本中消失。固定架构权重更新不改变其前向调用数时，可以固定这项成本；换深度、步数或求解预算必须重新计费。

## Solver adapter（待真实 pin）

预计只读接口是：
- Profile：alpha[4]、L[4]、z[4]、price[4]、p[8]、tauD[4,4]、tauL[4,4]、固定 driver 与同一全局可行集。
- solve(profile, work)：返回完整可行 x[4]/Y[4,4]、每行 waterfill 记录、实际 full20D gradient/Gamma 与完整终止/失败前缀。
- full(profile, q, work)：同一实际 q 的 value、全部20维 gradient、initial_gradient、观测根残差；initial_gradient=g_x+d/H'，不减 carry Lambda。

以上是接口约定，不是该未来源的事实 pin。approx waterfill 使用 reduced envelope proxy 时必须标示近似；接纳仍按实际 full20D 残差及其相应数值口径。lambda*slack 只有精确阈值与真实可行性下才是数学 dual bound；普通 F64 记录不自动满足条件。

## 局部 VJP adapter（本件源码）

MomentNode 保存同一 forward 节点的 p、Y、V、k、Delta、rho、lambda、beta 和公共界 M。node_vjp(node, cotangent, root_residual_tolerance=...) 输出：

| 输出 | 含义 |
|---|---|
| continuations | 传给每个 child value 的 cotangent |
| probability_tangent | law 单纯形切向 partial 的代表；不能随意用来提高预测收益 |
| probability_logits | 仅连续 softmax 模型的 logits partial |
| additive_reward | k 的 cotangent；费用和奖励各按原表达式接一次 |
| delta/rho/lambda/beta | 本节点 driver 的全部直接 partial |
| observed | 原质量、均值/方差、根残差、slope 和权重和；全为浮点诊断 |

输入在 bounded moment 域：Delta,M 属于 [1e-8,1e6]、0<=lambda<rho<=1e6、beta>=0、beta M<=1；Y,V 属于 [-M,0]、k<=0。这是该局部 adapter 的明确限制，不能据此收紧或改写已冻结的其他 solver 域。未声称任何该域外实例有此 adapter 的执行资格。

不静默归一化 p。质量容差 1e-12 仅是浮点输入 guard，实际 mass 原样返回，不成为实数单纯形认证。root_residual_tolerance 必须由未来已冻结 forward 协议明确传入；局部函数不决定全局根资格，也不把 residual/slope 当全部 roundoff 上界。

p、Y、V 的来源接合、所有 child 是否属于同一参数快照、public graph 完整性由 caller 冻结。源码不解决参数化 support 的移动；若 support/observation 随参数变化，其路径必须在 dY、转移重参数化或合法 likelihood-ratio 导数中另接。

实际 law 若依赖控制或初态，caller 还须回传 D_q p、D_z p。既有固定 law 的 waterfill/强凹证明和 initial_gradient 捷径不会自动覆盖这种新结构；应另审控制梯度、支撑残差和全局性，不能仅替换 Profile 的概率值。

## Batch、共享参数与梯度分工

每个公开状态独立 assemble law、solve 和 backward。一个 batch 的目标 J=sum_b nu_b V_b，以 nu_b 作为根 cotangent；任意额外外层 cotangent 再相乘。共享 w 收集所有节点、所有请求、encoder 和真实 decoder 的梯度。固定参数快照完成全部条件原子后才更新；不在一个 law 的中途更新权重。

已知真实 law 的受控合成机制可以直接使用同目标 envelope。未知 law 的控制器使用预测时，预测 law 在收益学习路径 stop-gradient，proper-score 路径保留；若共享 backbone，detach 整个预测 law 张量而非仅 freeze head。生成器对固定 q 的真实监督梯度、真实策略链的 actor 梯度、预测模型最优值 surrogate 三者分别报告。错误模型的 argmax 不能替真实目标触发 Danskin 消项。

外层 observation 分布若真实依赖训练参数，另加该分布的 pathwise 或 score 项；常见固定数据集权重 nu_b 不依赖 w 时不加伪项。真实价格、偏好与测试标签不是可学习的 NDU 旋钮。

## 实际证据与失败口径

未来资格会把每个 primitive forward 节点与对应 partial、重优化扰动、非零 seed、batch 共享上游路径都完整保存。不能只保留通过的坐标，也不能只对单 profile 扰动却宣称共享 w 的 batch FD。

所有模块的新入口数、求解次数、根次数、模型 F/B、更新、字节和实际时间按实际菜单计数；本件没有未来菜单、未来 SHA 或预填通过数。候选还没运行，当前只能声明源码/数学审阅范围。

求解器、VJP 与真实质量资格是三个不同证据范围。语音静音/均值和文本 bigram 等合法 baseline 必须在实际效用/成本报告中保留。原测试已观察；本件不授权重用为新的独立确认集。
