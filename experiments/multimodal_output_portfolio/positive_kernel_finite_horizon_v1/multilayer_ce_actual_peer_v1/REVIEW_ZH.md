# 多层 action-CE 六组实际资格的独立只读复核

## 结论与范围

本次独立只读 V2 验收通过，共 4,035 项检查。原唯一资格执行保持 exit 0；没有重新调用组合器、区间 exp/log、CE、有限 oracle、模型、native、目标或远端任务。完整读取原 414 成员归档、384 份 typed 请求/返回/异常原件及 17 次 DAG 请求。没有在所审实际资格范围发现确定阻断。

这项结论限定于原固定六组输入、保存的精确有理数/区间返回以及既定失败合同。它不证明实际 B2/N7 的局部误差已取得，不把条件共同域当作已验证的实际共同域，不证明整个 IEEE 运算图，也不声称共享神经网络达到全局最优。

## 原执行和独立读取的身份

原目录为 `runtime_hia_multilayer_ce_qualification_v1`。原 `ACTUAL.original.zip` 为 279,539 B，SHA256 `6eb7f0481db6d64a62a79681e78b0ace54640fa282c23d552e7b3eab2b9a0a80`。本次逐成员核实完整 SHA256、CRC、EOF 与原盘字节相同；16 个源清单成员与实际保存的前后快照匹配。源清单 SHA256 为 `115b6473b5d26066de4037aef5b8b79431e973e1a3879da4ccceab32d2582dde`。

原 child wall 为 8.2745912950013 s（归档前），wrapper 总 wall 为 8.425926465000884 s；child user/system 为 4.047664/0.45628399999999997 s，最大 RSS 为 17,280 KiB。原 stdout/stderr 为 56/0 B。独立读取 V2 的工具返回 exit 0，wall 0.470103374 s；该时间不是原资格成本。

| 原始计数 | 请求 | 正常返回 | 预期异常 |
|---|---:|---:|---:|
| action_errors | 28 | 28 | 0 |
| graph.compose | 17 | 12 | 5 |
| finite_model | 4 | 4 | 0 |
| log_point | 3 | 3 | 0 |
| action_ce_intervals | 18 | 18 | 0 |
| logsumexp_enclosure | 122 | 121 | 1 |
| 合计 | 192 | 186 | 6 |

六组共保存 384 份 typed 原件、473 个 journal event、77 个原资格断言。六个异常是五次 DAG 异常加一次嵌套原语异常；不是六次独立失败实验。17 个 DAG 的全部输入与冻结 INPUTS 中的图逐型比较，整数零没有被暗改成 Fraction 零。

## 六组结果的实际语义

### Q01：raw 负差不截零

保存的 normalized optimal/policy 均为 5/8；raw policy 为 7/8，因此 comparator−raw-policy 精确为 −1/4。该负值和区间完整保留，raw 模式没有伪置 normalized regret 上界。它是非归一 log-word 质量偏移造成的比较差，不能解释为 normalized 策略的负 regret。

### Q02：Stop 支持不等于 Stop 菜单

固定策略只支持 Stop，而允许比较的菜单仍含 continuation。保存的 optimal 为 5/8、policy 为 1/8，机会损失为 1/2；`only_stop_comparator` 为 false。停止策略只切断自身未来传播，不能同时删去比较器可选 continuation 的机会成本。

### Q03：不均匀子偏移先经过非线性

规范化子值 (1/4,1/4) 的父值为 1/32；raw 子值 (3/8,1/8) 的父值为 5/128。两子偏移之和为零，但父差仍为 −1/128。保存的有限算子是 `T(x,y)=(x*x+y*y)/4`，在 [0,1/2]² 的 sup 范数 Lipschitz 上界为 1/2；它不是物理 cubic C0。原父值、子偏移与父误差包络相互一致，未把零平均偏移移出非线性父节点。

### Q04：六/七 context 端点分片

2、6、7 个等 context 的规范化值均为 1/4，差为零、M 为零，context 没有额外 control gamma。2-context 使用一个 CE 及其四个嵌套 LSE；6/7-context 对四种 LSE 参数分别使用 5+1 或 5+2 叶分片和端点父调用，共各 16 次直接 LSE。独立读取核实父输入就是保存叶下界/上界，未使用中点代替区间。raw 7-context 的差为 log(7)/4，保存有理端点宽度小于 2^-80；负 raw policy 值被合法保留。

