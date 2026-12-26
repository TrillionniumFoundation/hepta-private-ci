# main 5bb826a 增量独立审计

## 结论与覆盖

本次建议按明确的源与历史条件合并该增量。未发现阻断所声明固定 secondary 容量结论的公式或实现问题。实际 compare 是 **56 个路径：54 新增、2 修改**，不是最初估计的 55 个；只有一个新 commit。两处修改均为在原文件末尾追加说明。审计基线为 e0631b0eb29d2a8204b97813246a7e563b748226，目标为 5bb826a44b29a15edfb3edafcae25be5f0c24461，目标树为 4c696ed78b521aad14691f7a21c6ce391191eb27。

全部 56 个 Git 文本、共 843,118 个 UTF-8 字节已经取得并核对 SHA256 与 Git blob SHA1。新增源码、证明、协议和结果完整读审；两篇旧总文档的增量完整读审，旧前缀沿用已审基线并逐字比较。相同函数按精确字节跳过重复推导；大型 JSON 完整解析并核对保存的有理数记录。完整路径、身份和覆盖方式在 FILE_INDEX.json。

**合并须保留两项边界。** 第一，零容量是固定 secondary 图、原三预算和完整历史条件核充分性合同下，相对该 law 自己根 SUBMIT_0 的结论；不是相对 E6、其他环境、总体或全模态模型的结论。第二，eta1 的源码仍有“返回 PMF 后、第一次保存前验证”的失败保全窗口。已有成功结果有效，但不能据此声称任意失败都会保存全部已返回原值。后续若修复应独立版本，不重写本次成功原件。[1][2][3]

本次审计没有运行仓库 Python，没有 LP/Bellman/PMF/model/native 调用，没有读取私有数组或重新生成原 world，没有训练、交易或 broker 动作。执行的核对仅为公开文本身份、既存 JSON 的 BigInt 有理数核验和源差异验证。未创建 Git tree、commit 或移动 ref。

## 一、单 η、全 η 与四对偶分别解决了什么

| 证据片 | 已保存结果 | 本次独立审查结论 |
|---|---|---|
| eta1 | 396 节点、1,453 非负动作流，1 次 LP、2 个候选实际 PMF，候选相对根收益均为 0；精确对偶上界约 1.4241e−15 | 固定 η=1 的有效微小上界，不能单独推出所有 η 零容量 |
| all_eta_q64 | 276 个完整损失支持点中 192 个合法阈值；187 负、1 零、4 正，上界为 240057320896417942 / 2^64 | 有效全阈值外界；旧正上界不等于找到正收益策略 |
| four_eta_duals | 仅对序号 188–191 做 4 次 LP，对偶修复后四个界都严格负 | 联同未改的旧 188 点和 η=1 精确零界，得到固定源容量 [0,0] |
| root_all_eta_audit | 独立读回 74 文件、2,838 有理记录、278,976 动作不等式 | 验证已有图与势函数证书，未重新生成原 world/E6 |
| root_four_eta_audit | 独立构造 5,812 列、1,584 流行、12 预算行，并检查修复前后 11,624 列 | 验证四个新证书及完整 192 点组合；未重新求 LP 或生成策略 |

计数与范围来自各原结果和实际检查器源码。本次没有重新执行这些检查器。上表前两片的旧“尚未闭合”保留为历史状态；后一片新增证据才完成该固定类的上界闭合。[1][2][3][4][5]

### 固定 η 线性化与修复方向

目标使用这里的有限决策指标
`J = E[R] − CVaR_0.95(−R)/4 − E[N]/100`。
固定阈值的 hinge 表达为 `Hη = η + 20 E[(−R−η)+]`，所以固定 η 的目标线性系数为 reward − 5 hinge − 0.01；全局常数 −η/4 与根比较常数只加一次。它不是本项目 full400 隐式 Neural Differential Utility 的同一函数，不能把此处的容量证明当成后者的训练收敛证明。[1][2]

