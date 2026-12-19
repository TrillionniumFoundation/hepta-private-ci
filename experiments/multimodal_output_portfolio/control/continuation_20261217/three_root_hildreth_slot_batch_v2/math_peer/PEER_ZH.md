# 批 slot Hildreth V2：独立数学与实际接线审阅

## 结论与范围

结论：最终准备包 `35bc85aaa2d1aa814b7e2834cca14f8d9bef1257` 在本数学/model/新增接线范围未发现静态阻断。作者已采纳两项计量口径收窄，没有据此改动冻结模型。
模型 `9c47234440eebd7d399b041f74fb47a5571bd6a1` 的741行/39,375B已全文读取；SHA256为 `518debc6cb7ae2c087b563b62e8630a07687d305c31d821968711053c7d57292`。
相对已审 `b004898b17f7009d9dc299ac0dde498530b3bf6e` 的六处唯一替换 `089e97ffd743114d636017fd1e9736cc652baab9`，正向和反向均恢复完整原字。
本审同时读取 worker `a7e901fa7fa4546aee798c36ef16d050a97bdc60` 的新调用/计数/接受接线，以及 parent `ae470c33d31e04f5cfa6350786b864bd8752cba7` 的完整 `inspect_root_repairs`；不重复声称其余原生命周期已在本轮重新全文审阅。
没有执行 Python、AST、import、模型、求解器、微例、H进程、tree或ref；数学意见不等于实际速度、数值成功或资源准入结果。

## 1. 每个 slot 的依赖关系与交换条件

固定 post-soft 根特征、目标前缀合法菜单和近邻 partner。位置 p 的生成状态是 `(W_p,v_p,lambda_p)`：该位置的257个仿射行、box法向残差及全部视图/竞争者共享乘子。
约束法向仅在同一位置的 target 行为 +z、rival 行为 −z；新 `indexed[position][target]` 保证 reciprocal partner 也在该位置，并保留距离、group索引并列规则。
因此该 group 的选 rival、NNQP/单坐标、两行 box 更新仅作用上述本 slot 状态。不同 slot 的完整映射在精确实数中可交换；旧 position→view、新 view→position 保持每 slot 内相同 view 顺序。
通过交换相邻的不同 slot 映射，可逐 sweep 证明完整精确实数状态相同。此结论需要冻结 features，不能用于边更新边重新计算反馈特征的另一算法。
本轮不存在 generation 阶段的跨 slot 球投影；合并 R8 在末尾独立验收，所以不破坏上述生成映射分解。
预算退出的全局前缀可能不同，F64 `bmm`、归约和缓存 Gram 也可能改变舍入及后续选择；源码明确 `cross_slot_F64_bitidentical_claimed=false`，没有同字等价承诺。

## 2. 共享乘子、box残差及向下修正

写 D=W−S、b=margin−AS，则不变式为 D+v=Aᵀlambda。pair的Gram对角为2||z||²，交叉为−2zᵀz₂。
`deficit+G*old_lambda` 等于 b_J−A_J(D−A_Jᵀlambda_J)，所以仍是固定其余乘子/残差时的二变量非负二次子问题。
NNQP helper逐字不变：在有效SPD域比较原点、两边、内点及旧点；归一行列式不大于2^-40等数值退化只回退单坐标，不能解释为不可行。
`lambda'=max(0,lambda+deficit/(2||z||²))` 保留负deficit时活跃非pair乘子的下降。所有合法竞争者仍参与最大投影残差选择；活跃用绝对deficit，不活跃用正部，最小token并列。
取 delta=A_Jᵀ(new−old)，两行按 `clip(W+v±delta,−4,4)` 后保存未裁剪值减新值。于是新的 D'+v'=Aᵀlambda'；不是丢弃法向残差的反复直接裁剪。
dense lambda 的0对应旧dict无支持项。first和partner只会更新合法/互反合法项；缺partner的safe_id=0仅统一读取，不参与写入。

## 3. 批量索引与最后实际验收

