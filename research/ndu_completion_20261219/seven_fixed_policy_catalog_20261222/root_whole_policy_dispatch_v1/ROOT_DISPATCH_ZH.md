# 完整策略 root ticket 与 dyadic 保存表验收

## 1. 固定对象和本包边界

本包只处理已固定的七列保存表中的 mean600 与 full_root600。输入是 commit d03309dfd067cd07c7ed76390900b947308f17aa 下 WORD_PACKET.json 和 EXPECTED_PLAN.json 原字节。Root 已报告原有限 LP 的解：
- mean600：235955053764687502109 / 272944197778741658197；
- full_root600：36989144014054156088 / 272944197778741658197；
- 其余五列为零。

本包不重求该 LP，不调用模型，不计算新的 exp/log，不更换 checkpoint。新源码尚未执行，所以不预填 mean 单列可行、dyadic 通过、实际 ticket 或模型成功。

冻结表仍为同一数值 epoch 的 continuous F64 soft-law 保存量。P1078 是主目标总体；C512 是原真实 ID 前缀约束集。四列依次为 M、−Q、pixel、保存的 normalized MAC。另有 raw MAC 单独检查。保存的 normalized MAC 不替换成 raw/18000，也不把二者的舍入差丢掉。

ROOT_POLICY_BUNDLES.json 从原 rescore 计划投影出两套完整 generator/actor 文件路径、完整原字节 pin、各自十八参数身份、三 buffer 身份、模型来源和数据来源。它不是本轮对宿主权重的重新读取。实际选择后的 loader 仍必须由已有 owner 完整核对选中的文件、参数、buffer、runtime 与成本。

## 2. 完整策略的线性对象

令 m 表示 mean600，f 表示 full_root600，t 表示选择 f 的概率。外部 root ticket 必须在运行任一候选 encoder 之前选择整套政策，而且相对于本请求的可见输入和未观察随机性满足均匀合同。这样，在固定输入 x 上完整路径 law 才是
\[
P_t(\tau\mid x)=(1-t)P_m(\tau\mid x)+tP_f(\tau\mid x).
\]
因此叶 reward 的 root moment 是
\[
M_t(x)=(1-t)M_m(x)+tM_f(x).
\]
这是 moment 的线性组合，不是两份 CE 的平均，不是参数插值，也不是先运行两个 encoder 再免费择优。Q、pixel 与路径成本的期望同样只在相同完整 law 下线性组合。

新 dispatcher 的抽签、装载与执行费用不在旧保存表中自动出现。若新流程额外产生非负费用 c，它一般改变 raw MAC、归一化约束以及 reward 的 moment。例如在同一个确定额外成本 c 且 reward 使用 fee 的特殊情形，M 会乘 exp(5·fee·c)。本包不把该因子设为 1；真实费用及其相对于 baseline 的差必须另行计入。也不把固定表中内部 soft routing 当成已量化的物理分支概率。

## 3. 全部同 μ 约束

令 N=512，Wε 的顶点为 μ_k=(511/512)u+(1/512)e_k。对任一保存指标 j 及非 baseline 列 a，原 exact catalog 构造
\[
A_{jk,a}=511\sum_x (y_{xja}-y_{xj0})+512(y_{kja}-y_{kj0}),
\]
再以 512² 与原 F64 公共整数单位恢复数值。所有 512×4 个 A 行分别验收，不以四个均值代替。

本包直接调用原 admitSevenCatalog、checkSevenProblem、verifySevenCertificate；三个父源字节不改。为只验已给权重，传入固定六个非负边界索引与零 dual 向量，不调用 basis proposal、Bareiss、pivot 或 solver。原函数可能正确返回 dual_verified=false/feasible_only；本包不把它解释成最优性证明。原 LP 最优性证据仍属于原实际结果。

完整 mean 单列、原有理权重、dyadic 候选各调用一次相同验收函数。每次检查 2048 hard 行、7 simplex/非负边界、512 raw MAC 行，并在 primal 成立时遍历全部 512 moment ratio。正常三遍 exact_rows 必须为 3×(2048+7+512)=7701。原 F64 word、P/C ID、字节前缀、十八参数和三 buffer 门照旧。

## 4. 向 mean 取整为何需要先验 mean 全列门

固定 D=2^32，原 full 比例记 t*=n/d。唯一候选为
\[
n_D=\lfloor Dn/d\rfloor,\qquad t_D=n_D/D,\qquad n_m=D-n_D.
\]
不搜索其它 D，不扫描邻近权重，不根据新结果更换两列。

对于任意 affine hard 行 g，有
\[
g(t_D)=\frac{t_D}{t^*}g(t^*)+
       \left(1-\frac{t_D}{t^*}\right)g(0).
\]
只有在原权重的该行以及 mean 单列的该行均非正时，该式才保证向 mean 的取整不破坏该行可行性。raw MAC 同理。原均值通过不能替代 g(0) 的全部 2048 行和 512 raw 行。

