# Scalar-risk 四维 allocator：独立源码与数学审阅

## 1. 结论、身份与实际范围

**ADMIT_CONDITIONAL_LIBRARY_SOURCE_ONLY；must_fix=[]。** 已完整审读两份活跃 Python、五例原始输入、父理论、实现合同、接口与资源合同。没有发现该范围内必须修复的数学或保存关系错误。结论只准入这份标准库回调实现的源码；不把它提升为已运行或完整 host/cloud 资格。

最终源目录：`continuous_portfolio_allocator_v1/agent_source`。

- SOURCE_MANIFEST.json：3317 B，SHA256 `70c41a4bf5576321b64c9423c7ead2112d172f5c9ba8d4814dc082cae41d5bdd`。
- source ZIP：83594 B，SHA256 `0ef92d2db7221f9abda102d11c9761e5922849fe1eb2055c79d432a6c4f9dc34`，11 payload / 12 成员。
- producer：20750 B，SHA256 `a72dacb82329e536af9a256edb40b800f2f42417ec7457a0f1bb0b143a1fe06d`。
- saved verifier：20728 B，SHA256 `847e7e045041992fbf71a5cc99b554d7df9cf3c4714ea4e27d1124b814069c8e`。
- 固定输入：9577 B，SHA256 `62898e14a2a0583a7f726115a968fe0bf9834d8ca7c2636e95db81ac5e0892a1`。
- 父理论：6820 B，SHA256 `1efbafc75cfdf66b53ff43b8899b50cf997f6e3bdcae1a07562d5d935c7c975b`。

最初离线读本是 Git blob `818fba10638c6b4737529ba589ea50664bf168cc`，72607 B / SHA256 `4ccda7a2bceb19416eeb912a33e4c1f734f3315f09c35791733b966feb07f8d4`，其中明确尚未冻结。两活跃源与输入已逐字接到本次最终 MF。缓存文稿不冒称最终磁盘原字：最终 contract/readme 的额外末尾 LF 和原缓存分别保留，其余元数据关系另核。

producer 全部426正文行与 verifier 全部400正文行已读；“三原件”中的第三件是输入 JSON，不是第三个活跃模块。0 候选 import、0 producer/verifier/线性求解/开方调用、0 H、0 新数学执行。仅读取、JSON/AST、SHA、Git blob 身份、ZIP CRC/EOF 等元数据检查。没有代填作者或 root flags，actual 仍 null。

## 2. 目标、严格凹性与支持枚举

目标为
\[
F(a)=r^Ta-\tfrac12a^TRa-\beta(\sqrt{1+\|z_0+La\|^2}-1),\qquad a\in\Delta_4.
\]
R 是严格正对角矩阵，\(\eta=\min_iR_i>0\)，β≥0，L 保留完整相关列与 z0。这里不支持额外线性预算、份额上界、整数动作或完整相关 R。producer:61–96 和 saved:89–109 锁完整输入 SHA；增加约束字段不会静默得到同一身份。

\(z\mapsto\sqrt{1+\|z\|^2}\) 的 Hessian 为
\(I/s-zz^T/s^3\)，其二次型分子至少为 ||u||²。故风险惩罚凸，F 至少 η 强凹。紧单纯形上最大值取得且完整权重唯一。正二次项是原登记目标，不是求解时偷偷加入的正则。

固定 τ≥0，取
\[
M=L^TL,\quad m=L^Tz_0,\quad B=R+\tau M,\quad r_\tau=r-\tau m.
\]
QP 最大化 \(r_\tau^Ta-\tfrac12a^TBa\)。被省略的 \(-\tau||z_0||^2/2\) 仅是与 a 无关常数；最终原 F 恢复了全部 z0。

producer:179–233 按 mask=1,…,15 枚举全部非空支持 S，解
\[
\begin{bmatrix}B_{SS}&1\\1^T&0\end{bmatrix}
\binom{a_S}{\lambda}=\binom{r_{\tau,S}}1.
\]
矩阵非奇异：齐次解 x 满足 1ᵀx=0，与第一行内积得 xᵀB_SS x=0，故 x=0、λ=0。这支撑151–171的精确消元，不依赖浮点 pivot 阈值。

slack=Ba−rτ+λ1 的符号正确。完整验收为 a≥0、slack≥0、sum a=1、a_i slack_i=0及全部线性残差零。负权重、负 slack 按原坐标保存拒绝码，没有 clip/renormalize。支持内允许零权重，因此边界可能有多个支持描述；严格凹性要求它们的完整四向量一致，最小mask只是规范选择。

