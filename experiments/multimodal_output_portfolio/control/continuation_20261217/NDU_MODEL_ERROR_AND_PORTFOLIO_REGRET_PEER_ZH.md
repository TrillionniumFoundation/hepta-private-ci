# NDU 模型误差与策略损失：独立数学审阅

结论：**PASS_STATIC_UNDER_DECLARED_COMMON_MODEL_AND_UNIFORM_POLICY_ASSUMPTIONS**。
最终稿无本次范围内的数学阻断；这是条件定理审阅，不是实际模型误差、训练近优性或总体收益的验收。

## 1. 精确对象与实际阅读

- 文件：NDU_MODEL_ERROR_AND_PORTFOLIO_REGRET_ZH.md。
- 旧稿：225 行、15,152 B，Git 6c0bc6deec09218b81090fa0c5fa590893c7a664，SHA256 4d93fe9a5855b3325adab498ab55c17cb618845117fc7686246e95d6e7a2a463。
- 最终稿：233 行、16,313 B，Git 72ff1b2d2f92cf35dabba316bebf6d54072f4739，SHA256 6675b7ed795f0c9bd364f7c930f5eb3970f4a6b101a5c7094045465aa0d8626a。
- 两稿均从作者实际本地文件完整读取；独立计算 UTF-8 字节数、行数、SHA256 和 Git blob SHA1，最终稿另与 Git 原文核对。
- 最终差分只有四段补充及末行审阅状态：学习 SDE 解的条件、S²/H² 定义、乘积鞅可积性、固定真实效用；公式全部未改。净增 8 行；删除这四段并恢复旧状态行，逐字还原旧稿。
- 本次复推全部命题及反例；未重新阅读所列论文全文或全部历史仓内证明，不将引文目录当作本次外部来源验证。

## 2. 连续 forward 误差

真实闭环 drift/diffusion 的状态 Lipschitz 界，配合沿学习轨迹的 L² 模型残差，足以得到
\(m'(t)\le[2L_b+u+(1+v)L_\sigma^2]m(t)+\varepsilon_b(t)^2/u+(1+1/v)\varepsilon_\sigma(t)^2\)。
drift 的 Young 系数及 diffusion 的 Frobenius 平方系数均正确；Grönwall 得到正文 \(M_t\)。
新增学习 SDE 存在唯一平方可积强解的前提必要且足够明确，不必令学习系统与真实系统具有相同 Lipschitz 常数。
共同状态、提升映射、初值、噪声与可行策略类是比较条件；该式不自动提供路径最大误差、停止时刻或边界穿越误差。

## 3. BSDE 表示与误差常数

差商线性化的符号正确：\(d\Delta Y=-(\alpha\Delta Y+\beta\cdot\Delta Z+\rho)dt+\Delta Z\,dW\)。
采用 \(d\Gamma=\Gamma\alpha dt+\Gamma\beta\,dW\) 后，乘积公式的交叉项抵消 \(\beta\cdot\Delta Z\)，得到正文的正号表示。
有界 \(\alpha,\beta\) 给出 \(\Gamma\in S^2\) 以及
\(\mathbb E\Gamma_t^2\le \exp[(2L_y+L_z^2)t]\)；不是遗漏 \(g_z\) 的仅 \(e^{L_y t}\) 界。
\(Y,\widehat Y\in S^2\)、\(Z,\widehat Z\in H^2\) 使
\(\mathbb E[\langle M\rangle_T^{1/2}]\le\|\sup\Gamma\|_2\|(\int|\Delta Z+\beta\Delta Y|^2dt)^{1/2}\|_2<\infty\)。
因此该局部鞅属于 H¹，取期望合法；无需另假设 Y/Z 更高阶矩。
对终端和 driver 分别用三角不等式及 Cauchy–Schwarz，恰给正文 \(k=L_y+L_z^2/2\) 与 \(\mathcal E_T\)。
Brownian 表示性质、标量 BSDE、固定真实 \(g,G\) 和所写可积性必须保留；二次 entropic driver 不能无条件代入全局 \(L_z\)。

## 4. 同策略类 regret 与离散 TV

统一 \(|J-\widehat J|\le\mathcal E_T\) 和真实模型内 \(\delta_{\rm opt}\) 全局差距，经三项相加给 \(2\mathcal E_T+\delta_{\rm opt}\)；不需要上确界被取得。
有限参数或有限动作训练的局部驻点不提供该 \(\delta_{\rm opt}\)；比较全部可行策略还需正文的 \(\Delta_\Pi\)。
两个模型值各有独立绝对数值上界时，差值门 \(2\mathcal E_T+2\varepsilon_{\rm num}\) 的方向正确。

有限联合核采用 half-L1 TV，\(|E_Pf-E_Qf|\le\delta(\max f-\min f)\) 且两个期望至少为 \(\min f>0\)。
由此 \(\eta^{-1}\log[1+\delta(e^{\eta W_q}-1)]\) 及零风险极限 \(\delta W_q\) 正确。
正文先固定真实 payoff 换核，再在学习核换 payoff；利用 CE 单调性、现金平移和 sup 范数 1-Lipschitz，得到 \(\varepsilon_r+\gamma e_{\rm next}+K\)。
前缀折扣乘积、终端全乘积和空乘积约定均正确；同策略值的统一界必须覆盖全部所比较 continuations，不能只验证最优表。
同菜单、相同风险/折扣规则、共同历史状态是必要条件；边缘分布准确不能替代联合核准确。

## 5. 适用边界与最终小修

硬阈值 \(G=1_{\{x\ge0\}}\)、初值 \(\pm\varepsilon\) 的反例正确：初值距离趋零而效用差恒为 1，恰违反终端 Lipschitz 条件。
768→16 或每模态 768→4 的秩亏可造成任务相关别名；有限样本可分、cosine 或前向成功不证明总体决策充分性。
随机费用留在联合 payoff，确定的当前费用才可现金平移；未知失败成本仍未知。
最终补充固定真实 \(g,G\) 并要求最终 checkpoint 或统一联合模型类上的界，堵住了评分器偏置自抬高的目标更换。
连续 STOP/reset、量化、统计误差、共同策略类之外的表示差与实际可验证常数仍需各自证据；本审阅不将其改成已闭合。

本次仅文本阅读、直接数学推导及纯文件/字符串身份核对；未 AST、import、编译、测试、模型、RNG、H 或 ref 操作。
