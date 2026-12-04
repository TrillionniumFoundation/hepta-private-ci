# 候选越来越多时，怎样接受一项有用性结论

## 结论、真实来源与交付范围

可以先实现一种窄而可验证的接受合同：**候选、实际 incumbent 和完整评分规则先固定；再从预先声明的目标总体独立产生配对挑战；按候选和查看次数消耗一个持久、不可由换账号重置的错误预算；真实 evaluator 重算两臂结果；最后只生成该比较的统计结论。** 这个结论供原 local adoption owner 审阅，并不自动发奖、改变共识或授予当前使用权。

本报告给出两种可审的计算形式：常规有界差值的下置信界，以及不依赖验收端浮点 `ln/sqrt` 的保守整数不等式。还把样本量、多个候选、重复观察、冷恢复和原支付合同放在同一个成本及状态边界内。它不是新的生产实现；这里没有构造可直接提交链上的“utility proof”，没有新增 issuer，没有发送链事件。

源码基线仍为实际本地 Chain 候选 `7f582fad85d708526a0eb406c35de3378f39e8be`，tree `c8efb89d81be2ddd04ad6d6f586ebc33e5b00d9f`，父 `efe83d0bc7b0d75c222760a248e23dec3e00f2b2`。原 43-source caller 审查的 957,326 B 本次重新逐 size/SHA-256/Git-blob 绑定；语义重读仅覆盖 `SOURCE_READBACK.json` 列出的函数和区间。没有重新扫描 4 GB 工作树，没有重跑原项目测试。

已有结论继续成立：原生整数模型会加载候选、父模型及 controls 重新计算有限任务得分；相同父/轮次/结果模型有 normalized-update 去重；服务任务允许为 `NoGain` 的合规评估付费；付款、统计改善、本地选择和当前使用是不同合同。[C1–C12]

本次只有一次预声明的标准库 Fraction 检查：8 个有限算术 case，0.0011614279937930405 秒；结果 SHA-256 `cfa5e179c829ec2e8edd1ca31ce316e814be30b50fd40dc2b42ee5b74f2a0186`。它核算有限反例、预算和足够样本量，不是训练实验、模型复现或实际 Chain 漏洞演示。原 PoUW V2 对论文全文访问失败的限制没有因本次统计推导而改变。[E1–E3]

## 1. 先说明接受的是什么

对第 j 个候选，固定候选 C_j、实际父模型 P_j、完整运行 profile 和任务分布 D_j。运行 profile 包括实际权重及版本、encoder/tokenizer、路由、prompt、量化及舍入、初始状态、最大执行预算、评分器和标签取得规则。仅固定一个权重 SHA 不足以固定这个函数。

令一次独立评估单位为一个任务或一个预定义 cluster，而不是任意一行日志。使用固定的有界效用 u∈[0,1]，定义配对差值

\[
D_{j,i}=u(C_j;X_{j,i})-u(P_j;X_{j,i})\in[-1,1],\qquad
\mu_j=\mathbb E_{X\sim D_j}D_{j,i}.
\]

本报告将 τ≥0 作为最小可接受平均改善，检验零假设 H_j: μ_j≤τ。通过表示有证据拒绝这个零假设；不通过可以是退化、样本不足、材料不可信或执行未完成，不能统一命名为“没有收益”。建议分别保留 `Accepted`、`BelowThreshold`、`Inconclusive`、`InvalidEvidence` 和 `ExecutionUnknown`。 本文的一侧下界只直接支持 `Accepted`；`BelowThreshold` 仅可由有限总体全量精确比较，或另有有效上置信界且≤τ来产生。没有这种证据时，未过下界门应是 `Inconclusive`。

均值 μ_j 的对象必须写进计划：对用户等权、对会话等权、对请求频率等权和对 token 等权不是同一个目标。多个用户复制同一任务，可能是实际需求频率，也可能是重复材料或身份攻击；仅凭总行数无法选择解释。

log-loss 没有天然有限上界。若用本协议，先固定概率下限或截断、归一化及数值规则，并承认接受的是修改后的指标。任务正确率可直接用 0/1 效用；教师对某个答案的偏好，只能成为已声明的代理目标，不能自动等于最终用户价值。[E1]

### 必需的条件与它们的作用

