# dc6 新增表示迁移、Fixed-C 风险控制与 Head147 的独立只读审阅

## 结论与身份

本审阅固定在 `TrillionniumFoundation/hepta-private-ci@dc6deeb06c42da6d304a80c97817fe3ef43f577a`，不追随后续 main。审阅范围为第二批 64 世界表示迁移比较、Fixed-C V4/V5 资源续接及数学延伸、全局混合风险构造、HIA risk-hinge 原生证明状态、Head147 数值合同。这里没有重新运行模型、训练、优化器、DP、HIA 或原远程任务；只读取固定 Git blob、保存执行记录和相关源码，并做文档/数值口径核对。

可以发布的结论是：第二批独立确认没有复现第一批 BP 的正平均收益，闭式表示迁移也没有改善 E6 的新批次平均效用；Fixed-C 已保存的 272 个构造结果与全 305 最终资格仍是不同阶段；Head147 完成的是 12 个合成数值检查；HIA 风险原子的最终机器码等价义务仍为 UNKNOWN。新增数学说明有明确用途，但没有因此产生新的生产采用或 BP 全面替代证据。

本包保存 51 个原字文件；[SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) 逐项记录原仓库路径、固定 Git blob、长度、SHA256 和固定提交链接。完整捕获不等同于重放全部私人科学输入。本审阅全文阅读主要报告、数学补充和所列五份 Python 执行/评测源码；大型 JSON 逐项核对本文引用的结果、计数、身份及状态字段。原字快照内的既有相对链接和绝对运行路径保留，未改写成一个可直接重跑的源码闭包。

## 1. 第二批 64：真实执行成立，效用改善未成立

冻结族有 16 个模型：E6、R3、两个 READ49 guard、四个完整 MLP4324 BP 教师，以及八个 READOUT196 闭式迁移模型。教师是两种学习率、两个 checkpoint 的既有完整模型；本轮没有重训教师。迁移保留 E6 的 W1/b1 和解析核心，改四个输出行的 196 个参数。它与仅改 READ 的 49 参数 guard、完整 4324 参数 BP 的修改支撑及目标均不同，不能称等算力或从零无训练比较。[FAMILY](sources/confirm_family.json)、[原报告](sources/confirm_report.md)

拟合只用原 177 个开发世界。原 305 加首批 64 已是 369 个曝光评价世界；新方法不能把它们重新叫作留出集。第二批冻结族 SHA 为 `96e7fbd58530b9eaa46a09661b111cda2129bfc2fdc8d44e746cff69af2785a4`。随后固定 4432 个历史签名黑名单，以一个 131072 字节 tape 采样 32 IID 和 32 OOD；实际 64 proposals、384 choice、0 历史拒绝、0 同批重复，无重抽。先保存 64 public、31099 状态及 128 个 law 图，再保存全部模型动作，最后评价。[生成协议](sources/confirm_generation_protocol.json)、[采样回执](sources/confirm_sampling_receipt.json)、[生成结果](sources/confirm_generation_result.json)

`generate_confirmation.py` 的 `freeze/history/generate` 分开了冻结与新 entropy；`evaluate_fresh.py` 从已封存动作读入，保留所有负世界，并在评价前核族/图身份。`benchmark_common.py::eval_world` 分别评价两个 law，将完整二元 payoff PMF 的均值、调用数与 DP 核对。它不是用多条 token 轨迹冒充独立世界样本。[生成源码](sources/confirm_generation_source.py)、[评价源码](sources/confirm_eval_source.py)、[公共评价源码](sources/confirm_common_source.py)

下表为保存聚合中相对 E6 的新 64 世界平均效用变化。A1/A2 分别表示 lr=1e-3 的 1000/5000 步教师，B1/B2 表示 lr=3e-4 的 1000/5000 步教师；r3/r6 分别是迁移 ridge=1e-3/1e-6。这里只缩写名称，未合并不同模型。

| 模型 | independent law | learned law |
|---|---:|---:|
| A1 BP | −0.0475284241 | −0.0541851688 |
| A2 BP | −0.0213394813 | −0.0268895165 |
| B1 BP | −0.0325248965 | −0.0406160989 |
| B2 BP | −0.0267165393 | −0.0326655691 |
| A1 transport r3 | −0.0273420870 | −0.0325334042 |
| A1 transport r6 | −0.0547275425 | −0.0593210693 |
| A2 transport r3 | −0.0319623278 | −0.0360213417 |
| A2 transport r6 | −0.0726306271 | −0.0762535385 |
| B1 transport r3 | −0.0314105311 | −0.0402055648 |
| B1 transport r6 | −0.0529367529 | −0.0588757158 |
| B2 transport r3 | −0.0286597671 | −0.0336726953 |
| B2 transport r6 | −0.0626778090 | −0.0682003573 |
| 两个 READ49，各自 | 0 | 0 |