LP 使用流等式、mean 下界、hinge 风险上界和 calls≤7。Scipy/HiGHS 仅提出 binary64 乘子。源码把乘子逐字转为有理数，先截去负的不等式乘子，再计算全部列余量。若最小余量为 −e，给 calls 乘子增加 e。每列 calls 系数确实是 1，因此所有列增加同一 e，右端完整增加 7e。不是把负余量容忍为零，也不是用 solver 的 success 标志充当证书。[1][3]

四 η 源正确取消了单 η=1 专用的“上界必须非负”断言，改核真实根动作在该固定 hinge 目标下的已知可行值 `(1−η)/4`。η>1 时这一值本来可以是负数；把它裁成 0 会丢失此处关键证据。公开 CORE_SOURCE_DIFF 的结果与两个 excerpt 精确对应，各 excerpt 的函数体也与完整源一致；旧 excerpt 省略了中间的 evaluate_vector 定义，不是整段连续摘录。[3]

### 全 η 覆盖与 Q64 外界

CVaR 的最小 hinge 阈值可取完整终端损失支持点；风险预算同时排除 η 高于该预算的候选。这里的 192 点是固定来源的完整覆盖，不是人为选出的 η 网格。Bellman 松弛允许更多策略并放松 mean/calls 约束，因此用它给上界方向正确；每步 calls 费用仍保留。每个完整 action 的有理值向上取整到 Q64，然后取最大；递归中的已存子上界继续保持向上。η 常数仅在终端出现一次。[2]

原 Q64 全域上界仍有四个正值。四对偶给出以下严格向外区间：

| 序号 | 新上界 Q64 两端 |
|---|---|
| 188 | [−165785380336284494, −165785380336284493] / 2^64 |
| 189 | [−190180268085964708, −190180268085964707] / 2^64 |
| 190 | [−196580906950990543, −196580906950990542] / 2^64 |
| 191 | [−230584300921362007, −230584300921362006] / 2^64 |

其余 188 点逐字继承。根 SUBMIT_0 本身合法且达到相对自身零收益，故上下界闭合为 [0,0]。这不推出优于 E6 的策略不存在；E6 只是预算来源，可能低于根基准。[3]

## 二、本次公开原值只读复核

PUBLIC_READBACK.json 保留实际核对范围和初次元数据错误。完成了：

- 91 条公开 publication/files/projection 记录与当前 Git 内容的 bytes、SHA256 和可用 Git blob 校验，全部一致。
- 2,769 次公开有理记录核验（含跨文件比较时的重复读取）：规范符号/互素分子分母、原二进制 rational 编码 SHA256、Q64 上下取整；全部一致。
- 192 个公开根值与 root_all_eta_audit 的 192 个独立读回 word 相等；384 组外向十进制显示均确实包住对应有理数。
- 188 个继承上界保持相等；四个新界与 root_four_eta_audit 完全相同且严格负；唯一最大值所在旧零点仍是序号 184。
- CORE_SOURCE_DIFF 精确变换 old excerpt 到 new excerpt；四个函数体均来自对应完整源。旧片段不连续的原因是省略 evaluate_vector，并非函数改写。

这些是**公开保存值的读回**，没有声称本次重新检查了私有原件中的 278,976 或 11,624 个全部列。那部分是当前仓库包含的既有独立程序及其已保存结果。本次完整阅读其源码，确认验证的是不等式证书、流矩阵和精确 RHS，而不是信任浮点状态码；其原 world/E6/T/K 来源绑定仍是继承条件。[4][5]

初次本地 JavaScript 元数据自检误传 TypedArray 给只接 Array 的 checksum helper，在任何文件比较前报错；改为正确类型后核验空串与 abc 标准摘要。另一次把旧 excerpt 误要求为完整源的连续子串，随后按实际选取的四个函数体验证。两项均在 PUBLIC_READBACK 中保留，不涉及任何仓库科学运行或阈值修改。

