# B1 正式 ROG 输入：独立静态审查 V1

结论：GO_STATIC_WITH_LIMITS。对本次明确冻结的 ROG 输入与既有 B1 生产源码，未发现确定的运行前阻断。本报告没有启动正式 study、curator、Reader、HIA 或数值资格，也没有读取正式 T/V/E feature/label payload。它不替代根代理的最终 inputs 身份核对与 study GO。

## 1. 真实输入与源范围

已全文读 FORMAL_INPUT_RECIPE、FROZEN_ASSETS、FORMAL_PLAN、ACTUAL_HOST_INPUT_OBSERVATIONS、RUNTIME_OWNER_CONTRACT、PREPARATION、原 curator GO 模板、现已写成的 ROOT_CURATOR_GO，以及历史/静态转移原件。另完整读取 ROG 的 14 个关键生产/引用源与原 manifest，并针对 IPC、artifact lease、实际调用方式读取 Pocket 已资格 A2 V9 的九个原 Rust 文件。

ROG SOURCE_MANIFEST_B1.json 为 12319 B / f9d7b1ee3f7adb6a2e0323ec96bde0205f0e314c0b7b38603f0f3e950d1219d5，与原 Pocket B1 一致。逐项比较静态转移原件的 actual_destination：73/73 个原文件的目标路径、大小、SHA 相符；整个转移清单为 80 项。这里是原回执与冻结清单的独立对照，不冒称本轮又全文重读了所有 73 个文件。正式入口仍实际校验完整 source manifest。

## 2. 资产复制与可执行来源

27 字段的 configuration_template 与 FROZEN_ASSETS 的 14 个角色逐 FilePin 相等。十项 planned copy 的 origin/destination 大小和 SHA 一致，origin 路径不同于 destination，均匹配原主机 origin 清单。总复制量为 73,554,388 B，低于生产 assets() 的 160 MiB 上界，最大单文件 A2 为 73,264,664 B，低于其 128 MiB 单文件界。

十项包括 A2 binary、A2 manifest、A2 原资格回执、五份编码源和两 HIA 库；Python、baseline lock、curator result、同一个 T1 normalizer 原位保留。encoder 与 quantization 的源字节相同但目标角色/路径不同，这是明确的角色绑定，没有覆盖同一文件。

assets() 在所有 actual bytes 检查后把 A2 目的文件设为 0700。原 binary 的静态传输与解压不冒充新运行；原 A2 资格属于 Pocket 的相同 binary/source，ROG 仅有静态转移。原资格文件和来源 manifest 不改写为 ROG 资格。

## 3. A2 的具体静态平台检查

本轮只读取了原 A2 binary 的有版本绑定 ELF 小片段，未运行 binary、解释器或动态 loader。解析得到：

- ELF64、小端、x86_64、PIE。
- PT_INTERP 为 /lib64/ld-linux-x86-64.so.2。
- DT_NEEDED 恰为 libgcc_s.so.1、libm.so.6、libc.so.6、ld-linux-x86-64.so.2。
- 所需版本最高分别含 GCC_4.2.0、libm 的 GLIBC_2.29、libc 的 GLIBC_2.38、loader 的 GLIBC_2.3；没有另一个未识别的非系统 DT_NEEDED，也没有此 dynamic table 中的 RPATH/RUNPATH 项。

ROG 四个实际系统库的只读 file_info 与原 ROG baseline34 资格留存的 mapped objects 逐大小/SHA 相同。原 dependency lock 记录 x86_64/glibc2.43；这些事实未显示缺失库或已知版本门槛不兼容。它们仍不是一次 ROG A2 动态 ABI/功能资格，也不证明所有延迟加载路径和硬件行为。根要求不追加跨主机重资格，本审阅没有追加。

## 4. IPC 与固定 artifact lease

从原 invocations.py 的固定 operation 格式与 A2 contract/issuer 源推导：短 transport root /home/qian-qi/a4b1 下，声明域内最坏 operation 目录长度为 40 字符，低于两端共用的 72 字符目录门；加上 /issuer-063.sock 后为 56 字符。A2 的 issuer 文件名使用此明确短目录，不把长科学证据目录当 Unix socket 目录。本配置没有旧的 socket-path 长度阻断。

owner_expires_ms−owner_valid_from_ms = 259,200,000 ms，恰为 72 小时。它们在所有 56 unit 和两代共享，不按窗口续期。A2 profile/driver 会检查原固定 lease，且每次执行另绑定实际 CLOCK_MONOTONIC 截止。若之后排队导致 lease 过期，应按原合同拒绝；本报告不授权改时间或续租。

