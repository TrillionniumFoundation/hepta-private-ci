# Native78 原失败与显式借用入口候选 R0

## 结论与资格边界

原 native78 run `53306869636` 的首因是控制在成功 assemble/verify 后断言标量入口集合为空；原 Core 没有显式 `exports`，而原编译器合同会把标量签名 helper 列入集合。原执行没有进入 build、emit、compile 或 native，不能据此宣称原生 lowering 已失败。原服务的失败终态、退出和清理记录完整保留。

本文候选引入明确的新 profile `hepta.hia.program.direct-linux-x86_64-borrowed-only.v1`，保留旧 profile 的拒绝规则。它仍是**待审查的编译器和控制补丁**：本目录实际执行的只有新写的纯准入/源码派生检查及 AST 检查；初次 67 项通过，补入异作者发现的监督参数缺口后第二次 71 项通过。没有新 assemble、build、emit、compile、VM、native、workflow dispatch，也没有修改生产代码、原控制或冻结科学原件。

`COMPILER_CANDIDATE.patch` 针对原执行编译器 `dc7c2d68440cc030426054e19665b6f20a85290a` 的两个文件。`CONTROL_CANDIDATE.patch` 针对原控制 `1123f069fb3cdad4713ba4300fa17ca32bd7518b` 的单个 compile 脚本。这是有意保持最小差异的新候选，**不是声称 dc7 等于当前 main，也不是完整可派发的新控制包**。

## 1. 原执行证据

原 GitHub Actions：[run 53306869636](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53306869636)，attempt 1，job `165085002050`。artifact `18470455336` 的完整 ZIP 为 31,660,167 bytes，SHA256 为 `0a04c4e99a698e9a0f7eee2724f99a78811fc0a816a439d7d438229d3e6fa817`。

数据读取器按 ZIP 成员边界读取全部 830 项，校验 CRC32、SHA256、长度、局部数据偏移与区间不重叠；展开总量 31,357,923 bytes。未执行归档中的程序，未解包运行两个嵌套旧 reference ZIP。嵌套 ZIP 的外层成员字节已核，但没有重新执行其数值结果。

进一步绑定检查核对 827 个 artifact manifest payload、51 个 published capsule 文件（含自身 manifest）、52 个冻结输入，以及 runtime 合同另外绑定的 protocol/environment；250 个编译器源文件的长度、SHA256、Git blob 与冻结清单一致；7 个原控制命令的请求、结果和输出身份一致。上述统计口径不同，不能相加称为 830 个科学执行。

`ORIGINAL_FAILURE_SUMMARY.json` 是此次读取器生成的事实投影，保留原记录的关键字段；它不是新的执行回执。首因原件为 `stages/compile/FAILURE.json` 与匹配的 stderr：

```python
# frozen/source/compile_stage.py, original line 71
C.need(program.scalar_entrypoints == frozenset(), "only explicit borrowed export")
```

| 原始事件 | entered / return event 或次数 |
| --- | --- |
| assemble_program | 1 / 1 |
| verify_program | 1 / 1 |
| build_program_machine | 0 / 0 |
| emit_program_machine | 0 / 0 |
| compile_program_machine | 0 / 0 |
| VM / native loader / link commands / native stage | 全部 0 |

原 compile 阶段记录的 wall time 为 2.732912657 秒。27 函数、170 blocks、1234 ops 加 terminators 的计数断言先于失败并已通过。失败发生在 canonical Core 与 report 保存之前，**原运行没有保存实际 scalar_entrypoints 集合**。本次仅从原 `.hepta` 头部与编译器定义静态重建 10 个标量 helper：`add64`、`mish_log32_shrjam_r46_v1`、`mul64`、`multiply_high`、`pack64`、`shrjam`、`gp_div_normal`、`gm_history_valid`、`gm_sum_valid`、`gm_term`。这不是原运行观测。

原 service `hepta-prior-r1-compile-53306869636-1` 保留 InvocationID `f5339a3f6a9e428083b17513abf43cb4` 与原 ExecMainPID 2628；最终 MainPID 为 0，Result/ExecMainStatus 为 exit-code/1。`main_pidfd_exited=true`、绑定原 cgroup 已观察为空、`stop_returncode=0`、`stop_terminal_class=retained_failure`、`systemd_scope_closed=true`；持有的原 cgroup device/inode 未换成另一对象，终态是 `removed_held_original`。`in_job_closure_observed=false` 表示完整成功资格没有形成，不能解读为原进程仍在运行。

