# HIA 两个小核的首次实际资格

源代码在执行前已发布到 `bb54ecc552673217187653f366c7cb8f9cb4c265`，源清单 SHA256 为 `933b7905de3582a98561f8e57f3df1c9ce1e63f555f21ed8b7f68ef45813b5b8`。本次严格按原计划顺序执行两个上下文，每个上下文只有一个候选。没有修改源文件、扩大后端范围、运行模型或执行 adoption。

## 实际完成范围

两个核均完成 source import、Core admission、同一 Core 的反身等价、direct shared ELF emit、encoding check、独立 lowering refinement，以及冻结工作负载的原生评价。原评价均报告 workload complete、report complete、termination confirmed，结论为 unchanged。baseline 与 candidate 是同一个不可变原生文件，因此这里没有优化或加速结论。

每个工作负载有 256 个不同测试输入；工具分别执行 baseline 和 candidate 各一次，所以每个核实际有 512 次原生调用及 512 次 Core VM 调用。两核共 1,024 次原生调用和 1,024 次 VM 调用。原生逐项返回全部与执行前冻结的独立 Python 合同一致。完整原始 measurement JSON 保留原 u64 整数；另提供的 ACTUAL_RETURNS.json 使用十进制字符串和 16 位十六进制字符串表达输入位字，避免 JavaScript Number 损失精度。

`route_quote_cap39` 穷举全部 256 个 u8 输入。14 个合法编码覆盖七条完整路线及零次或一次 critic 调用；其余 242 个编码返回 UINT32_MAX。合法报价保持 charged + remaining = 39，收费固定为初始化 1、每段 16 ticks、成对读出 2、critic 4。它不接受另一种控制器费用或预算上限。

`finite_binary64_le` 检查 16 个边界位模式的全部 256 个配对：79 个 true、65 个 false、112 个 nonfinite reject。有限输入含正负零、正负最小次正规数、最大次正规数、最小正规数、1 和最大有限数；另含正负无穷与 NaN。实际 HIA 程序只使用整数位操作和比较，没有 F64 算术。这些固定测试不是对全部 2^128 输入配对的穷举。

## 证明与执行边界

每个核的独立 lowering 证据均保留五条原始 SMT 查询：调用者约束非空为 sat；机器内存边界、SysV 栈/寄存器保持、所有输入在模型内终止，以及 Core 到最终 ELF 的返回/abort/调用者字节关系均为 unsat。这里的全输入范围是已检查的单个无符号、无环、标量函数在独立 Core/x86/ELF 模型中的 refinement，依赖明确的调用者、loader 和 Z3 假设。它不是任意硬件、完整 HIA 语言或外部调用者安全性的内核检查证明。

实际安装目录的 catalog 为 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。观察到的执行环境为 Linux x86_64、4 个逻辑 CPU，检查器为 CPython 3.12.3、Z3 4.15.4，链接器为 GNU ld 2.42。安装 profile 仍限制原生资格为一函数、最多 64 ops、16 blocks、6 个 ABI words、空 foreign export manifest；本次没有改变这些约束。

原始计时包含 ctypes FFI 开销，冻结工作负载为零 warmup、一次 repetition。它们仅是原始观察，不能用作成本校准或性能收益。成本摘要保留未知的外部 discovery/model 成本为 null，并明确完整搜索成本未被证明。原 full ledger 带有无归属的历史请求前缀；公开摘要只取当前 context，完整账本留在原件档案中，不把历史前缀累计给这次资格。

## 原件和再核验

完整原件档案包含所有请求键、原始 MCP 请求与响应、只读恢复记录、54 份保留 artifact、26 份冻结源与合同、八条子进程 stdout 的精确恢复字节及八条空 stderr。stdout 均从原保留 report 恢复，并与工具给出的原 stdout SHA256 逐字节身份核对成功。所有 artifact 的 SHA256 和源清单再次核对成功；没有重跑 HIA、VM、ELF、证明器或模型。

首次本地保存曾在 MCP dispatch 前因暂存区已满失败，改用另一个有空间的目录后才首次派发该请求。后来只读分页发生 observation unavailable 和客户端读取中断，均保存原请求并读取同一不可变对象恢复。它们不是新的科学尝试，也没有触发重新评价。完整控制回执、四份含私有宿主路径的 build/encoding 附件及两个全局历史账本只保留在 Library 原件包。公开 ARTIFACT_INDEX.json 记录每一份的精确身份和公开保留情况。

对完整原件包解压后，可运行 `python3 verify_retained_results.py --root <解压目录>`。该程序只读取结果、比较冻结合同、检查 hash 与生成公开摘录；不加载或调用原生 ELF。

## 后续真实接入

预算核可以服务于明确绑定模型和路线的宿主执行器；它本身不认证模型、特征、checkpoint 或完整400维 carry。有限位序核可逐次处理浅树阈值比较，每次传两个 u64 位字并返回 0、1 或拒绝2；若将它用于树，需要另外冻结真实树、逐层调用和费用，不能把15维特征强塞到当前6-word ABI。

完整 Hepta 模型仍由独立 F64 原生实现承担。要做到一次初始化后选择路线再继续同一400维状态，需要单独的 Prepared400 所有权接口及资格。已有小核的成功不表示该接口、完整树或400维模型已在 HIA 内执行。这里固定的 critic fee=4、cap39 也不能被静默替换为后续低费用树配置。
