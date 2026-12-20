# HIA 与 NDU 训练：当前主干与两个不同的接受条件

## 结论与审阅范围

HIA 对本项目有实际用途：固定控制核的直接机器码生成、有限语义验证、明确的调用与生命周期管理。但生成策略更新和编译优化必须保留不同的接受条件。新策略改善任务效用时可以改变输出；保持程序行为的编译等价证明不能充当这种学习更新的接受依据。

本轮正常 Git 观察固定到 Hepta `a2f95f599ef63ca19712b65aaefa7090a2e08391`、hepta-runtime `e6156de9569790e706d1af7c3b2158210ebee78f`；hepta-private-ci main 仍为 `009f20254945e6a3b7220c9f43a22a0522d35940`。这是各自当时的源码身份，不是部署升级声明。

先读 Library 当前 `Hepta_HIA_Architecture_Audit_20261218_ZH.md` version 6 的 1–240/780 行，以其 4fcb/e4f 阶段为上下文；随后独立查询主干、最近提交与净差分。Hepta 比该报告阶段领先3提交，43个净变化文件；Runtime领先1提交，10个净变化文件。只对下表五份最新合同全文阅读，未将差分清单冒称其余实现全文审计，也未重跑任何上游资格。

| 固定仓库/提交 | 全文合同 | Git blob |
| --- | --- | --- |
| Hepta a2f95f5 | `docs/HIA_AGENT_SCALAR_CALL_EXECUTION_V1.md` | e91792c3536ad24bd188f4168d23d1390a7306cc |
| Hepta a2f95f5 | `docs/HIA_SOURCE_U32_CALLS.md` | 78ddd991338c4141fb26c743b87d179f656e6817 |
| Hepta a2f95f5 | `docs/HIA_SOURCE_SCALAR_CALLS.md` | ec3fa4478c4cc64a50e3ad6d5c6fb25e76d84207 |
| Hepta a2f95f5 | `docs/HIA_SOURCE_SCALAR_CALLS_LOADED.md` | 746e2416eff868966258c4cf7b7e6a1ce143c064 |
| Runtime e6156de | `docs/HIA_EXPLICIT_PRODUCT_INTEGRATION.md` | 4d9d992a44f2117d31db33ccef4915b2657b73ac |

## 最新合同改变了什么

