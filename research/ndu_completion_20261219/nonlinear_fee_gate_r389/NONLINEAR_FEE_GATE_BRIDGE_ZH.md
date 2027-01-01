# 已声明 nonlinear-history 根增益到精确 u64 费用门

状态：SOURCE_ONLY。本后继不执行 nonlinear fixed16、旧 adapter fixed37、HIA、模型或 provider；不改这些已冻结源。已有 adapter 的数值门未发现需要修复的数学错误。本次增加报告消费、付款单位接合和更紧的两项取整界。

## 1. 来源与适用范围

原 adapter `exact_fee_gate_adapter.py` 为 6424 B，SHA256 `e033241923c6765871e2de0559d03ff26c7a7e121061e713114d91016eb53c15`，来源提交 `29d7dde52f5abbcdc1a051c337c7ff33106b2fca`。原证明为 2862 B / `886d01fcdc2552ae4270d6a9a801147f84270261b56aaad5cc98eac52637b141`。原固定37结果为 20529 B / `1cdda33ecfad030a460edd21051c485814db037386540828b9a2cd39caa4e8ed`。本审全文读取源、证明、资格入口及保存结果，没有再次运行。

nonlinear 来源为32件包 `47df6155d4a7ae73daa78f8ca168c0e1eca19cc8`，456288 B / `e644ba7089e1f190a572fbc7ce62045a91b83c80d6b55770f254ff03bc9d5724`。其 kernel、types、admission、H 接口和固定资格入口的原字节纳入本包。原目标保持

\[
F_\delta(Y)=\mu-\beta\delta\bigl(\sqrt{1+\operatorname{Var}(Y)/\delta}-1\bigr),
\qquad H(u)=au+b\log\cosh u,\quad a>|b|.
\]

全 payoff 盒共同跨度 D 满足 β≥0、δ>0、βD≤1。候选与基准使用同一已声明完整可观测历史、冻结模型、状态/预算/时钟、费用与效用。原保序/斜率归纳给出每个真实模型内的根差下界

\[
V^+_M(h_0)-V^F_M(h_0)\ge G_{h_0}\ge0. \tag{1}
\]

M 遍历同一不确定集。本后继不重证原 F/H 传播，也不把概率区间独立选择解释为真实矩形不确定性。G 是价值差的下界，不是候选绝对值。零相对基准不是“真实基准价值为零”。G=0 也不说明真实差为零。

旧 R381 的80步浮点逆、真实 encoder/联合 law、实测物理费用、共享神经网络同时实现全部动作、机器 FP 桥均不由该声明模型证明。信息/epoch/clock/unit 字符串和哈希只绑定声明。新映射保持实际生成及部署标志为 false。

## 2. 两种阶段必须分开

### 2.1 不加 setup 的根输出单位

`problem.setup is None` 时，已证根差下界为 G。本映射只允许 E=0，阶段为 `OUTPUT_UTILITY_SURPLUS`。额外 selector、观察、计划、验证、fallback 费用若未进入原模型，不能假定免费；须先在同一声明模型建立相应 operator/费用账本和已接受报告。

### 2.2 共同非线性 setup 前的 RHS 单位

`NonlinearSetup` 的语义是每个同一 M 有同一个实际标量 C_M、同一个 r_M、同一个 H：

\[
U^F_M=H^{-1}(V^F_M-C_M+\delta r_M),\quad
U^+_M=H^{-1}(V^+_M-C_M-E_M+\delta r_M),\quad0\le E_M\le E_{hi}. \tag{2}
\]

两 RHS 的真实差为 `V+−VF−E`。共同 C 与 δr 逐模型相消；仅落在相同区间、均值或分布相同都不够。这里的不确定标量费用不能替代另一个未进入 F 的随机费用 law。

令 d=G−Ehi。两逆值及整个连接根区间在同一已认证域 I，且 `0<m≤H'≤M_H`，则

\[
U^+_M-U^F_M\ge\begin{cases}d/M_H,&d\ge0,\\d/m,&d<0.\end{cases} \tag{3}
\]