来源：[AGGREGATES](sources/confirm_aggregates.json)。四个 BP 与八个 transport 的两 law 均值全部为负；这只否定这些冻结候选在该批次的相应正均值主张，并不证明任何 BP/编辑方法永远无效。

A2 的第一批 independent `+0.0330085342`、learned `+0.0268623773`，在本批分别变为 `−0.0213394813`、`−0.0268895165`。两批必须分别报告。八个 transport 中，A1-r3 与 B1-r3 比其自身教师的平均效用更高，但仍低于 E6；其余六个不优于自身教师。相对已支付训练成本的教师做重构，不能解释成无需该教师训练成本的胜出。[原报告](sources/confirm_report.md)、[与教师配对结果](sources/confirm_teacher_compare.json)

READ49 的两个候选在两 law 的根效用、调用数和逐世界 CVaR 全部与 E6 相同，但各自仍改变 4 个动作，并有每 law 7 个负条件状态。原报告把这些状态定位为从 E6/候选初始根不可达；因此根表现不变不等于所有条件状态都安全。未经新域验证，177 开发世界的充分条件不能推广到任意状态。[AGGREGATES](sources/confirm_aggregates.json)、[原报告](sources/confirm_report.md)

## 2. 统计与风险不能换口径

此轮预先登记 14 个非基线候选对 E6、8 个 transport 对教师，各两个 law，共 44 个单侧平均差比较。配对差范围为 [−4,4]，在固定的 32+32 分层抽样下，以两域等权混合的 64 个独立抽样计算 Hoeffding 下界；同时半径为 `1.8411846604119115`。没有候选获得总体正改善证书。该 95% 是以全部既有研究为条件的本轮范围；原首轮也使用 95%，不能合并写成研究全程 95%，不能把此次事后选优当新的独立确认。[保存下界](sources/confirm_bounds.json)、[评价源码](sources/confirm_eval_source.py)

平均逐世界 CVaR 与等权混合分布 CVaR 是两个目标。B2-r3 在 independent law 的平均逐世界 CVaR 损失变化为 `−0.02138460135`，但 pooled CVaR 损失变化为 `+0.04684697187`；learned pooled 增加 `+0.04928968966`。把前者称全局尾部风险改善会得出相反结论。[混合风险结果](sources/confirm_pooledrisk.json)

原报告的有限候选 NDU 区域把效用、调用计数价格和风险系数分列，价格非负，并分别保留两种 CVaR。它说明在什么**假定价格**下固定候选可能优于其他候选；没有测得生产价格，也没有得到任意策略/网络族的最优性。所有模型在本批根 STOP 均为零，部分调用下降伴随更早提交，不能直接写成更多安全弃权或物理计算收益。[原报告](sources/confirm_report.md)

## 3. 迁移与验证的真实费用

| 阶段 | 保存 CPU 秒 | 保存 wall 秒 | 主要计数与含义 |
|---|---:|---:|---|
| 既有教师训练 | 29.765298 | 31.182223 | 10000 Adam steps；2560000 BP rows；本轮复用 |
| 八个迁移拟合 | 8.089370 | 17.341885 | 307936 教师完整前向；615872 缓存头前向；0 新 BP |
| 独立迁移数值审查 | 4.759625 | 5.686348 | 307936 教师 + 76984 E6 前向；0 solve |
| 原 305 的新八模型前向 | 81.208088 | 151.187276 | 1073688 前向；旧对照 0 新前向 |
| 原 305 的新八模型评价 | 369.646196 | 598.916658 | canonical DP、legacy DP、PMF 各 4880；旧对照 0 新 DP |
| 新 64 生成 | 51.719027 | 92.991472 | 128 graphs；0 Actor predict |
| 新 64 全族前向 | 51.335498 | 74.930089 | 62198 原 Actor；466485 完整 MLP |
| 新 64 全族评价 | 178.189040 | 274.659858 | canonical DP、legacy DP、PMF 各 2048 |
| 新 64 pooled risk 保存算术 | 3.354710 | 6.755977 | 2048 世界-臂分布，32 混合分布；无采用 |