## 三、真实世界到固定矩阵的继承边界

本片用已锁定 secondary law，把保存的 binary64 概率视为精确有理数再按行归一化；完整正支持、终端结果核和合法 action 图是证书的对象。原公理是：对任何允许的完整可见历史和私有随机化，给定规范节点及 action 后的 T/K 与锁定核相同。满足这一条件时，占用测度线性化才覆盖所有此类 history 策略。[2][3]

本次增量没有新证明实际数据源对该条件普遍成立，也没有把私有原始 world/encoder/旧 D/A constructor 全部放入公开 Git。独立检查器重建保存图/矩阵，不等于重新生成真实环境。因而结论可以写“fixed-source、original budgets、declared history contract 下精确零”，不能删去这些限定写成 true optimum=0、真实市场无收益、或任意参数空间不可学习。现新增证明、结果和总报告第十六节已明确这些限定，未发现它们把结论升级为生产或总体保证。[2][3][4][5]

## 四、可见信号设计没有提供免费的新信息

observable_context 的三个文件是协议/设计与状态更新，没有执行新信号采样或训练。它固定前一 episode 的合法 READ₂→WAIT₁→STOP₀ 路径、公开 owner 观测与可见 E 位，并要求 unknown/OOD 不能默认为 E0。law identity、隐藏 posterior、标签和 seed 不能成为 actor 输入。[6]

跨 episode 使用信号至少要求同一 law 持续、给定 law 时 episode 条件独立、记录选择事前固定，并且原 T/K 对新的可见历史仍满足所声明合同。这些不是旧两张图自动证明的事实。

文档的一比特 TV 上界低于原必要阈值，只能排除该特别廉价信息类；两个 bit 的 OR 可能超过必要阈值，只表示未被该必要条件排除，不证明可行收益。探测本身的确定损失和 calls 均计入：两次固定探测先用 6 calls，原总预算 7 只剩一个终端动作；在这份固定设计中不能凭信号增加未收费 refinement。对分布混合而言 CVaR 是凹函数，J 因此是凸函数，所以随机混合根动作不能超过其中最好的根动作；这里不误用“随机变量线性混合的 CVaR 凸性”。[6]

新 conditional 矩阵设计使用完整联合分布和共同 η 计算无条件 CVaR，不平均各信号条件 CVaR。表中 2,936 个非负变量、802 条等式和 69 条不等式仍是固定设计范围，尚无新的执行结果。它不能替代实际 observation K 的来源、收费、可见性及总体校准。

## 五、Runtime quality 证据与 full400 主线的关系

formal_quality 新文件是公开结果摘要，并非本次增量中的完整 Runtime 实现。其原首次入口在已完成 72 个 original owned native 调用后失败；后续独立读回恢复这 72 条证据。第二个 session 只做 stage 与 inverse 各 72 次，合计新 144 次；总 216 owned 来自两个 session。另有两个 session 共 4 Core 与 4 native admission，故 physical native 总数 220，不是 216。[7]

原 original、stage、inverse 的 ACT40 raw 正确数均为 20/40、coverage 40/40、推荐 cost 1/2；PRICE32 输入上的 ACT2 logits 字节门只有 stage 失败。质量门于是分别 ACCEPT/REJECT/ACCEPT。PRICE 门不是 PRICE 预测质量，stage 拒绝也不是发现新的模型训练收益。历史 v2 quality 仅在完整 576 字节 logits 对应后复用，本次没有重算 encoder/Torch/softmax/RN reference。

同 key 同内容回放没有新增 owned，异内容同 key 被拒绝；预算耗尽返回 NOT_EVALUATED/NATIVE_BUDGET/null decision，owned 增量为 0；两个 owner、lease 和 worker 的终态分别保存。coordinator CPU 不等于整个系统成本；worker 成本另列。已声明的资源合计也不是整个宿主峰值内存证明。[7]

