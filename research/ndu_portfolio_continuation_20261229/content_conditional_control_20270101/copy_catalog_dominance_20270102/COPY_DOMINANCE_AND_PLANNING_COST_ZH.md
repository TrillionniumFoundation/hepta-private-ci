# 15 项物理目录的 copy 支配归约与规划费用合同

本稿接续已冻结的 15 项目录，给出“在什么条件下删去神经图像路线而不损失根最优”的可机核合同。它不更改目录冻结 28c6a1c7，不计算旧数据、计划值或逆根，不执行模型或 owner。配套 copy15_reduction.py 是待独审、待单独资格的代数门；本稿没有把它记作已经执行的后端。

与原有理论的关系：有限盒单调性、H 的逆单调性和原目录支配原理已有研究；这里新增的是 **四个非 controller 成员／五个 process 的实际 15 目录绑定、逐槽精确费用差、原件系数提取、保守失败协议与含自身 setup 根的规划费用比较**。旧目录 10→1 的证明和历史资格不能直接充当新目录的执行资格。

## 1. 先固定被比较的数学对象

令候选 \(r\) 为一个完整的八槽固定计划。节点算子为

\[
T_t^r(x)=H_t^{-1}\{\Phi_{\beta_t,p_t}(x)-d_t^r\},\qquad
H_t(u)=a_tu+\lambda_t\log\cosh u,
\]
\[
\Phi_{\beta,p}(x)=\sum_i p_ix_i-\beta
 \left(\sqrt{1+\sum_i p_i(x_i-\mu)^2}-1\right),\quad
\mu=\sum_i p_ix_i.
\]

概率必须是同一份正规化条件律：\(p_i\ge0,\sum p_i=1\)，不能把质量和不精确为 1 的独立舍入 F64 数直接当作正规化律。本目录的终端 law 用正整数 counts 全为 1、总数 \(n>0\)，理想目标为 \(p_i=1/n\)；更早的七槽及共同 setup 都是单后继。没有在生成前缀之后重新观察、重新条件化的能力声明。

\(d_t^r\) 是本槽真正进入 RHS 的确定扣费，不是未经换算的 fee rate。当前 source 的 dt=1、scale=\(10^{10}\)，所以 \(d_t^r={\tt fee\_rate\_ticks}/10^{10}\)。八槽中最后一槽已经包含 cleanup 与 close；共同 setup 是另一层逆 H，不能用“终值减总 ticks”代替递归。

copy 与 neural 必须引用同一任务目标、同一已验证的已知 frame3、同一视频前缀、同一配对视频条件 law 和相同信息时钟。复制过去图像的证明不能迁移到 future-image 目标；也不能用这份有限经验 law 宣称未知未来的真实条件分布已获校准。

## 2. 可机核的充分条件与不变域

对每个生成节点及共同 setup，逐项检查

\[
M>0,\quad \lambda_t\ge0,\quad \beta_t\ge0,\quad
a_t>1+\lambda_t,\quad \beta_tM\le1,\quad
0\le d_t^r\le(a_t-1-\lambda_t)M.                 \tag{1}
\]

所有终端值必须位于 \([-M,0]\)，所有待比较路线使用同一节点系数和条件 law。

在盒内，

\[
\partial_{x_i}\Phi
=p_i\left[1-\frac{\beta(x_i-\mu)}{\sqrt{1+\operatorname{Var}_p x}}\right]\ge0,
\]

因为 \(x_i-\mu\le M\)。因此 \(-M\le\Phi(x)\le0\)。同时

\[
H'_t(u)=a_t+\lambda_t\tanh u\in[a_t-\lambda_t,a_t]
\quad(-M\le u\le0),
\]

而
\[
H_t(-M)\le-(a_t-\lambda_t)M\le-M-d_t^r,\qquad H_t(0)=0.
\]

故根存在、唯一并留在 \([-M,0]\)。这给出完整向后归纳所需的域，不只是先假定每一个数值根都合法。若 (1) 不成立，不能用本归约；它并不自动说明整个有限问题无解，必须保留完整 frontier，另行处理域与数值资格。

这是充分域，非均值—方差泛函的全局单调定理。特别是 \(\beta M>1\)、负费用、异步不同持续时间、风险时钟变更或路线不同的条件律，都没有被本合同覆盖。

## 3. 同 video 前缀的终端顺序

