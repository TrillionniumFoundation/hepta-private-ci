# HeptaTorch 相关进度刷新：原生构建、训练与证据范围

**当前新增证据支持 HIA 原生 CPU 构建、若干有限训练/反向行为和源码恢复持续推进；没有支持“完整 PyTorch 或去中心化大模型训练已闭合”。** 尤其要区分新修正的 3397 镜像、原 3397 训练镜像和仅完成源码重构的 3478，不能跨镜像转移数值资格。

## 本次审查边界

固定比较 `a49454dea1f231f85eb5b720b2f8c7a9cd4d3f11` → `17aff317959cebf292dd6c161e76b50e7ab6f4ef`，仓库为 TrillionniumFoundation/HeptaTorch。父任务保存的 GitHub 比较元数据记录 ahead 37、behind 0，返回文件清单只有 300 项。因此本次是相关进度抽查，不能据此宣称穷尽全部变更。来源和字节 pin 见 [COMPARE_SCOPE.json](COMPARE_SCOPE.json)。

共读回 13 个固定 commit 文件版本，其中 README 包括两端，另读构建说明、实际报告、完整验收账和三个相应实现文件。逐个按完整 UTF-8 内容重算 Git blob SHA，全部与 GitHub 返回一致，再记录 SHA256 和字节数。[FETCHED_SOURCE_INDEX.json](FETCHED_SOURCE_INDEX.json) 给出完整目录与不可变 GitHub URL。本轮没有执行其中的代码、测试、原生程序或远端 job，也没有修改 Git。

两端 README 的完整 diff 只有新增 20 行 Int64 3397 构建说明，旧 README 内容保持一致；因此旧训练2971等段落不能作为这 37 个 commit 新增执行量。[README_DELTA.diff](README_DELTA.diff)

## 1. Int64 修正后的 3397：实际双冷构建已记录

新的源码 SHA 为 `a38b5f15071959f8b092a04730012ce0266d1ab084c535908c036c7749305569`，原生镜像为 `37a0ae3f3efbc56c7343628eefe16fc4e7feaa8ba4e0c40f97f25c65c7bd95b3`。两个构建各 29 个编译单元、30 个编译/链接进程、94 个对比产品，产品 inventory SHA 相同；外层报告绑定的 30093 字节 paired report，其 SHA 在本轮实际读回后吻合。两个 native 阶段的退出为 0、stdout/stderr EOF 完整，报告保留输入不变和全量产品重读结果。[外层报告](sources/int64_native_report.json)、[paired report](sources/int64_paired_native.json)

对应 HIA 函数在 opcode 32、参数位置 1/2、dtype 2 的路径中读取原 rank；rank>4 继续 descriptor 路线，rank≤4 回到 `int64mm_v1_previous_argument`。这与构建说明中的低 rank Int64 参数错误顺序修正一致。[HIA 实现](sources/int64_argument_source.hepta)

读到的 portable runner 会检查源码重构结果、3397 函数和另 3396 个函数体不变，验证原 native block 的完整字节后执行构建块；其结果明确保持 `native_application_executed=false`、`Torch_executed=false`、`numerical_qualification_transferred=false`、`default_runtime_promoted=false`。因此实际编译/链接成功成立，**不能据它宣称这张新镜像已经通过旧数值/资源矩阵**。本轮未下载全部产品二进制来重新独立复核，结论范围是已发布报告及其相互 SHA 绑定、源码语义一致。[portable runner](sources/int64_portable_source.py)、[构建说明](sources/building.md)

## 2. 原 3397 镜像有实际 binary96 训练/反向证据

另一个新读回 outer report 记录：96 个案例，包括 85 个数值案例和 11 个拒绝控制；237 次实际 backward，12 个真实 Saved 错误；native 16295 帧、45183 次 Owner 读取，replay 另核对同样帧数与 Owner 数，完整结果相等，原进程 exit 0。[binary96 outer](sources/training_binary96_outer.json)

