# 完整编码后四分支随机细化：最小条件 NDU 设计

状态：**PAPER_AND_PSEUDO_INTERFACE_ONLY**。没有新增训练代码、模型调用、H 调用或 Git 写入；没有新的 actual。确定性首版 `postencoder_image_output_control_v1` 的 MF 为 `dfc2aaf9a42fa3a4015445e41150348d9ce5ddcca7107a06699af11171e080a6`，保持原字。本稿规定独立后继的最小范围，不能据此派发；未来实现仍须完整源审及独立资源合同。

本稿先固定一次 CONTINUE 的研究图。原首版最多两次 CONTINUE，其 32 更新及资源资格不能移用。一个根状态的 STOP 与一次四原子 CONTINUE 已足够分开检查条件风险、风险敏感梯度和可部署选择器；两步全树将是 1+4+16=21 个历史节点，不属于本稿首轮。

## 1. 状态、信息和风险来源

|对象|维度|角色|
|---|---:|---|
|原 HCSN 完整编码结果 Z0|128|两层完整内部状态的拼接；每请求完整处理同一已知 28 行一次|
|原 D1 后的输出状态 h0|64|tanh(D1(2Z0−1)+c1)；此后 encoder、D1 和 D2 冻结|
|细化中的 h|64|真正被更新的输出状态；不是 128 维状态|
|refiner 输入 (h,h0)|128|两个 64 维向量的拼接，不增加状态维数|
|refiner 中间层|32|沿用首版 A32×128、B64×32|
|selector 输入|130|沿用 (h0,h,0,1)；一次决策时前两段相等，仍保持原 262 参数接口|

初始图像 y0 已由原 D2 真实产生并付费，再作 STOP/CONTINUE 决策。selector 主合同仍为 latent-only；不接受 x、类标签、当前质量、未来状态或未来噪声。重构目标 x 就是已知输入，本来可以在另一合同中使用已产出分支的 MSE；这里主动不增加该特征。理论完整状态可包含 x，selector 只见其限制观测，不声称 h0 是质量或控制的充分统计量。

随机性来自**算法内注册的细化噪声**，不是新图像观测、真实物理反馈或跨图片 batch 的方差。固定 x、参数和当前状态后，若没有该噪声，后继仍为 Dirac。随机化是否有用是待检验的问题；人为加入噪声可能降低质量，不能把风险惩罚存在当作生成能力提高。

## 2. 最小四原子后继

沿用 6240 个共享 refiner 参数，令

\[
s=\tanh(A[h,h_0]+a),\quad r_\phi=\tanh(Bs+b),\quad \bar h=h+\tfrac18r_\phi.
\]

固定有序原子 ξ0=(−1,−1)、ξ1=(−1,+1)、ξ2=(+1,−1)、ξ3=(+1,+1)，p_i=1/4。取 64 维标准基 e0、e1 和预登记振幅 ν=1/8：