原有限 CellLaw 令神经 image loss 为固定 cell mean \(I\in[0,1]\)，保留每个 atom 的四个配对视频 losses \(e_{i,j}\in[0,1]\)。对前缀长度 \(k\)，

\[
y_i^{N,k}=-I/2-\{\sum_{j<k}e_{i,j}+4-k\}/8,\qquad
y_i^{C,k}=-\{\sum_{j<k}e_{i,j}+4-k\}/8.
\]

故 \(y_i^{C,k}-y_i^{N,k}=I/2\ge0\)。所有路线使用相同的向下整数终值量化，floor 保序，量化后的顺序仍成立。代码无须求任何终值或逆根来证明这个结构性顺序。

合法执行层必须确认 copy 输出和已知图像评分 target 是同一已校验 FP32 视图的精确复制。已有 KnownImageCopyAdapter 对 CPU/F32/shape/range/input digest 有门，并进行真实 emission；这些事实不允许把 copy 的验证、克隆、序列化、留存或 owner 事务称为免费。

若之后的后端需要构造 copy ticks，可以使用精确恒等式

\[
{\tt copy\_ticks}(k)
={\tt law.terminal\_ticks(False,k)}+{\tt SCALE}/2,                  \tag{2}
\]

因为 SCALE/2 是整数。neural 仍使用原 terminal_ticks(True,k)。不能将当前 image_point 经验模型无声明地换成逐 capture image 随机风险；即便另一模型也满足单调性，那是另一个 law 身份。

## 4. 实际五 process 目录中的逐槽差

冻结 catalog15.py 使用三个生成成员 image、image_copy、video，另加 decision；controller 在外，共五个 durable process。neural 于槽 0 initialize、槽 1 readout；copy 只于槽 1 initialize。每条路线必须 stop 未选择的图像成员。下表是 **neural 减 copy**，同一 k=0..4 均成立。

| 槽 | dense MAC | neural calls | events | output B | 费用差 ticks |
|---|---:|---:|---:|---:|---:|
| 0 | 254464 | 1 | 28 | 0 | 3,924,640 |
| 1 | 58368 | 1 | 0 | 0 | 1,583,680 |
| 2..7（含 cleanup/close） | 0 | 0 | 0 | 0 | 0 |

总四轴差为 (312832,2,28,0)，总 owner operations 少 1。槽 0 的费用差包含少一次 owner action；槽 1 两条路线均有一次 image action，输出字节相同。未选图像的 stop 数相同，不能再人为多减一次 cleanup。

这不是旧 10 路的原价表：新五 process 目录中的旧 10 路，末槽都比旧四 process 目录多 100000 ticks。历史 fixed-copy 参考没有 decision，不能把其旧 setup 或 cleanup 直接挪进本合同。

在当前向下闭合的四轴预算和 owner 操作上限下，只要 neural 可行，对应 copy 也可行。实现仍直接核查 copy 确实存在于本次真实可行目录，且每槽／累计四轴与 owner 操作不增；不只相信一条静态结论。额外墙钟、留存存储、raw 可用性等约束如被加入，必须重新检验其可替换性。

## 5. 完整计划的严格支配与可删除数