前两行来自固定报告的既有训练/拟合账目；其余可分别对到保存的[迁移审查](sources/confirm_independent_review.json)、[旧前向](sources/confirm_old_applied_result.json)、[旧评价](sources/confirm_old_eval_result.json)、[新生成](sources/confirm_generation_result.json)、[新前向](sources/confirm_fresh_applied_result.json)、[新评价](sources/confirm_fresh_result.json)、[混合风险](sources/confirm_pooledrisk.json)。本审阅未重新获取私有全部权重和原训练进程账单。

迁移审查的最大驻点残差约 `3.886e-16`，核到 W1/b1 原字一致和解析核心一致；其源码没有 solve，但确实重新执行教师/E6 前向。因此数值审查不是零成本，也不是精确有理数最优性或任务质量证明。[审查源码](sources/confirm_review_source.py)、[审查结果](sources/confirm_independent_review.json)

这些阶段有并行及不同计时边界，不应相加冒充整个会话连续 wall 时长。迁移的因果成本须包括提供教师的既有训练；“0 新 BP”只描述增量阶段。比较对象未达同等质量，不能从 8.089 对 29.765 秒推出替代 BP 的同质量加速比。

## 4. Fixed-C：272 个构造记录，仍无全 305 最终通过

固定提交同时保留早期 V2 根 README/STATUS、V4 first160、完成 c10 的来源修订、V5 prefix272。它们是阶段快照，不是互相覆盖的现状。只读根 README 会误以为整个方向仍零实际执行；只读 V5 的条件批准又会误以为全 305 已完成。[早期状态](sources/fixedc_review_status.json)、[V4](sources/fixedc_v4_readme.md)、[c10 修订](sources/fixedc_amendment.md)、[V5](sources/fixedc_v5_readme.md)

V5 的复用清单列出 c00–c16 共 17 个原任务身份，每批 16 个世界，共 272；其原计数合计 942 个 eta 子问题、272 次固定路径前向、0 Actor、0 Bellman max-DP、0 新世界。每批列出九角色回执的路径/长度/SHA。这里核的是保存清单与数值一致性，没有再次读远端所有九角色原字，也没有重新解码全部候选。V5 静态审查本身也明确没有重新读那些远端回执；执行 driver 仍须重新核对。[prefix272](sources/fixedc_v5_prefix272.json)、[V5 静态审查](sources/fixedc_v5_static_review.json)

c10 的新正式任务 `71f6ea32-1446-42be-bf11-d8f7c61c02a2` 已执行、COLLECTED 并释放；原 exporter 因 runner 身份变化拒绝，随后单独审定来源修订，从同一次输出恢复元数据，未重跑科学工作。其保存 verifier 为 16 OPTIMAL、48 eta requested/returned/verified、16 固定路径前向；科学 CPU `0.518086678` 秒、wall `0.463089164` 秒是归档前快照，正式完整 elapsed `0.669777632` 秒另列。来源修订没有改风险预算或科学核。[c10 VERIFIED](sources/fixedc_completed_c10.json)

r4-c17 的最终保存状态是 REJECTED / allocation_absent：同一范围的两次正式观察均为 0 assignment/consumption，每次 3 provider reads；runtime submit 尝试 1、kernel submit 0。记录同时明确历史分配结果仍 unknown、没有证明未来分配不可能、原请求不得重放。它不是一个模型失败样本，也不是“从未发生任何资源副作用”的证明。[退休回执](sources/fixedc_v5_c17retirement.json)

V5 为剩余 33 个世界保存了新的资源入口和条件批准；固定 dc6 材料中有 `CONSTRUCT_REMAINING33_H_REQUEST`，没有相应完整终态、全 305 GLOBAL_SEAL、20 批最终审计及有界聚合完成证据。因此只能写“272 原构造记录可复用，剩余构造/全量审计尚未在此固定版本闭合”，不能把请求文本当新任务执行完成。[请求](sources/fixedc_v5_h_request.json)、[条件批准](sources/fixedc_v5_approval.json)、[协议](sources/fixedc_v5_protocol.json)

资源合同的 45/46 CPU 秒、60 wall 秒、1 GiB、单 CPU 是每个 scientific child 的限额，不是已花费用、整个服务的总量配额或吞吐测量。V5 准备阶段的约 0.724 CPU / 1.272 wall 秒只是准备元数据，不能替代 305 数学构造、审计与资源等待成本。[V5](sources/fixedc_v5_readme.md)、[退休回执](sources/fixedc_v5_c17retirement.json)

## 5. Fixed-C 和全局风险数学：成立条件与未被证明的部分

