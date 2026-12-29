# Joint raw-gain 因果读回器独立源码审阅

## 结论

**SOURCE-ONLY ADMIT，限定于本版声明的保存字节因果关联。** 对消费者 MF `4fb93f24312280706de0d0bd38b739a01cbdd7e8b4101dab5fbabf84ca7ef5e1`，未发现新增 readout PB / center-forward / probe / reverse / directional 接线的确定实现阻断。这个结论允许根继续其独立只读实际，不表示已经执行 reader、实际归档通过或数值导数被重新证明。

本次全读五个消费者 source 模块、安装器及原 reader 的完整差分；由当前全文加逐字差分覆盖原 before reader。20 个 MF 成员全部核字节/SHA，21 成员源码 ZIP 全成员 CRC/EOF/原字核同；7 个 Python 仅 AST/compile-only。四份继承活动文件与生产者原字相同，生产者 MF 仍为 `9159d14f07ed49e988f6ae9b8c3a684fe4da53c3e07be16b95aae18858f6d5ff`。另全文读生产者 primitive、probe、parent、experiment、directions、retention、h2_calls；typed/RetainedView/normal 只在报告列明的相关接口范围读。所有实际 read/compare/helper、模型、VJP、FD、H、Git/ref 调用均为零。

## 新增门足以证明的传递关系

1. **两次 readout PB 是原命名调用，而非汇总推断。** 全部 retained labels 必须恰有两个 request、两个 return；`center_row0` 与 `center_row1` 各唯一。每个中心 reverse request 之后有四个按 mode 区分的 candidate PB request/return，均先于该行唯一 readout PB。非中心 case 不得带 reverse ACK。
2. **中心 forward 与 probe 完整同源。** 最终 center case 与原 complete-case 返回全字相等；两行 forward/reverse ACK 核全部字段、sequence、entry SHA、run identity、phase、representation、label。forward 的实际 owner/parent/cache/state 身份和 gain/duration 与原输入连接；probe 的完整 tape 与该 complete forward 全字比较，而不是只比较 identity 字符串。
3. **0.5 与三类 cotangent 不混线。** 原 probe request 必须只有 `(packet, tape)` 与 `seed`，seed 为 binary64 精确 `000000000000e03f`。probe return 保存同字 seed/value。`output_bar` 与 `raw_bar` 各为四个明确 F64 block；`state_bar` 有四个完整状态域。它们分别与实际 reverse request 同类型、形状、全部原字节比较，不能把 post-activation bar 当作 already-raw bar。
4. **readout 输入和返回对上真实 reverse。** 原 readout tape 与当前 parent.composed.readout_tape 全字比较；真实 `(1,16)` feature seed 与 complete reverse.feature_bar 原字相等；readout 的完整 fixed-weight diagnostic 与 reverse 对应字段相等。parent physical 返回各域也核精确形状/类型。该层不重新计算 feature 累加或 state carry 加法。
5. **directional request 接收真实 center reverse。** 请求中的完整 reverse、原固定 directions、整数 row index 分别核对；相应返回必须是 generator/gain/physical/raw 四个浮点字段，原字已由完整 typed 图保存。它不重新求四个方向内积。

生产者实际调用顺序与新 gate 一致：`actual_forward_inputs` → complete forward → probe request/return → reverse request → 四个 candidate PB → 唯一 readout PB → complete reverse → directional request/return → complete center case。`gain.complete_case.return` 在完成 row1 后保留，所以新 gate 将唯一 center-case 定位到 `center_row1` 是有真实调用来源的要求。

## 类型、别名和保全

`exact_words` 保留 bool/int 区别、Python float 全8字节（含 signed zero）、NumPy scalar dtype/原字、array dtype/shape/C-F顺序/全部字节以及 tuple/list/dict 的局部双向别名拓扑。它不以 NumPy 数值相等代替原字，也不将不同 logical array node 因 CAS 共享字节而合并。`GraphView.materialize` 的原 inert dataclass 仍带 `__retained_class__` 字段，完整类型门来自原 registry/graph 验证；新比较保持该字段。

新增对象只在继承 reader 的原完整遍历中保留。没有新增第二轮大图重建，没有调用 `admitted_classes`/`restore_live`，没有恢复模型 live object。NumPy只用于 inert 类型、数组形状/布局及字节访问。每次比较节点/访问/depth 上限明确；32,768-node 小投影门仍在，不以本修订放宽旧 large-graph 门。

`causal.verify` 在失败时保留已完成 checks、当前边、两行定位和已有比较统计，原异常继续传播。主 reader 的最终 success 还必须合取原 normal 全两流、源包、完整 archive/disk/CAS/typed 图、原 RESULT/工作计数/FD 原返回、PROCESS/source-before-after 和新 causal report。关闭采用原绝对300秒 alarm 的不可捕获 `_exit(124)`；正常结束也不取消 timer 后执行大型 finalizer。源码安装器只 create-only 全字安装与 AST，不导入候选。3GiB/240–270 CPU/300 wall 是上界，不构成本次未执行的峰值或耗时保证。

## 必须保留的限制

本版证明的是**原返回确实被送入指定请求、以及原值被送入相应返回字段**。它有意不重算 probe 导数、四个 candidate feature-bar 之和、readout-state 与 state-bar 的相加、directional dot 或 FD。有关 `cache_pullback_applied_once` 等 flag 只是范围附注；真正的两次调用由标签及顺序门给出。

还有一条未新增的边应在最终报告中明确：本 reader 没有将两行 directional 返回的四个标量再求和并与四份 `gain.fixed_fd.*.request` 的 analytic 参数逐字连接。继承层核的是原 FD return 与最终公共结果一致且 passed；新层核的是 directional request 真实消费 center reverse。不能据本版宣称整个 FD 聚合参数链也已独立逐边认证。如果根未来要求这条更强链，应另版增加保存请求/普通保存值求和门，不能把它追记为当前已审范围。该缺口不阻断本次明示的 readout/center/probe/reverse/directional-input 关联任务。

本包不评价 hard utility、训练收益、自然泛化或任意状态导数。其实际 normal 与完整 causal report 尚须由根唯一执行并核验；本次没有读取目标正文或进行科学重放。
