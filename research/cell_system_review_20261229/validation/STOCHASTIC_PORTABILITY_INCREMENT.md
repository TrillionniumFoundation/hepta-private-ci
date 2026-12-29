# 随机 lift 与解析输入 portability：固定增量交叉审阅

日期：2026-12-29。截止提交固定为 359ec021398d9a3ed51a0a3189682d4694173b02，比较基线为 cd2470e2dd81a8bdbd3ebbc26a2d49e86093b3c7。本报告只审阅用户指定的三项增量：

- 707912548aa705b49e1f7451bd194346991e4b6e：analytic input-identity portable R2。
- 978dcd4d9845cd7a5b1ef6e2e0f4e3b11c5687c1：首轮 cloud_three_qualification 的混合结果。
- 359ec021398d9a3ed51a0a3189682d4694173b02：stochastic renewal lift、stochastic memory bound 和保存的 1195 项比较。

基线至截止提交之间还有另外四个提交，本报告不把它们计作已完成审查；没有追踪之后的 main。读取方式为固定 Git 对象、JSON 字段与压缩源码的静态解包/哈希/AST 比较，没有执行压缩 job、replay、资格脚本或模型。唯一写入为本文件；所有下述执行数均属于上游已有记录，不是本 root 新运行。

## 1. 结论与发现

**确定性外生输入下的 Poisson thinning、reset、线性均值闭合、PGF/阶乘矩及 Itô 误差公式未见实质错误。R2 输入身份修复和云端失败保留方式合理。** 有一项随机输入扩展的数学前提需要明确，以及两项记录口径应避免混用：

| 严重性 | 固定位置 | 结论 |
|---|---|---|
| **P2：随机输入扩展的前提需明确** | [RD] L9、L190–202 | 给定整条输入路径并纳入初态之后，发放 Π 与恢复 Q 必须仍保持原补偿强度。仅分别声称输入、初态与噪声边际独立，并不足够。第 5 节扩展应按本报告第 5 节的联合外生条件引用；不影响确定性输入主结论及 1195 项比较。 |
| P3：来源字段不能当成真实 Git 父关系 | [R2M] L4 | parent_commit 记为 32528c…，但 7079125 的真实 Git 父为 26686f182825bc04f05d9030b76ac55ed90c1e3a。该字段至多表达记录的开发/来源基线，不能据其还原提交图；源与产物 SHA 本轮均匹配。 |
| P3：计时版本需标清 | [AR] L110；[R2] elapsed_seconds | README 保留的约 0.066337 秒是 R1；R2 保存值为 0.0462751160011976 秒。两者都不是 Colab 三入口的 2.234679404 秒或控制路径墙钟，不能称作同一次最终执行时间。 |
| 无新增 P0/P1 实现阻塞 | [C]、[Q]、[CD]、[RQ] | 严格输入身份、候选实际门、负例保留和记录的失败状态没有被改成通过；本报告未发现需要阻塞这些限定研究结果的源码问题。 |

P2 是对随机外生路径扩展的条件限定，不是声称固定输入的主证明或已有数值比较失败。没有要求以新增可选实验关闭该项；本轮也没有修改被审源文稿。

## 2. 固定字节身份

以下 SHA-256 来自本轮实际读取的截止提交 Git blob。链接全部固定到 359ec，不依赖移动 main。