静态核对未发现下列公式的阻断性代数错误；它们都有明确有限域条件：

- 固定路径、原方向、固定 eta 时，均值与 hinge 是终端保留概率 x 的仿射函数；硬风险预算对应 signed-d 的 box LP。负 d、负预算、STOP 本身不可行都可能发生。LP 的最优对偶乘子可写成 `A(2q−1)−rho`，但它不是自动登记的生产 NDU 风险偏好。精确 tie、原索引、零质量单元 STOP 和最多一个分数单元不能在程序压缩时丢掉。[LP 推导](sources/fixedc_lp_math.md)
- 单费用终点的 CVaR 是三个仿射表达式的最小值。它对保留率并不总单调；高可靠提交可能比混入已支付费用的 STOP 风险更低。因此不能把向下舍入、更多 STOP 无条件称为风险保守。[单费用前沿](sources/fixedc_single_fee.md)
- 若只改保留概率，均值误差至多 `sum mu_i |delta_i|`，CVaR_alpha 误差至多该值除以 `1−alpha`；两 law 分别用自己的到达质量。没有严格 margin 时，极小舍入也不能自动通过原零容忍硬门。[执行合同](sources/fixedc_fractional_contract.md)
- q=3/4 的明确例子里，CVaR95≤1/3 和均值≥1/30 唯一要求 x=1/15；有限最坏数量公平随机位只能实现 dyadic 概率。这个执行障碍并未证明实际 305 中存在该同一个例子，也不排除另行定义的随机接口；它否定的是任意 Fraction 策略都可无条件、有限成本原生落地的主张。[有限随机位说明](sources/fixedc_finite_bits.md)

新全局风险构造还给出一个独立于真实模型的反例：两个等权世界分别满足均值和自身 CVaR 门，混合 CVaR95 仍可从 1/10 升到 19/100；均值增量 19/160，所以风险系数大于 95/72 时标量 NDU 反而下降。共享**混合父分布**最优阈值 eta0 的 aggregate hinge 门是足够条件，各世界各用自己的 eta 不是同一个条件。[风险数学](sources/globalrisk_math.md)

在固定路径、固定允许方向、固定概率混合、固定费用、没有附加硬约束的标量目标 `E[R]−c E[calls]−kappa CVaR` 下，可以枚举有限损失原子 eta，再按每个终点的仿射系数选择 0/1，获得该有限终端控制族内的确定性最优。其朴素代价是 `O(|T| m)`，不是任意网络或动态收集策略最优；加入硬均值/尾部门、多 law minimax 或非仿射资源费后不能直接套用。实际实现还必须使用合法可观察输入，不能以隐藏世界 ID 查表。[风险数学](sources/globalrisk_math.md)

原工程检查是 108 个合成标量目标、648 顶点评价、125 四分网格检查、48 结构检查，全部保存 PASS；0 实际模型/图/DP/外部求解器/训练。执行 chunk `efffbb` exit 0，内部归档前 CPU `0.348065138` 秒、wall `0.679881253` 秒，外层 wall `0.885756027` 秒。这验证有限例子和数学核，不是全 305 质量结果。[结果](sources/globalrisk_result.json)、[执行回执](sources/globalrisk_execution.json)

## 6. HIA risk-hinge：数学编码可用，原生资格仍未通过

风险 atom 利用固定编译期概率/系数，把一项期望 hinge 编成有界整数程序。HIA 语言本身有乘法；受限的是本次独立 ELF 验证 profile。冻结源码原注释的笼统措辞已由同版本补充澄清，不能将其引用为整套 HIA 无乘法。[范围澄清](sources/hinge_scope_clarification.md)、[原状态报告](sources/hinge_status.md)

三版 odd 系数程序均取得编译、Core 准入及相应编码检查记录；前三版的最后义务 `core_to_final_image_return_abort_and_caller_bytes` 全部 UNKNOWN，不能用前四个义务通过代替这一项。保存 checker 时间分别 `60.010923 / 60.009193 / 60.010291` 秒，最后查询约 `59.864001 / 59.866208 / 59.900533` 秒。三版均未请求 native evaluate；0 native/VM/模型/拟合/DP/采用。[保存证据汇总](sources/hinge_summary.json)

这里要区分两种 unknown：上述 checker 已完成但没有证明所需等价；bound-context job `1a29b836104-d253-7333` 及部分原 query 读取缺乏已确认操作终态。后者不能当成“证明失败”或“从未运行”。实际 query/object/ELF 原字并未全部恢复，不能声称本审阅独立完成全机器码字节复核。三次约 60 秒的证明成本已经发生；全发现/读取/外层成本仍不完整。[原状态报告](sources/hinge_status.md)、[证据汇总](sources/hinge_summary.json)

