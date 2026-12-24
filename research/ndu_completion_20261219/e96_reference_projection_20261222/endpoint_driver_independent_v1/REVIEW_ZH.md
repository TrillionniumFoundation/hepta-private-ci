# mixed96 保存值薄入口独立静审

## 结论与边界

对 endpoint_driver_review_v1 的 11 件冻结原文及所列调用接口，未发现必须阻断这一个固定入口的确定错误。此结论只覆盖静态接线；未导入候选，未调用 form、verify、原 proof checker、NPZ 解码、Fraction 运算、模型、LP、AST、HIA 或 Native。真实执行与实际 H 终态由 Root 负责。

源清单为 e3a27a3ec23fd87debf3607c5e16c781737dffc09f616ca33e1a9ceb10794d29；11 件共 59850 B，两次完整读取的文本和 SHA 全部相同，另用独立 UTF-8/SHA256 字节计算核同。24 份已保存旧 wrapper 本轮只读；其文件身份全等 INPUT_PLAN，seed/k、formed 与 wrapper/slot 两层 qualified=true 相符。本轮没有重新证明这 24 份结果。

## 可定位的接线依据

1. run_mixed96_saved.py::main / sources / load：先固定新输出根、授权、完整自有清单和依赖 SHA，再从已核原字节按固定顺序装入模块。e96_arithmetic → input_io → arrays → 原 proof/slot 依赖 → sparse_budget → pair_slot/original_words 的顺序满足实际导入。只显式加入固定 NumPy site；所有观察到的本地模块路径必须落在已读源 pin 中。没有导入 Torch、原 model 或 reference_graph。

2. 复用 e96_qual_owner_gate.runtime/modules/publication 的真实字段：解释器、-I -S -B、NumPy 2.3.5、stdlib/RNG 清单及原 link/nlink 合同均仍核对。实际发布门使用 connector observed_commit 与完整 content/blob 回读，不伪造 Git 子进程 exit。RETAINED_RUNTIME 中虽包含 Torch 历史条目，runtime 函数本次只消费明确的 NumPy/stdlib 子集；协议没有把它说成 Torch/libc10 完整准入。

3. mixed96_saved.py::execute：51 份固定 JSON 先完整读入；旧 INDEX 的 32 个成员逐 pin 对应，再调用原 publication_check。3 个完整 admit 各保留输入解析/独立 proof 两账，24 个原 candidate 各走原 independent slot 验证。新入口没有调用 LP 求解器，也不以旧 qualified 标记替代这些运行时复核。

4. 实际 sparse 来源分两层闭合：授权精确绑定已完成原 H 投影；固定 manifest/RESULT 及每 seed 的 INPUT、CONSTRUCTOR、CHECK、MAPPING 互相核 pin，并要求原 source/input 首末相同和 complete positive。新 pair_slot 仍重新核 Bz=0、gamma、真实储存位移和半裕量，但不重跑 sparse 构造器或完整 checker。输入文件的固定 SHA 是来源的一部分，不能只复制其成功字段。

5. checkpoint 路径来自 INPUT_PLAN，三个完整 STEP600 由原 ReadSet/npz 读取；ZIP/NPY 的数量、大小、类型、shape 与 pickle 禁止门沿原字节。extract 将完整 checkpoint pin 对到实际 E96 reservation，再分别核 parameter::model.theta.image_refiner__2__bias 的 64 字和 parameter::model.theta.image_refiner__0__bias 的 32 字。两个角色的 F64 payload SHA 均与保存的模型角色身份匹配，64 个原字还必须等于本 seed 的全部旧槽。这里没有把两个 bias 的字节检查说成重新执行 21 角色模型。

6. 每槽顺序是 form → create-only/fsync CANDIDATE → 全文读回 → 独立 verify；verify 消费保存值且核逐字段/类型相同。观察器保留 attempted/returned、partial words 和失败。完成但 qualified=false 仍可是合法形成结果，all_slots_qualified 单列；异常则保留未完成与其余 not_run，不能变成全部拒绝。

7. 新 32 字的数学/舍入门沿已审 endpoint_math 原字节；该薄入口正确补上此前要求的完整旧 proof/slot 与 sparse 来源。旧64字不改、固定 rho=r=1/16 和原8个 t 不变，Armijo 仍使用实际96维完整根斜率的四分之一。没有把旧64维最优性转写为96维最优性，也没有消费 USPS 选择参数。

## 费用、失败与收尾

固定完成量为3个 NPZ 解码、51 JSON首末102读、24个候选全文回读、旧30个 ProofArithmetic 实例、新24 form+24 verify。ReadSet 的 calls 是实际尝试，npz_events.complete 与首末 pin 共同决定完成；异常时这些数量不被补齐。原始 JSON、NPZ、源/runtime、输出回读、Fraction/API 费用分账。

work150s、final170s、外层H180s保持。每次新 API 前预留12s，API内部原10s，之后仍核工作/最终时限。48个10s上限并不意味着180s内保证完成；协议明确超时必须真实失败，不自动加时或换 key。原 proof checker 是有限工作而非可抢占式10s API，仍由外层 H 控制实际全程期限。

成功预元数据54文件 = AUTH/START 2 + OLD_ADMISSION 1 + ORIGINAL_WORDS 3 + CANDIDATE/VERIFICATION 48；最终加 RESULT/MANIFEST 后为56。dump 写前预留单件4MiB/总32MiB并记未完成尝试；最终 inventory 实际检查32MiB/64文件，且成功必须恰为56件。最终两元数据均计入，完整输出逐字回读，stdout后仍核170s。

execute 的首错与清理错分开，NPZ/input末次读取失败只把执行转为未完成。main 对 source/runtime/module 和恢复步骤的错误继续锁存；sys.path 与整数解析限额恢复可观察。RESULT 写入后的清单、回读、库存、stdout 或 deadline 错误可以使真实 H 非零，先前 RESULT.passed 不能单独当完成。不存在自动重试或后继模型执行。

## 本轮事实范围

本轮另外全文读了原 byte helper、runtime gate、ReadSet/NPZ、strict_contract、backtrack_math、原两个 word 核及其直接 arithmetic/proof 接口；既有数学独审的结论仍限于原相同 SHA。没有重新读取全部 runtime 文件或执行其门，也没有对全部51输入重新运行证明。24旧 wrapper仅作为已保存字段/身份的额外核对。

第一次首末合批读取返回 INVALID_ARGUMENT，没有 partial；随后以更宽的读取响应预算完整取回11件并完成逐字比较。该读取工具错误没有改变候选，也不是科学运行失败。报告写入使用 create-only 文件工具；没有新 H process job，因此没有可报告的执行 exit 或双 EOF。

Root 后续必须联合真实 H exit0、complete/durable/confirmed、双 EOF，以及最后 stdout、最终56件库存、输入/源/runtime首末身份作执行结论。该条件属于本入口既定合同，本报告不增加资格层。