| 条件 | 需要实际保证的内容 | 仅有 hash 不能保证的内容 |
|---|---|---|
| 固定候选 | 从注册到评估结束，相同完整函数和参数；两臂初始状态、预算规则固定 | 没有额外网络状态、隐藏路由或测试特化分支 |
| 挑战选择 | 给定注册前全部历史，新挑战仍按声明的 D_j 产生 | 挑战来源诚实、随机源未被 grinding、目标总体有代表性 |
| 独立计分 | 原 verifier 在实际答案上重算、来源和目标已绑定 | 标签本身正确、教师不是偏置代理、评估方与训练方真正独立 |
| 完整观测 | 固定顺序、两臂都有结果；异常有预定处理 | 慢/失败/负收益样本没有被选择性丢弃 |
| 统计预算 | 跨别名、重启和候选历史累计；注册时已分配 | 多个孤立账户分别宣布 α=.05 就有全局 .05 |
| 当前采用 | 原 owner 重新核当前 parent、policy、撤回及使用门 | 历史报告当前仍有授权、付款自动意味着选择 |

对固定有限总体进行独立均匀**有放回**抽样，条件于这个总体，随机索引可以是 IID，结论是该有限总体的平均值。抽到相同行并不必然使抽样无效，但它不是一条新的用户贡献，也不一定需要重复推理。复制既有 observation 并伪称新的随机抽取则完全不同。无放回、加权抽样、关联用户和交互式反馈需要适配真实抽样设计；本次最小 IID profile 不悄悄支持这些模式。全量评估一个有限集合则能给出那个集合上的精确比较，但不产生未来泛化保证。

## 2. 时序必须由 owner 保留，不能只写一个时间戳

推荐的最小状态流程如下。它是接线设计，不是声称现有源已经有这些统计状态。

1. **注册。** 原 reviewer/evaluator 的持久 owner 固定 candidate、parent snapshot、profile、总体/抽样单位、评分规则、τ、保持任务、最大样本数和运行预算。原子占用一次统计序号 j 与错误预算；相同请求/相同字节仅重读旧注册。
2. **挑战。** 注册被确认后，再取得挑战随机性和实际抽样序列。必须绑定注册、抽样器版本、随机源证据、完整单位列表/流序号和生成 cut。随机 seed 的 hash 证明一致性，不证明 seed 不可操控或确实晚于注册。
3. **执行及计分。** 同一单位进入父与候选；真实 evaluator 产生两臂结果和精确绑定。先完成已声明 prefix，再做一次查看；不能以“先完成”的子集代替随机样本。
4. **收口。** 输出完整样本数、差值和、拒绝/缺失数、具体错误预算、接受阈值及结果。任何已看过挑战的失败、取消或 unknown 都保留原序号和已分配预算；不用新 nonce 再免费抽一份。
5. **采用。** 原 local reviewer 读取完整报告，必要时在原 `CellAdoptionOwnerV1::decide` 的 snapshot CAS 下作显式决定。parent 已变时，旧结论仍是关于旧 parent 的历史事实，不能在新 parent 上自动升级。

若候选注册成功但 ACK 丢失，应按原 request ID 对账。不能重发一个新 ID“恢复”，否则可能同时复制统计预算和挑战机会。若统计 owner 只保存在内存，它无法提供跨冷启动的总体错误率合同；这是持久接线要求，不是用新的 JSON 文件就能补上的权威。

## 3. 一个足够简单的固定样本接受界

条件于候选注册前的全部历史 F_j，假设 D_{j,1},…,D_{j,n} 独立、同均值 μ_j、均在 [-1,1]。即使候选由过去反馈适应性选择，只要这次新挑战满足此条件，仍有

\[
\Pr\{\overline D_{j,n}-\mu_j\ge\epsilon\mid F_j\}
\le \exp(-n\epsilon^2/2).
\]

这是有界差值的 Hoeffding 型界。为明确常数，可从条件矩母函数界
E exp(λ(D−μ))≤exp(λ²/2) 出发，对 n 项相乘，再以 λ=ε 最小化 Chernoff 上界。区间长度为 2；不能误用单个 [0,1] 得分的区间长度 1。[P1,P2]

给单次错误预算 a∈(0,1)，令

\[
r(n,a)=\sqrt{\frac{2\log(1/a)}n},\qquad
L_{j,n}=\overline D_{j,n}-r(n,a).
\]

只在 L_{j,n}>τ 时接受。若 H_j 成立，接受概率不超过 a。这是频率学的程序错误控制，不是“这个候选有 1−a 概率真的有用”的后验概率。

### 不用浮点 ln/sqrt 的保守版本

设 b 为满足 2^{-b}≤a 的最小非负整数。由于

\[
e^{7/10}>1+7/10+(7/10)^2/2+(7/10)^3/6
=12013/6000>2,
\]