saved:129–183 由原输入与 τ 重建每个矩阵/rhs，直接核保存解的原方程，不做消元。十五个支持的矩阵、rhs、solution、完整weights、λ、slack、互补、z/variance、符号与拒绝码逐项严格类型比对。失败支持未被删去。

## 3. τ 单调性与完整二分的独立证明

a(τ) 是唯一 QP 权重，z=z0+La(τ)，v=||z||²。原目标的KKT等价于
\[
f(\tau)=\tau\sqrt{1+v(\tau)}-\beta=0.
\]
只知道 v 不增还不足以证明 f 严格增；需要以下桥接。

在一个固定活动面内，以 Z 表示其和为零切空间的基，令
\(A=Z^TBZ\)、\(u=Z^TL^Tz\)。微分 KKT 得
\(a'=-ZA^{-1}u\)、\(v'=-2u^TA^{-1}u\)。
由 \(A\succeq\tau Z^TL^TLZ\)，τ>0 时
\[
\tau u^TA^{-1}u\le||z||^2=v.
\]
因而
\[
f'(\tau)=\frac{1+v-\tau u^TA^{-1}u}{\sqrt{1+v}}
\ge\frac1{\sqrt{1+v}}>0.
\]
零维面 u=0 同样成立；τ=0 的右导数是 sqrt(1+v(0))。

唯一 QP 解连续且在紧 τ 区间局部 Lipschitz。有限多面体上可在活动面光滑段使用上述式，切换处以绝对连续性积分拼接。对本 simplex 枚举，候选解为有理函数，KKT符号是有限个多项式的符号；正定性排除实际解的分母奇点。恒为零的约束可留在等价面描述，不能据支持描述多重性声称解不唯一。

凸性给
\[
v(a)\le\sum_i a_i||z_0+Le_i||^2\le V_{max}.
\]
β>0 时 lo=β/(1+Vmax)、hi=β 满足
lo sqrt(1+v(lo))≤β/sqrt(1+Vmax)≤β，
hi sqrt(1+v(hi))≥β。两边非负，所以
τ²(1+v)−β² 的符号与 f 完全相同。搜索无须开方。

producer:333–377 与 saved:186–245 保留全部端点/中点、phase、before/after bracket、iteration 和选中index。saved 拒绝任何额外或遗漏τ，并核每个实际保存符号和有限宽度关系；它没有重新调用 QP oracle。β0单独τ0，不除β；Vmax0时 lo=hi=β、整个simplex上的 z=0，exact-lower分支正确。64步耗尽后仍只产生候选，原目标gap另验。

## 4. 十个平方见证、原目标与gap

最终候选与均分向量各保存一次原F评估；五例成功共十个根。β0和零风险也保留对应见证，不把可省略的数学工作冒称实际未调用。

producer:236–255 对 rad=n/d≥1，取 Q=2^96，
k=isqrt(floor(nQ²/d))，完整保存 n/d、nQ²、k、k²d、(k+1)²d、exact及区间。saved:248–267 只检查
\[
k^2d\le nQ^2<(k+1)^2d.
\]
这唯一固定 k。exact时区间坍为k/Q，否则为相邻格点。布尔、整数、字符串、rad和所有平方量均完整严格比对；没有用摘要端点代替原见证，没有新构根。

s∈[sL,sU]且sL≥1时，原值区间
[base−β(sU−1),base−β(sL−1)] 的方向正确。梯度
\[
g_i=r_i-R_i a_i-\beta(L^Tz)_i/s
\]
按有符号 y_i 的两个端点取 min/max；负 y 没有误用单调方向。

a_i≥0、sum a=1 给
\[
\max_i g_i-\sum_i a_i g_i
\le E=\max(0,\max_i u_i-\sum_i a_i l_i).
\]
凹性的一阶上界证明 F(a*)−F(a)≤E。强凹性及最优点的法锥条件证明
\(\|a-a^*\|^2\le2E/\eta\)。因此输出的是原 F 的后验gap/distance²，不是二次surrogate的gap或普通梯度范数。只有E≤10^-12可记GAP_TARGET_MET，否则保留BUDGET_HOLD。候选减均分的整个区间无论正负均保留。

saved:122–126 同时核直接 ||z0+La||² 与展开式 z0²+2mᵀa+aᵀMa，完整交叉项和非零z0在门内。saved:270–291独立复核原F、梯度端点、gap、η和distance²。

## 5. 固定案例及reader完整性

