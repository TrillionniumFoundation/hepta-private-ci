# 可见视频修复：V2 的实际三臂与解析强对照

## 状态与相对 V1 的更正

这是未执行的独立候选。原 V1 packet（SHA256 c8d0c63b5f9a0ab57de67841aa7d132d29c3948dfa40d17e7182204b3e1991e1）与其源码保持不变。本版还没有选择新的 16 行，没有打开新标注、媒体或目标，没有加载模型，也没有执行资格。

V1 理论文案曾把一般二元 C0 的变量写为 \(2\sqrt{p(1-p)}(V_+-V_-)\)。实际继承的固定内核 12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd 使用
\[
 z=\sqrt p\sqrt{1-p}(V_+-V_-).
\]
本版明确以无额外 2 的定义为准。原相同子值例中 \(z=0\)，所以那些例子的结论不受影响；没有为此重跑原数值。

另一个更实质的变更是：V1 中的 16 tick 结果不进入视频修复输出。一个执行完全相同可见决策、直接实施完全相同修复的程序，可以省掉这些 tick。已知这种结构性支配后，不应再执行该臂来凑实验。本版实际只运行 fixed_no_repair、fixed_repair、paid_router；Hepta 兼容费用及 NDU 仅解析比较，标志 actual/executed=false。

## 实际修复与联合效用

可见视频是四个 32×32 RGB 帧，其中第 0、3 帧可见，第 1、2 帧缺失。固定修复按每个可见像素 a,b 的精确整数三分之一插值，分别输出最近整数的 (2a+b)/3、(a+2b)/3。分母 3 不产生半整数 tie。16 个块只是该新视频修复的循环拆分，不能称为 16 个物理 QVI tick。修复后仍调用原完整四模态 compose、实际硬 codec、可见样本不变检查与 exact_reward。

其余文本、图像和音频 head 值、完整 825327 参数 owner、3072→5 输入映射、400-state 初值和完整 readout 均不变。新修复是显式 post-head 输出算子，不冒称它由原有限盒 tanh head 自动实现，也不声称训练了新的 foundation encoder。

原联合质量为
\[
 G=\tfrac12 \operatorname{mean}(q_\text{text},q_\text{image},q_\text{audio},q_\text{video})
   +\tfrac12\min(q_\text{text},q_\text{image},q_\text{audio},q_\text{video}).
\]
因此必须重新计完整四模态质量，不能把视频单项改善当作联合质量或 CE 改善。

## 条件选择的确切含义

令 r 为两个可见端点帧的平均绝对差除以 255。冻结模型给出两个条件 gross CE 假设：
\[
 \widehat V_0(r)=11/16+5r/16,\quad
 \widehat V_1(r)=1-25r/288,\quad
 \widehat\Delta(r)=(90-115r)/288.
\]
这些曲线是预先声明、尚未经自然数据校准的条件价值假设。它们不是连续像素插值的真实 MSE，也不是从新隐藏目标计算出来的在线优势。若把这两条曲线解释为条件指数矩 \(\widehat M_a=e^{-4\widehat V_a}\)，则比较条件期望指数效用等价于比较 \(\widehat V_a\) 减去本行动的新增费用。

令 P=1/2000。实际 paid_router 已付的一单位路由费对 stop/repair 两选项相同；选择 repair 当且仅当 \(\widehat\Delta>P\)，相等时 stop。固定两臂不计算这套条件模型。三臂分别按每次独立部署收取 15、16、16+1{repair} 单位，另加原 setup/copy 费。所有实际算法调用与真实进程 CPU/wall/写盘成本另外完整保存；这些抽象单位不是测得的延迟。

本次离线配对评估可以共享同一行已付的完整 root/head 返回，但每个独立部署仍必须支付自己的 root 工作。不能用共享评估时间声称更低端到端推理延迟。所有臂使用相同 owner 和相同新观测；没有一臂额外得到 target、参与者 ID 特征或更多学习参数。

## 可实现的两种可见情形

