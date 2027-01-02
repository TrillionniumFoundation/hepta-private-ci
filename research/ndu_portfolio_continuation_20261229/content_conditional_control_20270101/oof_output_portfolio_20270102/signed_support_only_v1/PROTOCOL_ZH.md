# 已保存 OOF 输出的反向射线：保守支持界有限步协议 v1

## 1. 本次新增、固定输入与不变量

本次只从已发布的四条 OOF 输出零点方向证据计算四个精确有理有限步及改善下界。原方向的坐标点积、四套 OOF 神经输出、训练和读回均不重做。唯一数值输入是原公开 RESULT.json：Git blob 51c09146cc443220b1a71d0e3d5557a84db30c27，96878 字节，SHA256 9f4130b61baa597bf116cd07c17b19e87fb551a298a933816b9360531d4f7adc；原科学 source freeze 为 fc18bc5c0bbdb16d2872fce212cb53996cd66a68699ac81439ee18b1125ec4d6。本协议不读取私有逐行 C/A/Q，也不读取已恢复的实际 Q 均值。后者只能进入以后独立声明的 tight-Q 比较。

原公开证据已发布在 content_conditional_control_20270101/oof_output_portfolio_20270102/actual_v1/RESULT.json；其独立读回最终提交为 63760bf8ee7ed802cf9b81ad2df54ad2224025ac。已有 OUTPUT_PORTFOLIO_CONCAVITY_ZH.md（blob 3738585691d84ec36c4125c10189bed3b888d1da）给出固定质量目标与输出组合凹性。本次是该定理的可执行保守推论，不重复声称新增通用凹性定理。

原四套输出 P_k 是同一任务、同一目标和相同有效前缀下已经保存的 OOF post-tanh 波形，k=0,1,2,3 对应 ridge 1e-6、1e-3、1、1000。每个原子 P_ij,t_ij∈[-1,1]，0<L_i≤4096。speech 共64行，行权重 p_i=1/128，总质量1/2；image 总质量1/2，在整个候选族内固定且支持在[-4,0]。image 的原始原子仍未知。本次只用这个主支持，不使用条件性的更窄支持，也不从旧跨环境 image 数值反推原子。

保留冻结质量目标
\[
F(Y)=E Y-\beta(\sqrt{1+\operatorname{Var}Y}-1),\qquad
H(U)=a_H U+\lambda\log\cosh U,\quad U=H^{-1}(F).
\]
精确常数为
\[
\beta=3602879701896397/2^{55},\quad
a_H=2296835809958953/2^{51},\quad
\lambda=5764607523034235/2^{60}.
\]
a_H 是实际 literal binary64(1.02)，不等于把 binary64(.02) 作为精确实数再加1。以上均直接与原 RESULT 的 word-exact 字段核对；β、费用和评分权重不为新结果调节。

## 2. 新的物理候选族与旧结论的关系

新增允许极性翻转的实际输出组合 x(w)=Σ_k w_k P_k，Σ_k|w_k|≤1。三角不等式保证每个有效输出坐标仍在[-1,1]。负权表示在固定评分前翻转波形，不是负概率或修改效用评分权重。原非负 simplex 的“零输出唯一最优”结论保持原样；新族严格扩大允许的物理输出。

固定 image law 时，所有联合原子仍在[-4,0]。原定理中的 Φβ 对原子向量凹，并在 β·4≤1 时逐坐标非减；每个 speech 原子为负平方误差的凹函数，因此 F(Y(w)) 在 signed l1 球上凹。这个定理并不表示本次求解了整个 signed l1 球。本次只评估四条 w=-αe_k，0≤α≤1 的有限步下界。

四条原方向上界均严格负，因此在相同零点，反向的方向严格正。程序必须读取原有有理区间 [g_k^lo,g_k^hi] 且要求 g_k^lo≤g_k^hi<0；反向区间是 [-g_k^hi,-g_k^lo]，采用 g_k=-g_k^hi>0 作为下界。这一步不重新计算方向，不将未知 image 原子换成任何点估计。

## 3. 保守曲率与额外均 MSE 保留门

对一条 P，令每行
\[
a_i=\operatorname{mean}_{j<L_i}(t_{ij}P_{ij}),\quad
q_i=\operatorname{mean}_{j<L_i}P_{ij}^2,\quad
A=\sum_{\rm speech}p_i a_i,\quad Q=\sum_{\rm speech}p_i q_i.
\]
在反向输出 -αP 下，
\[
y_i(\alpha)=-1/4-\tfrac12\operatorname{mean}(t_i+\alpha P_i)^2
=y_i(0)-\alpha a_i-\tfrac12\alpha^2q_i.
\]
故 A_-=-A，q_i 不变。公开 RESULT 含精确 A，但不含 Q。本次固定使用
\[
0\le Q\le\bar Q=1/2,\qquad
\bar L=(1+8\beta)/2.
\]
这不是对实际 Q 的测量或重建。

记 G(α)=F(Y(α))。在上述盒内，0≤∂Φ/∂y_i≤p_i(1+4β)，风险部分 Hessian 的二次型上界为 βΣ_i p_i v_i²。又有 |y_i'|≤2√q_i、y_i''=-q_i，因而
\[
0\le-G''(\alpha)\le(1+8\beta)Q\le\bar L,\quad 0\le\alpha\le1.
\]
原全局混合质量方向为正不自动保证 speech 均 MSE 保留，因此本次显式追加 A_->0 条件。这改变候选可行域；若不满足，程序返回 NO_STEP_EXTRA_MEAN_MSE_CONSTRAINT，不强行采用。

