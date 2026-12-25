# 固定 context baseline：保持 root moment 目标的 selected-leaf 后继

## 1. 本包的对象与已经发生的结果

目标仍是固定 320 叶、eta=5 的连续参考 moment。参数、五条路线、原叶物理成本、输入分布和训练目标均不由本包重定义。本包提供纯 Tensor 包装与十项有限资格源；没有执行本包、训练、模型、AD、H 或更新任何 ref。

Root 已发表的固定 seed1103、600×64 selected fit 使用旧 v1 核加 602 次固定训练形状检查。其初始 M=0.1802862628785541，末次 M=0.1711620411796472；完整树 root 对照末次 M=0.14216468651700812。[S7] 该结果支持“这次采样优化不足”，不支持“无偏估计必在 600 步达到完整树结果”。
原 fit 共 2651998592 个前向线性 MAC；同范围完整树对照共 26216696192。两次 fit 的单次壁钟分别为 10.953195604030043 与 12.503442991990596 秒，未做受控计时重复；MAC 省量不能改写成同倍数实际加速。[S7]
新包装显式复用已发表形状修订 selected_leaf.py，而不静默替换原已执行 fit 的 v1 核。原十二资格、形状八资格和原 fit 的历史来源各自保留。[S1–S3,S7]

## 2. 条件化的控制变量恒等式

固定历史 H、当前参数 theta 和输入 x。五路线 r 的叶集合 L_r 两两不交，合计 320 叶。记

\[
p_\ell=p_\theta(\ell\mid x),\quad f_\ell=\exp[-5(g_\ell-\mathrm{FEE}\,c_\ell)],
\quad M=\sum_\ell p_\ell f_\ell,\quad \sum_\ell p_\ell=1.
\tag{1}
\]

每个 c_l 是原叶成本，g_l 是可微 reward。所有合法 token/动作的 softmax 仍在已选择叶所依赖节点完整计算，不能只在抽中项之间归一化。[S1,S2]
本批抽样前固定公共 baseline b(x)、每路线整数样本数 n_r 和全支持 proposal q_{r,l}。它们可依赖 H 与当前 theta 的已知值，但反向图中必须停止梯度；不得依赖当前抽样结果再选取。各路线和各次抽样在条件 H,x,theta 下独立。
令 L_{rt}~q_r，则

\[
\widehat M_b=b+\sum_r\frac1{n_r}\sum_{t=1}^{n_r}
       \frac{p_{L_{rt}}(f_{L_{rt}}-b)}{q_{r,L_{rt}}}
 =\widehat M_0+b(1-\widehat P),\qquad
\widehat P=\sum_r\frac1{n_r}\sum_t\frac{p_{L_{rt}}}{q_{r,L_{rt}}}.
\tag{2}
\]

逐项条件期望给 E[Mhat_b]=b+M-bΣp=M。只有一个对所有路线共同的 b；不存在额外除以 5。
若改成路线各自 b_r，正确公式必须补上可微的 Σ_r b_r P_r，P_r=Σ_{l∈L_r}p_l。只加 Σb_r 或冻结 P_r 会删掉概率梯度，不能沿用本证明。

令 h_l=∇(p_l f_l)，v_l=∇p_l。有限叶集合且可微时可直接交换有限和；Σv_l=0。于是本包反向得到

\[
\widehat G_b=\sum_r n_r^{-1}\sum_t
       (h_{L_{rt}}-b v_{L_{rt}})/q_{r,L_{rt}},\qquad
E[\widehat G_b\mid H,x,\theta]=\nabla M.
\tag{3}
\]

固定叶成本的导数虽为零，它仍在 f_l 内乘上 ∇p_l：
h_l=f_l(∇p_l-5p_l∇g_l)。不能删除概率通路，也不能把物理成本仅当一次常数偏移。原目标 root CE 的精确梯度为 −∇M/(5M)；训练直接最小化 M，不对随机 Mhat_b 取 log。[S1,S2]

单次 Mhat_b 可以为负。这不破坏 (2) 的无偏性；新包装只要求有限，允许负随机损失。真实 M 严格正与单次随机估计非负是不同命题。资格 C03 固定构造 Mhat_0=1/2、Phat=2、b=1，得到 −1/2。

## 3. 标量与梯度最优 baseline 不相同