有 ln2<7/10。因此取

\[
r_b(n)=\sqrt{\frac{7b}{5n}}
\]

比上述半径保守，尾概率严格小于 2^{-b}≤a。令 q=Σ_i D_{j,i}−nτ，以下规则足够：

\[
\boxed{\ q>0\quad\text{且}\quad5q^2>7bn\ }.
\]

若分数差为 a_i/T，阈值为 τ_ticks/T，T 为 profile 固定的正整数，则 q_ticks=Σa_i−nτ_ticks。可改成完全整数比较

\[
q_{ticks}>0,\qquad5q_{ticks}^2>7bnT^2.
\]

预算 a 自身以正有理数保存，b 用整数移位及比较产生。没有要求把 Q24 模型权重改成这个评分格式；T 是效用指标的分母，属于另一个合同。若把连续指标量化，必须另外界定量化误差或直接将量化指标定义为目标，不可无说明认证原连续损失。

一个可实现的容量提案是 n≤2^20、T≤2^24、0≤τ_ticks≤T、b≤128。使用保守 |q_ticks|≤2nT，有左边<2^93、右边<2^78，均小于 signed i128 上限；仍需 checked 加乘、先验容量门和 canonical 编码。这只是数值实现边界，不是已经批准该大样本预算，也不修改任何现有共识数值 profile。

## 4. 适应性候选、多次查看和并发

### 4.1 候选轴

若一个预先冻结的 batch 最多 M 个候选，可用 a_j=α/M。只要每个真零假设在相应注册历史条件下满足错误界，就有

\[
\Pr\{\text{至少一次错误接受}\}\le\sum_j a_j\le\alpha.
\]

这不要求各候选测试相互独立。共享同一组新挑战和 parent 的结果可以引入相关性，但 union bound 仍成立。共享的前提是所有候选在这组挑战及任何结果暴露前已经固定，且每个候选的边际抽样合同都成立。

对按顺序无限提出的候选，可理论上取 a_j=α/[j(j+1)]，其总和为 α。实现必须有限容量拒绝，不靠无限内存；还必须记录真实全局注册顺序。 此处“全局”仅指 receipt 明示的同一接受政策及持久预算作用域，不是凭空已有全网统计权威。多个独立 owner 各自给出 α 的结果，再由上层择优采纳，需要该上层另行统一预算；本报告不假设这个上层 issuer 已存在。一个新 round、新模型 parent、新用户账号或进程重启都不能不加说明地重新获得 α。若政策只承诺“每轮 α”，就只能报告每轮保证；生命周期保证需再对轮次分配预算。

适应性声明的精确前提是：对于每个由 F_j 固定、且为真的 H_j，未来实验的条件错误率≤a_j。取条件期望再求和，得到总错误界。若未来挑战已经通过其他候选泄漏，F_j 下不再具有所假设的分布，分配 α 本身无法修复。随机选择预算也必须在挑战前可测，并满足全历史累计支出上界；最小实现可先只支持固定有理预算。[P3]

### 4.2 查看轴

不能每看一次都使用同一个固定样本 α 界。一个保守、容易审计的 anytime 方案是

\[
a_{j,t}=\frac{\alpha}{j(j+1)t(t+1)},\qquad
r_{j,t}=\sqrt{\frac{2}{t}\log\frac{j(j+1)t(t+1)}\alpha}.
\]

对每个 j,t 使用固定时刻尾界，再对两个轴求和，得到“所有候选、所有查看时刻”的下界同时有效。这时在任意查看时刻停止或接受不会额外花一份 α。也可对预先限定的查看点分配有限预算，或后续选定经过完整实现审查的更紧 confidence sequence；本报告没有把某个第三方库直接移植进原奖励路径。[P2]

这里 t 是纳入的真实独立单位数。并发返回顺序如果依赖成功率或执行长度，会改变它的含义。最简单的实现是预先给挑战编号，只纳入完整前缀，等待慢的父/候选另一臂；超时按冻结的 bounded 规则记分，或整个比较返回 `Inconclusive/ExecutionUnknown`。不能看到其他线程尚未按编号发布的分数后，再改变下一次抽样、选择性纳入或宣称自己还只看了前 t 个。

更一般的 martingale 界可以估计条件均值的时间平均，但那不是固定未来分布 D_j 下的 μ_j。若系统数据分布随在线采用或用户行为变化，必须显式改写 estimand 和 filtration；不能在原 IID receipt 上换一句说明后沿用结论。

### 4.3 Controls 与保持任务