| 路径 | 字节 | SHA-256 |
|---|---:|---|
| [research/hcsn_rollover_theta_20261229/STOCHASTIC_MEMORY_BOUND_ZH.md][MD] | 4149 | 7bd83e4aaa5eb7c9cc405c3c99e0491473caa3d42a1597023290ac1b81695558 |
| [research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_LIFT_ZH.md][RD] | 12106 | 90aa4958b648291e785e342ff3f12a75b446763f74719adea17364ea03741a9f |
| [research/hcsn_rollover_theta_20261229/cloud_three_qualification/EVALUATION.json][CEval] | 3834 | 682f1d84fe73c4a47e4cb0e15dbda8acc78b8e73777650e63738a338f8746e26 |
| [research/hcsn_rollover_theta_20261229/cloud_three_qualification/EXECUTION.json][CE] | 7043 | 9030854b9dadcbb4f273ffa875939b7248c5f1701f6dad521454ec14f5dee40c |
| [research/hcsn_rollover_theta_20261229/cloud_three_qualification/README.md][CL] | 5083 | adba286a433cfe67654afa45472f0b2999db42932e869c2035c85798f559b67e |
| [research/hcsn_rollover_theta_20261229/cloud_three_qualification/RESULTS.json][CR] | 245083 | a7027f1249650c1cce756e15c49628d3105c5ea3f759df05ca6f7aa3cf16a3c2 |
| [research/hcsn_rollover_theta_20261229/cloud_three_qualification/SHA256SUMS][CS] | 787 | 95ae89142b8de3c1390749043489c4c02b2947104f28634931685643d873f455 |
| [research/hcsn_rollover_theta_20261229/cloud_three_qualification/SOURCE_MANIFEST.json][CM] | 4125 | 32b48c1d30ddc1a4dee49b81752ee434d5a2f55c4e32223c5ae6b0b75cba733d |
| [research/hcsn_rollover_theta_20261229/cloud_three_qualification/driver.py][CD] | 5341 | 519617f3228be49f6f5beca33261fb0710842956761be242332e628cdad2cd93 |
| [research/hcsn_rollover_theta_20261229/cloud_three_qualification/job.py.gz][CJ] | 156167 | 4977ace94016cfef758f019e0ac6d600652871789faa7ce6098e17d1c1f15366 |
| [research/hcsn_rollover_theta_20261229/cloud_three_qualification/replay.py][Replay] | 858 | e105a0e5855ba84c988687ee53ac953e353f4c256b2cec560eb59715f1e5fee8 |
| [research/hcsn_rollover_theta_20261229/cloud_three_qualification/stderr.log][CErr] | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| [research/hcsn_rollover_theta_20261229/cloud_three_qualification/stdout.log][COut] | 636 | a677750df4883eeb60e5d5bfcd77e9a7afed2350f76b0651efb4328ba4140848 |
| [tools/hcsn/analytic_target_20261229/README.md][AR] | 11426 | 46bd05fdbdc8910c397ed0c260a222edf02637eb91c4d07115898a3cee45db05 |
| [tools/hcsn/analytic_target_20261229/RESULTS.portable_v2.json][R2] | 210373 | 51dbefeffef009b093179292f4b20966025ca8ff23e9ccc821912552d5514e1b |
| [tools/hcsn/analytic_target_20261229/SHA256SUMS.portable_v2][R2S] | 1011 | 177e0fd9cffdcb2ae351e2de59a3d9188dd50b861237a67ee630566431097c0c |
| [tools/hcsn/analytic_target_20261229/SOURCE_MANIFEST.portable_v2.json][R2M] | 1889 | c45c8125d5d2cf2a29d24f877151ba9d4a83e79fb224af325c21301cd9a6dc78 |
| [tools/hcsn/analytic_target_20261229/archive_r1/README.md][Archive] | 845 | 2048c688e9f687d45a3de32fcee5958ced9b726c8644c4a1bb4c983a01f8a94d |
| [tools/hcsn/analytic_target_20261229/archive_r1/compiler.py][R1C] | 6510 | bae4d9c77ac05e39944a0fb90a0506ee2585014397065c98bc61f01ed6fff545 |
| [tools/hcsn/analytic_target_20261229/archive_r1/qualify.py][R1Q] | 11906 | 41260be11e2f0e57d6d16872878ed28d4ffc9bf642fec733aa8f3053010d89f7 |
| [tools/hcsn/analytic_target_20261229/compiler.py][C] | 7407 | ba09dd085a3da3c56c46f263f457e4c8f1d604e96618ce1f39ca1f213ea5d1b9 |
| [tools/hcsn/analytic_target_20261229/qualify.py][Q] | 14239 | 24ce679bfa42c31b130aa2be2280e158835e7942edc8763a964f4f8db07cda7d |
| [tools/hcsn/qualification_20261229/run_cpu.py][Run] | 5154 | 951d74eb8baea67738b7e9daea087093c38d5bf8bb8a4e8adef17c9c5b05110c |
| [tools/hcsn/stochastic_renewal_20261229/RESULTS.local.v1.json][RR] | 2650 | f9556131191b8ac0fda2595bd4113107ff98935c18ee5e926669bc2a85304845 |
| [tools/hcsn/stochastic_renewal_20261229/qualify.py][RQ] | 6928 | 2040854e9cd75e3c93810a7403f99c580abf446cc80d8919e5acade6981b6beb |