原 56×1200 秒科学预算、每 unit 128 MiB、2 GiB cgroup 上限和无重试保持。67,260 秒外层限额是原 67,200 秒分母总预算加 60 秒末端 instrumentation 的计划上界，不代表预先保证各臂都能完成。

## 5. 依赖与实际方法入口

FORMAL_PLAN 使用已固定 Python -I -B，六个 BLAS/OpenMP/NumExpr 线程键均为 1，与原 dependency_guard 完全一致。source loader 先加载只含标准库/函数定义的 frozen 引用；prepare 再调用原 activate，之后才加载 fixed_schedule 和访问正式数据。

activate 在任何 NumPy/SciPy/Autograd 导入前校验实际 Python、完整 package 文件/元数据清单、wheel、隔离/无优化/无 bytecode 标志和禁止的额外覆盖键。正式新进程会记录实际模块来源与 mapped objects，并在结束时 verify_unchanged。未读正式数据来代替这些检查。

已只读原 ROG baseline34 的 DEPENDENCIES_BEFORE/AFTER 与原结果：同 dependency lock SHA、同三个实际模块来源、同六线程环境；原后置映射未变，人工资格 PASS。该历史资格已经完成，此次没有重复调用 grad/BVLS 或资格器。当前 ACTUAL_HOST_INPUT_OBSERVATIONS 内嵌 lock 的 STATIC_LOCK_NO_PACKAGE_IMPORT 是原锁文件的冻结状态，不应被读成“历史上从未执行 baseline34”。

## 6. 两 PID、科学留存与历史边界

正式 topology 只有原 h supervisor 与 controller；runtime_owner 以原 request/intent/child/launch/runner、boot/start ticks、PPID、namespace、argv/executable 和 cgroup 绑定。开始/阶段边界的 quiescence 要求精确两 PID；A2/native/curator 是 controller 同步管理的子进程，计入同一 cgroup。未知或未退出子进程不会被解释为零调用。

B1 entry 的首次 origin 先于源码/输入检查，初始区间通过 actual owner snapshot 绑定。资产验证与新复制、依赖加载、独立 curator、科学步骤和结果留存继续进入同一本 gross/shared 账；历史原件仍单列 null。源中的末端资格按 56*unit_gross_ns+all_shared_science_ns <= 56*1200000000000 判定，科学 result/COST/chain 写完才完成科学采样，末端 measurement receipt 的有限尾部与原 h 权威终态分列。

HISTORICAL_COST_INVENTORY 明确 raw_to_result_complete=false、historical_total_active_ns=null、unknown_replaced_with_zero=false、exhaustive=false。它保留原 A1/HAR 与 A2 费用范围报告及旧失败引用；静态跨主机取得固定资产不被改报成零历史科学成本。不能据此宣称原 raw-to-result 全成本缺口已闭合。

## 7. curator → inputs → study GO 无循环，E 门不变

现 ROOT_CURATOR_GO_B1.json 已实际读回：1215 B / SHA 92383abe2293ae39e5701ef6f3c40ec8d09bf4a0817140a0f93f1e6d7da1bf04。它仅绑定 source manifest、原 CURATOR_RESULT、固定 catalog 输出、60秒、独立 curator 身份与零模型/更新；不要求未来 inputs 或 study GO 的 SHA。

因此可先得到 curator GO FilePin，再按 recipe 唯一替换 configuration_template.curator_catalog_request.go，写成最终 EXECUTION_INPUTS，最后由 study GO 绑定其完整 SHA 和同 curator GO。运行时 child packet 可以同时引用已经存在的最终 inputs 与两个 GO，不形成文件身份求解循环。不能用旧 curator_catalog_entry.py 的另一套独立 entry 合同替代本 B1 的父计量 child；正式路径实际使用 catalog_setup → curator_catalog_child。

独立 curator 仅按其 GO 处理 label IDs/hashes，父 controller 计整个子过程；learner 的 E feature/label 释放仍由原 112 个 generation terminals、完整 cost audit、全部 56 个已知 gross/shared 预算门和唯一 release 控制，未被 curator GO 提前授权。当前审阅没有打开任一正式 label/feature 文件。

## 8. 最后需绑定的对象

已审的是 recipe 与实际 curator GO。最终 EXECUTION_INPUTS 仍须只有上述唯一 FilePin 替换；对应 hash 与 root-authored study GO 应由根再作 exact byte 核对后派发。没有提出源码修改、额外方法、换种子、增加测试或动态跨主机资格。结论限于当前冻结输入的静态可运行性；正式效用与实际成本尚待原计划真实结果。