代码先验 mean 的全部保存指标与 raw MAC，再验原比例，然后计算并直接验 dyadic 候选。任一失败返回原错误与已发生工作；没有自动 fallback。特别地，C512 可行不能单独推出 P1078 主目标严格改进。本包对最终 dyadic 另要求 primary delta<0，并要求所有 C512 moment 顶点严格改进。两个政策的计数均必须正；零质量退化不得冒充新的两策略收益。

## 5. Ratio 与不调用 log 的 CE 界

对任一顶点，M0>0 且 Mnew>0。定义 r_k=Mnew(μ_k)/M0(μ_k)。任意 μ∈Wε 是这些顶点的凸组合，其 ratio 是以 α_k M0(μ_k) 为非负权重的 r_k 平均，故最大 ratio 在顶点取得。

旧 gate 精确比较全部 512 个分数，保存 r_max 与其 index。dyadic 通过要求 r_max<1。最坏同 μ 根 CE 增益为 −log(r_max)/5，且
\[
(1-r_{\max})/5\le -\log(r_{\max})/5
   \le (1-r_{\max})/(5r_{\max}).
\]
所有分数由 BigInt 完整交叉乘积和约分得出。这里认证的是保存的 F64 moment 所定义的有限表，不认证原 exp 的正确舍入误差、理想实数网络或物理 q+ law。

## 6. Ticket 接口与单次选择

RootWholePolicy.verify 接受三个原始文本：固定 WORD_PACKET、EXPECTED_PLAN、ROOT_POLICY_BUNDLES。长度、ASCII 原字节、SHA 和原 packet 准入都必须成立。只有全部 exact 门成功才生成当前 JS realm 内 WeakMap 登记的 capability。复制/序列化 JSON 不能产生同等 capability；失败时 certificate=null。

RootWholePolicy.createRequest(capability) 创建一次请求 selector。外部提供整数 ticket∈[0,D)。当 ticket<full_count 时选 full_root600，否则选 mean600。每个区间含精确整数个 ticket；在外部均匀前提下概率恰为 count/D。源码不采样、不用 modulo 压缩有偏源、不根据输入或模型输出改计数。

dispatch(ticket, continuation) 在调用前消耗该 selector，最多调用一次 continuation，参数是深度冻结的完整政策描述，包括所选 generator 和 actor。同步抛出的原错误对象继续抛出，第二次调用拒绝。返回状态 continuation_returned 只表示回调返回：若返回 Promise，不表示 Promise 已结算，更不表示 decoder 或原 owner 已完成。异步终态、请求 ID 的全局唯一性、取消/费用/输出验证仍由既有 worker owner 负责，不能由这个纯 selector 冒充。

makeRootTicketSelector 是供有限源码用例直接检验的纯计数构件；它本身不签发真实保存表准入。生产接线使用 RootWholePolicy.createRequest 得到的登记能力，不能绕过 verify 后直接以人工 spec 宣称保存表通过。

## 7. 固定十六例及纸面 oracle

本包只写入源码，十六例尚未运行。八返回、八指定拒绝；失败停止，余例 not_run，所有已创建 Work 实例保留。

Q01 的 baseline/mean/full moment 是 10/9/8，pixel 差为 −1/+2，原 full 比例 1/3。D=4 向 mean 取整给 full=1、mean=3，pixel=−1/4，M=35/4，ratio=7/8；CE 界是 [1/40,1/35]。Q02 反方向上取整为 full=2，pixel=+1/2，必须拒绝。Q03 改成 mean pixel +1/full −2，原 1/3 可行但 mean 不可行，必须在 mean 门阻断。

Q04 构造 512 行：一个 pixel 差为 1/4，其余为 −1/1024。均值为 −255/524288，但第零个同 μ 顶点为 +767/268435456，均值不能授权 root 取整。Q05 保存 normalized MAC 相同但 raw MAC 增，额外 raw 门必须拒绝。Q06 P moment 改进而 C moments 完全不变，严格同 μ ratio 门拒绝。

其余例固定 D=2^32 的四个边界 ticket；拒绝非 dyadic/超过 2^32 的 D；七种错误 ticket 在回调前拒绝；同步错误保留并消耗一次；完整文件对不可变；伪 capability 拒绝；整数预算失败留下 Work；输入长度失败在 word 解码之前；原分子与分母不一致拒绝。合成回调不是实际模型或 decoder。

## 8. 最小后继与尚缺证据

Root 可先在同一固定三父源与两新 JS 上运行十六合成例，再对固定三输入调用 verify 一次。保存两份完整 result/text 和源首末身份即可；不启动新模型，也不重跑 LP。该阶段应有零真实 dispatcher 调用。

真正物理执行前尚需：外部 ticket 的来源、均匀性和独立性；选定政策的完整装载和只执行该政策；调度及模型装载的成本；内部连续 soft law 的分支概率量化及误差验收；decoder/任务输出关联、原 owner 完成；原 forty-case worker 资格。任何一项未闭合，physical_mixture_verified 继续为 false。旧实际七列表、旧 LP 及旧失败结果均保留。