R2 的 12 条新 checksum、cloud 目录的 10 条 checksum 均逐项匹配真实固定文件。R1 旧 RESULTS.json、SOURCE_MANIFEST.json、SHA256SUMS、FROZEN_BANK.json 与 cd247 基线字节相同；两个 archive_r1 源文件也分别等于基线中的原 compiler.py、qualify.py。[R2S]；[CS]；[Archive]

旧身份仍为：

| 历史/共同工件 | SHA-256 |
|---|---|
| R1 RESULTS.json | 91013c6d1c49a4d47481067af4590646fc2cb9504d319c6516209ba1ead21822 |
| R1 SOURCE_MANIFEST.json | 883cc2492bcf41486b7ccb57c0be2cf681047cf8c68f575ef6b59ef691c3b70b |
| R1 SHA256SUMS | ad348f093396d485a30d3a1e5754e1a51cdc6a3dd6a1d68064d8d4f56e83afe9 |
| 共同 FROZEN_BANK.json | f8e90262a2460675dff4d9310c072baa9af0772aa1abfcd855082ca7ecc20d10 |
| 原极性 model.py | 8401fcc3379d07ad098cc1c9d8ee3964285e0df01e9546024c9b262287c7ce49 |
| 相反极性 model.py | 85124fc421ab388e5e14336a5a4be2d81eeb9759904915334debd692b40c8a99 |

[R1Result]；[R1Manifest]；[R1Sums]；[Bank]；[Original]；[Opposed]。本轮还直接核对 stochastic 结果中的两个 model SHA 及 qualifier_sha256 与截止提交实际字节一致。

## 3. R1 → R2：修复了身份口径，没有放宽最终候选门

### 3.1 三类检查确实分离

| 检查对象 | R2 规则 | 作用 |
|---|---|---|
| 冻结文件 | 解析 JSON 之前先检查完整内容 SHA | 连空白字节变化也拒绝，不以近似数值替代文件身份 |
| 传入 rates、baseline weights | 转为 F64 后与 SHA 绑定 JSON 值作精确 array_equal | 当前固定数组全部有限且严格正，排除了 NaN/正负零等会使“数值相等”和“同位型”不同的特殊值 |
| 本机公式重建 | 分别记录 rates、weights 的绝对/相对差；最大相对差≤64 eps | 跨环境公式一致性，不是新输入身份 |
| 历史计算出的旧锚点 | 本机重算与历史值绝对差≤8 eps | 派生输出的数值一致性，不要求不同后端逐位同输出 |
| 最终物化候选 | 全部权重>0；与本机旧 baseline 的两行实际锚点漂移≤原 1e−12 | 仍是原有候选保持门 |

[C] L25–31、L108–138；[Q] L75–111。64 eps=1.4210854715202004e−14，8 eps=1.7763568394002505e−15，两者都没有替代最终 1e−12 保持门。

compile_target 仍只接受冻结的 151 项输入；权重计算和转移仍使用这些输入，而不是本机重建数组。本轮对 R1/R2 的 AST 静态比较确认 density_ratio、anchor_outputs、admit_candidate 和 CompiledTarget 未改变；转移节点、分母检查、归一化、物化及最终 admission 路径没有改成更宽容的替代算法。[C]；[R1C]

### 3.2 37 → 41 的计数和历史结果

