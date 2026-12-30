# Fresh v1r1：三个终末字段的精确可逆表示

本后继只关闭原 89d4 的 FG-B01 与 FG-B02，并建立独立的 profile、key、source、输出和正式 normal。原 89d4、217ade、bfd325、7787、e322 与数学 2b573 全部保持原字。原 89d4 没有实际执行，其状态是存在已知源码阻断而未派发；不能把本修复记成对实际失败的重跑。

## 原缺口与本次改动

`ds_exposure.record` 的 `portfolio` 为四个 Fraction，`fixed_external_mu` 为两个 Fraction。它进入 typed retained endpoint 后，又原样进入 producer 的独立 RESULT。该 writer 使用无 default 的标准 JSON，因此会拒绝该对象。独立 reader 还在自己的 RESULT 中放入两个含同样 Fraction 的 row bridge.record，形成第二条确定失败链。

新增 `source/fg_result_wire.py` 只编码 producer RESULT 的 `dynamic_dual_endpoint.root_exposure`。新增 `saved/fgr_result_wire.py` 独立解码这一字段，再独立编码 reader RESULT 的两个 `root_exposure.row_bridges[i].record`。两模块不互相导入，也不使用通用递归 tagged-object 编码。

每个 wire 的外层恰为 `schema` 和 `record`。内层保留原 record 的全部十个字段。六个 Fraction 各写为严格整数 `numerator`、`denominator`；`portfolio`、`fixed_external_mu` 和固定 `continuation_actions` 的 tuple 位置用 schema 明确规定的 JSON list 表示。原 input 的完整字段、参数来源 SHA、作用域和未资格化标志全部保留。没有删除或字符串化数值。

## 双向精确性及拒绝域

合法原 input 的分母是 16 至 2²⁰ 的 2 次幂，每个分量至少 1/16，且四个分量之和为 1。化为 Fraction 后，分子、分母均为不超过 2²⁰ 的正整数，分母仍是 2 的幂，且互素。固定 μ 的两个分量都是 1/2。因此六个位置均有唯一约分整数对。

producer 要求严格 Fraction 类型以及原 input、来源 SHA、固定动作和全部作用域字段相等，才编码这些整数对。saved decoder 要求精确键集、list 长度 4/2、严格 int（bool 不算）、正分母、有限 2 次幂及 gcd=1，再构造相同 Fraction。随后整个恢复的 typed record 必须等于原独立 `dsr_exposure.expected_record(input)`。因此对于原合同内的每个记录 r，`decode(encode(r))=r`；不存在 float 舍入或宽泛类型降级。

未知 schema、额外字段、缺失字段、字符串整数、bool、float、未约分整数对、非二进制分母、错误 μ、错误动作、错误 input identity 均被拒绝。所有未转换字段来自已严格核验的固定 input 和有限常量；它们本来就是 JSON 原生类型。producer 还对单条 wire 设 16 KiB 的纯元数据大小门；这不是增大原文件或总量资源帽。

## 原完整来源关系仍在

1. `ds_endpoint` 本身一个字不改，`ds.complete_dual_endpoint` 仍保存完整 typed root record 和原 ACK。
2. `ds_experiment` 创建新 endpoint 字典，只替换独立 RESULT 中该字段；不修改原 endpoint 对象。`dynamic_dual_endpoint_receipt` 原样保留。
3. `dsr_pipeline` 对独立 RESULT 做局部恢复，然后仍与全部 typed endpoint 比较，并核同一条 `ds.complete_dual_endpoint` 的精确 ACK。
4. `ds.complete_loaded_result` 保留同一 JSON-safe RESULT；reader 原 whole-result join 保留。decoder 不原位修改解析后的 RESULT。
5. 两个 reader row bridge 保留原 path_sequence、following/root 计数、keep_live 和未资格化标志；仅把已经独立核过的 record 转为相同固定 wire。其输入、物理路径和完整 ACK 的原验证不变。

## 其余差异及执行边界

新 identity 为 `ndu.root-exposure.fresh-conditional-gradient.v1r1`，key 为 `ndu-root-exposure-fresh-gradient-29c21622-v1r1`。全部 installer、metadata、producer、saved normal 和 source-before/after 使用新身份。存储格式与数学 profile 沿用原语义；不会以新运行 identity 冒充旧数学来源。

另一处非功能勘误只把 saved metadata 报错文字中的 “six root flags” 改为 “seven root flags”；实际七个 flag 的集合与门不变。

原完整 forward、固定策略、16 tick、VJP/JVP、全部模型与 native 调用、目标/费用/固定 μ、经验误差门和 HOLD、资源数值均不改。新增的操作只是三个指定字段的有限元数据验证和表示变换，不新增模型、物理、codec、风险求值、求根或参数更新。数学依赖的全部 82 个文件须逐字等于 2b573。

本次只做 source/AST/字节/元数据核验。没有执行本包的 encoder、decoder、reader、数学或科学函数；双向精确性由固定 schema 和 Fraction 的唯一约分表示逐项论证。runtime 同行对原 89d4 的审阅不能自动作为本后继的独立 peer；新 root review 和 actual 全部仍待填。所有入口维持 create-only 与原有限时钟，不能自动派发。