原 native score 的 candidate−max(parent,controls) 可写成各候选对 comparator 平均差的最小值。新统计版本应固定 comparator 列表与每项保持门，不能先看结果再选一个容易赢的基线。

若最终主张是“候选优于**所有**固定 comparators”，并且每一项都有有效的 a_j 级检验，则交并检验本身可以在 a_j 级控制这个联合主张：零假设至少有一项为真，通过全部门的概率不超过那一项的 a_j。若还要分别发布每个 comparator 的同时置信区间，或允许挑选任意一个显著结果宣传，应另做多重性校正。工程最小版本可保守地在所有输出指标间分配预算，并披露代价。

保持任务不能只用主目标均值遮住。应预先列出必要 strata 和非劣阈值 ρ_r，分别要求 μ_retention,r>−ρ_r 的有效下界，同时检查硬安全约束。稀有 strata 所需有效样本各自支付；总请求量不能代替某个群体的样本量。

## 5. 验证一个小收益并不便宜

区分两个量：τ 是要认证的最小改善；g=μ−τ 是真实改善离接受边界的余量。真实 μ 恰好等于 τ 时，不可能同时要求低假阳性和很高的接受概率。样本量必须以目标功效和正余量说明。

固定一次查看时，若 μ≥τ+g，希望接受概率≥1−β，一个足够条件是

\[
n\ge\frac{2}{g^2}
\left(\sqrt{\log(M/\alpha)}+\sqrt{\log(1/\beta)}\right)^2.
\]

推导是把接受界半径与下侧样本波动界相加，要求总和≤g。整数版本可令 b_a=ceil(log2(M/α))、b_β=ceil(log2(1/β))，采用稍保守但只需有理运算的足够样本数

\[
n=\left\lceil\frac{28\max(b_a,b_\beta)}{5g^2}\right\rceil.
\]

此时两侧半径都≤g/2。下表使用这个保守式，α=.05、β=.20、一个 parent、固定一次查看；它是可审核的工作量上界规划，不是必要最小样本量，不是实测 wall time。

| 候选数 M | g | 每候选评估单位 n | 各自双臂 forward 总数 | 所有候选先冻结、共享同 parent 的 forward 总数 |
|---:|---:|---:|---:|---:|
| 1 | .05 | 11,200 | 22,400 | 22,400 |
| 16 | .10 | 5,040 | 161,280 | 85,680 |
| 16 | .05 | 20,160 | 645,120 | 342,720 |
| 16 | .01 | 504,000 | 16,128,000 | 8,568,000 |
| 1,000 | .05 | 33,600 | 67,200,000 | 33,633,600 |

例如 τ=.02、真实 μ≥.07 对应 g=.05；不能把这一行写成“只要真实改善达到 .02，20,160 个任务就有 80% 把握通过”。更紧的方差自适应界或配对方差利用可能省样本，但需要匹配真实实现的证明及原始方差数据；没有数据时不先宣称其收益。

M=1,000 行只是展示增长成本。原源码有有限 candidate/round 或 local journal 容量，本报告没有授权扩大那些上限。固定原生 public retrospective tasks 的全量有限比较无需支付此随机推断样本数，但也没有由此获得未来分布保证。

设每次父、候选和 K 个 controls 的执行成本为 C_P、C_Cj、C_k。C_V 是一个挑战上对这里列出的全部臂与 controls 进行独立联合评分的成本，C_score 是所有挑战的实际评分总成本；若各挑战评分成本均为 C_V，则 C_score=nC_V。不能复用评分时按真实调用相加，下面不再另外加一遍 C_V。多个候选共用同一挑战集时，总工作近似

\[
C_{register}+C_{sample}+C_{load}
+ n\!\left(C_P+\sum_{j=1}^M C_{Cj}+\sum_{k=1}^K C_k\right)
+ C_{score}+C_{proof/replay}+C_{journal}+C_{review}.
\]

只有实际缓存语义与输入/随机源完全匹配，parent/control 的工作才可共享。权重驻留、文本生成长度、工具副作用、数据读取、commit/prove/replay、通信和争议处理都需实际计量。CPU 总工作不能直接除以机器数当 wall time；更多用户提供吞吐容量也不能缩小统计误差。若每次模型执行很便宜，标签取得与独立评分反而可能是主要成本。

收益还应和采用后的需求量比较：若未来授权使用次数 H、每次平均收益 μ 的单位可转换为业务价值，才能将 Hμ 与训练、验证、部署和保持成本比较。H、单位价格及真实需求是另外的假设；本报告不把它们伪装成模型数学证明。