设 H_r=Σ_{l∈L_r}h_l，V_r=Σ_{l∈L_r}v_l。独立分层样本给出精确条件梯度协方差迹

\[
\mathcal V_G(b)=\sum_r\frac1{n_r}
 \left[\sum_{\ell\in L_r}\frac{\|h_\ell-bv_\ell\|^2}{q_{r,\ell}}
                   -\|H_r-bV_r\|^2\right]
              =\mathcal V_G(0)-2bC+b^2A,
\tag{4}
\]
\[
A=\sum_r n_r^{-1}\left(\sum_\ell\|v_\ell\|^2/q_{r,\ell}-\|V_r\|^2\right)\ge0,\quad
C=\sum_r n_r^{-1}\left(\sum_\ell h_\ell\!\cdot v_\ell/q_{r,\ell}-H_r\!\cdot V_r\right).
\tag{5}
\]

A>0 时无约束最优标量 b_G*=C/A；若实现强制 b∈[0,2]，应将该解投影到此闭区间。A=0 时各分层随机 v/q 都几乎处处为常数，由协方差 Cauchy 不等式得 C=0，所有 b 的梯度方差相同；不能除以零。
当前方法不获取全部 h_l、v_l，也不声称 C/A 可免费计算。b=M_initial 仅是已经支付的起点输出，不是 (5) 的最优解。

标量 moment 方差将 (4) 中 h_l、v_l 分别替换为 p_l f_l、p_l；其最优 b_M* 的两个系数与 (5) 一般不同。降低标量估计方差不自动降低全部参数梯度的方差。

固定标量反例：p=(99/100,1/100)、f=(1/100,1)、q=(1/2,1/2)，M=199/10000。
raw 的两个值为 (99/5000,1/50)，方差 1/100000000。
b=M 的 CV 两值为 (149/500000,19751/500000)，方差 96059601/250000000000=0.000384238404，严格更大。
另一个独立梯度反例：h=(1,1)、v=(1,−1)、q=(1/2,1/2)、b=1；raw 两值 (2,2) 方差 0，CV 两值 (0,4) 方差 4。这些局部导数可由 p=(1/2+theta,1/2−theta)、f=(1,exp(4theta)) 在 theta=0 实现；不将第一个标量反例冒充第二个梯度结论。

## 4. 低成本、预先固定的候选

最小包装仅在原 selected API 完成后计算 Mhat_0+b(1−Phat)，返回原 strata、原 moment 与新带符号 loss。没有完整树调用、额外 linear、额外 exp、隐式 RNG 或 optimizer。
b=0 时仍登记相同有限 reduction，最后返回原 moment/loss 对象，以保持该分支原 AD 图及数值逐位不变。
每次调用只使用固定 CPU float64、shape(B,) 且无 grad 的 b∈[0,2]。原物理成本最大14496、reward∈[0,1]，理想 f≤exp(0.3624)<2，故起点精确 M 在该区间；实际保存 b 仍须独立有限/范围门，不凭此推导代替机器检查。

后继训练可直接从同一次初始完整1078评分已生成的 before_values["root_moment_eta5"] 复制冻结 b0 表；原 score_training 已支付这些 forward。[S4] 须同时核完整 id 顺序和 b0 的 bytes/SHA，按原批次索引取 b0[indices]。1078 个 binary64 值只占8624 B，不重新跑评分以选择 baseline。
本包没有读取旧训练 NPZ，也没有准备一个已经运行的新 fit。未来新训练必须有独立源/路径/请求，并保持初始参数、batch seed1201103及原600×64批次、eta/FEE/Adam/初末完整评分一致。叶 RNG 独立于批次流；新的 sample plan 在运行前固定。不会根据本次有限方差观测重选种子或步骤数。

两个可证伪变体分别固定五路线各 n=1 与各 n=2，使用同一 b0 规则和同一 proposal 规则。不能把重复同一个 word 当作独立二抽样；资格 C06 的重复仅核 reduction 与费用，实际方差论证要求独立抽样。
当前包装保留原 balanced_counts；历史 proposal 是可另行实现的候选，而不是本包已实现收益。若使用历史选中叶的 p|f−b| 作为稀疏分数，未知叶必须有固定正先验，更新在当前批次完成之后；每次取冻结整数 counts、完整支持下界和 sum=2^20 再抽样。该分数仅是标量 proxy，不是未知全梯度范数或当前最优 q 的 oracle。

