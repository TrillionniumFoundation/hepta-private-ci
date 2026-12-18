# 真实连续路径：schema 修正版实际结果

科学源94a5bdc0cd7b7af89025f4ab76196806d8e3ea0f，请求d4a8fda53e2ab68bfc1f1209e422ea01eb52e8be，根执行准备7ade156302158882f5a30cd241d49330f10af169。唯一原生job为1a2892cd693-774e-54f8，request digest为1e64e1bce5f8a4fd299e8f1203d3b02a723569148646a41b6478d61e75e47e07；没有重放旧key。

## 实际闭合

模型加载前，DATA_ADMISSION实际核验原12个cohort的24个k1/k7 NPZ，通过冻结manifest、flat摘要、NPZ metadata、float32形状和state/clock/budget/context/noise身份。此时Torch未导入、模型未加载、decoder调用0。随后从原noise/k0建立inherited0、cap16、reserve2的同一owner，执行固定连续路径：

| 操作 | 新调用 | 累计entered/completed | 剩余 | revision | 状态 |
|---|---:|---:|---:|---:|---|
| 初始noise/k0 | 0 | 0/0 | 16 | 0 | open |
| continue到k1 | 2 | 2/2 | 14 | 2 | open |
| 恢复新cursor并附着同owner | 0 | 2/2 | 14 | 2 | open |
| continue六步到k7 | 12 | 14/14 | 2 | 4 | open |
| paid FINISH到u1 | 2 | 16/16 | 0 | 6 | closed |

三条decoder route与owner入口/完成计数一致。六个旧revision、别名、储备透支、关闭后调用或重分配请求，均在新增模型调用前拒绝。没有重复分配预算或把历史prefix作为本次新计算。

独立NumPy进程实际完成12/12组audit，无模型调用。它核对原prefix数组、同owner修订链、完整前16条decoder trace、两分支37层整数MAC、原k7 FINISH端点、零调用拒绝、原75个模型张量/forward/RNG。新k1/k7完整NPZ字节与原参考相等；终端对齐原k7 paid FINISH而非完整25步端点。三数组均有限，prefix形状[8,1,768]、终端[8,768]，均float32。具体SHA在RETRIEVAL_AUDIT及AUDIT原件。

## 真实费用、资源和旧失败

本次16 batch NFE、128 sample NFE、576次Linear层调用、8,782,872,576 MAC。MAC仅计执行的Linear层。科学源wall21.372793468646705秒、CPU18.409420167秒、peak RSS717,787,136字节；SCIENCE子阶段22.23807179601863秒，独立AUDIT0.3202867629006505秒，outer22.62113904999569秒。SCIENCE实际UTC为2026-12-18 12:42:31.887211至12:42:54.125273，AUDIT截至12:42:54.449014。两个阶段exit0、无timeout；原生终态succeeded，输出完整且durable。源及原参考前后完全相同。

旧科学v1独立执行v2的失败保持在60fe12c5643b9b25c54468599022e7ddbcc72f7f：已付2 batch、16 sample、1,097,859,072 MAC，failed owner没有恢复或退款。本continuation系列已知新增为18 batch、144 sample、9,880,731,648 MAC，即旧失败2加本次成功16。原更早launch历史仍unknown、未来已fenced，不能记成0，也不能把18当成包含未知历史的精确总量。其他实验成本另列。

## 原件保全和范围

results_v1保留RESULT、AUDIT/AUDIT_CASES、DATA_ADMISSION、完整账本/模型绑定、OUTPUTS、两个cursor NPZ、两个owner checkpoint和三事务阶段。execution_v1保留START/END/SOURCE_BINDING/环境准入、两阶段dispatch/raw stdout/stderr、原生start/status/read、外层日志及取回记录。共24件实际远端非源原件全部取回；独立逐文件验证长度/SHA256/Git blob。

取回过程中两次SSH connection closed原样保留；仅继续同一已完成job的原文件，OUTPUTS第二块绑定第一块version。没有重新运行模型或audit。RETRIEVAL_AUDIT只读这些实际保存字节，不执行生成源码。

本次闭合真实continue→恢复cursor→continue→paid FINISH的同owner接口及旧schema缺陷。动作在观察前固定，没有target/未来质量选择；不证明NDU策略学习、最优性、同时多路配置、backbone训练或最终媒体质量。HIA接线和学习策略需后续各自冻结及实际证据。
