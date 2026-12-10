# HIA 固定整数行检查：正式服务门已完成

## 结论与边界

相同的冻结 `row_gain` 源、Core、object 和最终共享 ELF，已经完成独立精确字节验证、35/35 原生控制例，以及正式 HIA 服务的 `core_admission`、`encoding_check`、`lowering_refinement` 三项验证和 `evaluate`。正式 evaluation 返回 `outcome=unchanged`、`planned_workload_complete=true`、`report_complete=true`、`termination_confirmed=true`、`adopted=false`。

这关闭了**这一个冻结整数检查程序**的原生验证和服务评估门。baseline 与 candidate 是同一个 ELF，目标原本允许 unchanged；因此没有代码优化、速度优势、模型训练、学习收益或生产采用声明。它不关闭真实 Cell 权重增益计算、异步调度、在线共适应或 foundation model 的研究缺口。

## 精确输入身份

| 对象 | 字节数 | SHA-256 |
|---|---:|---|
| HIA 源 | 718 | `87cad0914f4273e281ae47f6657d76c0d018feb8e2ef8ac44f9887217209b5a0` |
| Core | 1706 | `a0c49d8495534e9debb710fee188b7d4909de543aa35a7ac9b4c5d29f3cfceca` |
| object | 1368 | `00258c7ca45982b3fc2b760898ecf1733394e28914547291ce72c5636a9ff4c7` |
| 最终共享 ELF | 13712 | `fe382a1a0296779b2e2110aa10ce5c68cddca3ffef33b324ebbae5312a97853a` |
| 35 例 workload | 3292 | `0c1cf3e40616719491a46119334144b1c6411cb551aa60ea40359c26e65c2294` |

函数 `row_gain(a:u32,b:u32,row:u8)->u8` 用 u64 计算 `2a+b`。仅 row=0/1 有效，阈值分别为 12/6，其它 row 拒绝。最大和小于 2³⁴，因此没有此算术的整数溢出。这对应正权重 v=(2,1)、q=3/4、非负增益系数以 1/8 编码的两行充分条件检查。实际模型的路由和专家增益必须先由独立合同建立，不能由这个整数检查反推。

