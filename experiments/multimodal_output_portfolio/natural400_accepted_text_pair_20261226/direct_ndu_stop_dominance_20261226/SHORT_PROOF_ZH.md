# 固定自然400终端表的直接 NDU 停止支配

状态：独立新理论与最小源码合同候选。未修改任何旧 profile、actor floor、owner、原结果或 Git ref；未运行模型、C0、exp/log、采样或新资格。唯一新增数据操作是对 stage372 已保存 Fraction 原值做 BigInt 读回检查，原文与结果随包保存。

## 0. 与已完成工作的关系

已发布 stage372 同 owner static8/dynamic8 结果，以及 stage375 的独立审查（commit 7c42409ce5dc46db855c15135942d0418d16bb4f；packet 89aee4f31e9d598147f841e0c908936622dd285e），证明固定八行终端表的外部 CE 支配。它们没有实现新的停止控制器，也没有把外部 CE 支配当作一般 C0/NDU 支配。本稿直接从原 C0 方程证明一个额外的、条件明确的 NDU 支配定理。

已有 finite-policy 理论/LP（dbab97bec28cd779a9e2998911631e6a74f203fc）处理19个可达确定性计划、243个 floor 角点表，以及完整策略在公共时刻的 CE 组合；LP18 已实际通过。已有 conditional-route LP 及14组资格（结果 commit 7f15c4aae3ae614a16c14c56d61950f8ca405f5f）处理固定可见类上的外部混合。这里复用这些结果，不重造或重跑这些求解器。新增内容是收费停止合同、C0 的直接支配证明、受 CE 约束的策略边界以及与真实新 owner 的一次有限对照接口。

## 1. 固定对象与两个目标

固定一个已认证 owner θ、其完整参数字、相同的 input-only observation、内部 innovation 核、C0 状态系数函数和目标评分规则。对八个已曝光训练 context i，权重固定为 w_i=1/8。目标不是在线控制器的输入。

每个 context 有根、4个深度1状态、16个深度2状态。历史 h 是已执行 action 与已观察 innovation 的 tuple；深度 d=0,1,2。内部节点动作 E、A、B，深度2只允许 E。内部 innovation 的真条件概率 p_h^a 必须来自原 target-free kernel。风险上界使用的 p_safe 或后验编码不准替代这个事件 law。

本稿首先讨论已保存的确定 hard target 下的精确质量 G_{i,h}∈[0,1]。一般目标 law 下，应另存 NDU 的终端质量 L_h 与外部矩 μ_h=E[exp(−ηG_h)|可见历史]，不能未经定义令 L_h=−log μ_h/η。η=4>0。

令 P=1/2000，a_i 为同一行 setup+copy 精确费用。原静态净值是
S_i=G_{i,∅}−a_i−15P。
动态路径的外部净奖励是
R_{i,h}=G_{i,h}−a_i−(16+18d)P。

原递归费用时序为：
E_h=G_h−9P，
Q_h^a=H_h^a(V_{h−},V_{h+})−18P，
V_h=−η^{-1}log Σ_a π_h(a)exp(−ηQ_h^a)，其中 Q_h^E=E_h；
根动态净值 U_i=V_{i,∅}−a_i−7P，静态为 E_{i,∅}−a_i−6P。
current fee 在当前 H 反解之外扣除；子值已经包含其后续费用。停止不再经过一个额外 H。根 setup/copy 只扣一次。

全队列 NDU 是 CE_η,w(U_i)。外部 CE 是
−η^{-1}log Σ_i w_i E_{π,K}[exp(−ηR_i)]。
两者需要分别求值。费用一致并不使这两个目标相等。

这些公式使用声明的精确实数 tariff。原机器代码还包括 G→F64、18*PRICE、root fixed-fee 加法、exp/log 与反解误差。本稿不把下面的实数界自动当作整图 IEEE outward 界。

## 2. 原 C0 的单调、比较点与共同盒

原 driver 为
F_h(y)=(1+ρ_h)y+κ_h y³，
F_h(H_h(u−,u+))=(1−p)u−+pu+−A_h tanh²(sqrt(p(1−p))(u+−u−))。
实际 frozen coefficient 构造和 Coefficients 准入给出 ρ≥0、κ≥0、A≥0；不是仅凭某个已返回的局部导数来假设这些符号。

ContinuationBox 的实际合同要求共同盒 I=[l,u]，宽 R=u−l，2AR<1。对于盒中两子值和所有 p∈[0,1]，原导数公式给出非负子导数；在有正事件质量的分支严格为正。于是 H 对所有存在的子值单调。F'(y)=1+ρ+3κy²≥1，F 严格递增且可逆。