speech 64行的均 MSE 满足精确恒等式
\[
\overline\ell(\alpha)-\overline\ell(0)=-4A_-\alpha+2Q\alpha^2
\le-4A_-\alpha+\alpha^2.
\]
故 α≤2A_- 足以保证下降至少2A_-α。这里是 OOF 的经验均 MSE，不是 fullfit train、validation 或 test 的保证。

## 4. 不扫描目标的固定步长与下界

每条满足 A_->0 的反向射线固定计算
\[
c=\min(1,g_k/\bar L,2A_-).
\]
取不超过 c 的最大二进制幂 α=2^{-k}，整数0≤k≤1074。程序用精确整数位长确定初始 k，至多调整一次，并核 α≤c<2α。若没有这个范围内的正步长，返回 NO_REPRESENTABLE_DYADIC_STEP，不向上舍入或修改约束。

固定可报告下界为
\[
\Delta F\ge \alpha g_k/2>0,\qquad
\Delta U\ge\frac{\alpha g_k}{2a_H}>0,\qquad
\overline\ell(0)-\overline\ell(\alpha)\ge2A_-\alpha>0.
\]
第一式来自 Taylor 余项及 α\bar L≤g_k。由于 F≤0，U≤0，且 a_H-\lambda≤H'(U)≤a_H，得到第二式。该 U 下界是实数 H 的单调比较，无需计算任何 inverse root。

程序同时原样保留四条结果。可执行的 advisory 索引选择规则预先固定为：最大“已证明的 ΔF 下界”；精确相同则保留原 k 顺序先者。这不是比较真实 ΔF，也不是四射线或联合权重的全局最优证书。零条通过允许 selected_index=null。

## 5. 原语、输入、一次性与真实工作账

certificate.py 仅用 Python 标准库 int/Fraction/hash/json，精确读取原有 ratio words。RIDGES 浮点字面量只用于固定标签身份，不参与数值证明。没有 NumPy、Torch、模型、tanh、exp、sqrt/isqrt、拟合、优化扫描或 NDU 逆解调用。

冻结闭合集合恰含 certificate.py、PROTOCOL_ZH.md、INPUT_REFERENCE.json；SOURCE_FREEZE.json 列逐文件 bytes/SHA，调用者额外固定其 SHA。运行前后分别核三个成员、freeze 与唯一公开输入；输入只解析一次。任何身份不符或异常均停止，不换输入、不重试。输出目录必须不存在，由入口原子创建并写 ONCE.json；完成或普通失败写 RESULT.json。外部杀死导致来不及写结果时，未完成工作记为未知，不能当作0。

预声明上限：

| 工作项 | 上限 |
|---|---:|
| 原报告验证 / 反向候选 | 各4 |
| ratio 字段解析 | 36：每条3参数+2支持+1image质量+1A+2方向端点 |
| dyadic 尝试 | 4 |
| 二进制幂候选 | 8 |
| 有限步有理不等式检查 | 24：每条6项 |
| 下界排名比较 | 3 |
| 输入成功读取 | 2次，共193756字节 |
| source/freeze 控制成功读取 | 8次 |
| 新坐标乘积、模型、逆根、实际Q读取、image/validation/test读取 | 全部0 |

计数是上述语义操作次数，不冒充 CPU 整数乘除的逐条硬件计数。所有错误保留截至异常的实际计数。程序记录真实 host 用时和 I/O 字节。资源范围为单进程、1 CPU affinity、RLIMIT_AS=256MiB、CPU上限5秒、入口墙钟alarm15秒；调度端再设不超过30秒的外层截止。输入和源的准备、Git/Library保全是控制 I/O，和本次有理证书计算分别说明。若出现普通异常，本次仍消耗了真实工作，必须保存而不能无痕重提。

本次新增规划/核验费用仅实记，没有自动扣入原 common_value 的训练质量标量。因此上述 ΔF/ΔU 不是付费推理 portfolio 的净收益。

## 6. 采用与泛化边界

此结果只对已保存的 OOF 输出、精确 PCM 目标和有效长度所定义的经验实数函数成立；OOF 此前已参与 λ 选择，不能称新的未见验证。既有 holdout 被看过的事实不改变。物理权重/波形文件不写，authority=DENY_ALL。

当前没有把 -αP 变成可部署单个 head：OOF 由四个 fold head 产生，原只保存 tanh 输出，并未保存全部 logits/完整可恢复折内 head。一般 -αtanh(z)≠tanh(-αz)。α=1 是对已有波形翻转极性，不能包装成新训练或新神经推理。

后续落地须单独验证 binary64 缩放、实际算术与保存/PCM 编码误差，以及需要的 validation/任务保留门；不能把极小理想实数增益当作已经实现的音频质量提升。本次也不重新解码、播放或渲染音频。

真实 signed 联合最优仍需各行的交叉 Gram 项 mean(P_kP_l) 及可执行成本/约束。现有 A 和每射线 Q 不能恢复这六组交叉项：相同目标0下，P1=(1,0)，P2=(0,1) 与 P2=(-1,0) 有相同各自平方范数而组合误差不同。该缺口不通过臆造独立性闭合。本次结束后可继续独立 tight-Q 比较或合法配对 Gram 采集，但不扩本次固定任务。