原两个检查改名并改为职责正确的数值比较：geometric_log_grid_and_baseline_identity → regenerated_grid_geometry_consistency；old_recorded_two_anchor_identity → old_recorded_two_anchor_numerical_agreement。另增加一个冻结内容 SHA 检查和三个拒绝检查：rate 单 ULP 改动、baseline 单 ULP 改动、冻结文件增加空白。于是净增加 4 项，为 41；并非删除失败项后维持一个虚假的通过数。[Q] L80–111、L165–183。

保存的 R2 本地环境为 Python 3.12.16 / NumPy 2.3.5 / SciPy 1.17.0，41 个不同名称的 checks 全部 true，source_sha256 和 manifest 均与截止提交相符。本轮逐字段比较 R1/R2 的 weights、fixed_grid、independent_density_integrals、long_tail、all_time_error_bound，五段完全相同；R2 本地公式差和历史锚点差都记录为 0，不能据此推测其他环境也为 0。[R2]；[R2M]

旧 R1 的本地 37/37 与云端输入身份失败均被保留。旧 SHA256SUMS 仍描述 R1 身份，不能拿它验证当前 R2 源；新清单分别绑定新源和旧归档。archive_r1/README 也指出原 qualifier 的相对路径布局不可在归档目录中直接照跑，必须按原提交或精确 job 布局复现。[Archive]；[AR] L3–17。

CPU runner 对当前 analytic 入口的预期计数已从 37 更新到 41，仍同时要求 all_checks_passed=true。该代码变化只改变未来对应执行的验收计数，不构成任何新 CI 成功回执。[Run] L81–87。

## 4. 首轮 Colab：mixed outcome 的身份与终态一致

### 4.1 源包和科学结果没有错配为 R2

保存的 Colab 运行源提交为 32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5，其中 analytic 使用 R1，不是 7079125 的 R2。[CM]；[CR] source_commit。

本轮只在内存解压 job.py.gz，未运行其中代码。实际解压源码为 209708 bytes、SHA ffa941965d091ee29b88f008293bff7e10c5d3a5cd1666366e064c6688e61cfa；其结尾与 driver.py 字节相同。再从 AST 读取常量并解码冻结 snapshot，得到 20 文件、snapshot SHA df738bace92d99f3074dff743157c4e890f9e3d2a0b049a8dd6a38e1f6b59843。20 文件分别与常量清单、SOURCE_MANIFEST 及原 32528c Git 对象逐字相符。公开 RESULTS 的 source_sha256 也相符。[CJ]；[CM]；[CD]

公开 RESULTS.json 为 245083 bytes，SHA a7027f1249650c1cce756e15c49628d3105c5ea3f759df05ca6f7aa3cf16a3c2，本轮直接验证与 EXECUTION 一致。原始云端结果的 245247 bytes、SHA fecc2a29db00f8b3fd547051426fe96243b03788f6076d00f71ab118735c6468 是回执中的历史记录；原始未脱敏文件不在此次固定公开包内，本轮没有重新计算该原始 SHA。两者不能互换为同一工件。公开转换声明只替换瞬时作业目录前缀，失败堆栈仍存在。[CE] artifact_integrity；[CL] L31–41。

### 4.2 三个入口与整体失败

| 入口 | 保存状态 | 本轮静态核对 |
|---|---|---|
| analytic R1 | exit 1；passed=false；没有 result 字段 | 堆栈止于 R1 compiler.py L100 的冻结 151-rate baseline 身份拒绝；没有云端 37 项结果 |
| opposed | exit 0；360 组通过 | 保存 cases 数确为 360；all_checks_passed=true |
| theta R5 | exit 0；revision 5；42/42 | 源 SHA 与相应 R5 文件绑定；原 heldout_quality_gate_passed=false、candidate_admitted=false 仍保留 |
| 整体 | all_sections_passed=false | driver 在写出完整结果后以 SystemExit(1) 结束；EXECUTION 的 compute_succeeded=false、provider_terminal_state=failed 一致 |

[CR] sections；[CD] L56–116；[CE] outcome/sections。

