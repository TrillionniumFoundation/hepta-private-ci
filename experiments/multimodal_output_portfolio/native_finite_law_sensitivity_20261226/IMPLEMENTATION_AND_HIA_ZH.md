# 全模态 NDU 输出组合：训练实现与 HIA 分工

依据研究分支408 `1ac251d50a278a1ae10df40a95e1f77a715d830a`、原生加权条件律406、完整概率导数407，以及Hepta固定源 `e8e4620c38ddad64a57a8fc54aed027fb85b82b7`。新原生导数已经主审；执行器与数值测试结果分别保留。

## 1. 控制问题怎样成立

Encoder可以把文字、声音、图像、视频转换为生成过程的条件初值。初值还应包括缺失模态掩码、可观察信息、预算、已有输出和Hepta carry/reset状态。只有这些变量足以确定未来条件律，才能视作Markov状态；否则需belief或等价历史表示。拼接四个embedding本身不证明状态充分性。

需要同时决定产生哪些输出、怎样分配生成计算。输出没有金融资产的可交易财富过程，因此可以借用Merton的随机控制结构，不能直接套用其封闭解。用户要求的模态、同步、预算、最低质量应进入可行域；可互相抵消的加权总奖励可能违背输出规格。

| 变量 | 含义 | 接口位置 |
| --- | --- | --- |
| 条件事件概率 p_i | 给定状态和控制的下一状态/continuation law | 条件期望及C、B、Z |
| 策略概率 π(a∣s) | 控制器选择动作的随机性 | actor与明确选择的策略目标 |
| 资源份额 α_m | 各生成任务的计算或输出配置 | 预算动态和动作可行域 |

三者不能直接互换。406/407和新原生导数针对第一种概率。路由softmax只有在目标确实把动作随机性纳入条件law时才参与相应期望。

## 2. 连续目标与有限实现

可研究受控状态dS=bθ(S,a)dt+σθ(S,a)dW与预算dB=−c(S,a)dt，递归效用为Y_t=G(S_T)+∫f(S_s,a_s,Y_s,Z_s)ds−∫Z_s dW_s。在明确的正则性、适应性、比较条件和可行控制类下，Markov值函数对应半线性HJB，Z=σᵀ∇V。停止需要障碍G−V；最终时间、预算耗尽、first-passage/reset边界必须另定义。加入跳跃时，生成元和反向未知量也须相应增加。

这是建模目标。可执行有限近似还须明确可见状态、动作、条件事件、transition、terminal decoder、费用与时间单位。物理状态400维不等于噪声400维或偏好维度；已有E/A/B动作也不等于四模态输出组合。[连续比较审计](../ndu_continuum_audit_20261225_418/THEORY_ZH.md)与[blocker清单](../RESEARCH_BLOCKERS_20261225.json)保留这些条件。

## 3. 完整条件律导数解决什么

有限原子定义p_i=w_i/W、μ=Σp_i x_i、ν=Σp_i y_i。中心化a_i=x_i−μ、b_i=y_i−ν后，C=Σp_i a_i a_iᵀ、B=Σp_i b_i a_iᵀ，回归满足ZC=B。Z是continuation对状态增量的回归敏感度，**不是参数梯度**。

完整方向为dp_i=(dw_i−p_i dW)/W、dZ=(dB−Z dC)C⁻¹。dC、dB同时包含概率、状态、continuation和费用来源路径。固定p、x、C只更新continuation会漏项。407独立有理数/原始多项式核对完成56个精确断言；新原生候选使用同一加权primal及同一Cholesky因子。[完整推导与原件](../population_moment_sensitivity_20261226/)

反向把mean、stored covariance、raw B和Z的cotangent合并一次，返回raw weight、increment、utility的cotangent。上游仍须连接encoder/Hepta状态、transition概率、增量、child continuation和child fee、当前费用及driver参数的真实依赖。

最大权重仅为数值缩放，其导数在归一化中抵消，不增加max选中分支项。零质量本版只允许固定支撑方向。奇异协方差、支撑改变、Q24/RN、hard argmax和codec不属于此光滑接口。