证明：对逆函数的差用中值定理；正差的下界除以上斜率，负差的下界除以下斜率。该分段函数递增，所以真实 RHS 差可由其下界 d 替代。不能对负 d 也除 M_H，更不能用 `H^{-1}(d)` 代替两个逆值之差。

严格改善充分条件为 d>0，量化下界为 d/M_H。新门接收同一 RHS 单位的 G、Ehi，阶段固定 `BEFORE_COMMON_LOGCOSH_SETUP_H`；不接收已过 H 的 `net_gain_lower` 再扣 pre-H 费用。

代码重接输入快照、setup_evaluation 和 setup_admission 的原/压缩粗 RHS、内像包含、共同域及斜率、两个实际 RHS 区间与有符号差。H 端点包围的真实性和上游数值验收仍为外部已接受前件；本接口不重算 H。

## 3. 两项取整界

不修改原 adapter，专门调用 `(L,U,C,S,Mshift)=(G,0,Ehi,S,0)`，S>0。量均为严格 `Fraction`；精确缩放值及整数都必须在 `[0,2^64−1]`。G/E/S 超过512位时拒绝，不饱和、模转换、浮点化或偷偷压缩。

令 l=floor(SG)、u=0、c=ceil(SEhi)，则

\[
e_L=SG-l\in[0,1),\quad e_C=c-SEhi\in[0,1),\quad
l-c=S(G-Ehi)-(e_L+e_C). \tag{4}
\]

所以整数门为真蕴含 d>0；`S d≥2` 是统一充分条件。门为假可能只是取整假阴性，不能证明 d≤0，更不能证明真实策略没有改善。

常数2为统一充分阈值的下确界：S=1，G=2−ε，Ehi=ε，0<ε<1，得到 `(l,u,c)=(1,0,1)`、门假，净缩放下界 `2−2ε` 任意逼近2下侧。原通用 adapter 有第三项 baseline 舍入损失；原“3单位充分”证明、37菜单和源码完全不变。这里更紧的2来自零相对基准的舍入误差精确为零。

HIA 逻辑数学形式为 `(l>u) and ((l−u mod 2^64)>c)`。l≤u 时两侧判假；l>u 时减法不绕回，等价于无界整数 l>u+c，即使 u+c 超过 u64 也无需实际加法。新接口只构造精确字。ELF、参数顺序、执行身份和 trusted Core/x86/ELF 范围的 lowering/refinement 另行接合；本包无新 native 调用。

## 4. 不能省略的前件：反例

**共同账单仅同名。** H=2u、旧根值0、新根值1，G=1；若旧 C=0、新 C=2，实际净差−1/2，虽然错误使用 E=0 会得到正门。

**共同 rate 仅同区间。** 同样的值和 H，δ=1，旧 r=0、新 r=−2，实际净差仍为−1/2。rate 须是同一实际项，或将差额完整进入 operator。

**post-H 与 pre-H 混用。** H=u/2，根差1对应不收费 post-H 差2。若额外 pre-H 费3/2，误以2对3/2比较会判正，但真实净差为 `(1−3/2)/(1/2)=−1`。

**漏 selector 费用。** 收益11/32、额外费用13/32未记入，真实净差−1/16。精确整数门不发现缺失的经济项。fallback 到原动作也不能自动免掉实际新增的选择/验证费用。

**均值费用冒充上界。** 基准0，候选毛收益33/64，费用0或1各半，β=1/4、δ=1。净 payoff 跨度1满足 βD≤1。若错把 Ehi 写为均值1/2，则毛差减该数为1/64>0；实际原 F 为 `17/64−sqrt(5)/8<0`，因为 `5>(17/8)^2`。随机费用必须进入同事件 law 或使用合法逐情景上界；期望不能冒充上界。这是纸面反例，不新增 sqrt 运行。

**模型、信息、偏好改变。** 参数名相同不保证同一冻结参数；各历史独立最优动作不保证共享 actor 可同时实现；单位标签相同不保证标量化偏好相同。完整输入 hash 绑定全模型、历史、预算、F/H、费用和策略，但不建立真实性、部署可实现性或真实信息滤过。

