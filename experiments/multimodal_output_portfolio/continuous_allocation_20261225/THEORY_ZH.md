# 真实 QVI 动力学中的连续份额反馈

## 1. 让 portfolio 成为可实现的控制变量

固定终端律的随机选路与连续物理分配是两个不同问题。若两个动作的终端指数矩为 mA、mB，随机选 A 的概率为 alpha，则矩为 alpha*mA+(1-alpha)*mB。固定正风险参数下最大化 CE 等价于最小化此线性矩；无额外约束时存在端点最优解。

本 profile 改为在状态更新前混合两个有界 held-input actuator：

`x_t = e + delta_B + alpha_t*(delta_A-delta_B)`，

其中 `delta_A=.25*tanh(v_A)`，`delta_B=.25*tanh(v_B)`，`alpha_t=sigmoid(w'phi(S_t,e,B_t)+b)`。这是一个连续物理输入，随后只执行一条真实 QVI 轨迹。非线性的状态更新与输出 head 意味着其终端律一般不等于两个端点律的概率混合。这里两个 actuator 是神经动力学输入方向，尚未赋予“文字预算”和“图像预算”的物理含义。

两段各16个原始QVI ticks；每段开始都根据当前状态选择连续份额。policy特征包含八个当前边界、五维encoder和两维精确账本的归一化读数。完整400维law仍参与演化。使用部分特征定义一个受限反馈policy是合法的；不能因此声称15维特征足以表示所有最优policy。

终端使用独立已固定的all-eight boundary读出及原双输出head。观测只含32个可见像素，推理函数没有label或目标入口。两个份额都在实际到达该状态后计算，不预读未来状态。

## 2. 全局目标与完整反馈导数

目标仍是固定 eta=4 的终端 entropic CE，token正确性与图像误差合成后进入指数；训练使用连续图像，序列化需要另行评价。费用为 encoder 1、32 ticks、两个allocation调用各1、paired head 2，总work=37。这个抽象费用固定后不对它求导。

对于一个片段的实际 held-input 余切 `g_x`，有

`g_alpha = <g_x, delta_A-delta_B>`，

`g_logit = g_alpha*sigmoid'(logit)`。

除更新actor权重外，必须把 `g_logit*w` 经过当前边界归一化传回该片段起始状态，并将encoder部分传回同一个encoder。第二段的状态余切还必须通过第一段QVI反传。这是连续反馈对早期参数影响的路径，删掉它不再是同一全局目标的总导数。

实现从终端head开始，对两段反向调用既有完整law `pullback`，保留boundary、active、age、escape四组余切；再应用各节点actor的状态反馈项；最后对唯一初态调用一次 `initial_pullback`，包括ResetDeposit。每段全部16个held-input余切均求和。driver、encoder和head为共享参数，所有访问的贡献累加到同一参数块。token概率的law-changing项由已固定的 `joint_loss` 给出，不能用效用噪声敏感度Z代替这些参数导数。

在固定预算菜单、原QVI的光滑deposit与严格可行的参数邻域内，这是普通有限复合函数的链式法则。它不需要把离散token抽样路径当成可微；token law在目标中被精确求和。参数box边界的受限优化应另用可行方向或投影，不将无约束导数当成边界最优条件。

## 3. 对最优控制结论的影响

连续份额具有非线性的动态后果，因此前述随机菜单的端点论证不能移植到这里。反过来，连续份额也不保证内点最优，更不自动给出Merton的逆协方差公式。给定光滑Hamiltonian H，对可行份额区间的内点候选需要 `dH/dalpha=0`；端点需要对应单侧条件。只有证明合适的凹性和控制可实现性后，局部条件才足以推出全局最优。

本profile的sigmoid actor且参数限制在[-16,16]，通常只能产生严格内点份额；它不是全部可测[0,1]控制的完备参数化。资格脚本可以直接注入端点来核对actuator语义，但这些注入不是学得的actor输出。

这是原有Hepta动力学上的连续控制原语，不是一般内生preference NDU或完整Merton问题的求解器。后续若把两个方向连接到实际模态decoder、计算时钟或专家，需要补齐其状态、真实成本和噪声协方差定义。当前原语先解决“物理连续分配及其反馈导数是否真实接线”的问题。

## 4. 执行前的资格约定

`QUALIFICATION_PROTOCOL.json` 固定合成seed、teacher身份、差分方向和误差阈值。只用三个合成观察，不读取handwriting训练、validation或confirmation。检查完整反馈梯度、故意删去状态反馈的负对照、同actuator时份额失效的恒等性、四个端点路线，以及物理混合与随机选路的实际律差异。所有输出与失败都保留；该资格不用于选择模型或宣称任务性能收益。