特别地，任何 x∈I 满足 H(x,x)=F^{-1}(x)。若 x≥0，则 0≤F^{-1}(x)≤x；若 x≤0，则 x≤F^{-1}(x)≤0。x≥0 是下文上界的必要符号条件，不能删除。

本定理同时要求实际子值和比较点 (M,M) 在同一已准入盒内。对本深度2、G∈[0,1]、9P Emit 与18P Refine，盒的闭合可直接归纳，不需要假设未知控制解先存在：

深度 d 的所有行为策略值均位于
[−(9+18(2−d))P, 1−9P]。
叶值显然在 [−9P,1−9P]。若两 child 在下一层区间，H 的单调性和上述对角性质给出 H≥下一层负下界、H≤1−9P；扣18P后得到本层下界。动作 CE 位于动作值的最小值与最大值之间，归纳成立。最低下界 −45P=−0.0225，最高 1−9P<1，均严格在原 [-.35,1] 盒中；(.35 的实际 binary64 端点也远离这些界)。原 A≤1/4，因此这整盒通过已有 2AR<1 门。本稿未放宽该门。

若有新费用、新深度、随机/隐藏收费或新质量范围，必须重新证明共同盒闭合；不能沿用这一归纳数值。

## 3. 直接 NDU 支配定理

固定一行，假设所有终端历史满足 G_h≤G_∅，并令 M=G_∅−9P≥0。由第2节 M∈I。则对任意合法部署行为策略，包括零动作概率、停止概率1和所有原 floor 策略，有
V_h≤M，因而 U_dyn≤S−P。

证明：叶 E_h≤M。若子值均≤M，单调性和共同盒准入给出
H_h^a(V−,V+)≤H_h^a(M,M)=F_h^{-1}(M)≤M。
所以继续值 Q_h^a≤M−18P，停止值 E_h≤M，任意动作 CE≤M。逆深度归纳至根；动态根比原静态根多扣 P，因此结论成立。无需假设 H 平移不变，也无需把 C0 展开为路径期望。

若同一结论逐行成立，则 NDU_dyn≤NDU_static−P，因为外层 context CE 单调且对共同常数平移等变。这里仅外层 CE 使用平移等变，H 本身没有这一性质。

原外部 CE 定理仍独立成立：R_h≤S−P−18Pd，因此在真实归一化路径 law 下 CE_dyn≤CE_static−P；保留每次 Continue 总质量至少1/8时 E[D]≥9/64，得到更强的 CE 损失113/64000。该更强常数不在本稿中擅自转成 NDU 损失常数。

### 3.1 对 stage372 的新增精确条件核验

本包读取原 RESULT blob 3d922f26b2beae09fcbdf35e3f5cea0a6d8f5012，770766 B，SHA256 892873d55169a682e50f41df6edcd3d104ee5465570a9cf46b1bf230ab74e609。用原 gross/fee 的 BigInt 分数直接计算八个 M=G_root−9/2000，并逐个核验 0<M<1、S=G−a−15P、M=S+a+6P。同时重新比较168个保存 gross≤同行 root gross、深度0相等、同目标/packet、setup/copy及16+18d费用。

完整八个 M 的分子分母在 SAVED_ROOT_CONDITION.json，检查代码在 CHECK_RETAINED_ROOTS.js。这里没有重新运行 C0 或媒体评分。原八行 path-mass F64 质量和均非1的事实保持：外部 CE 理论使用明确真实归一化 law，不对原未归一机器质量直接套 Jensen。

由此可得：对这个固定 d891bc… owner 和这八行固定表，仅改变 actor/停止概率不能超过同 owner static 的上述实数 NDU 或外部 CE。撤掉探索 floor 可以改善较差的动态策略，却不能凭空消除动态入口的额外 P。这个结论不限制新 shared-text owner 或改变 refinement 输出质量后的新表。

若要完全按保存的机器输入字定义另一实数模型，应以保存的 e、c_refine、b_static,i、b_dynamic,i 分别作精确实数常数。相同证明给出逐行 U_dyn≤U_static−(b_dynamic,i−b_static,i)。这不是断言该差恰等于 P，且仍不包含 libm/反解舍入。本文不从导数或目标值反推未保存的费用字。

## 4. 后续必要条件

真正有用的continuation必须使 H_h(V_minus,V_plus)−18P>E_h；根要胜过原static15还须 V_root−E_root>P，新路由费另加。原static15可用预先选定的整体常量mode flag完整保留；这不是按输入免费路由。后续收益算法/QVI残差另作独立稿，本短稿不新增实验矩阵。