## 5. 可执行消费路径

`map_kernel_witness` 重接根 G、完整历史集合、selected policy、F/H 系数、付款阶段和共同 setup。Context 额外绑定完整 problem/policy 的语义 JSON SHA、objective/epoch/clock/tariff/root、固定单位和偏好 ID。原报告没有独立物理单位证明；新增 ID 是调用者的明确条件声明。

`consume_saved_result` 先核调用者给的原始 RESULT 全字 pin，再用拒绝浮点和重复键的 JSON 解码，接合完整冻结 source/interpreter before/after、原 operation key、PASS/CERTIFIED/entered/returned 及选定输入。expected pins 必须来自独立验收；自己制造一份报告再提供其 SHA 不能成为科学证据。本函数不复演数值验收、进程退出核验或上游算法。

语义 JSON pin 与原始文件 SHA 分开，不能相互冒充。G 只取 `initial_gain_lower`/`gain_lower[root]`；Ehi 只取同一 `NonlinearSetup.incremental_candidate_cost.hi`。不得从 after-H 值或其他费用报告拼接。

门为真表示**该声明模型及全部既定前件下**有严格正增益。返回的 `physical_generator_admitted`、`physical_cost_model_admitted`、`native_execution_performed`、`native_identity_admitted`、`deployment_authorized`、`global_optimum_claimed` 全为 false。

## 6. 新固定资格的范围

新16只调用映射：8个手推的一节点完整历史模型、8个精确拒绝，另保4个精确标量反例。正常例覆盖正负净差、βD=1、负 b、δ=2、共同费用/rate 区间、舍入假阴性、逼近2和等于2的阈值。它们不冒充上游 nonlinear fixed16 的实际报告；没有上游 F/H 调用。

每例保存完整输入、独立手算期待、当前阶段、进入/返回、第一异常和已返回整数包。16映射进入、8返回、8拒绝；显式 pack 11进入/8返回，8次 `packet.record()` 各自再调用原 validate/pack，故原源内总 pack 19次。无 workload/native-return 函数、H/risk/isqrt/model/provider/旧资格调用。

该固定菜单不运行 saved RESULT reader。其另列真实报告消费规格，只有原执行独立验收并取得精确 pins 后才可使用。源码和菜单均未 import/AST/运行。数学推导、历史实际证据和后继资格状态分别记账。任何失败、位宽拒绝、输入缺失或 pin 不符都应保留前缀并停止，不删例或修改费用争取通过。

## 7. 原 actual 已到后的优先接合

后续收到 Root 唯一 nonlinear actual：原 key `ndu-nonlinear-history-fixed16-282018-r388-v2`，RESULT 1621089 B / `b50aa6efc1f0414f56e39394ee74c761aa1b10d1c0f1337d96fb2dc7a3cbdbd2`；Root 保存态验收 12967 B / `17e0b9308fa6df3b4d51e2db758592001793f6e42c246a108cffc1cb81921ec3`。本作者只全字 hash/JSON 提取其字段，没有调用求解器或新映射。

按 Root 最新优先级，下一资格应为 `qualify_saved_fee_gate8`，只消费这8个已接受正常记录，统一 S=2^61。所有 G/E 缩放恰为整数，原舍入损失为0；N01/N03/N04/N05 的预声明门真，N02/N06/N07/N08 为假。N06 原报告另外给出严格负净上界；其余假门不能一般化为负增益结论。

该 saved8 入口还输出原 adapter 的精确 UTF-8 workload 字符串及其 pin，但不执行 native。8次显式 pack、8次 record 内校验、8次 workload 内校验共24次 pack；0 H/F/模型/旧资格调用。8个大原 RESULT 的解析按顺序释放，不保留8份巨大树。原字 RESULT、Root 验收及合同为独立输入；不能只靠结果里的 PASS 字段自动取得信任。此前手推16只保留为未运行规格，不排入本次下一执行计划。