beta_zero_known 的登记权重(3/4,1/4,0,0)、λ=1/4与F=9/16可直接纸面核；symmetric的均分由原目标置换对称和严格凹性确定。correlated_shift包含两行相关L与非零z0；vertex_boundary保留零权重；zero_risk_map保留缩退根区间。它们均未在本次审阅运行。

saved:295–399 消费每一完整输入副本、case、所有τ文件及最终RESULT。SHA/长度描述符逐一接回trace；exact namespace拒绝额外或遗漏数学文件。所有final summary、原目标、解析登记值、case status、root status、成功保全字节数与数量均重新构建后作严格类型比较。bool不能替代计数或平方见证。

源码中的无效支持记录不是另一个已执行的mutation suite。本包没有登记十六或其他固定变异，不应报告不存在的反例执行成绩。后续可用完整原件变异核错误符号、遗漏交叉项、错支持、错根floor、错trace和错gap，但那需单独执行与保存，不属于本结论。

独立性具体是：保存原方程替代线性求解，展开方差交叉核，整数平方替代isqrt，完整记录和搜索历史替代调用producer。原动态Fraction计数只是按源码上下界核验，返回值明确reported_fraction_operation_count_recomputed=false，未伪称从保存数据重新测量运行次数。

## 6. 操作、字长、存储与失败边界

固定成功上界：β0和零风险各1个τ，其余三例各最多67；共203τ、3045系统、10最终根、210成功数学文件。它们是固定输入源码上界，不是实际运行统计或任意API的普适成本。

五阶消元最多270个显式Fraction算术调用；残差55、slack40、互补4、simplex8、z/variance44、符号5，总426/支持；每τ另组装40，得≤6430<8192。即使用8192×203加5000额外操作，仍<2,000,000。比较、gcd、整数isqrt、序列化、哈希、I/O和Python管理开销不在这一计数内，不能推出墙钟或AS保证。

父/实现合同给出的τ分母、公共D与五阶行列式界支持403-bit解的保守级别。1024-bit结果门逐次硬核；临时乘加和saved原式的纸面字长包络必须与OS资源分开。超帽应FAIL，不转浮点、不截断结果。这里不声称未来profile一定能在帽内完成。

每支持24KiB、每τ512KiB、case/root256KiB、数学raw128MiB。成功最坏约103MiB，再保留1MiB failure prefix和512KiB pending，仍有算术上的余量。source/ZIP/owner元数据/日志另计。**128MiB不是全流程峰值，也不是外层owner的可直接复用额度。**

emit在put之前累计完整body费用并记录尝试，不退款。回调未成功返回时 pending_name/pending_bytes 和 attempted descriptors 留在AllocationFailure中，由owner完整独占保存。超总帽时尚未调用put，charged可能包含被拒绝的最后一笔，它是尝试记账，不表示已落盘字节。

接口非阻断澄清：load_fixed位于producer try/AllocationFailure之前。输入SHA/schema失败在首次输出前直接抛ValueError，不自动带AllocationFailure.prefix。外层必须保存完整原输入及普通异常，不能只捕获AllocationFailure，也不能声称所有构造前失败都由库保全。包没有承诺不可捕获中断时最后CPU状态已落盘。

## 7. 真正执行前的条件

最终MF明确SOURCE_ONLY、actualnull、rootflagsfalse；resources.runtime及FUTURE_NORMAL仍空。以下属于另一个必须全文审查的owner：

1. 原source/input完整before-after身份和最终源ZIP接线。
2. 新root/key、O_EXCL、文件与目录fsync、所有写前不可退款byte/file reservation。
3. 至少210数学成功文件，另计source、owner、failure与pending槽；不得继承128文件旧owner。
4. work/close/absolute不续时、CPU/AS/单CPU/nice及完整stdout/stderr。
5. 回调返回、root RESULT、INDEX/receipt及真实外部lifecycle完整联接。
6. 独立进程saved，只消费完整已保存正文，不第三次求解。
7. 实际执行后才记录目标达标、耗时和内存。此前null不改。

root正在另做256文件/160MiB外层的消息不等于该外层已经本peer审阅；本包独立保留其未资格边界。也不覆盖神经训练全局最优、真实媒体、HIA native或云allocation。

## 8. 保全说明

第一次本地apply_patch封装给读本副本额外加了一个LF，独立字节检查已识别；原副本保存在extraction_preimages，并仅按原完整字符串/Git blob SHA恢复精确副本。原作者源未变，未运行任何候选。初次检查与纠正回执一并保留。

最终peer保存完整70c41源树/原ZIP/必要delivery、最初818f恢复包、全部已读原文、元数据脚本与原工具封套。源码结论只绑定本页唯一身份，未来owner或源差分需另审。