每波通过唯一position断言，且target不在rival集合。故first/paired lambda写入、两行参数及残差写入均不与另一个波内更新别名。
partner共享本slot的其他view乘子，但该波无另一个同slot group，因此统一读取旧乘子/分数不会漏掉本该先发生的同slot更新。
最终仍逐group重建全部正乘子 Aᵀlambda，核支持数、有限数及漂移，再生成 `clip(S+rebuilt)`。漂移阈值与浮点dual point属于一致性诊断，不是严格可复放的最优性或不可行性界；lambda仍只保存hash。
`stationary_complete_sweep` 在有限精度下也不是KKT证明。固定64扫完成、数值退化或短预算都没有被提升为QP全局最小编辑。
从combined参数构造到return的原验收正文逐字不变：25槽合并的整数F32 R8平方范数、盒、全部尾槽/非text参数不变、根特征同字、24个实际F32全头、66027合法margin与target-free UTF8目标逐字。
只有该整套门通过才安装trial。真实完整树CE与四模态B仍在原worker独立计算；根修复没有替代它们，也没有增加评估选参或树次数。

## 4. 计量、前缀及退出语义

64扫上界为1536波、23616组、4225728合法竞争比较；评分实际计算整257行，另记6069312个score words，不把非法辅助分数当新增合法约束。
dense存储是369×257=94833个F64单元；Gram缓存为24个对角+276个交叉=300次setup点积。该计数不包含重构的center点积、所有浮点操作或Torch内存。
`active_multiplier_peak` 是count_multiplier按每个update first/paired顺序得到的逻辑支持计数峰值，不是两批张量赋值之间的实际瞬时非零峰值；最终active与重构支持全等，固定dense容量和47232支持上界另核。
batch_calls在bmm前增加，scored在有限完整评分后增加，故最多相差1。groups/constraints一次记录整波，NNQP或box非有限退出可能已经评分该波但尚未写入。
parent按scored=24w+t重算 n=369w+sum(batch_sizes[:t])、constraints=179n−scored，按calls另重算score_words，并逐slot核已评分view前缀。计数不再误用旧position-major前缀。
stage明分setup、sweeps、reconstruction、completed_reconstruction；setup未完成的时长仍为None，不能填0。已完成重构后若最终stop命中，仍返回soft。
4CPU/8wall取时从函数开头，覆盖setup、波次及重构；检查是协作式，单个有限native调用或波内循环可以跨过阈值。它不是硬抢占或保证每轮完成的时限。
有限预算/非有限/漂移返回None，caller保原soft提案；外层check及非预定错误仍传播原失败。总repair成本另包括前后实际probe、复制和最终验收，且是worker总成本的子集，不相加重复计费。

## 5. 尚须遵守的实证边界

原NNQP helper、NeuralMedia全类、soft proposal与实际F32门均未改变；本增量改变执行组织和诊断，实际性能须由新正常attempt观察。
完整训练实际原件、candidate/parent终态、是否成功修复、CE/B接受、CPU/RSS/墙钟均不得由本静态意见预填。
ROOT已报告的旧Hildreth V1的16次solver_cpu_budget事实保留，本审未重新接收其全体实际原件；新批量方案可能减少解释器开销，但本审不承诺4CPU/8wall内完成或实际改进。

## 6. 最终合同、输出容量与 normal request

完整方法/合同 `3396a2428935fc53e216cd761dd78c54490df9cb` 的34行、预算 `91a7080ba9452aea97008c2fac8fc10c9e2c6b25`、RUN/source闭包与prepared PROCESS已读；上述逻辑支持峰值和setup-only点积范围已明确写入。
worker11替换与parent16替换也正逆恢复完整前像；本审仅新增接线及其上下文语义，不替代repo对其余生命周期/materializer整包的独立资源审阅。
独立保守JSON联合形状覆盖全部116个repair字段、48个probe、25槽、16原gradient及两checkpoint SHA，紧凑编码含LF为29,165B，低于32,768B，余3,603B。其互斥分支同时计入，不是实际结果，也不保证异常时完整出版。
原485件child上限总100,104,332B，加524,288B parent reserve得100,628,620B，距96MiB余34,676B；本包没有提高单件/总输出门，实际文件大小仍unknown。
PROCESS `9ddbbeaf91ba41cb2e17b43219d5befd8e1b1d41` 绑定新parent与RUN实际SHA、独立slot-batch-v2目录/key；600外层/576共享child截止、480/481 CPU、1GiB/100%CPU/nice15未改。prepared请求不是已获实际资源或已启动。
本审51项纯文本/身份/JSON容量与人工代数检查；作者250核和ROOT后续实际结果不计作本审新执行。完整model与11/16差分已核，18项既有materializer原件未在本轮重收。