已安装 catalog：`61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。backend 聚合身份 `929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe`，worker 聚合身份 `7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642`，正式验证前后保持一致。

## 独立 exact-ELF 验证与原生执行

原只读私有 solver 探针 job `1a25daab9a9-e37d-24c2f` 已读回 succeeded / exit 0。它此前遇到全局工具超时，没有重复 launch。

冻结脚本 `independent_exact_elf_qualification.py` SHA `0c4dc3425b282110a12ce6c4d88dc1b7a726229195f9a81f216370a6d6a8a35d` 直接验证保留的 Core/object/final ELF，没有重新编译。执行 job `1a25dcdf177-10ced-13b` succeeded / exit 0。原安装的 `hepta.hia_safe_core.validate_safe_core_artifact` 在指定 Safe Core、SysV、loader 和 Z3 假设下完成五项义务：

| 义务 | 预期与实际 |
|---|---|
| caller_contract_nonvacuous | SAT |
| machine_memory_access_bounds | UNSAT |
| sysv_stack_alignment_and_preservation | UNSAT |
| all_inputs_reach_a_terminal_model_outcome | UNSAT |
| core_to_final_image_return_abort_and_caller_bytes | UNSAT |

模型记录 101 条 decoded instructions、147 symbolic machine steps、4 个 machine terminal paths、1 个 Core terminal path、最大 280 字节栈。原始五个 SMT 文件及其结果在 `qualification/queries/`。只有上述义务通过后，独立 native 子进程才执行原 35 例，并得到 35/35、exit 0。完整结果与身份见 `qualification/RESULT.json`、`INDEPENDENT_REFINEMENT.json`、`NATIVE_STDOUT.json` 和 `EXACT_EXECUTION_RECORD.json`。

## 官方服务依赖缺失的受限修复

正式 worker 使用原 venv Python，命令保留 `-B -E -s`，工作目录和 checker 不变。服务没有 caller-selected 私有依赖路径。实测原 venv 的 Z3 Python 4.15.4 绑定齐全，但包内 `z3/lib/libz3.so` 缺失，导致回退到系统 lib 后报 `Z3_solver_register_on_clause` 未定义。

在根任务明确授权的范围内，`restore_missing_service_z3.py` 仅恢复这个缺失的官方 package payload：

- 官方 z3-solver 4.15.4.0 wheel：29268352 字节，SHA `7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e`。
- 恢复的 `libz3.so`：22597712 字节，SHA `56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3`。
- 先核对全部已安装 Z3 Python 源与官方 wheel 一致；37 个原有 package 文件的身份不变。
- 使用 create-only 原子创建，不覆盖已有文件。原系统 lib、checker、worker、backend、catalog 与准入规则均未改动；没有重启共享服务、升级其它包或绕过 `-E/-s`。
- 修复 job `1a25dd606b1-10ced-1ce` succeeded / exit 0 / output durable。之后原 worker 直接加载恢复的 packaged lib，版本 4.15.4。

完整安装前后清单及结果保留在 `service_dependency/BEFORE.json`、`AFTER.json`、`RESULT.json`、`REPAIR_EXECUTION_RECORD.json`。修复脚本 SHA `207f671527298e12f129481d58a765aab321caad24fb83d2013ceb23236dc8c6`。BEFORE SHA `ee9d1cba8f31f656f69c176f3ae1816aa1de6e28dab39fb7ce19e8ba5aeb4204`，AFTER SHA `1bac84660f6abd5b367079a1d81daeda9d7be2c16b60960e6875c9b7e251b58a`。

所有操作实际在 x230 Linux 执行。worker 历史状态目录名包含 “mac” 不代表本轮用了 Mac。

## 正式 HIA 原请求、原收据和终态

新建独立研究 context `ctx-42ab296380b34ec1ae2c73b8e0fc5b4a`，SHA `5c797fffce1a81c33e035c246139e6e7ff4634c9be770ad406ff759a9d0fa232`。没有复写旧 context、修改 HIA 分支或部署候选。沿用原 source、objective、workload、costpolicy 与 budget：1 candidate、256 MiB、model tokens=0、native 30 s、context 1800000 ms。objective 始终要求全部三项 claim，没有降级门槛。

| 步骤 | 原 job | 观察结果 |
|---|---|---|
| context | `1a25dd70c0e-10ced-1db` | completed，新 research context |
| candidate | `1a25dd77a43-10ced-1df` | 相同 Core |
| core verify | `1a25dd7b805-10ced-1e1` | core_admission proved |
| native emit | `1a25dd7f5c7-10ced-1e2` | 相同 object/ELF；hia-direct；使用 linker |
| native verify | `1a25dd8398f-10ced-1e5` | 全部三项 proved，authoritative succeeded / exit 0 |
| evaluate | `1a25dd89710-10ced-1ec` | unchanged、workload/report/termination complete、adopted=false；authoritative succeeded / exit 0 |

关键原件都通过 artifact API 完整分页读回，保存原 UTF-8 字节后验证 SHA：

| 原件 | SHA-256 |
|---|---|
| `official/VERIFICATION_RECEIPT.json` | `40100f911f2a3b1d800b1d1a6258e8dd8c59a4e05208dca8becc9199dc2e12ba` |
| `official/LOWERING_EVIDENCE.json` | `3b447bbcc47091d6a4a31b215a725bf2d6e62288aa2b9fb806f7399deed6486c` |
| `official/EVALUATION_RECEIPT.json` | `37d7623f35ce247c15fe77784443c35f1ca1e09872903abd44e623fdae8cf322` |
| `official/COST_LEDGER.json` | `4951fc9300e5b50a662959d1a66c279bde1b1d6b40592df7de5eb0987f476fb4` |
| `official/MEASUREMENTS.json` | `6de78705880a68a961bc9ec371a8e2d2597320853d07a1ad8e1c6f8648f76bed` |

全部原请求、响应、安装身份和进程终态见 `official/REQUESTS_AND_REPORTS.json`。正式 lowering 的 SMT 身份与独立运行相同。证明使用独立 Safe Core/x86/ELF 模型验证最终映像；encoding check 的完整 native rederivation 是另一项检查，不能与其混淆。

正式 measurements 对 baseline 和 candidate 各执行同一冻结 35 例，均完整返回且无 mismatch；这些重复执行不是新增独立语义样本。指标是 artifact_bytes，二者都为 13712、结果 unchanged。测量报告本身只验证有限 workload，独立的 lowering 收据才承载其限定域内的全输入模型证明。cost ledger 明示 external_costs_complete=false、full_search_cost_complete=false、net_optimization_benefit_proved=false，不能把服务观察到的成本前缀当作完整优化成本或训练速度证据。

## 保留的失败历史与未证明事项

旧 context 过期时的 E_HIA_BUDGET、旧 Python/system-lib 不匹配、下载超时、首次私有准备脚本内部属性探针 exit 1，全部保留在原目录、`initial_records.json`、`build_records.json`、`private_ready_records.json` 及本文件更新前副本中。它们是历史失败，不再被误用为当前门未完成的证据，也未改写为成功。

当前证明仍信任已标识的 Python checker、Core/x86/ELF 模型、Z3 和哈希实现，假设 SysV caller 提供有效 16 KiB 栈、loader 映射正确、libc abort 不返回。正式 agent profile 只接纳一个无符号 scalar、无环函数和空 foreign export manifest。它不证明完整硬件 ISA、整个 HIA 语言、任意 native caller、并发、信号、侧信道、时序或真实学习系统安全性。全量权重编辑到 Circuit 的收益和稳定性仍需要另行完成模型、域、输入和真实未见任务验证。