R1 源确实先读取冻结 JSON，再在 compile_target 内重算 baseline_grid 并作精确 array_equal。输入源字节未变及拒绝位置足以支持“至少 rates 或 weights 的本机重建不满足逐位身份门”；由于没有保存当时的重建数组，不能补写差了几 ULP，也不能确定某个 SIMD/BLAS 指令是原因。R2 分离输入身份与公式比较是合理修复，但此 Colab 记录没有运行 R2。[R1C] L94–100；[CL] L13–17；[CR] sections/analytic/error。

环境为 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、Linux x86-64，asserts_active=true；保存 CPU 规格的 accelerator=NONE。Theta 子结果内的旧字符串 execution="local CPU F64" 是原入口字段，执行地点应由外层 Colab 回执解释，不能误作另一条本地执行。[CE]；[CR] environment、sections/theta_r5/result。

### 4.3 收集成功不是科学任务通过

路由 plan/execute/collect 的退出码均为 0，状态为 COLLECTED，release confirmed；它们表示终态观察、结果收集及本次资源释放完成。provider failed 和科学整体失败没有被这些控制路径成功覆盖。空外层 stderr 也不表示没有失败：analytic 堆栈保存在 RESULTS 的 section/error 中。[CE]；[COut]；[CErr]。

科学入口与导入共约 2.234679404 秒；plan/execute/collect 墙钟分别约 16.073、180.004、14.117 秒。它们不能混成模型速度、R1/R2 编译主体时间或训练速度。EVALUATION 中 ready 的资源可用性也只描述当时观察，不保证分配或执行成功。[CE]；[CEval]。

截至本次固定证据范围，正确状态是：R1 本地 37/37；R1 Colab 输入身份失败；R2 本地 41/41；该次 Colab opposed 360 与 theta R5 42/42 通过、整体失败。没有可用这些记录推出的 R2 云端成功或完整 GitHub CI 成功。

## 5. Poisson lift 的均值闭合及随机外生条件

### 5.1 确定性外生输入主结论成立

对确定可测 c,p,h∈[0,1]、独立发放提案 Π(dt,du) 和恢复 Poisson Q（率 ρ=1/2），接受规则

\[
dN_t=\int_{(0,1]}R_{t-}\mathbf1_{\{u\le h(t)\}}\Pi(dt,du),
\qquad
dR_t=(1-R_{t-})dQ_t-dN_t
\]

保留 R∈{0,1}。发放只在 ready 状态接受，接受后 R=0；恢复只在 inactive 时生效。Π、Q 不同时跳的几乎必然性质及有界提案数保证有限时不爆炸。[RD] L7–33。

路径界是 N_t≤P_t、状态跳数≤P_t+Q_t，不是 N_t≤t。文稿给出的 h=1、a0=1、t=0.2 时 Pr(N_t≥1)=1−e^−0.2 为正确反例；E[N_t]≤t 仍成立。N 是被状态门控的重复发放过程，不是具有独立增量的原始 Poisson 提案过程。[RD] L20–33；[RR] L71–75。

B 的驱动为 d+βhR，原极性与相反极性的 d 均在 [0,3/4]，β=1/4；所以逐路径驱动属于 [0,1]，初始 B∈[0,1] 时 B 始终有界且绝对连续。R 的 reset 不使 B 跳跃。对补偿积分取期望后，

\[
a'=\rho(1-a)-ha,\quad
b'=\kappa[d+\beta ha-b],\quad n'=ha
\]

精确闭合。B0 与 R0 可以相关；这里不需要假设 B、R 独立，关键是仿射漂移和确定外生 h。[RD] L35–81。反馈网络一般应保留 E[hR]，文稿没有用 E[h]E[R] 替代它；非线性效用和 sampled-path gradient 也明确未闭合。[RD] L196–214。

### 5.2 P2：随机外生路径扩展的充分条件须说完整

[RD] L190 说“整条外生输入路径与驱动 Poisson 随机测度独立”即可条件闭合。应明确的是：**在条件于完整外生输入路径，并包含初态信息的滤过下，Π 与恢复 Q 仍具有原来的补偿强度，且输入/强度按该滤过适应、可预测。** 一个直接、足够的构造是