由终端逐 atom 顺序、同一概率核、\(\Phi\) 单调和 \(H^{-1}\) 单调，向后归纳有 \(V_t^{C,k}\ge V_t^{N,k}\)。更强地，若各子值至少相差 \(g\ge0\)，由 \(\Phi(x+g\mathbf1)=\Phi(x)+g\)，再用负域 \(H'_t\le a_t\)，父节点差至少为

\[
g_t\ge\frac{g_{t+1}+d_t^N-d_t^C}{a_t}.                         \tag{3}
\]

从终端的保守下界 \(g_8=0\) 开始，不利用任何经验 image 质量优势，就得到

\[
V_0^{C,k}-V_0^{N,k}
\ge \frac{3924640}{10^{10}a_0}
+\frac{1583680}{10^{10}a_0a_1}>0.                              \tag{4}
\]

这处理了终端最小差为 0 的情况。若用旧统一常数 \(L=33/32\)，必须另核 \(a_t\le L\)，然后可将 (3) 分母替为 L；L 不能仅凭字段名自动成为导数上界。

给定本次完整真实可行集 \(\mathcal F\)，每个可行 neural(k) 都有严格更好的可行 copy(k) 时，可删除这些 neural 项，且
\[
\max_{r\in\mathcal F}V_0^r=\max_{r\in\mathcal R}V_0^r.
\]
全部 15 项可行时，恰删 5 项、保留 10 项；预算受限时只删本次可行的 \(K\le5\) 项，即 \(N\to N-K\)。omit 不能仅因 copy 存在而删除：它可能因输出字节或 owner 约束成为必要可行项。更长视频前缀是否支配其余前缀，需要另外的支持范围与费用证明；本阶段代码不执行第二层归约。

这里比较完整固定计划，不把“局部 NDU 较大”当作任意非单调递归问题的合法剪枝。也不把随机选择一条路线的 mixture 当作同场景多输出的可分散 portfolio。

## 6. actual a 必须绑定新数值后端的真实计算

当前新 numeric15.py 草稿的 EXACT_PROFILE 明确从原六个 F64 PROFILE words 取 Fraction；其 Decimal90 / ROUND_HALF_EVEN residual 为
\[
(1+\delta\rho)u+\delta\lambda\log\cosh u-\text{argument}.
\]
该实际表达式以及 \(\delta=1\) 必须绑定到新后端 descriptor 和源码冻结。不能仅凭概念 rho 字段猜另一个求值器的 a。固定 dyadic words 能在 90 位内精确转换，系数加乘亦无舍入，因此这一后端具体取得

\[
a=\frac{293994983674745979}{288230376151711744},\quad
\lambda=\frac{5764607523034235}{1152921504606846976}.
\]

另一个实现若使用 literal F64(1.02)，a 为
\(2296835809958953/2251799813685248\)，两者相差 \(5/2^{58}\)。
speech common_value 的 literal 系数不替代本后端系数。

当前目标的风险项可写为
\(\beta\delta(\sqrt{1+\mathrm{Var}/\delta}-1)\)；
只有当前 \(\delta=1\) 才与本文 unscaled \(\Phi\) 完全相等。更改时钟必须重验，不能只保持字段名称。

固定 \(M=4\)、\(\beta=F64(0.1)\)，有 \(\beta M<1\)，并且
\[
(a-1-\lambda)M
=\frac{17293822569102705}{288230376151711744}.
\]
它超过全部当前生成槽费的最大值 \(14975520/10^{10}\)，也超过完整 15 项规划 setup 的 \(1334243/10^{10}\)。配套门仍逐槽检查全部本次可行计划和完整 setup，不仅依靠这段文字放行。

系数 descriptor、source hash 只是身份记录；装配和 owner 版本绑定必须实际验证使用的是这份 numeric15。自称正确的字典不构成认证或执行权限。Decimal90 点值和固定残差阈值也不自动变成严格区间。

## 7. 省掉的规划费怎样进入根目标

设完整真实可行项为 N，其中 K 项通过归约。完整逐计划方法需要 \(8N+1\) 根：每计划八根，另有包含自身费用的共同 setup 根。每根成功完成时执行 2 次端点残差、280 次二分残差和 1 次最终残差，共 283 次。

在同一个已冻结规划价格合同中，
\[
B=1000000+3(100000)=1300000,\quad
C_{\rm full}=B+283(8N+1),\quad
C_{\rm kept}=B+283\{8(N-K)+1\}.
\]

固定 B 必须明确覆盖新增有理证明、完整目录重建、身份验证及有界的 moments／argument 验证；新增验证 sqrt 等工作另列实际计数，仍记录 host 时间和 catalog WORK。减少残差次数不等于同比减少 CPU 指令或证明硬件提速。五 process 的新 owner 准入仍须证明 setup 确实是一项 coordinator 加两票 decision；若实际操作数或收费方式变化，旧 B 不得沿用。

两个方法的生成最优值相同，记为 G。净目标分别是
\[
J_{\rm full}=H_s^{-1}(G-C_{\rm full}/S),\qquad
J_{\rm kept}=H_s^{-1}(G-C_{\rm kept}/S).
\]
若双方 setup 均在同一负域，令 \(\Delta C=2264K\)，则
\[
\frac{\Delta C}{Sa_s}\le J_{\rm kept}-J_{\rm full}
\le\frac{\Delta C}{S(a_s-\lambda_s)}.                           \tag{5}
\]

完整 15→10 省 40 根、11320 次残差计价单位，即 **1.132×10⁻⁶ 个 setup 报价的 utility 单位**。净 NDU 改善还须经过 (5)，不能直接将报价差称为 J 差。K=0 时两边相同，没有严格增益。

若证明另计 \(C_{\rm extra}\)，应改用
\(\Delta C=2264K-C_{\rm extra}\)；只有 \(\Delta C\ge0\) 才保证不损净根目标。配套源码本版仅接受“相同 B 已含证明、额外收费 0”的显式合同；其他收费合同保持完整 frontier，等待重新资格，不能隐去已发生的证明成本。

预定根数不是失败后实际工作量。任何残差、求根、law 或 owner 步骤失败，均须保存 attempts、partial residual counts、时间和原始失败。没有完成全部保留项时，不能只在成功项中挑赢家；无可靠界不得丢掉失败候选。共同 setup 的预付上限、实际耗费和 post-seal 诊断须分别记账。

## 8. 新后端的 argument 门需要额外覆盖

新 numeric15.inverse 不仅检查根是否在 \([-4,0]\)，还先拒绝不在 \([-4,0]\) 的 argument。只证明根的宽盒不变性，不足以越过这个门。

当前终值原本就在 \([-1,0]\)。取更紧的工作半径 \(B=1\)，实际阶段和 setup 均满足
\[
d\le(a-1-\lambda)B,\qquad d\le R=1/32,\qquad B+d\le M=4.
\]
又有 \(\beta B\le1\)，所以完整向后归纳实际理想值位于 \([-1,0]\)，每层 argument 至少为 \(-1-d>-4\)。代码同时检查三项，不能把收费上帽 \(R=1/32\) 自动当作不变域条件：\(R\) 大于本工作盒容量，单有 \(d\le R\) 并不充分。

这里的“理想值”是当前系数、正规化概率和费率定义的实数函数。ordinary Decimal90 exp／ln／sqrt、均值归约和二分点值的误差没有被假定为 0。本阶段证明不发出数值区间或唯一赢家证书；它只给精确目标下的支配与域条件。后端应继续保留点根残差、完整工作账和数值范围门。若需要严格数值采用，应把既有区间后端或独立有向误差界另行接入。

## 9. 必须逐项绑定的源字段

| 来源 | 需要机核的内容 |
|---|---|
| catalog15.CopyTask／descriptor | 新 known-frame3 目标、source/model generation、原 bank raw SHA、三生成成员、decision、八槽、真实资源与价格身份 |
| PaidQuery 与已验证 CopyVersion | task/model/binding-set/context、future_targets_exposed=false、真实 post-admit remaining、used_operations=3、maximum=32，以及新五 process 的 owner 版本 |
| numeric15.backend_contract(source_generation) | 固定 schema、完整源码 generation、六 profile words、实际 a/lambda_coefficient/beta/M/R/delta 的约分有理数、H/aggregation/law 规则、Decimal90/HALF_EVEN、非区间标记 |
| 原 conditional_law.CellLaw | 非空、自排除、同 cell/query、同有序配对四帧、uniform counts、image_point 为原 cell mean，所有损失在[0,1]；完整 bank/witness 来源须上游验证 |
| 原 return_contract.SCORE_SPEC | 同一已知 frame3 target，image weight1/2、各 video weight1/8、缺失loss1、同一向下 floor 终值量化；不能替成future-image |
| 实际 known_image_copy／registry15 | 复制对象确为该已知 target、真实input摘要/shape/dtype/range门；恢复后的 raw 可用性、一次读取及 output history 身份 |
| 本次完整 catalog | 每个实际可行计划的八槽、四轴、累计owner数、cleanup/close、真实 fee ticks；归约不能接受调用方悄悄删掉一项的列表 |
| 新规划报价合同 | 基费1300000、每完成根283次残差、每次1tick、每保留计划8根、共同setup1根、proof纳入同基费、host另测 |
| 新状态／执行合同 | 四个非controller成员加controller全部fresh；真实commit前核query/版本，之后按实际progress/budget调度。代数报告的DENY_ALL不授权effect |

代数函数不能从传来的 SHA 字符串认证真实文件或 owner。上游必须完成源码前后身份、完整银行／witness 和实际五process快照验证，并把同一 backend_contract 放入 target、predictor 和响应身份。检查失败不可悄悄复用旧 R4/R5 的四process查询或已授权状态。

## 10. 配套接口、保守失败与资格范围

接口为：

    reduction(task, paid, law, plans, *,
              backend_contract, cost_contract, expected_source_generation)

其中 backend_contract 必须就是新 numeric15 的实际 export；expected_source_generation 从已验证的 CopyVersion／冻结入口传入。进入归约门时还必须明确检查 task.source_generation == expected_source_generation，将数学后端、调用方冻结身份与实际任务连接起来。cost_contract 必须明确等于本版 COST_CONTRACT。函数不导入 numeric15，避免循环依赖，也不调用逆求解。

函数重建一次冻结 catalog，检查输入列表完整且逐字一致。这个重建会进入原 catalog 的 WORK 账；它是无 I/O、无模型、无 owner 的代数步骤，不是无计算开销的数学 oracle。完整 bank 的认证不由此重建代替。

通过时只返回保留／删除 keys、对应 copy 证明、逐槽 fee 差、有理 gap 下界、域与 setup 改善区间。**删除项没有 value、JVP 或虚拟已求解记录**。全部保留项仍须数值求解；本 gate 不宣称数值唯一赢家或真实 owner 已通过。

任一归约前提失败时返回 FULL_FRONTIER_REQUIRED，kept_keys 等于完整真实可行目录，pruned_keys 为空；不存在“只跳过证明失败的那项”的分支。非法 paid query 连完整目录都无法成立时，由目录入口直接拒绝。超时、进程终止、MemoryError 等外部中断不伪装成完成了一个保守 gate，须由调用方保存 partial work 与失败。

预声明的最小相异 source 例：构造 source_generation='a'*64 的合法 CopyTask 及其匹配 PaidQuery、完整15目录，保留同一合法合成 law；传入 expected_source_generation='b'*64 和该 'b'*64 对应的真实 backend_contract。预期 status=FULL_FRONTIER_REQUIRED、kept_keys 为完整原15项且顺序不变、pruned_keys=[]，reason 为 task and verified numerical source generation differ。即使 backend 与 expected 相互匹配，也不能越过任务源身份。此例在本稿中仅为构造与预期，应纳入新后端同一有限资格，不额外运行旧模型或数据。

当前仅做源码构造和 AST 解析；新 gate 尚未导入或实际调用，没有重算旧 law／终值／根，没有新模型或 owner 执行。冻结28c6的325项结构资格保持原范围，不能算作本 gate 或五process执行资格。正式冻结和有限合成门需要单独审阅；本稿不填不存在的结果。

## 11. 已读源码与边界

| 文件 | 已读 Git blob |
|---|---|
| 冻结 catalog15.py | ade28fc6dc66edc4da6235411ecd6f83ffcedc3a |
| registry15.py | 97440dc114a8a07b89a075cc7e3d2ae9caf2abd0 |
| 15目录协议 | af67b4d717110aaae98c05f86bbf1b0efe811016 |
| portfolio_catalog.py | a8d50d808b3216cb0cc8aa008941bdac75028d02 |
| conditional_law.py | 23eca5865592f30c9055d921b2bea05a028cb98a |
| return_contract.py | 61e3b7c1e0f3b698862a1c97bda5d8a6ebc21b34 |
| known_image_copy.py | 731ba4fed53bdb4655a8e8eb3414fd86fe79455c |
| 新 numeric15.py 草稿 | e3ce189d24b91d75be5512939c369595db2f9533 |
| 任务对齐审计 | 4c836a51785003843925af8be473db921871564e |

新 numeric15 还未冻结，之后的具体修订须重新核相关差分。本文引用这些源码来固定可替换域，不声称逐行全仓审计或生产运行。最新外部 R5 实际资格也不能自动成为新增copy成员、五process与新价格规则的资格。

## 12. 与原目标的关系

若目录的结构性质量与费用关系已把最优策略固定下来，应直接验证并采用较便宜的有限选择方法，不制造“自适应选择差异”来掩盖支配关系。15→10 闭合的是新目录中显然受支配路线的合法删除；其余10项能否再归约为1项是有额外条件的后续命题。

即便最终根最优恒为 full-copy，这也只说明在当前“已知图像重构＋给定有限经验视频law＋固定价格／预算”任务中，该计划最优。它不说明复制会生成新内容，不说明视频质量已足够，也不证明 encoder/HCSN/Neuron/Cell 的全模态训练、真实条件law或端到端最优控制已经闭合。模型能力与费用下的选择问题必须各自保留可证伪的验收条件。