## 6. 一次有限核查：为什么候选总量和日志总量不能直接记功

构造一个有限 bounded-utility 世界：任务含独立公平 bits；parent 效用恒为 1/2，第 j 个不同候选读第 j 个 bit，效用为 0 或 1。每个候选 μ_j=0，函数确实不同，不能将反例解释成同一模型换 ID。每个候选用 5 个独立任务，只有全部 5 次差值为正才宣布改善。

对单候选，错误率为 1/32=.03125，低于 .05；对 M 个相互独立的这类检验，至少一次错误率为

\[
1-(31/32)^M.
\]

M=16 时约 .3982896966，M=64 时约 .8689159675。固定一次注册后重启 16 组全新的 5 样本实验、只报告成功那组，会产生同样的 .3983。这证明需要累计搜索/查看预算，**不证明当前 Chain 接受这种伪造输入**。

若在这个特定 Bernoulli 例子里预先改成 M=16 要求 9 连胜，单项错误1/512≤.05/16，联合错误约.0307964；M=64 要求11连胜，联合约.0307742。它们只是这个确切有限 law 的核对，不是一般 bounded 差值的通用“连胜检验”；通用接受式仍用上一节推导。

另一个有限例子只有一个真实独立观察，D=±1/2 等概率。把它复制100次后，正值一侧会通过假装 n=100 的整数门，而实际错误率为1/2。按真实 n=1 则拒绝。这样增加的是记录条数，没增加独立信息。

真实工程应至少区分四类 identity：

| 去重对象 | 可以复用的原约束 | 统计/贡献上还缺什么 |
|---|---|---|
| 同一任务或有效 token 输入 | `paired_performance` 已跨 future/retention 拒绝重复 task ID 和 token digest | 新用户/新 nonce 不是独立 cluster 证明；语义近重复需要明确规则 |
| 同一抽样 draw 重放 | 新统计 owner 需固定 draw-index 与 request，对相同 bytes 幂等 | 不得重置为新的独立 draw 或免费新 seed |
| 同父/同轮/相同完整结果模型 | 原 `linear-update-v3` normalized key 不含 author/因子别名 | 不是全球函数等价检测；后续轮次和父模型变化有不同合同 |
| 同服务合同、同 release 领取 | 原 escrow resolution / release claims 防重复 | 可以合法另买一次服务；不是又创造一份学习增量 |

多用户重复轨迹不能只靠“不同账号”算独立。若目标是用户等权，先固定真实用户/cluster 抽样及每 cluster 聚合方式；若只可证明 byte/root 去重，就把保证停在该层。对跨候选重复使用同一隐藏评估集，单次 α 调整不修复自适应泄漏；应采用新独立挑战，或另行实现具有明确访问/隐私预算的 reusable holdout。本文不假称现有 owner 已实现后者。[P3]

## 7. Receipt 的最小语义，而非新增签名外壳

以下是设计字段集合。必须由真实 evaluator 路径产生并由现有 reviewer 验证其原始材料；不是允许调用者填字段就得到认可的 JSON authority。

| 字段组 | 最少绑定的内容 | 谁核查/为何需要 |
|---|---|---|
| 域与目标 | schema/version、network/parameters、family、目标分布/有限总体、单位/权重、metric及范围、τ、retention门 | 防止同一统计数在不同目标或 family 重放 |
| 完整比较 | current parent ref+artifact、candidate完整manifest/bytes、controls有序列表、encoder/router/运行/评分 profile | 模型字节、作用函数、控制基线不能偷换 |
| 注册 | 原 owner namespace、request ID、journal sequence/checkpoint、候选序号、预算政策、a/b、样本/时间/资源上限 | 由持久 owner 分配，不由提交者选择有利序号 |
| 挑战 | 注册 commitment、抽样算法版本、随机性来源及生成 cut、单位 membership/抽样序列、重复策略 | hash只作绑定；来源和不可操控性要另有可验证根据 |
| 逐单位结果 | index、原材料身份、两臂实际运行receipt、评分器结果、缺失/超时状态 | 聚合必须可重算，不能只有训练方 self-report 总分 |
| 聚合与结论 | 实际n、分母T、Σa_i、每个retention统计、b、精确比较结果、各轴累计支出、终态原因 | 验收端重算，不信 `accepted=true` |
| 当前性及成本 | 评估时parent/read-set、当前许可观测的作用域；CPU/加速器/IO/存储/评分/证明成本及测量范围 | 历史事实与当前采用分开；物理成本未知字段保持未知 |
| 原合同关联 | 原task/claim/operation/contract/output/evidence，或者原local candidate/evaluation reference | 只连接真实原对象，不创建新的支付人、签名者或奖励资格 |

