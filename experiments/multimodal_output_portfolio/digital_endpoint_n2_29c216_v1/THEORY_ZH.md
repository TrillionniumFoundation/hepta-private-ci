# 数字端点的精确递归效用与四项 gross 质量：独立新 profile

## 1. 定义与结论范围

本包定义 `ndu.digital-endpoint.n2.normalized-utility-four-gross.v1`。输入是**一个实际候选、两个已曝光开发观测**的完整已执行数字端点：输出字节、输出 F64 词、完整 root400、路由日志词、事件两原子词、偏好系数词、实际四模态硬评分、原精确费用及来源收据。N2 指两个上下文，不是深度二的另一个树。

生产端复用固定来源的 `modal_finite_table.generate_row/close_cohort/score_released` 和 `modal_finite_objective.evaluate_row` 已产生的对象。新 `capture_n2` 只验证、复制、保留这些对象；不调用模型、codec、目标 reader 或 native 运算。它额外用原 `mm4_fees.record` 做两次费用元数据核对。消费者完全不导入生成器、NumPy、codec 或 native。

输出是五个有限问题的包含区间：递归净 NDU 的 J，以及文本、图片、音频、视频四个**不扣现金、不加 C0 风险**的 gross CE。严格区间来自整数向外舍入；不把区间端点当某个已运行程序的 F64 结果。

此 profile 与旧结果有明确差异：

- 路由由保存日志词的精确实数指数重新归一；旧 raw-log F64 CE 的归一常数、libm 舍入不被追认相同。
- 事件法则由保存的两个正权词精确归一；不强制其 F64 和为一，也不把实际两原子法则换成 Gaussian。
- 三次方程的线性系数是精确实数 `1 + rho_word`，不使用旧 `RN64(1 + rho_word)` 定义。
- 硬评分的 Fraction 和各层费用 Fraction 保持精确，未先转 F64 再相减。
- 生成器、codec、状态和偏好映射的**实际数字输出**被冻结为输入。没有证明这些词与其理想连续模型一致，也没有构造对完整生成器或硬 codec 的统一 Jacobian。

因此本包是“实际数字端点上新定义的精确效用”，不是旧 F64 全程序的等价证明，也不是新的自然任务质量成功。所有实际运行字段目前为 null。

## 2. 必须先成立的实际来源

每行有 16 个 static key 和 4×2 个 paid key；每 key 都有四模态完整输出。两行共 48 bundles、192 payload、192 个完整输出数组。生产胶囊复制全部这些字节，并另存两份 root400；共 386 个数据文件，再加 CAPSULE.json。

主要目标只用九条路径：固定 Stop=static15，加八条 paid 路径。其余 15 个 static endpoint 保留为原图闭包，不能在消费时按目标质量另选最佳菜单。

实际来源门的顺序必须是：

1. 同一候选、固定两行、固定费用/目标 reader/源，真实生成完整 192 payload。
2. 完整 generation seal 已获 durable receipt。
3. 原目标 reader 的 request、return 原件真实发生，不能由本胶囊授权。
4. `score_released` 的 48 个完整 hard return 已保留；每个 return 有四个 Fraction 和 joint。
5. 四次每行 C0 的实际输入、状态、事件、系数词及原完整 native 来源已保留。
6. 本 capsule 完整复制后，把其全部绑定保存为新的 `endpoint.complete_word_binding` 收据。
7. 原 producer 归档、正常终态及对应完整 typed reader 真正成功；root 独立确认 capsule 与该图的关联后，才形成后置 origin admission。
8. 独立精确消费者在该 admission 的明确 SHA 下重新读 capsule、386 个数据文件、13 个原始控制/来源文件及全部所列收据。

归档和独立读回的 SHA **只能在第7步后出现**。它们不放进第6步之前的 source_binding，避免“归档包含自己的未来 SHA”循环。后置 admission 不是任意 caller 填一个 passed 字段：它是 root 审阅实际原件后固定的输入，必须有真实 normal IDs、完整 archive pin、原 typed-reader source/result、原 owner/native capture 和 pre-target freeze。

本消费者不重新下载或扫描原 producer 大归档；这一层依赖已过完整原件准入，并明确输出 `prior_generation_archive_reread_by_this_consumer=false`。独立 Active76、Joint、H2 或其它 profile 的通过，不能代替本次对应来源。若旧实际包没有 endpoint capture，不能靠改标签补出该收据；需要明确的已审保存数据适配或新的已授权生产运行，本包都不会自动启动。

## 3. 同一个保存词法则