下面是合法有限盒 head 类中的另一个可实现配置，不声称当前固定 d891bc owner 在自然样本上输出为 0。令视频权重为 0、bias 为 −4，则 tanh 后 RGB round 给缺失像素 0；其他三模态取准确、共同的固定合法输出。
S：可见端点都为 255，缺失目标也为 255；不修的联合质量是 11/16，修复是 1。
U：第一个端点为 0、最后一个为 255，缺失目标都为 0；不修是 1，修复是 263/288。
可见 r 分别为 0、1。这里的质量可以直接由原硬 MSE 与联合最小值公式推出。并未读取新自然样本或执行新的 scorer。

在两情形等权且共同 setup/copy 相同的例子中，fixed_no 的净值为 (0.6800,0.9925)，fixed_repair 为 (0.9920,263/288−0.008)，paid_router 为 (0.9915,0.9920)。相同决策但多付 18P 物理边费用的兼容 H 臂为 (0.9825,0.9920)。以 η=4 的指数 CE 比较得到 D>H>R>N。这个例子说明有条件的修复资源分配可以有价值，不能证明 16 tick 自身有价值，更不能证明当前自然 cohort 的收益。

## 必须保留的同决策直接实现

旧 paid_router 的阈值为 P；Hepta 兼容条件选择的阈值为 19P。一般 r 下两者决策可能不同。因此实际 paid_router 不是自动的 policy-matched 强对照。

本版另外记录解析策略：按同一 \(\widehat\Delta>19P\) 决策，直接重用已经实际生成的不修或修复硬 payload。这个 matched direct 的费为 16+1{repair}；H 的费为 16+19·1{repair}。两者同 row gross 完全相同，净值差精确是 18P·1{repair}。对任意真实归一化、相同 context 权重的 law，
\[
 M_H\ge M_{\mathrm{matched\ direct}},\qquad
 CE_H\le CE_{\mathrm{matched\ direct}}.
\]
这不需要执行旧 kernel、物理 rollout 或额外媒体生成。解析选择和 exact fee 运算仍单列保存，不伪装成实际 H 运行。

对 NDU，令 \(x=G_\text{repair}-9P\)。仅在 \(x\ge0\)、固定 \(\rho,\kappa\ge0\)、相同子值时，隐式备份满足
\[
 H(x,x)=F^{-1}(x)\le x,\qquad F(v)=(1+\rho)v+\kappa v^3.
\]
所以有同样的条件性上界。若新数据使 x<0，本版把这项 NDU 上界留空，不把 CE 支配偷换成无条件 NDU 支配。stop 始终不穿过额外 cubic。一般真正有用 continuation 必须比较 \(m-A\tanh^2 z\) 与 \(F(E+c+k)\)，而不是只看 repaired gross 上升。

若以后要运行真正 Hepta 臂，必须先冻结一个实际使用后续 state 的输出算子，并保留同信息、同决策直接实现。这里没有这样的新物理贡献声明。

## 偏好与 portfolio 的范围

driver_raw 是两个行动的输入执行器，用于 OFFSET*tanh(raw+sign·DELTA)；它不是可训练的 ρ/κ/A 评价权重。原 C0 参数函数的 BASE/SCALE/WEIGHT 固定，物理 state 改变可间接改变系数。对固定此语义可以比较其 NDU；若未来直接重训外生偏好函数，则必须另列共同评价标尺。外部 CE 门本身不能使不同效用函数自动可比。

原 E/A/B 是同一状态上的动作概率，A/B 并不直接代表四模态 portfolio。每次原 terminal 都执行四头。本版只是明确选择视频是否修复，其他模态按原输入/头/可见复制合同保持。它是一个小的、可检验的模态资源分配接口，不是完整基础模型的多模态最优分配。

## Prospective 解释

原 train8..15 与 eval0..7 均已暴露，不属于本版新评价集。新 selection 必须在源冻结后仅从公开视频 metadata 生成；所有旧 16 个 participant 组排除。规则并非对 participant 总体均匀随机抽样，不能直接给总体无偏保证。foundation 预训练数据是否包含 EPIC 不由此证明。

本版固定算法和所有 owner 后仅做一次新 cohort 评价；不给新数据选择 owner、位置、阈值或修复公式。16 行配对结果只能支持所声明的 prospectively frozen 规则在这些新准备观测上的评价。失败无替补，结果不佳不改阈值重跑。