逐单位完整记录可以用有界 transcript root 加实际可读内容/成员证明保存，但 hash 本身不能证明采样概率、材料真实或 evaluator 真执行过。最小实现须保证验证所需的内容可用，并规定容量耗尽时不发表统计接受。只保存 sum 可做算术重算，却不足以审核独立性、实际评分和 selective omission。

当前性不是永久字段。报告可以保留某 cut 的事实；真正采用/使用时，原 owner 仍检查 current parent、selection、撤回和资源。一个合法历史 report 在当前撤回后仍可读，并不意味着其效用事实必须被改写；也不意味着可以再次训练、执行或领取原款项。

## 8. 精确接回现有 caller、issuer 和 escrow

### 8.1 可复用的入口与不能跨过的门

| 固定 7f58 源入口 | 本次实际重读确认 | 可落的最小接点及边界 |
|---|---|---|
| `scripts/dev_funded_owned_evaluation.py::freeze_admission / contract_binding / measure_funded` | request、candidate、source listing、完整reservation wire绑定；运行前create-only intent，完成后重核输入和预算；Python正文比较不自授验签/支付权 | 在真实 evaluator 运行前固定统计 registration/challenge profile，并用新显式 schema保持旧档案语义；原限额和measurement owner继续使用 |
| `scripts/dev_circuit_evaluation.py::score_receipt / paired_performance` | 两臂/同有效输入/原四格计数；仅受支持JSON verifier可独立重评；未知verifier返回independent=False；重复task/token拒绝 | 新统计接受必须要求对应评分器真正重算，绑定完整挑战计划；旧`future`名字和declared training-disjoint不能升级为独立新样本 |
| `model_evolution_v5.rs::derive / admit` | 真实parent、nonnoop、完整结果模型normalized身份和重复拒绝 | 原整数family保持；统计subject可引用这些实际身份，不能重标HMCELL3/Q24/PFT为该family |
| `model_evidence_v3.rs::record / check_reveal / adoption` | 加载完整candidate/parent/controls重算，reveal需等原native score，release前再核 | 不能把新LCB写进旧score或替换旧evidence digest；旧有限任务逻辑和false范围仍有效。新共识profile需另立方案，本轮不做 |
| `public_evaluation.rs::freeze / commit / reveal / close` | 由cfg.evaluators形成冻结roster（排作者）；绑定plan/round/score/evidence/salt、phase和重复门；明确objective_model_quality=false | 可以作为已有授权评估/争议过程的宿主，但roster/salt承诺不是挑战独立性或总体随机性的证明；不能把本设计receipt直接塞入旧native reveal通过 |
| `funded_service_task_v1.rs`、`funded_service_v1::apply_task_command` | 已有payer/provider/arbitrator、evaluation_protocol、output_spec、完整预算及期限；原actor才可交付/裁决/接受；remaining和resolution一次消费 | 统计评估可作为合同约定服务的输出，继续按原fee/NoGain语义支付；新报告不成为奖励issuer |
| `CellCandidateEvidenceV1` + `CellAdoptionOwnerV1::observe_candidate / decide`、原CLI `decide` | evidence仅外部引用；本地reviewer评估；`--local-review`非验签/质量bit；真实snapshotCAS、同request旧receipt幂等 | 最小可实施路线是显式local reviewer消费报告后作原决定；若希望自动gate，必须新增真实owner校验caller，不是仅多填一个digest |
| `with_selected_manifest_guard`及Node current payment observer | 实际selected catalog/同writer reservation；支付当前分支与历史receipt区分 | 收到统计接受或付款后仍不能跳过此当前门；报告不能承诺跨外部effect的原子性 |

实际 native fixture `circuit_evaluation.rs` 已按 `NoGain` 写 costs、complete、原 provider交付及 arbitrator结算，并冷读原paid observation。本次只读这些旧定义，没有执行它们。它证明原代码提供了服务结算调用路径，不证明独立用户已经购买了本次新统计服务。[C11,C12]

### 8.2 最窄的实施切片

可先以**原显式 evaluator→local review**为首个 caller，只支持一个已实现数值 family/评分器和一个固定样本比较。实现前应固定下列边界：