仍开放的是：将实际 patch、质量拒绝、inverse 恢复与再次校验装入同一个可幂等恢复的 controller 事务；任意模型形状、完整 encoder/base/A/softmax native 化与生产 adopt 均未由本片完成。当前 full400 NDU 的 owner/费用/真实状态接口可借鉴其 request identity 和未知调用状态处理，但这里的 ACT2 finite quality 结果不能替代 full400 NDU 数学资格。

## 六、Pocket4 的只读结论与禁止外推

只读诊断确实针对已存 execution 源、二进制身份、checkpoint、环境 allowlist 和 journal。固定 journal 共 47,519 行，其中 checkpoint 后三条相关 catch-up 事件是 accepted、place_sent、PreSubmitted；该本地链没有找到 complete 或合法 zero-fill cancellation。源码在未终结 catch-up 下拒绝恢复，与固定日志结构一致。[8]

这只能证明本地恢复 guard 的状态原因。不能推出 broker 实际没有成交、已经取消、或允许清除 pending。公开 SOURCE.public.py 是两个路径前缀替换的未执行 projection；原执行 source、stdout、摘要身份单列。它没有读凭据文件或发送交易动作，且不是完整生产解析器/owner qualification。

后续 reconciliation helper 设计说明其可能建立 session、写文件、复制 journal、查询当日全部 order 再过滤 account，因此不能把它称作无副作用的纯读取。旧 order id/permanent id 单独也不足以证明 owner provenance 或历史完备。当前没有批准或实际执行 broker reconciliation、取消订单、启动自动交易、修改 guard、重置 ledger。[9]

本次没有重新取得 SOURCE_PINS 所列另一仓库全部实现或私有 broker 原件；这里只读了当前增量提供的源投影、协议和保存结果，继承边界明示，不补造缺失材料。

## 七、旧177恢复与新研究状态

old177_recovery 只报告在有界位置恢复了两份真实 old fixed177 输出档及冻结输入，checkpoint 字节与本轮 E6 不同。相同 177=33+16+128 组成不等于原 7b12 D/A 的精确 DATASET/CONSTRAINTS constructor；没有取得逐字绑定就不能替代。限定搜索未命中也不是全 Library 或全机器不存在的证明。[10]

总报告新增 LS159 对照仍属未来计划：固定 teacher/readout、三块各 53 continuation 坐标与共同球约束，直接代数法和 4,096 Adam 更新比较。它不等于整个大模型 BP 比较，更不是已发生的提升。训练/选择不加载独立评估 law、封存后再评估、world 层 pooled CVaR 等描述是协议要求，不应先记为完成。[11]

## 八、明确保留的工程缺口

**RETENTION_AFTER_PMF_RETURN（非本次数学合并阻断）。** eta1/SOURCE.py 的 366 行 actual_pmf 返回 pmf/x，367 行增加返回计数，368–379 行依次做 occupancy 等式、metrics、hinge 和 flow 验证，到 380 行才第一次保存 RAW_PMF。任一前置断言/转换失败，会留下 dispatch/returned 计数及之前 proposal，但未必留下刚返回的完整 pmf/x。成功的两次 PMF 已有原件，不因这个窗口失效。这里只指出失败保全没有全覆盖，未重新运行，也未修写历史源。[1]

同理，四对偶和原检查器在某些内部验证后才写派生 certificate；现有成功 certificate 可复核，不等于所有首次失败中间数值都会完整落盘。后续如需要严格 record-before-assert，应采用新 maintenance profile 和纯故障夹具，保留旧成功 source/result，不能把旧源码的成功结果冒称已经覆盖异常路径。

**PUBLIC_ORIGINAL_BOUNDARY。** formal Runtime 的新公开摘要、broker/source pins、原 world/E6 私有输入、旧177定位均不是本次重建的生产/私有材料。报告和合并意见保持该边界，不将摘要阅读升级为全生产实现审计。