但它绑定的是**旧**源码 `dd5b20e3d5f43402fd264d8d754c30267640ea8448a54a83a2012e2ad5ddeb4a` 和镜像 `e60c66ed129c5d8b5ed6956af5c8ea4343a1461491ca8591158f1bf06e043d98`。它明确 `new_cold_build_executed=false`、`original_reference_rerun=false`、`Torch_executed=false`。不能将它转记到上一节修正后的 `37a0ae3f…` 镜像。报告当时仍标 `independent_readback_of_transports_pending=true`；本次没有读取其两个约 54 MB 的完整 native/replay 原报告，不能把这次 outer 抽查升级为运输证据全量闭合。

retained96 的另一份 outer 记录为 `mode=replay`、状态 `PASS_96_NATIVE_F64_RETAINED_OPTIMIZER_INTERACTIONS_FULL_RAW_REPLAY`，过程 exit 0、流 EOF 完整；这里只能确认该已发布 replay 阶段，不能把它计为本轮新的 native 或 fresh Torch 执行。[retained96 replay outer](sources/training_retained96_outer.json)

## 3. 3478 完成完整源码重构，尚非 native 训练资格

`actual-v5/report.json` 的状态为 `PASS_COMPLETE_PORTABLE3478_SOURCE_ONLY`：3478 个函数、30 个物化单元、77 个完整源输入，源码 SHA `a7d96720b8d61387df347ca8c3508c64512d99fe0d51430f5ed802adddf595a1`。报告明确编译器、native application 和 Torch 都未执行；native cold/double-cold、runtime qualification、original876/35/F64 qualification 均为 false。[3478 report](sources/training_report.json)

对应 admission 实现会重放完整源码组合及逆变换，核对 parser/SSA/arity/DAG/外部签名、全部 3478 函数体和 30 个物化分区；它只检查旧 native builder 的 physical parent gate，**不执行或替换该 gate**。源码还明确写出未来 native recipe 为未执行，需要独立完整 cold receipt 和新的 physical reader。这个边界与报告一致，属于有价值的可复建源码进展，尚未构成实际原生训练。[3478 admission](sources/training_admission_source.py)

同一刷新中读到的 original876 记录是原报告与真实终态的读回：876 cases、35892 frames、130764 Owner observations；它自己标明 `new_native_or_Torch_execution=false`，且本阶段未独立读完整 raw 原归档。其镜像 `40d102f5…` 属于2962，不能向3478或新3397转移。[original876 terminal readback](sources/original876_terminal.json)

## 4. 总验收仍有明确未闭合范围

固定 head 的完整验收账为 **HOLD**，`whole_pytorch_rewrite_complete=false`。账内冻结 2590 个 native declarations、688 个 derivative declarations；17 个完整子系统 gate 中 10 个为 IN_PROGRESS、7 个为 OPEN，明确尚无完整 native declaration 获得全契约资格。3397/3478 是 HIA 实现函数数，不能当成已支持的 PyTorch operator 数。[完整验收账](sources/acceptance_ledger.json)

七个 OPEN gate 是 frontend/dispatch、serialization、accelerators、distributed、compiler/export、data pipelines 和 final integration。已有 bounded CPU、first-order AD、SGD/Adam 等数值/状态记录有各自作用，但不替代完整设备、异步 collectives、分布式失败恢复、DDP/FSDP/DTensor 或全部高阶 AD。

## 对当前 PFT/Hepta 研究目标的含义

HIA 的实际价值已有具体工程证据：源码重构、原生 CPU 编译/链接复现、有限训练/反向与 Owner/Version/拒绝行为可被记录和核对。当前证据仍不足以把语言或编译成功等同于跨节点训练收益。

这次抽查暴露的直接剩余工作是：新修正3397镜像的同镜像数值与资源资格、3478的独立 physical native 构建及原资格链、尚未在本抽查中读到的完整运输/原始证据闭合，以及验收账明列的分布式与加速器实现。也没有任何本次读到的报告证明“从边界 input/output 唯一恢复未知全模型参数”或开放网络同质量端到端训练加速。

上述结论只适用于被读取的固定 commit 和 13 个文件版本，不等同于全仓库审计结论。完整机器可读摘要和每项范围保留在 [HEPTATORCH_PROGRESS_REFRESH.json](HEPTATORCH_PROGRESS_REFRESH.json)。
