# Q52 HIA 原证明 artifact 保全审阅

## 结果与范围

本次只读保全已闭合原 BUILD、NATIVE_VERIFICATION 和 core verification 三个根所形成的 typed artifact 引用集合。图含 20 个身份节点、64 条递归引用边：17 个 artifact 本次完整取得，3 个沿原普通发布保留。没有未取得的已签发 hia:// artifact 引用。此结论是原件保全与身份接合结论；没有新运行 verifier、求解器、编译器、native 函数或模型。

原普通提交：1aa484805fa95b276aa2a3a3322f6c3b5644676f。
原目录：research/ndu_completion_20261219/hia_q52_joint_mass_20261222/actual_native_v1/。
catalog：61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8。

原 NATIVE_OUTPUT_BINDING 中的 full_all_proof_artifacts_retention_pending=true 没有改写。本包提供后继保全事实，普通发布仍由 Root 完成。

## 完整字节和原编码

17 个新件包括 11 份 JSON、5 份 SMT2 和 1 个 object。解码后的原 artifact 总量为 147475 B，保存原编码的文件总量为 148027 B。所有完整 SHA256 与原引用一致，16 个 UTF-8 件未补删换行或重排 JSON。

object 的原 hia_read 编码为 base64，保存为 NATIVE_OBJECT.o.b64：2208 B 原编码逐字保留；解码为 1656 B，SHA256 为 21383c23e36193a3a53138efc9a4e44392029927577c15a4f6a8ebe41045da46。没有把编码文本的 SHA 当作 object 的 SHA。

原普通 BUILD_RECEIPT.json 为 8395 B，其最后一个 LF 是运输附加；仅除去该一个 LF 后，8394 B 严格匹配原 artifact SHA85f6f23a81b111858d8f1f26cba632be5dfef42e12e55f21a17f97545295ef41。NATIVE_VERIFICATION.json 相应为 13013/13012 B，原 artifact SHA9ee1314e0165dc9564286aa581c5103d2de8a31d8e2586b7c35176bd7687674e。ARTIFACT_MAP 同时保留普通文件和 artifact 两种 pin，不归一化覆盖原文件。

原 13728 B final ELF 沿 Root 已发布的完整保留事实与原 SHA2da032e886cf3b5a34dc0629cfd7bcbc2805a4278084bddab633fae59e038c7d 接合；本次没有再次取其 hia artifact 或执行它。原 build/native verification 的 HIA artifact、evaluation、measurements 和 global cost ledger 均未重新请求。

## 只读 operation 收尾

只调用 17 次 hia_read，每页上限 65536 B，实际均单个 artifact 页。15 次返回 accepted，全部沿原 host=x230 / job_id 收到 succeeded、exit0、完整 durable 输出、终态发布及双 EOF；2 次直接 completed。没有创建替代身份、重放原科学链或自动重试。

原 accepted 读取共 20 次 status、20 次 stdout/stderr 页读取，完整 stdout 共 167567 B，stderr 为 0。reads/ 保存准确请求、原返回值、每个原 job 身份、全部状态观察及含十六进制的完整流页。stdout 文本与原 hex 逐页核同，offset 连续，最终 seen/stored/EOF 接合。这里的 H0 仅说明读取工作完成，artifact 全字节 hash 是独立核对项。

READ_LEDGER 只记录本次保全读取，不代替 Root 正在续收的原科学 global cost ledger。

## 五份原 SMT 的接合

五份查询的名称、完整 SHA 与 LOWERING_EVIDENCE.validation.obligations 一一对应：

| 原查询 | 原记录期望/结果 |
|---|---|
| caller_contract_nonvacuous | sat / sat |
| machine_memory_access_bounds | unsat / unsat |
| sysv_stack_alignment_and_preservation | unsat / unsat |
| all_inputs_reach_a_terminal_model_outcome | unsat / unsat |
| core_to_final_image_return_abort_and_caller_bytes | unsat / unsat |

这些是保留的历史结果，本次没有重新解题。source program 与 canonical candidate 的 JSON 结构一致；原字节分别为 2485/2484 B，两种原 SHA 分别保留。object、canonical Core、final ELF 的绑定在 BUILD、encoding evidence、lowering evidence 与 native verification 中相同。60 项纯 JavaScript 静态核对覆盖完整 byte/hash、引用、读取闭合和这些身份接合，不能作为重新证明 semantics 的测试计数。

## 原证明的四个不同结论

1. core_admission 是已安装全程序 checker 对准确 Core 的准入谓词。
2. behavior_equivalence 使用相同 canonical Core 的自反性。它不是新增算法正确性或收益证明。
3. encoding_check 记录同一已识别实现的完整重发射与 linkage 字节相等；保留其共同实现缺陷可能性的前件。其原 linker 命令及 stdout/stderr 是历史证据，本轮未重发射。
4. lowering_refinement 使用已保留 supplied object/final ELF 的独立 Core/x86/ELF 模型验证，范围为单个 unsigned scalar、acyclic 函数，空 foreign export manifest。

这些记录的 execution_authority_granted 和 global_safety_proved 均为 false，assumptions_proved_here 也为 false，均保持原文。

## 必须保留的前件与未证明项

准确的调用者遵守 SysV AMD64，提供活的、不环绕的栈及 RSP 下方 16 KiB 可用区域和合规返回地址。loader 映射被检查的 ELF 字节/权限，并将 abort 绑定到不返回的 libc abort；恶意符号 interposition 不在合同内。原借用范围前件逐字保留，但本 Agent scalar profile 不开放 borrowed/foreign 入口。

Python checker、独立 Core/x86/ELF 模型与被识别的 Z3 实现是可信前件。本包没有给出它们到完整硬件 ISA 的 kernel proof，也未证明全 HIA 语言 soundness、任意原生调用者安全、并发/信号/硬件故障、计时/侧信道、真实资源耗尽或物理成本。原生 trap 保留 nonreturning abort 观察；不声称保持每个 HIA trap code。

原9个 checker source identity、solver binding/library SHA、context/profile id+SHA 全保留在原件和图中。未带服务器签发 URI 的身份声明不能变造读取地址；本任务不宣称新保全了整个运行时或 checker/solver 的全源码/二进制。这不是已发现但丢失的 typed artifact。

## Diagnostics 与缺件审计

完整 JSON 引用闭包没有独立 diagnostics artifact 或 diagnostics 字段。原 BUILD 与 encoding evidence 各嵌入两条 linker 命令；版本输出 281 B、链接输出空、stderr 空，均保留原 hex、长度和 complete 字段。LOWERING_EVIDENCE 包含完整 validator 状态、model counts 和五个 obligation 的原结果。DIAGNOSTICS.json 是这些原记录的有来源投影，不是假造新诊断。

missing_typed_artifact_references=[]。保全不补造源中没有的机器检查证明，也不覆盖 Root 的执行授权或原统计/科学验收。