RatePerSecond存储C/h，cross_moment始终是raw B；solver内部同时使用B/h。Z的显式h两项抵消，但x(h)、y(h)、p(h)的来源导数仍保留。若seed针对B/h，先转换raw B seed，再加时间cotangent。整数duration_micros也不能当作可微连续时间映射。

## 4. 从局部算子到全局训练

真实forward应保存节点状态、控制、law、continuation和预算，再从根目标反向。测试中的标量C0剖面为(1+ρ)u+κu³=ν−A tanh²z，Q=u−k_current。局部导数包括ν、z、A、ρ、κ；当前费用在隐式反解之外。child fee若已进入y，就沿child utility回传。移动费用的非线性位置或重复扣除都会改变目标。

接入law VJP后，还要沿carry、first-passage/reset、belief、encoder与策略图反传。已有有限全状态图验证可以复用，新连接仍检查单位与图边。共享参数在不同节点上的贡献必须相加。

反向链提供参数化策略的梯度，通常支持局部优化。有限全动作动态规划若满足条件比较、可测选择和逐状态拼接闭包，可以对其完整有限控制类求最优；共享神经策略类一般不具备拼接闭包，不能据此宣称大模型参数全局最优。hard最优动作的唯一最优邻域envelope导数与动作切换边界也不同。soft策略、采样策略和枚举最优控制应分别定义和记录。

## 5. 收益必须由真实比较确认

固定law、同信息和成本下的停止支配结论仍有效。若策略不能改变信息、状态或最终输出law，增加计算不自动带来NDU收益。旧自然数据实验中部分静态/直接训练基线更强，负结果保留；自制两上下文分配表不能替代自然模型结论。

新实验恢复固定模型与原媒体窗口。完整encoder环境已完成，模型还需完整SHA。首窗口解码实际返回，运行后新增系统库身份需在明确的新producer中验收，原任务仍FAILED。之后还要完成16窗口、64次新forward和三个冻结方案。已经用过的8+8上下文仍是开发数据。[408进度](../PROGRESS_408_ZH.md)

比较需报告语义质量、全部训练/推理/失败成本、各输出最低质量约束以及选择和停止规则。能改变真实信息获取、状态转移或条件输出law的预算控制，是值得检验收益的机制。

## 6. HIA的直接用途和当前边界

本次读取固定源的[README](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/README.md)、[CURRENT](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/docs/CURRENT.md)及[v9 opcode catalog](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/docs/hia-opcode-catalog.v9.json)。

| 层 | 用途 | 证据边界 |
| --- | --- | --- |
| HIA控制/类型/资源/所有权 | 状态布局、预算、动作准入、调度、效果接口 | 已有有限integer actor和部分直接机器码/模块路线，按实际源和目标分别使用 |
| 编译器与agent工具 | 显式machine plan、模块合同、能力发现 | 文档有12工具目录及固定配对资格，不等于本次现网12工具全部调用成功 |
| 数值后端 | 条件law、矩阵求解、JVP/VJP、encoder、张量 | 本研究新增为Rust原生接口；所读v9的16类型/54指令没有F32/F64/张量/GPU原语 |
| 全模型训练 | 生成器、全局反向、成本评估 | 尚需浮点/张量设备接口、训练图、模型和数据 |

catalog没列浮点原语不意味着整数不能实现软件浮点；它意味着这些接口不能称为已完成的全HIA原生浮点训练栈。VM、LLVM、直接x86-64、ARM64与设备后端的语义和资格分别说明。

[NDU native value](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/docs/HIA_NDU_NATIVE_VALUE.md)及[bridges](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/docs/HIA_NDU_BRIDGES.md)描述固定Rust适配器、Q32仿射backup及有限排序/图控制，各有源pin。它们与非线性C0、一般FBSDE、新law导数是不同剖面。同信息、同目标、同算术的普通控制器可得同一选择，净成本与质量收益须实测。

当前可执行路线是HIA管理明确的控制、资源和状态合同，数值调用保留可追溯后端；接通完整训练链与真实基线后，逐项用同语义工作负载替换数值后端并测量成本。语言选择不会替代目标定义、条件law校准或全局最优证明。