- 由既有 reviewer policy 指定 challenge 来源、统计预算作用域和实际模型运行者；没有已授权来源时只产生 `Inconclusive/UntrustedSampling`，不新造 issuer。
- 在这个真实 owner 的持久域添加有界 registration/结果记录及不可回退预算；候选、parent与a先原子固定，再取挑战。所有 entry 都需要同 request 对账和冷恢复；不从 peer receipt 恢复写权。
- 复用实际两臂 evaluator和cost collector，新增小整数聚合/阈值验证；保留全部原源、模型、输入与成本验证。现有不支持独立评分的verifier不进入接受profile。
- 报告通过原 candidate observation 的 evaluation 引用交给本地 reviewer；由原 `decide`显式采用。原 CLI 目前只接review commitment，不自动审核其材料；真正自动接受需在该实际调用边界加入完整验证和parent一致性检查。
- 原 funded service合同只处理已承诺的评估服务；`model_evidence_v3`、tag8/tag9及原奖励预算不改。以后若要让链原生验证这个新统计profile，必须明确完整挑战来源、确定性数值/成本及共识版本迁移，不能拿本地lease代替链上authority。

跨库 Q24 consumer/export 当前是另一个独立源码候选及资格链；其物理输入/parent/候选可成为后续实际评估源，但本报告不借其source-only状态称已经跑通上述随机挑战、结算或生产采用。

## 9. 什么被攻击者控制时，保证会失效

1. **控制挑战或重复申请 seed。** 注册后再抽也可能只抽容易任务；seed grinding、只披露通过的挑战都破坏条件分布。必须保留拒绝/unknown挑战和完整预算。
2. **控制标签、评分器或失败样本去留。** 独立执行同一个错误评分器只能证明代理指标；忽略超时、拒答或一臂失败可制造选择偏差。
3. **候选从同一holdout反馈中继续训练。** α/M只控制预设/条件有效的多个检验，不自动控制重用holdout的适应性泄漏。新采样或正式reuse算法是独立条件。
4. **控制所谓独立用户身份。** 多账号、相同会话拆行和同源派生任务可能是同cluster；hash去重只覆盖字节及已绑定身份。
5. **使用动态模型/隐藏状态。** 运行期间改adapter、外部工具/缓存读取不同状态、读challenge标识走特殊分支，都会使冻结模型主张失真。须定义模型函数的完整作用边界。
6. **在真实用户上需要反事实。** 离线两臂在同固定输入上可直接比较；交互动作会改变后续状态时，重放原teacher轨迹不能直接估计候选真实策略收益。应另设随机分派或具有覆盖/一致性假设的因果估计，不沿用此离线IID receipt。
7. **把贡献归属当模型改善。** 新候选相对parent有改善，不证明谁独立创造了更新、训练源是否必要或每份轨迹该获多少credit；需要预先定义的ablation/边际贡献及真实source合同。原不同release/source-settlement逻辑不能被这份简单平均差取代。

若 Good 表示认证、采样和执行前提同时成立，而统计界仅在给定Good及适用历史时为α，可最多在另外证明P(¬Good)≤ε后写总体坏接受≤α+ε。不可把几个来自不同设置的可靠率直接相乘，也不能把未知ε当0。密码学绑定、历史真实性、评估泛化、真实用户因果效用和credit分别对应不同命题。

## 10. 下一实施阶段必须有的实质对照

这些是未来真实新增caller的测试计划；本轮没有执行，也没有说旧源码已漏这些门。

| 对照 | 需要观察的真实拒绝或保持 |
|---|---|
| 正确execution但candidate=parent | D全0；τ≥0统计接受拒绝，原服务费合同语义不改 |
| 同模型换author/因子表示/本地nonce | 原normalized去重保持；统计owner不重置序号或已消耗预算 |
| 挑战后替换candidate、parent、metric、encoder或controls | 实际source/profile绑定失败，不能只更新外层hash修复 |
| 合法旧receipt重复提交及ACK丢失 | 原request精确对账；n/alpha/奖款都不增一次 |
| 完成顺序只暴露快的正样本 | 不能发布不同于计划prefix的统计结论 |
| 一个真实row复制为多用户/多nonce | 原task/token门及新增cluster/draw身份门按范围拒绝；不同范围不得假称全球去重 |
| 正确统计接受后parent或撤回frontier推进 | 历史报告仍可读，原current采用/使用门拒绝旧scope |
| 预算、样本、日志或owner容量耗尽 | 明确Inconclusive/Unknown且保留消耗，无自动扩大预算或新namespace重试 |
| 冷恢复篡改sum、n、预算索引、结果列表或缺失状态 | 从持久原transcript重新核整数gate与完整前驱链，不从孤立accepted字段恢复权利 |