令行 i 的五个有限日志词对应实数 l_ia，a=0,…,4。当前范围要求五动作均允许、所有日志有限且位于[-16,0]，保存温度为4。定义

```math
w_{ia}=\exp(l_{ia}),\qquad
\pi_{ia}=w_{ia}/\sum_b w_{ib}.
```

保存的 machine_probability_words 全部保留并检查有限正性，但新法则使用上述归一化日志定义；不能偷偷混用 machine 概率与实数日志。

每个 paid 动作 m 有保存正权 q_im、p_im，均在[1/16,15/16]。定义

```math
\bar q=q/(q+p),\quad \bar p=p/(q+p).
```

增量 x_-<x_+ 是原实际 native 输入词，位于[-4,4]，间距 d=x_+-x_-≥1。对于任意两个 continuation u_-、u_+，

```math
\mu=\bar qx_-+\bar px_+,\quad
C=\bar q\bar p d^2>0,\quad
\operatorname{Cov}(x,u)=\bar q\bar p d(u_+-u_-).
```

故本包精确回归量

```math
z=\operatorname{Cov}(x,u)/C=(u_+-u_-)/d
```

对所有这些正权成立。这里不令 C=1，不把两原子换成 Gaussian，也不使用未保存的连续噪声模型。

两行上下文法则固定为(1/2,1/2)。同一包内不能改变行次序、参与者权重或后验。

## 4. 偏好、费用与递归 J

rho、kappa、A 是实际 root400 经**固定 source 定义的状态依赖 ψ**产生并实际保留的三个 F64 词。它们作为精确实数输入；系数范围进一步限定为 rho∈[0,1/4]、kappa∈[0,1/8]、A∈[0,1/4]，并要求能精确落在192位网格。实际旧范围更窄。两模态分支在同一行使用同一 root/features/ψ 词；root400 必须逐字等于原 C0 record 的完整状态。

ψ 的定义不是可自由优化的奖励参数。本包把原 `ndu_weighted_driver` 的固定 WEIGHT/BIAS/BASE/SCALE 及 `modal_native_adapter` 的状态特征接线钉为来源。不同候选的状态改变可以改变 ψ 的**实际词**，这是同一固定 state-dependent preference 定义；若要冻结常数偏好，必须另 profile，不能在此改参数。

记实际 hard joint 为 g_{im,s}，原 terminal 费用为 t_im。孩子值为 u_s=g_s−t_im。令 a=1+rho，定义唯一实数 y：

```math
a y+\kappa y^3
=\bar q u_-+\bar p u_+-A\tanh^2 z.
```

a≥1、kappa≥0，左端严格递增且满射，故根存在且唯一。这里 h=1 是原 native 的模型参考时钟，不是 wall time 或物理 Hepta 步长。

动作值为

```math
Q_{i0}=g_{i,\mathrm{static15}}-c_{i,\mathrm{static15}},\quad
Q_{i,m+1}=y_{im}-c_{im,\mathrm{current}}-c_{i,\mathrm{dynamic\ root}}.
```

定义归一化 CE

```math
C_\eta(v;w)=-\eta^{-1}
\left[\log\sum_j w_j e^{-\eta v_j}-\log\sum_jw_j\right],\quad\eta=4.
```

于是 J_i=C_4(Q_i;w_i)−c_{i,critic}，J=C_4((J_0,J_1);(1,1))。

费用位置保持显式：terminal 在 C0 的孩子侧；current 与 dynamic_root 在根逆之后扣；critic 在动作 CE 之后扣；两行再做上下文 CE。共同前缀费用不穿过三次逆，也不逐层重复扣。

费用原规则来自 `mm4_fees`：P=1/2000；common=1/1024+visible_count/2^24+原 extra；static(mask)=6P+emit+common+popcount(mask)P；terminal=emit+P；current=原 refine；dynamic_root=11P+common；critic=P。emit/refine/extra 是原已准入规则的实际精确 Fraction 常量，保留其 F64 来源说明。消费者独立检查全部16 static、四 terminal、四 current 和根费用的 Fraction 等式，不把名义 P 擅自替换原 emit/refine 字。

这只是原规范化路径价格。真实 offline 图确实生成全部48 bundles、计算全部八 C0；实际 work ledger 全额保留、逐维相加并检查 limits。这里没有按路由概率给未执行的工作退款，也不声称 gain=0 或小概率节省了计算。

## 5. 四项 gross CE

每行路径权重为

```math
W_{i,0}=w_{i0},\quad
W_{i,m,-}=w_{i,m+1}\bar q_{im},\quad
W_{i,m,+}=w_{i,m+1}\bar p_{im}.
```

