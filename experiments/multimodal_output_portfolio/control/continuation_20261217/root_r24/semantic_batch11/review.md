# 固定 22e9 研究语义审计：全局 NDU 聚合与 HIA 风险原子的实际证据

固定源：22e9f7df460818ba9aaeadd0e08961ca1e81abda，tree 092e11e2f82905aa9703c3b098e97b69be7d5b0f。接续完整 3633 条索引 bb944ae96b9ec5363e4ff74ecef5a790f7d65034。本批只增加 28 个完整阅读并作语义判断的原始文本记录：global_ndu 9 个、risk_hinge 19 个。已审源码、四份 CoreJSON、既有数学文稿与前批固定 C 证据作为支持输入，不重复计数。

本批没有 Python、H、Core 解释器、SMT、VM、native、优化器、模型、云计算或 refs 操作。纯 JavaScript 使用 BigInt 有理算术核对保存的选择与期望，未重新搜索候选或阈值。43 个普通 Git 原文输入共 283679 B；校验器 06a9fa492250c7e5b7833c894b8fbfda0ab4a630，4331 项结果 13b1aace599381f91a8dedb873d29744fa1211ab，最小输入映射 3fe24001c5170b4f8b613eba993ce67d270da346。结果保留全部 108 条逐行均值、CVaR、期望调用数、完整目标和记录阈值的 surrogate 值。

## 1. 原目标需要混合分布的风险；逐世界门不自动给出全局 NDU

完整审阅原数学合同、其独立 peer、定义域与平局修订，并绑定冻结脚本、原始 EVENTS、RESULT、执行回执和完整 11 文件 manifest。原始脚本的 108 个算例来自三个固定合成终端状态集合，并没有编码文字、声音、图片或视频，没有读取真实世界，没有训练共享参数。

两世界反例的所有值以精确有理算术重算：

| 量 | 精确值 |
|---|---|
| 世界 1 父 / 子 CVaR95 | 0 / 0 |
| 世界 2 父 / 子损失 | 1/10 / 1/10 |
| 混合分布父 / 子 CVaR95 | 1/10 / 19/100 |
| 全局平均回报提升 | 19/160 |
| 全局尾风险增加 | 9/100 |
| 标量目标的风险系数临界值 | 95/72 |
| 子分布在父共享阈值 eta0=1/10 的 hinge 期望 | 9/2000 |

因此，当 kappa>95/72，逐世界均值不下降和逐世界 CVaR 不增加仍可以伴随全局 J 下降。这里并不是给原 305 逐世界实验改门；两种目标应保持各自的冻结合同、单独计算与报告。现有逐世界通过数、平均逐世界 CVaR、少数模态局部得分不能替代固定世界混合分布的 root CVaR。

若 eta0 是父混合分布的真正最优阈值，在同一组固定世界权重下约束候选的 pooled hinge 不超过父 hinge，可以作为混合 CVaR 不增加的充分条件。每个世界各用自己的 eta_w 不具有相同保证。若还要全局 J 不下降，需一起核对真实平均回报和统一外部计算、编辑摊销等项；当前合成式把计算价格放在风险项之外。把计算费计入终点损失是不同合同，需要重新定义原子和推导，不能只换报告标签。

**仍开放：GLOBAL-NDU-MIXTURE-01。** 这里闭合的是一个有限数学反例及其保守比较条件，不是生产 global NDU 接线。真实 encoder / shared state / output controller 的候选选择尚须在同一允许信息、单位、混合权重、风险系数、完整尾部和实际成本口径下比较。

## 2. 保存的 108 条选择一致，但固定 C 的“全局最优”有明确边界

本批直接评估 EVENTS 中已经保存的控制 x 和 eta。对每条记录，独立建立该固定合成结果分布并排序积分最差 tau 质量，得到：

J = mean_return - c * expected_calls - 3/100 - kappa * CVaR.

108 条完整目标都与保存值相等；108 条记录阈值的完整 surrogate（含共同 -kappa*eta）也相等。81 条正风险系数记录满足精确分位质量条件 P(L>eta)<=tau<=P(L>=eta)。锁定 STOP 约束、记录阈值上的逐坐标 g 符号和全部 6 个零系数 STOP 均一致。校验没有遍历其他控制、没有比较其他 eta，也没有重新运行 648 个顶点、125 个混合网格或 48 个解析区间检查；后三个数字保留为原一次合成执行的历史计数。