读取器自身的第一次 R0 检查把冻结目录集合写得过窄，漏计 runtime 单独绑定的 `FROZEN_ENVIRONMENT_R1.private.json`，实际退出 1。原脚本和失败记录保留在私有审计目录；修订只补入这个已被合同绑定的 environment 并核其 673,418 bytes / SHA256 `a2a6ae5630094a1caf4e4a32ca4fd294b5fea438033dd5f4bf48a230772aa61c`，第二次 R1 读取检查通过。两次都是数据核验，科学执行次数为 0。

## 2. 已撤回的单行方案与公开接口

曾提出仅插入 `exports()`。完整读完 borrowed ABI 后已撤回此方案：原 `_reference_normalize_exports` 在存在任何 `"exports"` 字段时拒绝借用入口，包括空列表。删除原空集合断言则会让标量 helper 成为额外候选导出，不能接受为修复。不得用修改 VerifiedProgram、`dataclass.replace`、绕过 verify 或扩大导出白名单解决冲突。

| 原源 | 确定行为 |
| --- | --- |
| `hia_agent_assembly.py` | 函数前允许一次 `exports(...)`，语法支持空列表；assemble 随后进入 verify |
| `hia_program.py` | 显式 exports 列表控制标量入口；缺省时列出全体标量签名函数；显式空列表本身合法 |
| `hia_native_byte_abi.py` | 旧 borrowed profile 不接受 nominal 程序或任何显式 scalar exports 合同 |
| `hia_program_native.py` | 公共 emit/build 接收 foreign manifest，但没有独立 scalar export filter；immutable Core、重新 emit、完整 object/shared ELF 白名单检查仍生效 |
| `hia_byte_wrapper_selection.py` | 每次公开 emit 用 ContextVar scope 固定选中的 byte-wrapper owner；旧 owner 只有原有实参合同 |