[scalar-call 合同](https://github.com/TrillionniumFoundation/Hepta/blob/a2f95f599ef63ca19712b65aaefa7090a2e08391/docs/HIA_AGENT_SCALAR_CALL_EXECUTION_V1.md)要求，在三个明确 checked execution 选择中，候选 Core 若不同于实际 baseline，evaluate/adopt 前必须有绑定这两个准确 Core 的 behavior_equivalence。把这个 claim 从 objective 中省略不能免除它。机器 refinement 比较一个 Core 与自己的机器映像，不会自动证明两个 Core 行为相同。

该直接 scalar-call 执行域是2–4个可达单块函数、无环调用、unsigned/bool、正常返回等明确有限条件。新 Core 等价方法只接既定纯 wrapping 域；checked 算术、资源、循环、递归等不因此自动进入这项等价检查。新的 source-u8/u32 supplied-byte profile 与该执行选择也不是同一个域。

[source-u32 合同](https://github.com/TrillionniumFoundation/Hepta/blob/a2f95f599ef63ca19712b65aaefa7090a2e08391/docs/HIA_SOURCE_U32_CALLS.md)新增的是明确选择下的零扩展、32位 wrapping add/sub 及相应原件验证；它的 supplied-byte 检查不执行生成程序，也不选择普通 Agent/MCP。不能把 wrapping u32 与本研究原 checked u64 风险质量运算直接互换。

[Runtime 产品合同](https://github.com/TrillionniumFoundation/hepta-runtime/blob/e6156de9569790e706d1af7c3b2158210ebee78f/docs/HIA_EXPLICIT_PRODUCT_INTEGRATION.md)仍固定 Hepta `0e494f6...` 的准确配对，分别验证 complete-pipeline 与 scalar-call 普通 MCP 链。它不自动采用更新的 a2f 源；新 workflow、源码控制或某个旧链 PASS 也不构成当前安装的更新资格。

## 数学上应当分开的对象

记生成器与反馈策略参数为 θ，输入/信息状态为 s，随机源为 ξ。实际 forward 为 F(s, θ, ξ)，完整效用为 J(θ)，其中费用、终止与多输出质量按同一合同计算。

编译器改变的是实现 p→p′。其目标是在所证明的全部合法输入域内保持 K_p′(s,θ,ξ)=K_p(s,θ,ξ)，然后在相同工作负载下比较完整执行成本。这里 θ 是该语义对象的参数，而非可以在证明中悄悄换掉的 baseline。

学习改变的是 θ→θ′。它通常希望 F(s,θ′,ξ) 与旧输出不同。接受条件来自共同冻结目标下的效用改善和实际成本。例如，明确以外层 `J−κ` 为比较目标，且两份政策的有效误差 e_old/e_new 与尚未计入评价值的新增更新费用 κ 已建立时，要求 `Jhat_new − Jhat_old − e_new − e_old − κ > 0`。若评价值已按同一合同包含全部相关费用，则这里取 κ=0，不能重复扣费。若费用是轨迹内随机量，应先进入共同收益或递归 driver，再评价完整目标；一般 NDU 并不自动满足“先算效用再减期望费用”的现金平移性质。时间、内存或货币成本进入效用时也必须使用预先声明的单位转换，不能拿一个观测秒数直接与无量纲效用相减。该条件不由程序行为等价、源码 hash 或一次编译成功推出。

若把两个不同的策略常量分别编译进 Core，再把它们送入要求保持 baseline 行为的 HIA 优化接口，那么“更好但输出不同”本来就不满足该接口。正确接线是 owner 记录新的策略/参数版本，在允许的参数化计算接口中传入新数据；编译优化只证明每个被接受的实现忠实执行其声明的计算语义。若现有 ABI 无法表示所需张量/参数，应先扩展并验证该明确计算域，不能改名为已支持。

这只是架构上的职责分离。当前有限 scalar-call/source profile 不由此获得高维动态参数、浮点张量、自动微分或 GPU 支持；本文没有新增参数传递 API、选择管理员 profile 或修改当前安装。

## 接回本仓的具体位置

| 层 | 本仓已有证据或本轮源 | 下一步作用 |
| --- | --- | --- |
| 输入与状态 | 全模态固定模型资产观察器；desktop 实际只读预检；完整 encoder 尚待执行 | 原输入、模型 revision、实际数值和信息状态必须可追溯；同维 embedding 不能替代决策充分性 |
| 联合 critic | 实际 owner→joint count/N→固定 η point；新增 numeric observer 与独立区间接收器 | 核对实际 point 的来源与数值误差，保持总体误差另记 |
| 真实学习更新 | 2bc controlled fit、6c3bc observed fit；普通失败保留实际完成单位和 elapsed | 将 owner/frontier/dataset/credit/mask 与真正 learner 连接；尚未观测的内存不填零 |
| 参数/策略版本 | CellUpdate 与 owner generation 的既有语义 | 记录有意改变模型行为的学习动作；独立评价收益与成本 |
| HIA 控制核 | 6cf6c13 的22例实际整数终值核，以及最终 tiny 风险质量的解析绑定 | 固定有界整数计算的实现与验证；既有 baseline=candidate 不说明新增净收益 |
| 完整神经执行 | 高维 tensor、梯度和 GPU 尚无本任务的完整验收 | 需要各自真实算子、依赖、数值与设备资格；不是标量证明的自动推论 |

HIA 的近期工程价值是让受控、可计费的核更可靠地进入实际执行链。它能否减少训练时间、改善完整生命周期成本，以及能否承载整个全模态 forward/训练反向，仍要用明确的新工作负载和实际结果判断。本轮更新提高了架构判断的来源新鲜度，没有把上游合同阅读扩张成新的机器执行或本模型的性能结果。