保存的原生执行回执 exit0 与 RESULT 的全部字节（加 print 的末尾换行）相符；原 CPU 0.348065138s、wall 0.6798812529996212s、RSS 11136KiB 仅描述该有限 Python 夹具。原 real_model_forwards、real_worlds_or_graphs、real_PMF_or_DP、native_or_VM、external_solver_calls、gradient_or_fitting_steps 均为 0。manifest 中 scientific_execution_count=1 应解释为一次有限检查，不能计成一次大模型实验。

数学证明成立所需的自由度是：固定信息获取路径 C；终端到达质量 w_i、正确率 q_i、费用 f_i、允许提交方向都固定；终端 x_i 可在独立 box 内变化；只优化一个 kappa>=0、tau>0 的标量目标，且外部成本为仿射项。固定 eta 后目标关于各 x_i 仿射且可分；所有可能损失的有限原子并集足以覆盖最优 eta，因而存在确定性顶点最优控制。这个结论关于固定原子的概率混合；不能误用为同一概率空间中随机损失逐点线性组合的结论。

以下条件会改变所证明的问题：共享参数造成的状态别名与动作耦合；动态改变信息获取路径；均值或风险硬门；多个 law 的 minimax；非仿射编辑成本；依赖状态的隐含成本；从评价 truth 获得 q_i；用隐藏世界 ID 查表。现有理论不能直接把这些条件下的最优性一起继承。

零系数必须按冻结规则 STOP。原文的解析开区间只刻画 g<0；q=1/2、lambda=0 或其他平局可在区间外形成整段 STOP。单独保留原稿、修订稿与修订回执是正确做法，本批没有改变旧源码、protocol 或结果。

## 3. 固定 C 的 305 项封存，与全局 NDU 或 305 项最优不可混同

本结论接续前批全文源码审阅 04a5c844536758e882fa9bf7a3bf9d9f1a25ed8c 和 1913 项证据检查 d1e9c193438b0382dbcbf79e6eadf2284efe5090，不把前批 49 条记录重新计数。

- 准备轴有 305 个 case、20 个 construction batch。构造层允许把明确失败/未完成的分类封存，故 all_305_cases_sealed 不蕴含 all_305_optimal。
- c10 保存的 16 个 OPTIMAL、48 个 eta 检查指向该固定 C 候选域；其记录明确没有创建全局 seal、没有释放独立 law 质量评价。原 job 的完成被复用，receipt completion 没有新科学或 provider 调用。
- 160 / 272 的已封前缀及其原件身份、555 / 942 历史 eta 检查不能自行变成完整 305 新实验或聚合质量结论。前批没有重新解码全部 272 个 case payload，也没有重新读取原远端 ledger。
- 该候选域明确不声称 production NDU 或原 196 参数等价；独立终端自由度的数学最优性不能转移到共享 encoder/controller 参数球。
- 对旧 allocation UNKNOWN 的 scoped retirement / 当前 absence 观察没有给出全时间、原子性的无运行证明；原未知请求不重放。此处也没有重新调度它们。

这些是研究结论的适用范围，不是因为封存字段完整就宣布原目标已闭合。

## 4. HIA 的有限风险原子公式一致，最终机器语义证明仍未通过

两组原始 workload 与独立 expected 各 111 行，全量核对配对参数和每个字段：各 98 个合法输入、13 个非法输入；合法输入使用物理单位 97 和概率 p/2^20，从 realized utility 得到 common-fee-corrected 整数分数，再加 2^52 编码；非法输入返回 2^53-1。所有保存输出都是 JSON 可精确表示的整数。bound 合法分数范围达到 -2^52 至 2^50，与独立公式一致。这是对保存期望的算术审计，没有执行 HIA Core，也没有重新生成原 workload。

三份真正保存的独立机器验证证据与四份已审 Core 输入逐一绑定。原始 JSON SHA、canonical Core SHA、object SHA 和 final ELF SHA 分开保存、不可互换。三个 odd 修订的记录如下：

| 修订 | Core 操作数 | Core 终止路径 | 已解码机器指令 | 记录的 checker 秒数 | 最终语义义务 |
|---|---:|---:|---:|---:|---|
| v1 | 38 | 1 | 211 | 60.01092297700234 | UNKNOWN |
| v2 | 33 | 1 | 219 | 60.00919321301626 | UNKNOWN |
| v3 | 28 | 2 | 207 | 60.010290694015566 | UNKNOWN |