## 九、可直接执行的合并计划

审核目标 research branch 头为 e93214e04f687248e248af26abb1f77cfabac672，树 b15333f75f91b142f86c7c1ba5d4eb8e55bae0cb。只读目录核验表明所有 54 新路径在该头不存在：顶层新增目录/文件不存在，Pocket4 的两个新子目录也不存在。MERGE_PLAN.json 给出每条新路径的精确 incoming blob；root 应在实际提交前按新 head 再核 absent-or-identical，不能覆盖并行不同字节。

README 的 destination/base blob 都是 68281f4ce3b5e4085c4b9e2495151a6f35fd8d2b，可用 upstream 974e199c67e398ea9e0747cd913bf94c3011371e。

总报告不能直接采用 upstream 全文覆盖 destination。base blob 为 26310fc2b6f1cd8f7d4ab70df0aa86291531964f，destination 是 9eb5c7b8d1d70404bed2ea3d8c23029f7a320dcd，upstream 是 4ac5f847cc293006374b8800c700feaab5c1a26b。upstream 恰好是原 base 加 11,502 字节第十六节；destination 仅有已审的 Q64/F64 文字修正。**将该精确后缀加到 destination 原字上**，得到 140,275 字节、Git blob da38fc0275b21e8b5a4fdc9d5377b177a275dd7a、SHA256 06aee8f5b6bcca6a25dea0c7a4474edcb9f4cdf85e91939d3191b70d2d5022be。

保护的精确分数仍是 75660473739824333/72057594037927936，不能改成 21/20，也不能再称其为单一 F64 字。分母为 2^56、分子奇且数值在 [1,2)，不在该区间 F64 的 2^-52 网格；原修正说明其由相同 Q64 上下端点恢复，保持不变。

CAPACITY_PUBLICATION_MANIFEST 是 main 5bb 的历史 publication manifest，指向未加 branch 修正的 upstream report blob。应原字保留，并用本合并计划记录 merged report 的不同身份；不能静默改旧 manifest，也不能声称它核验合并后报告全文。其他 55 upstream 成员在本次元数据核对中仍一致。

## 十、对研究进度的实际贡献

这次增量提供了一个有用的方向约束：固定 secondary 已允许完整 history 随机策略，单纯再换路由器、记忆编码或求解器不能突破该固定源相对根的零容量；但可以消除 E6 相对根的低效，也可以在明确付费、合法可见的新增信息或改变生成动力学后研究新问题。它没有否定同输入、有限计算预算下的 refinement，更没有证明所有 decoder 参数训练无用。

可复用的具体接口是完整有限 PMF/occupancy 的来源绑定、固定 η 对偶列逐项证书、向上 Q64 全动作 bound 和 Runtime 的 owner/request/cost 读回。仍须分别解决真实 observation K、完整生成器学习、目标风险约束和实际 controller 事务。这里的 J 指标与本线 implicit NDU 需要明确适配，不能靠同名 NDU 直接替换。

本审计是限定增量的独立 source-and-saved-evidence review，结论为 **可按 guard 合并；保留上述域、来源与异常保全限制**，不是新的科学实验或生产批准。

## 固定来源

[1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/secondary_capacity/eta1/SOURCE.py
[2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/secondary_capacity/all_eta_q64/PROOF.zh.md
[3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/secondary_capacity/four_eta_duals/PROOF.zh.md
[4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/secondary_capacity/root_all_eta_audit/VERIFY.py
[5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/secondary_capacity/root_four_eta_audit/VERIFY.py
[6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/observable_context/DESIGN.zh.md
[7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/formal_quality/PUBLIC_RESULT.json
[8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/pocket4_status/readonly_diagnosis/README.zh.md
[9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/pocket4_status/reconciliation_design/README.zh.md
[10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/old177_recovery/STATUS.zh.md
[11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67/Hepta_WSP_Research_20261225_ZH.md
