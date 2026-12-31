# 冷表核独立资格与同目标费用比较 V1

状态：源码冻结候选；0 candidate import / 0 graph function call / 0 scalar reference / 0 compile / 0 native / 0 model。需要 root 独立审阅本资格和最终格式化集成，再由唯一 runtime 执行门。原 cold core V1/V2、旧科学失败/负收益和所有旧核原字节保留。SCOPE_AND_COUNTER_ADDENDUM_V1_ZH.md 对原理论求交范围和原协议计数措辞作必要限定；无算法变化。

## 固定输入与独立参考

唯一新的科学入口 qualify_cold.py。72 次 probe 调用=原精确39有效+24拒绝、8新增冷表有效、原 actual-A 图有效一次。48有效没有执行到通过才换样；每输入恰一次，全部先执行并保存 input/stdout/stderr/receipt，再 seal 完整72原件，之后才 import tail_reference、解析旧数值输出。原图元数据及全部旧字节 hash 可在 seal 前读；它们不作为求解器 oracle。

原39的所有63输入 bytes 与 STRUCTURAL_PREFLIGHT.json 的已固定身份相等。旧6个 Python helpers 逐字复用，qualify_tail.py 仅复用 invoke 函数，不调用它的 main/source_identity；tail_codec 仅 encode/基础语法及在 seal 后解析原 A 输出。新输出必须由 cold_codec 核验，旧 codec 不接受它。旧核/旧模型/基线零重跑。

新增7个单 TAIL+不可达 padding 夹具：左外侧、右外侧、中央、精确节点、左未覆盖小段、固定余项门禁 profile、少于4个网格点。padding 只扩展数值扫描域，明确无真实服务且不可从初态到达。第8个三层共享表分支图完整12策略。新案例不得用416211工作阈值挑选。原 case_graphs/reference 中 λ=0用 Fraction 真正精确，非零 λ 用 Decimal100、固定80 Newton步/残差≤1e-85、比较余量1e-75；后者是独立数值风险检查，不是正式任意精度舍入定理。

精确全策略枚举总85；Decimal枚举原87+7单策略+12分支=106。原三 holding、原数学四模态满容量及 actual-A 用独立 DP，并逐节点/动作/TAIL和整个固定所选策略复核。实数根调用数按实际不同 RHS 记录，不强造固定数。所有高精参考行/全策略行和失败 partial 均留存。

## Rust 六项额外资格

仅在新 namespace 追加独立 tests 模块；原核文件不变。六项：完整 RHS 包围+负差商+首尾网格节点；宽区间 fallback 原标量结果一致且额外 lookup 计费；两次全新引擎分别冷付费、同引擎查询共用表；小 cap=500 在冷构造中触发 counter=501并保留尝试/None未完成；预取消第一 tick=1且无冷阶段；图盒裁剪不承诺包含不可能 Cartesian 极端但保留实际代表点。测试中的原标量 kernel 对照是新单元资格，不重跑原宏科学。

科学正确性门：48有效全部正常退出、无超时、DENY_ALL/所有摘要/顺序/计数严格相符；完整新 root gap≤1e-8，全部独立实数参考和所选策略包围成立；24坏输入全部明确拒绝、无 stdout 计划且留 final attempted tick；source/binary/旧输入/已 seal 原件前后不变。新 TABLE 与旧 NUMERIC 的成功恒等式、实际 cold_setup共享counter差、全图保守B、真实 binary64 K4余项上界由独立 codec 核。Six Rust tests 属 Cargo门；科学JSON不伪造测试执行。

## 不变资源与失败取证

每 probe 无参数，stdin≤2MiB、stdout≤8MiB、内部30s/1e7、root1e-8不变。科学 supervisor 预声明1CPU/512MiB/240s整树，Python入口自行读回单affinity与AS512MiB；native继承同进程组，由外层固定deadline终止整组。invoke的45s是每个异常外部等待上界，不增加内部30s。最终包装另审；当前没有实际资源/执行声明。失败后不重启科学、不提高任何门限，不回收已经消费工作。

输入、输出、退出码、超时、部分根/策略/比较记录先保留，record在断言前挂到report；每条执行/比较/拒绝journal flush+fsync。输出目录必须全新，任何原件不覆盖。外层资源中止时部分原件由wrapper在整组停止后封存；不能靠最终QUAL缺失掩盖失败。

## 三种结论分别报告

(1) 生成数值资格：相同完整图/所有合法动作、独立整策略区间及精度门；不要求与旧核逐位相同。
(2) 全setup声明目标：U=g(J-c0-W/1e10)，只用本次policy J和本次真实W。旧三holding的本次结果直接复用，不再调用，比较原已seal最优观察基线；actual-A图比较全部26个已实际固定基线。固定rho/lambda真实binary64给g'∈[1/(1+rho),1/(1+rho-lambda)]，按差符号给严格Fraction上下界。原A全setup负收益、旧三holding负结果全部保留。收益符号可负/未定，不作为资格门。
(3) 实际算法成本：每个本次native wall、总W、cold_work、lookup/fallback、原单次wall原值，和宿主source/input hash、构图/序列化、decode、离线reference时间分开。W不是CPU指令或全部规划成本，单次wall比不是重复基准；成功减少W也不等于净收益。

416211仅原四模态已观察声明价格阈值，0/0/199231仅旧三holding阈值，均不作输入选择或成功门。已观察基线是development，不能再称新heldout。所有比较复用原 decoder 输出和原费用证据，不发生新模型调用。即使新表选择路径与旧A相同，也只报告符号路径一致，不能冒称新tensor执行；若路径不同，旧A输出不能当本策略实际输出。旧BIND属于旧实际图；未来真实新controller须独立新identity并显式共同问题映射，不得伪造旧表/Binding。

## 精确调用与后继冻结

python -B qualify_cold.py --binary <new-retained-probe> --binary-sha256 <actual-new-built-sha> --freeze-sha256 <this-source-freeze-sha> --prior-root <original-holding-public> --actual-a-root <original-A-public> --baseline-root <original-fullsetup-baseline-public> --holding-seal-root <original-holding-threshold-v2> --output <new-output>

当前二进制身份待构建，不能使用旧 binary 冒充。最终格式化源码/完整crate继承身份、test/fix/example-build及实际binary保留身份由后继freeze绑定；不能先科学执行再补审。新核心仅增加test模块接线与格式化，任何实质更改先保留本版并重新审阅。