每份原始 obligations 的结果序列是 SAT、UNSAT、UNSAT、UNSAT、UNKNOWN。第一项 expected=SAT，是 caller 合同非空检查，不能称为失败反例；中间三项针对机器内存界、SysV 栈/保存状态、所有输入到达模型终点的反例查询得 UNSAT。最后一项 core_to_final_image_return_abort_and_caller_bytes 应为 UNSAT，却为 UNKNOWN。三份 complete=false、ok=false、claims={}、required_proof_satisfied=false；因此不能用前四项成功替代最终 lowering refinement。

UNKNOWN 没有证明编译器错误，也没有证明不存在正确实现；它表示所需性质未建立。相同预算下因式分解和显式 CFG 并未使最后义务通过。原 expected_native_calls=444 / expected_vm_calls=444 以及 v2/v3 的 222 / 222 是冻结计划，不是实测调用。保存摘要报告实际 native/VM/model/fit/DP 和 production adoption 均为 0，bound context 则仍是 operational_unknown。没有把该 allocation 的状态说成 absent 或 completed，也没有重发旧请求。

完整校验摘要与三份原件的全部语义字段、15 个 query 身份和输入绑定；本批没有取得原 SMT query bytes、object 或 ELF 内容，没有执行 solver。三个摘要 query_raw_bytes_recovered=false 保留。原 protocol 18 个源 pin 中，本批重绑 13 个实际可得正文；五个安装文档正文没有因摘要声称已查就自动算本批审阅。

## 5. HIA 可以承担哪一层，尚缺哪一层

已审的整数风险原子是有用的有限组件：域检查、固定常数的加倍/相加实现、与非法 sentinel 分离的结果范围、确定的 scalar ABI 和完整失效门。它能够成为一套受约束效用计算内核的一部分。

从该原子到用户要求的全模态训练/推理，还缺共同单位与真实概率质量的编码、完整 suffix 支持、共享 root eta、累积费用、可观察状态到动作的合法映射、多个输出过程的联合状态、概率近似误差与决策裕量、真实运行时证明和成本。固定策略的 hinge bank 还要求增加费用不改变后续策略行为和分布；若策略函数读取该费用而改变动作，必须加入策略分区边界并重新绑定每段的 law，不能只检查原 hinge 断点。

有限质量误差 peer 的 TV、hinge 和严格行动保持界在固定归一化分布与逐原子对应下合理；这不等于已经构造了真实多模态 PMF。父行动与自己比较须恒等为零，不能以两次绝对误差扣除把父自身排除。score advantage 的费用 Lipschitz 常数含 lambda，不能无条件写成 1。

ROOT_HINGE_BANK 的旧 peer 明确审阅的是 6826 B 稿件；当前 MATHEMATICS 为 8671 B。该 peer 不能跨字节变更自动继承到当前稿。当前稿已有前批独立语义覆盖，本批只明确这个时间与身份边界。

cost_policy 保存未来调用数 0，外部推理/发现/token/模型时间成本未知；objective 的优化量是 artifact_bytes，允许 unchanged。由此不能给出全局净收益、模型质量提高或摊销加速的结论。Library 与 ZIP 回执仅证明其各自记录的历史封装/存储动作；本批没有新取回 183 个 ZIP 成员，未给其新增语义覆盖。

## 6. 覆盖与下一步

28 条新增 review rows 为 a35021e67f4b0c2cb2e36da2e4eedb020dbce087。6 个完整浅层 Git tree 经原 Git 字节算法验 hash、路径逐层回连固定根；458 项检查结果 6a9b9c11b86c31f62b83fcab948549e625fc3137，输入 b5726eb45a4c7ac45bbad6300b2e7ad316e024c2。

完整索引从 3633 增至 3661，链式分母仍为 15206，未审从 11573 减为 11545。782 个变化路径中 297 个完成语义审阅，485 个未审；156 个 recognized changed executable 源码仍为 156/156，本批不新增源码计数。未变子树中仍有 11060 个路径没有已建立语义覆盖。15206 来自已接受基线 14428 加 778 个增量叶，不能称为本批对所有未变子树重新 uncapped 盘点。

本批没有发现应立即覆盖归档历史的代码修复。真实未闭合的是上面的全局聚合、共享参数/多模态接入和 HIA runtime 门；保留负结果与历史协议，继续阅读尚无覆盖的核心调用链和实质研究原件。没有把目录扫描、字节封存或计数增加当作全仓语义审查完成。