\[
(R_0,B_0,\text{完整外生输入路径})\ \perp\!\!\!\perp\ (\Pi,Q),
\]

同时 Π 与 Q 相互独立；初态与输入路径之间仍允许相关。也可用更一般的条件补偿/非预见性假设代替这个较强的联合独立条件。

仅分别要求初态与噪声独立、输入路径与噪声独立，并不能推出上述条件。静态反例说明如下：取单位 Poisson 提案数 P，T=log 2，Z=1[P_T=0]；另取独立公平 bit U，令 h(t)=U、R0=1[U≠Z]，Q 独立于这些变量。输入路径与噪声独立，R0 也在边际上与整条噪声独立且为 Bernoulli(1/2)，但联合的 (U,R0) 揭示未来事件 Z。给定 U=1，0<t≤T 时 Pr(N_t≥1)=1−e^−t；若误把初始条件均值 1/2 代入独立噪声模型，其短时斜率应为 1/2，而这里为 1。

这不是合格的非预见外生系统，恰说明必须在包含初态及输入信息的正确滤过下规定 Poisson 噪声/补偿强度，不能只列两条边际独立性。若作者的“外生”本意已经包含该联合条件，随机输入扩展成立；目前引用它时应将该定义写明，并包括恢复 Q，而不只提发放 Π。确定性输入主结论和本次所有 1195 比较均不受此限定影响。

## 6. PGF、阶乘矩及长期统计

列向量 g=(ready 部分 PGF, inactive 部分 PGF) 的 tilted generator 为

\[
A(z)=\begin{bmatrix}-h&\rho\\zh&-\rho\end{bmatrix}.
\]

发放 1→0 才乘 z，恢复不乘，符号和行列约定正确；G(z,T)=1ᵀexp(TA(z))v0。由 A 的迹与特征根得到文稿的 cosh/sinh 公式；D=0 时 sinh(DT/2)/D→T/2。[RD] L83–126。

资格脚本只在 z∈[0,1] 数值比较，使用 exp((−s±D)T/2) 的缩放形式；D≤s，使两个指数非正。小 DT 分支用 −expm1(−DT)/(DT)，含 DT=0 的连续极限，避免直接 cosh 溢出和除零。未声称这个 F64 helper 已覆盖任意复数 z 的数值稳定性。[RQ] L53–61、L92–94。

零事件公式区分初始 ready 的单次等待与初始 inactive 的“先恢复后发放”；h=ρ 时的极限公式正确。分段常输入按时间顺序乘矩阵指数，未用平均 h 替换非交换的时变传播。[RD] L112–126；[RQ] L118–135。

6×6 阶乘矩系统的下次对角块依次为 J、2J；这是对 A(z)g(z) 求导产生的系数。二阶量为 E[N(N−1)]，方差必须再加 E[N] 并减 E[N]^2，源码执行了这一转换。[RD] L128–156；[RQ] L40–46、L105–116。

恒定 h>0、ρ>0 下，间隔为独立 Exp(ρ)+Exp(h) 之和。长期率 hρ/(h+ρ) 和 Fano=(h²+ρ²)/(h+ρ)² 与 PGF 主特征值推导一致。平稳初态的有限时间方差含额外的指数瞬态项；h=ρ=0.5、T=1000 的保存 Fano≈0.5005，不能写成已等于极限 0.5。h=0 时计数恒零，方差/均值比未定义，这个端点已正确单列。[RD] L142–186；[RR] stationary_moments。

## 7. 1195 项比较实际覆盖什么

资格器没有 Monte Carlo 或 Poisson 路径采样。它是确定性的 F64 矩阵指数、闭式、积分及两个旧 frozen_step 的比较；既有两份 model 在执行前后核对 SHA，保存结果中的 qualifier SHA 也与本次固定源相符。[RQ]；[RR]

计数可从源码静态还原：

\[
90(3+4+2\cdot3)+4\cdot2+4\cdot2\cdot2+1=1195.
\]