当前可确认的进展是：统计保证和数值接受式有可审证明；实际 Chain 的复用边界、不可复用的原native score及escrow路径已锚定。尚缺真实的独立challenge authority/生成cut、持久统计预算owner、已授权caller的完整接线，以及该新profile自身原生资格。它们是明确的实现与证据缺口，不是新增一份签名就能省略的步骤。

## 来源、版本和阅读范围

### 一手统计资料

- **P1** Wassily Hoeffding, *Probability Inequalities for Sums of Bounded Random Variables*, JASA58(301),1963,13–30，官方出版入口 https://www.tandfonline.com/doi/abs/10.1080/01621459.1963.10500830 。本轮官方搜索索引可读，正文直开失败；大学保存的原论文扫描 https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf 可打开但无可提取正文。没有声称完整读扫描或其无放回定理；本报告的常数推导在正文独立给出。
- **P2** Howard,Ramdas,McAuliffe,Sekhon, *Time-uniform, nonparametric, nonasymptotic confidence sequences*, https://arxiv.org/pdf/1810.08240v10 。本轮明确取到v10（PDF标注2026-11，非假称2021期刊字节同版），读§1的同时覆盖/随时查看定义与§2的filtration/条件均值/指数supermartingale范围，约PDF前5页。未读全部48页，未运行作者库。本报告选择的双轴union bound和保守整数式是自行展开的简单方案，不冒称文中的最优边界。
- **P3** Dwork,Feldman,Hardt,Pitassi,Reingold,Roth, *Generalization in Adaptive Data Analysis and Holdout Reuse*, NeurIPS2015，官方PDF https://proceedings.neurips.cc/paper_files/paper/2015/file/bad5f33780c42f2588878a9d07405083-Paper.pdf 。读摘要、§1–§1.1的适应性holdout条件及局部§2说明，未读完整9页或实施Thresholdout。本报告仅据此确认旧holdout反复反馈不能沿用非适应性保证；没有声称DP自动可用或没有隐私/访问成本。

### 固定源码锚点

以下相对 `reference-source/`；完整identity及精确语义阅读区间见 `SOURCE_READBACK.json`。路径身份来自原43文件索引，未把有界函数审查扩大成全仓审计。

| ID | 路径 | 本次语义重读 |
|---|---|---|
| C1 | scripts/dev_circuit_evaluation.py | score_receipt445–482；paired_performance736–841 |
| C2 | scripts/dev_funded_owned_evaluation.py | validate_policy180–241；contract_binding243–290；measurement/measure293–365；freeze入口定位 |
| C3 | trillionnium/crates/trnm-mvcc-fee/src/model_evolution_v5.rs | derive130–186；contribution_id188–204；admit235–277 |
| C4 | trillionnium/crates/trnm-mvcc-fee/src/model_evidence_v3.rs | 1–330及345–710：固定数据合同、记录、admit/reveal/adoption/reservation主体；其余尾部未本轮重审 |
| C5 | trillionnium/crates/trnm-mvcc-fee/src/public_evaluation.rs | freeze/commit/reveal108–309；close/adoption448–522；quorum模块不是本轮完整重审 |
| C6 | trillionnium/crates/trnm-protocol/src/funded_service_task_v1.rs | 1–225：完整terms/decision及编码核心 |
| C7 | trillionnium/crates/trnm-mvcc-fee/src/pon_executor/funded_service_v1.rs | apply_task_command297–485 |
| C8 | trillionnium/crates/trnm-data-availability/src/cell/adoption/types.rs | 1–205：本地policy、evidence仅引用、snapshot语义 |
| C9 | trillionnium/crates/trnm-data-availability/src/cell/adoption/store.rs | observe126–228；decide_checked及selectedguard257–421 |
| C10 | trillionnium/crates/trnm-data-availability/src/bin/trnm-cell-adoption.rs | observe尾部及decide145–197 |
| C11 | trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/circuit_evaluation.rs | 480–598：原cost拒绝/NoGain/settlement/current观测；只定义无运行 |
| C12 | trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation.rs | actualcurrentobserver114–285 |

E1为原 `POUW_OUTCOME_REVIEW_V2.zh-CN.md`，保留abstract-only/局部OpenReview范围。E2为已发表V5的 `chain-callers/UTILITY_CALLCHAIN.zh-CN.md`及43源索引/rootreview。E3为本目录PLAN、script、单次RESULT、EXECUTION_RECEIPT。精确文件SHA、原checkpoint身份与web ref范围另列；本报告无生产修改、无新native资格、无付款或部署。