### Q05：本层共同费与未来绝对误差

同一个真实本层费用在同位置比较差中消去；它的不确定性仍进入子值绝对包络，并经父算子传播。保存 true fee 3/16 时，child 为 5/16、parent 为 5/32。子 fee 误差 1/16 乘父灵敏度 1/2 后得到 1/32 的 action error。另一个当前费例的 optimal/policy 为 9/16 与 1/16，差仍为 1/2；绝对误差与 context 双侧包围仍在，没有把局部消去误当成整棵图的现金平移。

### Q06：异常发生前的完整前缀保留

七 context 的第二分片 span 为 65，触发既定 64 门。首个五项 LSE 的完整正常返回在 event 440，第二分片 request 在 441、异常在 442，DAG 异常在 443；成功前缀先于下一请求保全。DAG 异常保留七个已完成 terminal 节点。其余拒绝覆盖前向引用、额外字段、非 Fraction 输入及未使用节点。最后一种在三个节点、一个 CE 与四个嵌套 LSE 已完成后才拒绝；这些返回均没有被失败清理抹去。

## 完整读取与复核方式

全文语义阅读包括 `source/backend_adapter.py`、`source/typed_journal.py`、`source/qualify.py`、`source/run_once.py`、`source/cases.py`、`source/finite_oracles.py`、`vendor/source/raw_ce_composition.py`、`vendor/source/load_frozen_backends.py`、`vendor/dependencies/action_ce_error_bounds.py` 与 `vendor/dependencies/action_ce_intervals.py`。同时读取协议、完整固定图输入与计数合同。16 个 manifest 成员均核身份；未将仅核身份的 `prepare_source_only.py` 等元数据宣称为本次全文语义审阅。

独立 reader 只构造 inert 类型表示；不导入保存图中的类、不执行候选模块。384 个 typed JSON 全量解码并核规范 Fraction、类型/字段、计数与字节身份；192 个请求及各返回/异常逐一配对。所有 CE 的四个嵌套 LSE 与对应内嵌返回逐字值核对；122 个 LSE 请求均核保存参数、返回或异常及层次关系。算术只涉及已保存有理数的和、差、乘、除及端点次序，不重新计算 exp、log、CE、DAG 或 finite oracle。

Q04 的 log_point 是不同的原调用入口，但仍复用同一严格区间数学依赖，不能称为独立 transcendental 实现证明。原资格中的对象复用 `is` 断言属于原运行观测；序列化之后只能独立验证值相等、原调用次数与该已保存断言，不能从反序列化对象重新证明原进程内 alias 身份。

## 独立读取器自身的失败与修订

只读 V1 完成 3,841 项检查后，错误地尝试将 INPUTS 顶层说明字符串 `q:canonical_numerator/...` 也作 Fraction 解码，因而失败。该失败发生在独立 reader，不在原资格执行。原 `FAILURE.original.json`、完整 stdout/stderr、工具执行观察及三份原 reader 源全部保留。

另保存 V2 准备时一次相对路径元数据读取错误。它没有启动候选或实际 reader。最终 V2 只改为解码 `INPUTS.graphs`，并调整独立目录中的源路径；未改门限、候选、输入、原返回或原资格状态。三份精确 patch、REVISION 与实际只读 exit 0 原件均在 `readonly_v2`。最终 4,035 项通过包含全部 V1 范围及后续语义门。

## 使用交接

`readonly_v2/RESULT.json` 是本独立验收总结果；`ORIGINAL_CHAIN.json` 给全归档/源/实际进程身份；`TYPED_JOURNAL_REVIEW.json` 给完整 typed 与调用索引；`SEVENTEEN_DAG_REVIEW.json` 给全部 DAG 返回/异常摘要；`SAVED_VALUE_SEMANTICS.json` 给已保存分数的有理解析结论。`HANDOFF.json`、`INDEX.json` 与独立交付归档只组织现有原件，均不改变原科学来源。