即 90 组常输入，每组 3 个基础比较、4 个 PGF 比较、两个极性各 3 个均值比较；4 组平稳矩各 2 项；4 段输入两个极性各 2 项；最后 1 个分段零事件比较。这是 1195 个比较，不是 1195 个独立随机场景。[RQ] L78–135。

| 保存类别 | 最大绝对差 |
|---|---:|
| 常输入 E[N]：6×6 vs 强度积分 | 3.410605131648481e−13 |
| 零事件概率：矩阵 vs 等待时间积分 | 2.220446049250313e−16 |
| PGF：缩放闭式 vs 2×2 矩阵 | 1.021405182655144e−14 |
| 原／相反极性 B 均值 | 8.881784197001252e−16 / 1.1657341758564144e−15 |
| 平稳方差 | 1.8100081433658488e−9 |
| 分段计数 | 1.734723475976807e−18 |

[RR] L3–26。一般比较门为 atol=4e−11、rtol=2e−10；平稳方差单列 atol=2e−8，记录的最大差并不代表失败。all_passed=true、failures=[]、source_unchanged=true 相互一致。[RQ] L70–76、L114；[RR]

保存主体时间为 0.34329996800079243 秒；它是上游记录，不是本轮计时。该结果未保存 Python/NumPy/SciPy 版本，不能用前述 Colab 或 R2 本地版本替它补环境身份。记录支持限定源的有限数值比较，不构成全域 interval proof、采样事件梯度验证、随机互联均值闭合或生产 owner 中的实际发放实现。它也不是下节随机 memory bound 的数值测试。

## 8. Itô memory bound：公式与适用条件正确

### 8.1 同一 Brownian 驱动下的固定时刻均方界

文稿明确 W 为给定滤过中的标准一维 Brownian 运动，σ 可预测且 E∫σ²<∞，r、rN 为确定核，两种随机卷积可积，且在相关 lag 区间 sup|r−rN|≤ε。零初态、同一 W 和同一 σ 下，线性与 Itô 等距给出

\[
E|Y(t)-Y_N(t)|^2
=E\int_0^t|r(t-s)-r_N(t-s)|^2\sigma_s^2\,ds
\le\epsilon^2 E\int_0^t\sigma_s^2\,ds.
\]

σ 可以与 W 适应相关，无需独立。取 t 的上确界得到 sup_t E|error(t)|² 的界，不得到 E sup_t|error(t)|²；随终点改变 lag kernel 的随机卷积一般不是可直接套 Doob 的那个 martingale。文稿已正确区分。[MD] L7–22。

该 ε 必须是所比较两核的真实确定性误差界，不能把有限 F64 网格最大残差自动代入充当全域 ε。若使用解析目标的新实数 C0 界，也仍继承其理想实数、输入及核身份条件，不会由 Itô 等距自动补齐 F64 实现误差。

### 8.2 模态噪声必须保留联合协方差

对 rN=Σwj exp(−λju)，同一 W 驱动各 dqj=−λjqjdt+σtdWt，其加权和与有限核随机卷积相同。若在预先给定的一步区间上 σ 冻结为左端 F_t 可测的 σt，则条件创新为 Gaussian，且

\[
C_{ij}=\sigma_t^2
\frac{1-e^{-(\lambda_i+\lambda_j)\Delta}}
{\lambda_i+\lambda_j}.
\]

Δ 应是该步开始时已知的长度，不能把这个条件 Gaussian 声明推广到由未来噪声决定的停止时长，或区间内继续适应变化的 σ。文稿已经把公式限定为冻结系数；exp−1 的稳定求值建议与公式一致。[MD] L24–51。

Δ>0、互异 λ、σt≠0 时，该 C 是指数函数 Gram 矩阵乘 σt²，严格正定；σ=0、Δ=0 或重复 rate 需分别处理退化。给各模态独立 normal 会丢掉交叉项；给所有模态同一个 normal 再缩放只有秩一，也不等于 K>1 互异率的完整 C。文稿的联合噪声说明和正定证明正确，并明确没有实现/计时新的随机一步采样器，不能把现有确定性 O(K) step 当成该实现。[MD] L53–63。

