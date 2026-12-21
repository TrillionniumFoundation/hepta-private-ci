# 新局部菜单：有限资格预声明

SOURCE ONLY。此处是新的资格计划，不是运行结果。实现候选、原源、运行器、环境身份和此计划必须完整审阅/冻结/预发布，获得独立唯一执行授权后才可运行。当前没有执行 Torch、原 `_sample` 或任何新案例；没有加载真实权重、数据或训练。

## 固定计划

16 次候选 `_sample` 调用；预期 30 次 Spy forward，硬上限 40。每次 forward 的张量上限为 batch 2 × sequence 6 × vocab 3，CPU F64 固定 logits，无训练参数。仍用已观察 Python 3.14.4 / Torch 2.14.0+cpu 环境，运行前后重新核对原环境绑定的明确依赖，不宣称完整 OS 闭包。

每例 prompt 长度 1、值全 0，mask_id=2；默认 logits 为 `[-2,3,-7]`，恒选 token 1。第 13 例为 `[-6,-3,4]`，恒选 MASK。所有例 temperature=0、top-p/top-k=None、eps=1e-3、CFG=0、penalties=1、return_history=True。BOA=151684 仅由假 embedding 无查表接受。

`CASES.json` 给出全部 16 例的固定参数和预期 forward。prefill 是初始化 token hook 的显式 fixture，之后 hooks 只观察。原固定 9 例不会重跑；旧 case 1/2/3 的保存原件作为兼容对照，分别对应新计划的 L01/L02/L03。使用这些三例各自原种子，其余例也固定种子而不按结果重选。

| 新例 | 核查目标 | 预期 forward | 结束状态 |
|---|---|---:|---|
| L01 | entropy 单块旧有效基线 | 2 | COMPLETE |
| L02 | maskgit_plus 单块旧有效基线 | 2 | COMPLETE |
| L03 | origin 仍在首块全局填完 | 1 | COMPLETE |
| L04 | entropy batch 2，逐行配额 | 2 | COMPLETE |
| L05 | maskgit_plus batch 2，逐行配额 | 2 | COMPLETE |
| L06 | entropy BOA，空块不写，末物理块仍覆盖 | 4 | COMPLETE |
| L07 | maskgit_plus BOA，同上 | 4 | COMPLETE |
| L08 | 第 0 行已全完成，第 1 行仍需生成 | 2 | COMPLETE |
| L09 | 两行各有不同的已填位置，块宽 1 | 2 | COMPLETE |
| L10 | 开始时首块已空，尾块需执行 | 3 | COMPLETE |
| L11 | entropy，alg_temp=0.5，仅局部合法抽位 | 2 | COMPLETE |
| L12 | maskgit_plus，alg_temp=0.5，同上 | 2 | COMPLETE |
| L13 | 永远预测 MASK，保留未完成 | 2 | INCOMPLETE |
| L14 | step_ratio=0，保留零执行 | 0 | INCOMPLETE |
| L15 | 正 total_steps=1，但两个块的整数步数均为 0 | 0 | INCOMPLETE |
| L16 | 两行全部预填，零执行 | 0 | COMPLETE |

总计 13 COMPLETE、3 INCOMPLETE。每例调用一次纯完成分类和一次 require_complete：应有 13 次返回及 3 次明确 IncompleteCanvasError。分类和错误不触发额外 forward。它们只检查 MASK 完成状态，不验证实际多模态 decoder 或质量。

## 验收必须观察真实轨迹

每次候选调用均保存 seed、初末完整 RNG、所有实际 forward 的 canvas/logits、全部候选 proposal/confidence、块/iteration、每次选中的行/位置/配额、初始预填及最终 payload。未来 harness 可以用只读 Python frame 观察保存这些局部量；不得把观测值改写后送回算法。所有最初异常也先写完整记录，再判定，不重试。

对非 origin，每次变化必须属于该步前当前行的 E[b,j]；每行选位数等于 k，所有行的 k 不互相消耗；M=0 零写入。每块开始前已全部空，不能调用 forward；尾部物理块仍要被枚举。第 13 例允许“被选择但仍写 MASK”，因此变化数可以小于选位数，不能错误以 changed_positions 数替代 transfer 数。

对 origin，仅验证原全局合同和旧 case 3 的保存轨迹；不应用块内断言。L01/L02/L03 与旧保存原件比较所有共同字段：canvas、logits、proposal/confidence、输出/history、RNG、实际 forward 和 helper 次数。允许来源文件名和新 case 标识不同；不排除任何数值字段。其它案例不把原错误路径当成全域等价目标；并列 top-k 的选位不预设具体索引。

记录完整成本：Spy forward、helper 调用、候选 token 数、位置抽样次数和被丢弃的 proposal；不把仅交付位置数当成生成调用数。不运行计时对比，也不将任何 forward 数变化称为模型加速。没有第二轮训练/调参或新数据验证。

## 必须补齐的执行入口

此批只交最小 patch、字节投影器、纯完成分类和固定资格计划。新的可执行 Spy/保存 checker/Owner 外层仍需实现并单独静态审阅；不能直接把原 9 例驱动器的 14/25 计数门改写成一次“重试”。资格入口在 Torch import 前检查整个新 source freeze、真实发布回读收据、原源和旧保存原件。外层新目录、新稳定 key，内部 180 秒、H 300 秒；真实 wait/输出闭合/ECHILD 与 H 实际终态同时成功才算新资格通过。任何首次失败保留并停。