\[
h_i'=\bar h+\nu(e_0\xi_{i,1}+e_1\xi_{i,2}),\quad
y_i=\operatorname{sigmoid}(D_2h_i'+c_2),\quad
v_i=-\operatorname{MSE}(x,y_i). \tag{1}
\]

这仍可写为 h′=h+Rφ(h,h0,ξ)，但噪声幅度和方向不可训练、不可由 gate/test 调整。选 ν=η=1/8 是结构注册，不由已见 8 图挑选。它不要求新增可训练矩阵；四支共享一次真实 refiner 计算，分别真实调用同一 D2。共享只能省去重复 refiner，不能省掉四个 decoder 输出。每个样本的四个数学状态因前两坐标的扰动而不同；四个质量仍可能相等，必须允许条件风险为零。虽然 E h′=hbar，非线性 decoder 下 E y 不必等于 decode(hbar)，不能把 S0 与确定性臂的全部差异归为纯方差效应。

因为 |h0|≤1、|rφ|≤1，H=1 时所有坐标 |h′|≤5/4。sigmoid 输出和输入均在 [0,1] 时 v_i∈[−1,0]。这些界不依赖训练参数幅度。有限 F32 实现须检查实际有限性和范围；微分是平滑实数模型及其自动微分实现语义，不是 IEEE 舍入映射的经典导数证明。

确定性匹配臂使用 ξ_eff=(0,0)，执行同形状的 64 坐标加法和四次 decoder，得到四份相同数学分支。它是预算匹配的四副本负控制；不能用原首版两步实际替代。未来实现须保存实际副本相等关系，不能只由纸面同值断言逐字相同。

## 3. 条件 G+ 与 β 的单调域

固定风险参数 h_risk=1、γ=1。h_risk 是注册算子参数，不冒称测得的 wall 时间，也不接连续时间极限。定义

\[
G_\beta^+(p,v)=\min_{q\ge0,\,\sum q_i=1,\,\tau\ge0}
\left\{q\cdot v+\beta-\tau:
\sum_i\frac{(q_i-p_i)^2}{p_i}+\tau^2\le\beta^2\right\}. \tag{2}
\]

设 m=Σp_iv_i、s²=Σp_i(v_i−m)²、S=√(1+s²)。对 0≤β≤1/2，完整概率约束问题恰为

\[
G_\beta^+=m-\beta(S-1),\quad
q_i^*=p_i\left(1-\frac{\beta(v_i-m)}S\right),\quad
\tau^*=\frac\beta S. \tag{3}
\]

**全实数域支持证明。** p_i=1/4 时，条件均值/Cauchy 不等式给 (v_i−m)²≤3s²。因此 |v_i−m|/S<√3（有限非恒定 v），从而 q_i*/p_i≥1−√3/2>0。保守有理界为 1/8≤q_i*/p_i≤15/8，即 1/32≤q_i*≤15/32。且 Σq_i*=1，χ²(q*||p)+(τ*)²=β²。去掉 q≥0 的椭球由 Cauchy–Schwarz 得上述最小值；该最优点已概率可行，所以也是 (2) 的最优点。β=0 时可行点只有 q=p、τ=0，G0=m，无除零分支。

一般 p_i∈(0,1) 的全域条件为 β²h_risk≤min_i p_i/(1−p_i)；本例右端1/3，β=1/2留有余量。临界等号失去严格正的统一下界，不意味着有限 v 必然达到零权重。这里无需裁剪 critic 值来伪造概率性；固定 h_risk、β、p 不得混用首版 Dirac 或其它风险时钟。

由微分

\[
\partial_{v_i}G_\beta^+=q_i^*,\qquad
\partial_\beta G_\beta^+=-(S-1) \tag{4}
\]

可得逐坐标单调、现金平移 G(v+c1)=G(v)+c，以及 sup 范数1-Lipschitz。q*不是实际抽样 law；部署仍按名义 p=1/4抽取，q*仅用于估值/梯度。

同一状态的风险扣减为

\[
P_\beta(v)=m-G_\beta^+(v)=\frac{\beta s^2}{\sqrt{1+s^2}+1}. \tag{5}
\]

它在 β>0、s²>0 时严格正；小方差时约 βs²/2。因此四支存在不保证动作变化，也不保证风险扣减超过 CONTINUE 费。应保存精确区间下界与费用比，不以打印小数或跨图片波动宣称风险效应。

## 4. 学习梯度、零初始化和固定 law

原 A 随机、a/B/b=0 的初始化保留。因另加固定非零噪声，初始四支不再与原 y0 必然相等；首版“零残差+正费必选 STOP”不能无条件套用。若实际 Gβ(v)−continue_fee<q0，仍有严格 STOP 及局部邻域。refiner 训练一律预登记强制一次 CONTINUE，不从未选分支 greedy max 期待梯度。

父 warmup 的 h1=h0/y1=y2 断言不能直接复用。新原点检查应为 rφ0=0、h′=h0+固定noise；D4仍为原状态，S0/Sβ不应被强行判成原状态。冻结父原件不作修改。

固定 p、固定噪声时，每支真实路径求 g_i=∇φv_i：

\[
\nabla_\phi G_\beta^+=\sum_iq_i^*g_i
=\frac14\sum_i g_i-\frac\beta S\frac14\sum_i(v_i-m)g_i. \tag{6}
\]

没有 law-gradient、REINFORCE 项或额外除四；四支已由p加权，任务均值再且仅再除角色样本数。共享 refiner 只计算一次，四支上游 cotangent 相加后反传。固定 D2 不更新参数，但梯度必须穿过 D2、sigmoid 和损失回到 h′。

风险梯度修正是式(6)末项。s²>0不推出该向量非零：各支梯度可能相等或抵消。VALUE_RISK_NONZERO 与 GRADIENT_RISK_NONZERO 是不同判断；后者不能从方差推断。初始 A 梯度仍可能因 B=0为零，B/b也不保证有信号；所有零梯度和 NO_SIGNAL保留。

仅在一个预登记 train 样本、最终 S0参数处做分解诊断：同一四支图分别取四个v_i的VJP，再取G_{1/2}的VJP，共5次额外backward，不更新参数。保存完整分支cotangent与聚合梯度。独立saved可核加权算术/容差，不把记录当作第二次独立模型或自动微分证明；该诊断不在test选择超参。

## 5. 三个匹配臂和数据隔离

|臂|噪声|训练β|作用|
|---|---|---:|---|
|D4|ξ_eff=0，仍执行四副本|0|同枚举预算的确定性对照|
|S0|式(1)四原子|0|随机化本身的对照|
|Sβ|同S0的law/幅度/方向|1/2|条件NDU风险敏感训练|

三臂从相同注册初始化开始，原权重冻结；每臂固定16 refiner更新、16 selector更新，学习率/clip暂沿父1/64和[−1,1]，不选择最佳checkpoint。**这是可辨识性首稿，不声称训练强度足够。** 若后续尺度分析要求加强优化器或更新数，须执行前统一修订三臂的新注册，不能按暴露test个别加训。

四角色不扩面：train64、selector_fit16、selection_gate16、diagnostic_test8，官方索引/字节绑定父INPUT_CONTRACT。test是已曝光的复用诊断，不是首次盲测。禁止对test挑β、ν、方向、迭代数或模型臂。

完整encoder/D1和y0可按角色共享缓存一次；各臂对每个新部署请求的计费仍包含完整encoder/D1/y0。共享研究缓存的实际开销与单策略成本分列。

强制训练目标为固定任务均值

\[
J_\beta(\phi)=\frac1{64}\sum_{x\in train}
\{G_\beta^+(v_0(x),\ldots,v_3(x))-\kappa C_{cont}\}. \tag{7}
\]

费用与φ无关，故无梯度，但必须计净值。每图先做其四支G，再在图片间求均值；禁止把64×4值混成条件law。D4重复支也必须全部保全。

## 6. selector和自己的后继

固定q0=−MSE(x,y0)、κ=2^-26、Ccont=56320。各臂冻结refiner后，付费枚举selector_fit四支，形成teacher

\[
\Delta_\beta(x)=G_\beta^+(v(x))-\kappa C_{cont}-q_0(x). \tag{8}
\]

head只读(h0,h0,0,1)，拟合[−Δ/2,+Δ/2]，共16更新。teacher使用完整训练角色目标与未来支，只是离线标签；head不接受这些量，平分STOP。不对argmax伪造平滑梯度。

所有gate/test动作在未计算未来支时封定。若CONTINUE，决策后从名义law抽一原子，只执行该支；STOP不抽取不执行。selector不接受seed、未来draw或未产出y。实际采样器及独立均匀2-bit假设须在新源合同中明确；日志能证明返回何值和调用顺序，不能由8样本证明独立均匀。固定回放tape可作复现对照，但不声称在包含完整tape的条件信息下还有新随机性。

动作和实际单支输出封定后，再付费完整四支审计，核已选支。此时计算候选自己的条件值：STOP为q0；CONTINUE为Gβ(v)−κCcont。gate用固定均值再扣实际selector费，与无需head的固定STOP比较；只有candidate lower>STOP upper才接纳，否则HOLD_STOP。单次好样本、teacher最优值都不能代替own值。

部署单支样本净值、名义条件均值、条件Gβ、已付枚举成本四项分别保存。每臂独立准入，不用gate挑赢家后隐藏其它臂；test枚举仅为事后诊断。

## 7. 可辨识性及不利结果

第一层不增模型调用：固定S0同一参数和四输出，在β=0、1/4、1/2下核保存算术。保存m、s²、Pβ、全部q*、own值和teacherΔ。β增加G只能非增；全质量相等报CONDITIONAL_RISK_ZERO，区间不能分开报UNRESOLVED，不能称无风险。

同一固定四值/费用下，0→β的teacher只可能CONTINUE→STOP，不能反向。平分STOP时，翻转条件为

\[
0<m-q_0-\kappa C_{cont}\le P_\beta(v). \tag{9}
\]

这只约束相同模型的精确teacher；分别拟合的head、不同训练参数或多层图不自动有同样排序。风险非零而无翻转是有效不利结果，不临时抬β、改费用或挑样本。

第二层检查学习：共同报告J0(φ0)、Jβ(φ0)、J0(φβ)、Jβ(φβ)及同协议own值。强制继续同费用比较分解为平均质量变化减β倍平均(S−1)变化；不能直接比较不同β的两个分数就称提高。另列式(6)修正是否可辨识。

第三层负控制：D4同一四副本方差和风险必须零，即使跨图方差非零；否则条件law、重复支或归一有错误。D4对S0检验随机化，S0对Sβ才涉及风险敏感学习。MLP/零/常数、固定STOP、全部失败/未接纳/逐图负改进都保留。结论仅是固定角色及注册law的有限结果，不是神经全局最优或泛化。

## 8. 成本与有限数量

单策略沿父dense-MAC计费：base312832、head260、CONTINUE56320，故STOP313092、CONTINUE369412；固定STOP无需head为312832。每次CONTINUE另有2-bit draw和64次noise加法，连同非线性、quality/risk、I/O、wall单列，不偷算成MAC已覆盖。D4执行同形状零加法及同抽样接口的丢弃draw。不同最终动作数按实际付费。

一次四支枚举共享refiner，dense成本6144+4×50176=206848，不是一次56320，也不是虚报四次refiner的225280。D4也真实执行四次decoder。训练枚举不抽样。

|部分|上界/范围|
|---|---|
|原图角色|64+16+16+8=104，不增加test|
|候选臂|3，全部保留|
|更新|3×(16+16)=96 backward|
|诊断|仅S0一个train样本，5额外backward|
|warmup父状态|3×16×64=3072，各有四支，不是12288独立请求|
|部署式draw|gate/test最多3×(16+8)=72，只在CONTINUE后|
|refiner调用|≤196，batchshape逐条保留|
|D2调用|≤572，含初始decode、全部枚举/单支/诊断|
|head调用|120，含48训练batch及72实际单样本决策|
|encoder/D1|4角色batch、104样本；内部调用接原源|
|dense forward|≤697273632，含所有上述项|
|一次MLP test8|527752；合≤697801384|
|warmup backward解析界|1270874112，即相关forward的2倍，不是hook实测|
|head backward解析界|399360|
|5诊断backward解析界|2068480|

按最坏全部CONTINUE，gate/test单支之后重新独立四支审计，未把已算未来支免费复用。缓存只共享声明的encoder/D1/y0。实现改变batch/缓存须更新调用表，实际轨迹优先于解析帽。

四支训练y本身64×4×784×4=802816B/步；父1MiB bundle/64MiB总帽不能直接继承。规划可按48个≤2MiB warmup记录、48个≤128KiB head记录、每臂每角色≤8MiB评估记录、32MiB共享来源/cache/诊断和8MiB控制预留，再证明≤256MiB raw及ZIP/失败峰值。此为待实现预算，不是已部署硬帽。

原180秒工作钟也不继承：3臂、101次反向和约6.98亿forward MAC不是一次32更新。未来须冻结新的有限profile，或预先拆3个独立有界臂并保持同源/输入/初始化/预算、完整聚合；不能借现成CPU600或ROG资格保证完成。

## 9. 保存验证与信息放松

每条四支记录须有source/参数seal、role/index/history、父h0/h原字、原子顺序/p/noise、全部child h/y、同一x、质量F32词、实际fee/calls、mean/variance/sqrt原operands和q/G区间。p不能由自报梯度反推。

未来producer可用预注册Q128向外根；独立saved只核整数端点平方和完整operands，不import Torch/producer、不重新模型或isqrt求解。G区间为[m−β(S_hi−1),m−β(S_lo−1)]，q区间按正确符号除法。所有严格gate用lower/upper；重叠保持HOLD。

saved核实际单支与事后同shape分支来源、动作先于draw/未来计算、角色参数seal、draw未作为actor输入、已存梯度加权与更新算术。它不独立证明OS分布、Torch执行/自动微分或一般模型语义。

全枚举付全部成本只是事后对照，不自动上界。若另列免费未来信息放松，精确定义

\[
U_{info}=G_\beta^+(\max\{q_0,v_i-\kappa C_{cont}\}_{i=0}^3)-\kappa C_{base}.
\]

由单调与保常数，它不小于抽样前选STOP/CONTINUE的max，再省掉selector费，所以是冻结四支图的明确放松上界。它非可部署净值，不给实际枚举免单，也非参数全局上界。

## 10. 伪接口及执行前闭合项

以下仅文字接口，不是可执行模块：

```
encode_full(x) -> z0[128], h0[64], y0[784], paid_trace
refine_common(phi, h0[64], h[64]) -> hbar[64], paid_trace
branch(hbar[64], atom_id in 0..3, arm) -> hchild[64]
decode_frozen(hchild[64]) -> y[784], paid_trace
conditional_value(beta, ordered_four_quality_words, fees) -> operands, interval, q_intervals
visible_choice(head, h0[64], h[64], budget) -> STOP|CONTINUE, scores, action_seal
draw_after_continue(action_seal) -> atom_id, sampler_origin, sequence
verify_saved(complete_raw_files) -> independent_arithmetic_and_source_joins
```

执行前须冻结新source/MF、实际sampler、三臂完整输入、clock/内存/文件/失败高水位和独立reader。新root flags=false、actual=null。不得修改dfc2，不以纸面稿替代8图或首版训练实际。

本稿完整读取父pc_contract.py（4c4fb0f8…）、pc_model.py（7a926cfa…）、pc_training.py（d790868c…）、PROTOCOL_ZH.md（d2339903…）、INTERFACE.json（26cdf4b6…），原文及完整SHA在READSET。MF/ZIP只作字节身份核。数学为纸面推导，同伴只窄核式(3)/(9)，不计整体peer/actual。