截至 2027-01-02 14:49:08 UTC 的直接读取，Hepta main 为 [`cc5541adf0df073aec3aee7b365f927320466792`](https://github.com/TrillionniumFoundation/Hepta/commit/cc5541adf0df073aec3aee7b365f927320466792)，不等于 dc7。本次完整核对该提交的 program、byte ABI、native 三源：byte ABI 与 dc7 **字节完全相同**；scalar_entrypoints 规则相同；新 native 接口增加其他机器选项，但仍没有所需 scalar export filter。此结论仅对应这个固定观察点，不推断其后的提交。

12 个完整源的 Git blob、SHA256、长度、固定 ref 与公共 API 签名见 `SOURCE_INTERFACE_MANIFEST.json`。原执行编译器来自 [dc7 固定源](https://github.com/TrillionniumFoundation/Hepta/tree/dc7c2d68440cc030426054e19665b6f20a85290a/hepta)；控制来自 [1123 固定源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1123f069fb3cdad4713ba4300fa17ca32bd7518b/research/cell_system_review_20261231/gaussian_prior_native78_github_r0)。

## 3. 新 profile 的最小合同

新增 kw-only `borrowed_export_profile`，缺省为 `None`，沿 build → emit 传递。新 profile 仅允许精确字符串、一个 tuple 中的显式 borrowed entry、非 nominal 程序，以及 Core 中精确的空 list `exports=[]`。非空显式 exports、缺省 exports、错误类型、空/多入口 manifest 与其他 profile 字符串均拒绝。

新 gate 只处理 profile 组合。原公共验证继续检查每个 pair 的严格 tuple/str/int 类型、名称存在、重复名称、保留符号、extent 1..2^20、1..8 个 loan 参数、参数类型和单个 u32 返回值。该公共检查尾段在候选中 AST 完全不变。新 profile 若发现已有 selected byte-wrapper owner，则拒绝；不让旧 owner 自动继承新资格，也不在旧 owner 拒绝后回退。原 emit 的 scope 在整次发射期间固定这个 owner。

旧 profile 的 nominal/显式 exports 拒绝、selected-owner 调用和借用 wrapper 实现保持原样。新 profile 的实际导出集合必须精确等于经过原验证的单个 borrowed manifest；原 `_Emitter`、标量入口计算、object 检查、shared ELF 检查都不改。针对 native78，控制继续把 manifest 固定为 `(("f0", 21073),)`。

无需扩展或替换冻结 dataclass。新 profile 写入已有不可变 `HIAProgramMachine.profile`；compile 从此字段恢复精确的新 profile，再独立重新 emit 并比较整张 image。未知 profile 不被推断为新 profile。现有 receipt 继续携带 profile、完整 exports、foreign manifest、Core/input/compiler/ELF 身份。

## 4. 原科学源码与新编译输入

原 `.hepta` 保持 62,809 bytes、SHA256 `6f6b4d84bd01bfda69a81ae510f16760b555b2dd39d61cce921502df711053c4`。新纯派生函数先严格核 bytes 类型、完整长度/hash 与原 header，随后只在 header 后插入 `exports()\n`。新输入为 62,819 bytes，删除这 10 bytes 后逐字节还原原科学源码；函数体、操作、fixture 与 reference 结果不改。

候选控制在 assemble 前保存 `COMPILE_INPUT.hepta` 与 `COMPILE_INPUT_DERIVATION.json`，明确原/新 source 身份。它保留并加强空标量集合断言，使用新 profile，保存原 build receipt 后再要求 receipt 精确满足新 profile、`exports=["f0"]`、`foreign_buffer_exports=[["f0",21073]]`。原调用次数上限、VM/native 禁入、完整 ELF/toolchain 验证、监督与 cleanup 路径不改。

这里的新 derived source、canonical Core、compiler implementation 和将来 ELF 都必须取得新身份；不能冒充原78执行的同一源码/编译资格。纯源码插入不证明浮点算法、78个样本或生成机器码正确。

异作者预审还发现一个真实的后续阻断：原控制末尾要求每条 linker command 都有 `process_guard.profile == linux-pdeathsig-sigkill-exec-v1`；但原 build 没有接收/转发 `parent_death_guard`，内部 compile 默认为 False，`_run_logged` 仅在 True 时记录该 guard。这不是原失败已经到达的步骤，而是从完整源码确定的潜伏合同冲突。候选给 build 增加缺省 False 的显式参数并原值转发，由新控制明确传 True；原 guard 断言、实际进程守卫、调用次数上限和清理逻辑不删不改。第二次纯检查增加四项，分别检查默认兼容、build 转发、控制 True 和 `_run_logged` 原实现不变；没有把这种静态核对称为已完成原进程守卫执行。

## 5. 实际检查与下一执行条件

`test_profile_contract.py` 当前实际通过 71 项。它执行本目录新写的纯 helper，覆盖原件 identity 拒绝、单行派生可逆、严格 profile/manifest/nominal/exports 边界；它以 AST 检查原公共验证尾段、旧拒绝、selected-owner 分支、wrapper、immutable image、Emitter、ELF 检查与控制后续检查保持不变，并核上述监督参数。原程序集和候选编译器只作为文本/AST 读取，未 import、执行或生成机器码。静态 10-helper 重建也明确标为静态值。初次结果 `PURE_CHECK_RESULT_R0.json` 与当前 `PURE_CHECK_RESULT.json` 分别保留，原初次源身份列入执行验证，不能把两次当作同一版。

复现此有限检查需要 exact pinned inputs；不应先运行归档程序来生成输入。两份 patch 的 parent 与 postimage 身份在 `CANDIDATE_MANIFEST.json`，生成器在输入 hash 不匹配时拒绝。生成器只写研究补丁、manifest 和单独的私有候选源；生产源不被覆盖。

下一次 qualification 前仍需完成：审查并冻结一个新 compiler commit，或对固定后继源另做精确移植；审核新 profile 的拒绝/对象符号测试；完整更新新控制的 compiler inventory、输入 pins、收据 reader 和 artifact custody；确认后续 reader/loader 明确接受新 profile 且仅接受 f0；确定新的原 owner、资源/预算、唯一执行身份和完整回收合同，再由 root 授权实际 compile/native。保留原78 fixture与全部 ABI/rejection 检查，不用旧失败 run 的编号重写新成功。当前补丁不具备这些未执行的资格。
