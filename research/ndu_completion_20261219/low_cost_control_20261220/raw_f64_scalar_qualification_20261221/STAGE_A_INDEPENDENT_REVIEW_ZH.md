# Raw-F64 标量资格 A 组独立静态审阅

绑定作者 STAGE_A_MANIFEST SHA 11776fb6a3fd5f3b6a9b1a9af1d30bc4384727cba5fbe5f867d2efedc280ba2e 的四源、341 行；三份 Python 仅作 AST 解析。未 import 候选、枚举案例、生成 Core、编译或调用 HIA。全文阅读及依赖身份核对未发现确定错误。本结论不是执行资格通过。

## 固定调用数量

计数通过循环范围的闭式推导核对，没有调用 scalar_cases：每尺度 grid 为 2048×4×2=16384；其中有效 8266、非有限 8、有限域外 8110。五尺度 grid 合计 81920，成功 41330。

中点范围 r=42−s…53。在 r≤51 时每 r 有两个正规 mantissa；r=52/53 各只有一个。故每尺度中点邻值数量为 6×[2(s+10)+2]=12s+132，其中最低 r 对应的 12 项都在 1024 之外。五尺度共 1860，成功 1800、域外 60。

每尺度 r54 有 4 项且均成功；named_edge 有 28 项：18 成功、8 非有限、2 域外。buffer 为 19 项：2 成功，Core 10/11 各5项，ABI extent/null 各2项，overlap3项。于是每尺度调用数为 16567+12s，成功数为 8410+12s；代入 s=12/16/20/24/28，与 PLAN 所有逐尺度计数一致。

总调用 84035、成功 43250、拒绝 40785；Core 10/11 各25、Core12为80、Core13为40620、三个 ABI 状态为10/10/15，均一致。这些是执行前条件，不是已观察结果。

## 依赖与构建身份

common 显式绑定新七源、原 scalar 四源与数学稿、固定 helper/Owner、八个 compiler 文件、linker、成功 v2 的完整成员及清单。七个直接依赖摘要已只读核对相符。身份冻结入口只读取/哈希并通过固定 helper 读取旧资格；它不调用 case/Core/model/build 函数，实际运行仍需独立授权。

旧 v2 必须整体 passed、outer/driver 均0、非 timeout、输出完整、最终 ECHILD，并含437次内层调用；不能用 v1 内部通过代替。collect 还要求既有 ABI 清单与当前完整成员集相等，不能添加或遗漏成员。

构建前后验证固定干净 Hepta commit/tree，以及冻结 compiler 字节；linker 按固定摘要与 GNU ld 2.44 输出绑定。CPython 按版本/平台固定，并记录实际可执行文件摘要，不将版本检查夸大为解释器字节已列入 freeze。输出须是 compiler checkout 外的新目录。

两次 build_core 限定 object/shared、native、五个 extent=8 导出；记录 commands/elapsed/receipt，核两次 object 摘要及共享产物摘要，拒绝 self_hosted 声称。构建程序不加载生成库。异常和后置身份失败都会保留错误并返回非零，构建通过仍不代表整体生命周期或标量功能资格通过。

## 缓冲区和完整返回语义

全部指针来自 OwnedBuffers 当前持有的64字节 ctypes分配，普通布局两块、其他布局一块。所有索引/偏移固定；最长9字节声明也处于实际分配范围。正反相邻切片不重叠，同址及正反一字节错位为明确自有重叠；null只用None，没有外部地址或伪造地址wrap。

原始 bits 必须是精确 u64，按字节写入，不先转float，因此保留非有限位模式。call 保存完整 returned_u64 并拆分高32位ABI、低32位Core，同时保存全部后字节。verify 以完整状态核对；成功只允许指定8字节输出变化，拒绝要求每一块自有分配完全不变。保护区、源和未写区域均在比较内。

真正调用的 ctypes argtypes/restype 属于 B 组 worker 接线；必须是 void*/u64/void*/u64 → u64。A 组 adapter 不自行替调用者设置这些类型，不能提前声称完整调用链已审完。

## 必须由 B 组闭合的范围

当前 A 只含 common、构建程序、buffer adapter 和合同。协议要求的真实 build OS wait→BUILD_EXIT→完整产物消费、worker逐例gzip原件、84035实际计数、真实outer/Owner/ECHILD、发布身份与最终外部exit，需要继续核对 B 源与后续真实执行。不能仅凭A的build RESULT将完整合同视为已经接通或通过。

协议正确区分180秒owned wait、后续有界reap/drain及额外I/O，不承诺任意逃组后代回收，也不把gzip flush说成逐例fsync。有限标量资格与96字段语义、真实actor、预算、NDU、质量和部署性能的边界明确。作者原源没有被本审阅修改。