### 8.3 无限时与低通端口限制没有被掩盖

r1(t)~1/sqrt(πt)，所以常非零 σ 下原卷积方差按 (σ²/π)log T 增长；固定有限指数和的核平方积分为 Σij wi wj/(λi+λj)，有限。原核与有限核的交叉积分收敛，不能消掉误差方差的同一对数发散项。有限时间均方界和全时间 C0 绝对核界不保证无限时间方差或相对尾部保持。[MD] L65–80。

独立低通的理想脉冲核 −r1′(u)~1/sqrt(πu)，其平方在 u=0 附近不可积；常强度白噪声下不能直接套用前面的普通 L2 Itô 卷积。该限制与正指数有限逼近、确定性单位 DC 性质并不矛盾，文稿已正确分开。[MD] L82。

## 9. 截止 359ec 可引用的进度

| 项目 | 截止证据 | 不得替换的边界 |
|---|---|---|
| analytic R1 | 原本地 37/37 和原 Colab 身份拒绝都保留 | Colab 没有产生 37 项结果，不能写成“旧云端已通过” |
| analytic R2 | 源绑定本地 41/41，五段保存数值与 R1 完全相同 | 不推出 R2 云端成功或旧失败被覆盖 |
| cloud three | opposed 360 与 theta R5 42/42；整体 failed，后来 COLLECTED | 收集/退出码 0 不等于三个科学入口均通过 |
| stochastic renewal | 固定外生均值解释、PGF/矩公式和上游 1195 项有限比较 | 非随机路径模拟、非一般随机反馈闭合、非 sampled-path gradient |
| stochastic memory | 条件性 Itô 均方界及相关模态创新公式 | 尚非生产随机 sampler、非全时间方差保持、非任意低通白噪声接口 |
| 本 root 审阅 | 固定对象静态交叉核对 | 新模型/资格执行数为 0 |

这支持给现有确定性流增加一个明确、可审阅的重复发放概率解释，并进一步界定随机记忆端口的数值合同；不能合并成一般随机神经网络、非线性决策目标或七类 Cell/RSI 的整体闭合。随机输入扩展应携带第 5.2 节的完整外生/滤过条件。

[MD]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/STOCHASTIC_MEMORY_BOUND_ZH.md
[RD]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_LIFT_ZH.md
[CEval]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/cloud_three_qualification/EVALUATION.json
[CE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/cloud_three_qualification/EXECUTION.json
[CL]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/cloud_three_qualification/README.md
[CR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/cloud_three_qualification/RESULTS.json
[CS]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/cloud_three_qualification/SHA256SUMS
[CM]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/cloud_three_qualification/SOURCE_MANIFEST.json
[CD]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/cloud_three_qualification/driver.py
[CJ]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/cloud_three_qualification/job.py.gz
[Replay]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/cloud_three_qualification/replay.py
[CErr]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/cloud_three_qualification/stderr.log
[COut]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/research/hcsn_rollover_theta_20261229/cloud_three_qualification/stdout.log
[AR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/README.md
[R2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/RESULTS.portable_v2.json
[R2S]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/SHA256SUMS.portable_v2
[R2M]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/SOURCE_MANIFEST.portable_v2.json
[Archive]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/archive_r1/README.md
[R1C]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/archive_r1/compiler.py
[R1Q]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/archive_r1/qualify.py
[C]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/compiler.py
[Q]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/qualify.py
[Run]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/qualification_20261229/run_cpu.py
[RR]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/stochastic_renewal_20261229/RESULTS.local.v1.json
[RQ]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/stochastic_renewal_20261229/qualify.py
[R1Result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/RESULTS.json
[R1Manifest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/SOURCE_MANIFEST.json
[R1Sums]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/SHA256SUMS
[Bank]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/analytic_target_20261229/FROZEN_BANK.json
[Original]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/hx_renewal_20261229/model.py
[Opposed]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/tools/hcsn/hx_opposed_20261229/model.py