## 5. 固定更多叶的费用与方差边界

原选中依赖闭包逐 context 的前向线性 MAC 为

\[
C(n)=5792+288n_{\rm STOP}+3776n_T+8704n_{TI}+5504n_I+8704n_{IT}.
\tag{6}
\]

5792 是共享初始 encoder/head；路线余项包括实际 actor/refiner。它们是训练计算费用，不等于 policy 期望物理成本。[S1,S2]
新包装 reduction 为 4D+8B 个登记标量算术，D=BΣn_r；无新增 linear/exp。该口径不冒充软最大值/比较/内存/AD 的全部底层指令数。

| 固定方案 | 每context选中linear | 600×64选中linear | 初末1078完整评分linear | 总forward linear |
|---|---:|---:|---:|---:|
| 原selected n=1 / 新CV n=1 | 32768 | 1258291200 | 1393707392 | 2651998592 |
| 新CV n=2 | 59744 | 2294169600 | 1393707392 | 3687876992 |
| 原完整树root | 646432 | 24822988800 | 1393707392 | 26216696192 |

CV n=1/2 的额外 reduction 分别为每context 28/48、600×64 合计1075200/1843200；backward 次数仍600，但不虚构 backward MAC 相等。初末评分各17批，共34次完整评分。
固定 H,x,theta,q,b 下，同时将所有 n_r 加倍使 (4) 精确减半。完整训练中的 context 波动、优化轨迹变化、历史 proposal 变化和浮点误差不随该等式自动减半。
若独立均匀 context 抽样的梯度方差分为 V_c+V_l（共同 batch 因子可约去），按单次 forward MAC 比较，n=2 优于 n=1 的“费用×方差”充分必要条件是
26976 V_c < 2896 V_l；若 V_c>0，即 V_l/V_c>1686/181。这里 V_l 是采用同一 b 后的条件叶噪声，两个分量目前未知。此比较不是 Adam 的有限步收敛定理。

有界调用必须先固定 B≤64、各n≤100和完整形状，再按 (6) 预约。原公共 core 每个 linear 调用前还有剩余计划门。本包装最大新增 reduction=128512；不靠期望预算掩盖一次调用超额。若按成本随机决定样本数/停止，不能原样套固定 n 的无偏和方差式。

## 6. F64 边界、有限观测与保留失败

(1)–(5) 是固定有限理想可微图上的等式。实际 CPU F64 各形状路径可能有不同求和/舍入，softmax 质量之和也未被假定逐位等于1。新 C02 对所有320叶作 proposal 加权，检查完整参考的值和18梯度，并记录质量残差；容差3e−10相对/3e−12绝对只是固定回归门，不是对所有参数的机器无偏证明。
proposal 是已核整数 counts/2^20，分母停梯度；baseline 停梯度；p、reward 及成本穿过 p 的依赖图保留。输入为原合同普通Tensor，模块全局/参数/buffer在调用期间不得并发修改或注入自定义dispatch。

C10 固定一个合成 context、固定模型、固定初始 b0、seed1511103、16组独立词，在同一图分别取 raw 与 CV 的全部18参数梯度。保存两个 trace sample variance 和比值；raw 方差0或比值溢出时比值为null。没有“CV方差必须更小”的通过条件。16组样本方差只是一项可重放有限观测，不是置信保证或训练收益。
所有已尝试/已返回 selected linear、exp、wrapper scalar、reverse、完整参考调用与方差统计步骤分别保存。失败不重试、不续训练、不改写旧 fit，也不把未完成观测当方差0。真实试验必须由Root以冻结完整源和原14critical门执行；本交付的 actual_H/actual_passed 为null。

## 7. 最小可运行范围

十个精确方法、九个指定拒绝、两个内部 reduction/预算单元；成功路径33 wrapper调用中24完成，另1原core调用、4完整参考、40 reverse、0更新。全文预期与预算见 CASES_AND_BUDGET.json。
每次 source/14critical前后核验和失败收尾复用原实际形状八测试 runner。新生产模块只有106行，测试320行；runner仅固定模块/名字/工作表和新目录差分。它是一个有界资格请求，不是另建训练owner。
源引用及完整字节身份在 SOURCE_BINDINGS.json；未来训练适配只能在此资格实际结果之后形成单独冻结请求，不把此次source-only状态追认为通过。
