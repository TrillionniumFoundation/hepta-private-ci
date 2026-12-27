# 有限完整程序的同时系数区间：真实风险可行性与 CE 最优差的两 LP 推论

状态：本稿是既有风险前沿余量定理与完整程序 LP 的有限列特化，补入每列 C 与每个风险的同时置信区间；不声称新的通用状态聚合定理。没有运行新 LP、模型、H 或重复旧检查，没有把自然模型的未知系数视为已知。

来源已核原文身份并阅读相关定理：ENCODER_CONTROL_SUFFICIENCY_ZH.md §11，blob 414c4c19b306e82a68c22fbbbccac34177900951，33,606 B / SHA256 081bd72c15dcf0054290248fb9e11c43d23d39c138b7ee4325c433664f571b96（[原 Page](https://chatgpt.com/space/page_2ee732edbbf48191a2bffef31fd0372b)）。另核 COMPLETE_PROGRAM_MIXTURE_AND_HISTORY_FLOW_LP_ZH.md，blob 7e45b60cc06e51611c642091a44e39d593cb7fd5，24,409 B / SHA256 e31115522abf64aeecb56849205ed88e43a89ce794aa89c6f5fb3314e96d3483；其 §10 原本给 moment 数值区间与精确风险，本稿把风险区间也纳入。

## 1. 固定目录、归一化与同时事件

固定 K≥1 个合法完整程序 Πk、有限输出风险数 m、同一外部输入 law、模型版本、η>0、共同 reward 界 a≤Rk≤Rmax。encoder、selector、clock、全部费用、失败、缺失输出与终止均已计入完整程序。根只抽一次 I∼w，然后执行对应程序；Pk 与其成本机制不随 w 改变。输入依赖的免费路由、共享 actor 的任意节点拼接、未计入的 w-dependent selector 成本不属于此 LP。

```math
X_k=e^{-\eta(R_k-a)}\in[\ell,1],\qquad
\ell=e^{-\eta(R_{\max}-a)}>0,\quad
C_k=\mathbb E_{P_k}X_k,\quad
r_{jk}=\mathbb E_{P_k}e_{jk},\quad 0\le e_{jk}\le1.
\qquad
C(w)=C^{\mathsf T}w,\quad
r(w)=rw,\quad
J(w)=a-\eta^{-1}\log(C^{\mathsf T}w).
```

C 是固定归一化的指数矩，区别于原 LP 稿的未归一化 moment；二者只差同一个已知正因子，权重最优解相同，对偶单位相应缩放。真实风险始终按物理 Pk，不按指数倾斜或训练 proposal。设已建立同一个同时事件 ℰ：

```math
\mathcal E=\{
 C_k^-\le C_k\le C_k^+\ \forall k;\
 r_{jk}^-\le r_{jk}\le r_{jk}^+\ \forall j,k\}.
```

先在 ℰ 上作确定性推导，再给建立 ℰ 的有限采样方式。端点必须有序；可与已知 C∈[ℓ,1]、r∈[0,1] 相交。空交集须记录为不一致，不能靠调端点制造通过。原预算向量 b 不因区间较宽而放宽。

## 2. 两个 LP 与同时有效的真实界

```math
F^+(b)=\{w\in\Delta_K:r^+w\le b\},\quad
F^{\rm true}(b)=\{w\in\Delta_K:rw\le b\},\quad
F^-(b)=\{w\in\Delta_K:r^-w\le b\}.
\qquad
F^+(b)\subseteq F^{\rm true}(b)\subseteq F^-(b)\quad\text{on }\mathcal E.
```

证明只需 w≥0：逐列风险顺序在求和后保留。保守 LP 是 min(C+)ᵀw subject to w∈F+；乐观 LP 是 min(C−)ᵀw subject to w∈F−。任意已直接复核的保守 primal 可行 w 都是真风险可行，不要求它已经是保守最优解。记其 U=(C+)ᵀw。

```math
\lambda\ge0,\qquad
t\le C_k^-+\sum_j\lambda_j r_{jk}^-\quad(k=1,\ldots,K),
\qquad L_D=t-\lambda^{\mathsf T}b.
```

这是乐观 LP 的 dual 可行点。对任意真可行 v，有 (C−)ᵀv≥t−λᵀr−v≥t−λᵀb；再用 C≥C−，得到 L_D≤Cᵀv。因此 L_D 是真最优矩的下界，完全不要求 dual 已最优。令 L=max(ℓ,L_D)。已知 ℓ 必须来自同一完整 reward、归一化及全部列；不能把 raw moment 的下界混入归一化 LP。

```math
M_{\rm true}^*(b)=\min_{v\in F^{\rm true}(b)}C^{\mathsf T}v,\qquad
\ell\le L\le M_{\rm true}^*(b)\le C^{\mathsf T}w\le U.
\qquad
0\le J_{\rm true}^*(b)-J(w)
 =\eta^{-1}\log\frac{C^{\mathsf T}w}{M_{\rm true}^*(b)}
 \le\boxed{\ \eta^{-1}\log(U/L)\ }.
```

保守 w 同时证明真可行集非空，因此该有限最优矩存在且正。若尚无 dual 点，但 ℓ>0 已真实建立，也可报告仅靠先验的 L=ℓ，明确其通常较弱；若没有任何正的有效下界，就不报告有限 CE gap。若没有已核保守可行 w，就不输出新的风险可行策略。若出现 L>U，应保留输入/数值不一致，不能将负 gap 裁成0。

系数事件一旦成立，这个推论同时适用于所有 simplex 权重及所有已验 primal/dual。算法可以在数据之后选择连续 w、λ、t，不需再对不可数个 w 作 union bound。这里的最优只相对已冻结的 K 个完整程序的合法根混合，不是所有神经策略或未列出的程序。

## 3. 固定列采样怎样建立同时事件

给定评估前的信息，目录、模型、nₖ≥1、η/a/ℓ、δ∈(0,1) 及采样方式先冻结。对每个固定列 k，取得 nₖ 条原物理 Pk 下的 iid 完整 episode，记录 X 与全部 m 个风险。失败、停止和缺失输出按原 assessment 进入样本，不能只保留成功完成者。一个 episode 内的风险与 moment 可以相关；不同列也可以通过合法共享输入/随机数配对，不要求列间独立。

```math
A_\delta=\log\frac{2K(m+1)}{\delta},\qquad
h_{C,k}=(1-\ell)\sqrt{\frac{A_\delta}{2n_k}},\qquad
h_{r,k}=\sqrt{\frac{A_\delta}{2n_k}}.
\quad
[C_k^-,C_k^+]=[\bar X_k-h_{C,k},\bar X_k+h_{C,k}]\cap[\ell,1],
\quad
[r_{jk}^-,r_{jk}^+]=[\bar e_{jk}-h_{r,k},\bar e_{jk}+h_{r,k}]\cap[0,1].
```

此处 C−、C+ 分别是该区间的下、上端，风险同理。每个非退化量的双侧 Hoeffding 失败概率至多 δ/[K(m+1)]；对 K(m+1) 项取 union 得 Pr(ℰ)≥1−δ。若 ℓ=1，则 X恒为1，moment 半径直接为0，无需除以零范围。union 不需要各项独立，只有每列用于该 Hoeffding 界的 episode 序列满足其 iid 前件。

新程序可以由旧训练数据产生，但评估数据须在程序冻结之后按规定独立取得；或者事先已有覆盖整个可选择类的有效统一界。使用同一数据生成新目录、再只按事后选出的 K 计数，不由本式覆盖。自适应 nₖ、可选停止、旧 CAL/TEST 曝光及 importance 采样也不直接满足本段固定 nₖ 的物理 Hoeffding 公式；需要各自合法的界，不能换名沿用。

以至少1−δ 的概率，事件 ℰ 上所有已验结果都满足第2节。因此即使数据决定是否返回策略，返回一个违反上述保证的策略这一联合事件概率仍至多 δ；不能无条件进一步声称“给定算法返回成功”后的条件错误率也至多 δ。若算法没有找到可行见证，保留 null/unknown，而不是伪造一个通过候选。

## 4. 可行性状态、工作帽与实际权重量化

保守 LP 不可行只说明当前区间没有给出这条充分性。例：K=1、真风险 r=b=1/2，而区间为 [2/5,3/5]；保守问题不可行，真问题却可行。反之，若对完整目录已证明乐观 LP 不可行，则在 ℰ 上真问题也不可行，因为 Ftrue⊂F−。

乐观不可行必须有覆盖完整目录的可信不可行证明，例如完整枚举并核验，或已复核 λ≥0 且 minₖ λᵀr⁻ₖ>λᵀb 的严格分离。求解器的状态字符串、只访问部分 basis、算术位宽/预算耗尽、数值 unknown 或尚未找到 primal，都不等于不可行。提前停止时，已有的已验 w 和 dual 仍保留其条件界；完整求解状态与见证本身是否有效分别报告。

实施的 ŵ 必须非负、精确归一化，并用实际概率编码重新检查 r+ŵ≤b，重新计算 U=(C+)ᵀŵ。不能只验理想 w 后就把其风险资格交给 Q52/整数 sampler。若只用误差界，则需真实 slack 覆盖下式最坏增加；紧预算时任意小但方向未知的舍入都可能违规。

```math
r_j^+\hat w-r_j^+w
 \le\frac{\|\hat w-w\|_1}{2}
       \left(\max_k r_{jk}^+-\min_k r_{jk}^+\right).
```

此界利用两个权重都在 simplex；它不是省略实际复核的授权。selector 的实际抽样 law、额外费用和失败必须仍对应固定列。若量化改变了这些机制，需重建列的实际含义，而不只是把一个理想向量替换成小数。

## 5. 区间宽度、预算收紧及正确的 dual 方向

定义逐风险的全宽度 dj=maxₖ(r⁺jk−r⁻jk)，以及 dC=maxₖ(C⁺k−C⁻k)。这不是统计半径；对称置信区间的全宽通常是两倍半径。在 ℰ 上，任何真风险满足 rw≤b−d 的权重也满足 r+w≤b，因为每行加权误差至多 dj。

```math
F^{\rm true}(b-d)\subseteq F^+(b),\qquad
M_+^*(b):=\min_{v\in F^+(b)}(C^+)^{\mathsf T}v
 \le M_{\rm true}^*(b-d)+d_C.
```

若真收紧问题有解，且实际采用的保守 primal ŵ 确有已证明的目标次优量 εopt≥0，即 U≤M+*(b)+εopt，则有下式。εopt 要来自有效求解范围或同 LP 的 primal/dual gap；工作预算耗尽不能自动命名为 εopt。若 εopt 只针对理想权重，还须另计量化目标增量与重新检查可行性。

```math
C^{\mathsf T}\hat w\le U
 \le M_{\rm true}^*(b-d)+d_C+\epsilon_{\rm opt}.
\quad
C^{\mathsf T}\hat w-M_{\rm true}^*(b)
 \le
 [M_{\rm true}^*(b-d)-M_{\rm true}^*(b)]
       +d_C+\epsilon_{\rm opt}.
```

证明：真收紧最优点在保守可行集中，且 C+ 比真 C 的任一 simplex 加权值最多高 dC；随后加入保守优化误差即可。这是已读状态充分性稿 §11 的“预算余量/前沿变化”结构在有限列上的直接特化。b−d 可能不可行，甚至有负分量；不能把负分量裁成0再继续宣称原结论，也不能在空集合之间作未定义差值。

假设同一真实 C/r 的两个预算问题 b 与 b−d 均可行，令 λ(b)、λ(b−d) 是各自真实最优 dual 乘子。由两个端点的 weak dual 可得正确的方向：

```math
\boxed{\quad
 \lambda(b)^{\mathsf T}d
 \le M_{\rm true}^*(b-d)-M_{\rm true}^*(b)
 \le\lambda(b-d)^{\mathsf T}d.
 \quad}
```

左边用原点的最优 dual 在收紧预算下仍 dual 可行；右边用收紧点的最优 dual 在原预算下仍 dual 可行。故需要收紧点乘子给上界，原点乘子通常只给下界。未知真系数下，估计 LP 的 λ 不能冒充这个真实前沿乘子；该敏感度关系不替代可直接核算的 U/L。

方向反例：两列风险为 (0,1/2)、归一化矩为 (1,1/2)。原预算 b=3/4 时 M*=1/2，最优 λ(b)=0；收紧 d=1/2 后预算1/4，M*=3/4，最优 λ(b−d)=1。实际矩代价为1/4，而 λ(b)d=0，不能作为上界。收紧点的上界为1/2，方向正确。若沿途发生基切换，不能把某端点局部导数当整段等式。

## 6. 最小实现合同与返回范围

输入固定原程序/source/model/selector/根 law 身份，η、a、ℓ、原预算 b、K/m、每列固定 nₖ、δ、完整失败与 assessment 约定，以及原始 episode 数据来源。程序或模型一旦改变，旧列置信区间不能直接沿用。数学定理允许任意有限 K/m；工程仍保持原求解器的真实范围与工作帽，本次接合提供的已验参考范围为 K≤16、m=2，不能由这篇推论扩容。

区间阶段保存每列实际完成样本数、均值、半径及端点；对 log/sqrt、端点、primal/dual 加权和与最终 log 比值使用精确算术或向外包围。统计置信半径与数值舍入误差分列，后者必须纳入最终端点。原物理 IID 采样未完成或被删失时，不能把计划 nₖ 当实际 nₖ。

返回保存：实际 w 编码或 null；其归一化、非负及 r+w≤b 的逐项复核；U；乐观 dual (λ,t) 或 null 与逐列不等式；L_D 与有依据的 L；有效时的 CE gap 上界；求解完成范围/工作量/首个失败与已完成前缀。没有所需见证的字段保持 null，不由摘要中的 successful/infeasible 字符串补齐。

若使用 U/L 作为接受门，必须把预定阈值与实际向外包围结果一并保留。算法可在完全相同的已覆盖系数盒上继续改进 primal/dual，而不增加对连续 w 的统计 union；但修改候选程序目录、模型或用额外新数据调参改变评估时序，必须重新说明覆盖。给定发布/返回条件后的错误概率不可未经分析重新标成原 δ。

## 7. 当前结论

在一个同时系数事件上，保守 primal 负责真实风险可行性，乐观 dual 负责真最优 moment 下界；已知同单位 ℓ 保证对数定义域。二者给可审阅的 log(U/L)/η，而不是依靠经验最优权重、求解器声称穷尽或错误方向的局部风险价格。

这份有限列推论保留一般前沿定理的余量条件，补足 C/r 同时统计区间与量化部署接合。它没有识别自然模型的真实 law，没有证明未列目录的最优性，没有把有限合成/已曝光数据升级为总体置信保证；0 新 H、模型、求解或统计实验。