其精确和是 sum_a w_ia。对真实 hard return 的第 k 项质量 h_{i,path,k}∈[0,1]，定义

```math
H_{ik}=C_4((h_{i,path,k})_{9\ paths};W_i),\quad
H_k=C_4((H_{0k},H_{1k});(1,1)).
```

所有 h 都来自真实 `media.exact_reward` 的四个返回；joint 必须独立满足 (mean(h)+min(h))/2。不能只拿 joint 反推四个 h。H_k 不扣费用、不套 C0；四项约束与递归净 J 是不同指标。

如 root 以后比较两个完整候选，本包的可选 saved-only 门是 J_trial.lo>J_old.hi 且四个 H_trial,k.lo≥H_old,k.hi。还必须同 profile、同目标/cohort/行法则、同偏好来源、同费用规则与实际预算；拒绝只表示这些区间未认证。它不自动采用参数、不调用优化器、不增加精度或重跑，也不宣称不存在其它改善方向。

这五项门保护的是固定两个开发观测上的该向量。它不自动保证自然 heldout、多模态一致性或单个样本质量；这些需要独立预注册约束和真实未触及评价。

## 6. 严格区间核心与 signed cubic

继承的 `words.py` 和 `dyadic.py` 是旧 strict V1R1 的逐字原件，具体 SHA 在 SOURCE_PINS。它们仅提供原整数词解码与固定 exp/log 区间，不继承旧 portable 的115词模型、原计数、原 a=RN64(1+rho) 或旧[0,1] cubic 假设。

网格 S=2^192。每个 add/mul/div、常量有理数转网格均向外舍入；正除数必须有严格正下界。固定 exp 用 |x|/64≤1、128阶正 Taylor、第一遗漏项×130/129 尾界，再六次平方；负 x 取正区间倒数。log 将正 x 写成2^k m，用 t=(m−1)/(m+1) 的128项 atanh 级数和显式正尾界；k 可负，区间倍乘依符号交换端点。所有原 primitive 完整返回/中断进度进入 enclosing trace。

新 signed inverse 在[-2,2]上对 RHS 两端各做194次整数二分。令 a=A0/S、k=K0/S、y=n/S、rhs=t/S；多项式符号由整数

```math
A_0 nS^2+K_0n^3-tS^3
```

精确判断。起始两个端点符号必须满足包夹；最终上下端符号再检查，宽度≤1/S。初始宽度4S=2^194，所以固定194次足够。保存每个端点完整194位分支及最终整数比较，拒绝不能证明的区间。八个 C0 共3104次二分迭代，另有64次起始/末端符号核对，不能把3104说成全部整数指令数。

tanh² wrapper 先精确处理 z 区间是否跨0，再用
tanh(v)=(exp(2v)−1)/(exp(2v)+1)，v≥0；
下界与0相交有独立的非负性证明。随后正区间平方。没有重新调用 libm tanh。

值域：孩子在[-1/4,1]；规范化正平均仍在此区间，风险在[0,1/4]，精确 RHS∈[-1/2,1]。根同号且 |y|≤|RHS|，动作、J_i 也有有限统一范围；当前宽裕的[-2,2]根包夹足够。代码仍对实际外包 RHS 检查[-2,2]，不能凭精确值域绕过区间失败。所有 exp/log 参数也保留原域门，超域直接失败；不外推原 primitive 的证明。

区间算法按包含关系传播，故即使相同权重在分子、分母重复出现造成依赖膨胀，最终仍包含所定义的有限精确值。这里不需要把 C0 关于所有孩子的全域单调性假装已证明；原 whole_box 诊断通过与否也不能由本包推断。本包不输出 hard-lower 跨树比较定理。

## 7. 固定工作与失败语义

一个候选一次消费：来源准入1个命名调用、ln2一次、两行一次各自完整返回、五个上下文完整返回，总9个 request/return 对，成功18个 journal records。数值内核固定110 exp interval、30 log interval、8 signed cubic；计数上界在 profile.py，不按结果探索。

每个完整数值返回连同完整 trace 先 create-only 写入、fsync 文件和目录、完整 SHA/EOF 读回后才发 ACK；再检查计数或成功门。失败保留已完成记录与当前 primitive 进度，存储失败时不伪造 ACK。最终成功还要求完整 source-before/after、全部 ZIP 成员 SHA/CRC/EOF、最终 receipt 与实际外部 normal exit0。SOURCE-only AST 不满足这些门。

细节见 INTERFACE_ZH.md、RESOURCE_BOUNDS_ZH.md 和 templates。代码尚未执行任何本 profile 的 interval、模型、codec、native 或目标调用。