最大余数质量编码的 TV 恒等式和评分误差界可提供未来有界近似门；报告的 37/50、13/50 反例说明舍入可能把负效用显示为正效用。它仍要求完整概率分布及误差/动作 margin 核对，尚未接入实际 305 PMF。费用平移的 hinge 优势是 1-Lipschitz，评分优势是 lambda-Lipschitz；若后续策略读取费用而改变动作，先按策略边界分区，不能仅用一处参考分布。[质量误差界](sources/hinge_finite_mass.md)、[独审补充](sources/hinge_finite_mass_addendum.md)

## 7. Head147：12 个合成资格，零实际 147 参数候选

事件 `wsp0b80-head147-numeric-contract-toy-v1` 的保存执行 chunk `82ca94` exit 0。结果明确 `actual_checkpoint_or_producer_qualification=false`。完成 12 个固定检查，其中 7 个最多二维的 primal/dual 点检查、5 次显式 float 加法、2 次 Fraction→float、5 个 F64 字的 40 字节保存回读；0 solver 迭代、模型、encoder、DP、随机世界或 HIA。不能写成 147 参数模型已安全训练/安装。[冻结协议](sources/head147_protocol.json)、[结果](sources/head147_result.json)、[执行回执](sources/head147_execution.json)

静态核对 `run_once.py` 与数值补充：它先独立验证 `A delta>=b`、`lambda>=0`，再暴露连续投影的 gap/距离界；不可行 primal、负 multiplier、空集合但代数 gap=0 的三类拒绝均保留。它没有调用 optimizer，已知 optimum 只用于微型资格，并需与对偶下界精确相等。[源码](sources/head147_source.py)、[数值合同](sources/head147_contract.md)

正向成果是把保存 F64 字、真实数值 producer、严格 tie 和存储后的半径分开了。明确的 toy 表明：不同归约可以在 delta=0 时翻转赢家；subnormal 半 gap `2^-1075` 存成 F64 会归零；连续半径边界点保存后可能超球。这些是接纳条件的反例，不是实际 NumPy/BLAS checkpoint 已出现相同错误的证据。[数值合同](sources/head147_contract.md)

原始/对偶可行后的 `||delta−delta_*||²<=2 gap` 仅约束连续代理的参数最优点。真实模型仍需同 producer 的全域误差界或完整声明域赢家核验，覆盖新策略全部可达状态。共同 pooled 父阈值、均值/hinge/调用一步优势条件也须在相应完整状态、history、fee 域成立；开发 177 不等于未来总体，调用计数不等于 wall/能耗/价格。

实际终端快照为 CPU `0.853233` 秒、guarded wall `0.659894179` 秒、maxrss `20096 KiB`、输出 `8607 B`；这是 fsync 后、最终 stdout flush 和解释器 teardown 前的快照。外层 wall `0.902194126` 秒另列，不能相互替换。原执行回执保存的是 combined output，不是独立 stdout/stderr 字节。[资格报告](sources/head147_qualification.md)、[执行回执](sources/head147_execution.json)

## 8. 对原系统目标的有限意义

这些新增材料支持继续把固定特征读出、明确目标下的解析控制、数值保存与验证做成 Cell 的可复用算子；同时给出了真实拒绝、负收益及资源缺口。它们没有证明用户越多就自动出现有效 Neural Circuit，没有闭合真实在线分布下的累计净收益，也没有证明用权重编辑替代全栈 BP 后可在同等质量/保持门槛下获得总体训练时间优势。

本审阅没有发现需要改写这些修订数学文稿的阻断性代数问题；需要严格保留的是上述统计、执行阶段和成本边界。下一次真实工作应对应一个尚未满足的具体门，而不能将本次 toy PASS、源码静审或请求已生成累计成新的模型质量 PASS。

私人原始数据的复现边界见 [PRIVATE_ARCHIVE_IDENTITY](sources/confirm_private_archive.json)：新 delta 包 99920230 B、SHA `36fc1cbd4dbf6f4c9dc6be4739ed66cf9be999ff25d2c005763b9fbb5f3e40ad`，仍依赖两个先前私人包。此审阅绑定公开固定 blob 与保存身份，没有下载/重跑这些完整私人输入。所有 51 个文件的原字身份和本报告的文件闭包见本包 manifest；没有修改 publisher、冻结证据、运行中的 ROG 树或生产服务。
