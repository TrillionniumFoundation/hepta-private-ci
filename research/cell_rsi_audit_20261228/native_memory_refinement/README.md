# 两槽 Q12 MEM：unsigned 入口与独立机器精化

本阶段获得了一个有界但实际完成的结果：新增的 **64-op、单函数、单代码块、unsigned MEM 内核**，对工具绑定的确切 Core/object/final shared ELF，通过了独立 Core/x86/ELF 模型中的全输入精化检查。随后在已确认允许执行的配置主机上，真实调用同一新 ELF 重放原来保存的 **352724 条请求**，与旧 signed ELF 保存的返回字节 **0 差异**。旧核、旧学习实验和生产 slot 均未替换。

## 三层证据

1. `ABI_EQUIVALENCE.md` 与 `THEORY.md` 给出全 64 位参数表示的代数桥接：payload 按 two's-complement 位解释，状态、opcode、地址的非法输入都保留原拒绝行为。候选 2 用缩放后的掩码比较和受限乘法消除移位，推导见 `candidate_2/SHIFT_FREE.md`。这项 Core 桥接没有被冒充成旧 ELF 的机器证明。
2. HeptaRuntime 的 `h_hia_verify` 实际调用 `hepta.hia_safe_core.validate_safe_core_artifact`，独立读取已经生成的 object 与最终 ELF。原始记录明确 `producer_reemission_used=false`；它不是重新生成同样的机器码来代替语义检查。
3. `replay_1/RESULT.json` 与原始调用日志证明消费者实际加载该新 ELF，并以四个 `c_uint64` 参数调用原 32 字节请求。重新记录的 11287168 字节请求和 2821792 字节返回，都与旧持久化记录完全相同。重复这些旧输入是工程回归，新增科学样本和训练次数均为 0。

## 独立模型检查的实际结果

| 义务 | 结果 |
| --- | --- |
| 调用者前提存在可满足状态 | SAT |
| 机器访问能越过允许的内存范围 | UNSAT |
| SysV 栈对齐或保存状态能够被破坏 | UNSAT |
| 输入能够缺少终止的 Core/机器模型结果 | UNSAT |
| Core 与最终机器映像在返回、abort 或调用者字节上能够不一致 | UNSAT |

五份原始 `.smt2` 查询均已从实际服务逐页读回并核对 SHA-256，保存在 `candidate_2/queries/`。原始证明证据为 `candidate_2/NATIVE_EVIDENCE.json`，原始验证回执为 `candidate_2/VERIFICATION_RECEIPT.json`。Z3 为 **4.15.4**，Python binding 与实际 solver library 的摘要均包含在证据里。验证核心耗时 **0.411484 秒**；模型遍历 1 条 Core 终止路径、16 条机器终止路径、315 条解码指令和 657 个符号执行步骤。模型观察的最大栈使用为 712 字节，但调用者前提仍要求提供 **16 KiB** 活栈空间。

| 绑定对象 | SHA-256 |
| --- | --- |
| 原始候选 2 JSON | `898b5612c3ff621ef47178da6afb3187d9dc268dac00069ca1d07daea7c8051e` |
| canonical Core | `ccd620d31b12fcd5c3db124526da54ffb77ac139b85d81c2ce29598a3e1c5b03` |
| 实际 object | `1aa942a9206426fce45a19a9dd32462520cee3f08df224f8e74d54cd09051b31` |
| 实际 shared ELF | `abe825ecd18afd220f421fd3546d763ef774bb611076d4f83b04693519ea7cf3` |
| 独立验证回执 | `f0d1db6c7b91ad6e8d5bab94bd150402624ba5d64823045232921aa08d33c81c` |

最终 ELF 为 13728 字节；直接生成的 text 为 1985 字节，函数 frame 为 640 字节。没有 LLVM、外部汇编器或 C/Rust 代码生成替代路径；shared 链接由回执识别的 GNU ld 完成。

## 实际调用与成本

回放前重新读取了主机能力和硬件：配置允许 operator 执行，Linux x86-64、Intel Core i5-3230M，内存可用约 5.78 GiB。任务使用独立目录，以一个 CPU 配额、256 MiB 内存上限、nice 15 和 60 秒超时请求启动，不分配云实例。解释器是 CPython 3.12.3，glibc 2.39。

实际 `attempted = returned = journaled = 352724`；其中合法返回 100176，拒绝 sentinel 返回 252548。逐调用写入并最终同步的日志已收集和解压校验。回放循环及日志同步耗时 **2.497325 秒**，CPU **2.463320 秒**；包含压缩等准备/收尾阶段的进程峰值 RSS 为 **45960 KiB**。进程 supervisor 从创建到终止为 6.560 秒，退出码 0，stdout/stderr 完整且持久化。模型设计、交互及网络传输成本未完整计量，不能把它们记为 0，也不据此宣称净性能收益。

原 `COST_POLICY.json` 中的预期 HIA workload 调用数为 0：本阶段没有调用 `h_hia_evaluate`。后续单独授权的真实差分回放在自己的 `REPLAY_FREEZE.json` 中固定为 352724 次，并由实际进程回执记账。不能用前一阶段的 0 去掩盖后续的执行成本。

## 保留的失败

首个候选为 62 ops，Core 接纳及真实 ELF 生成成功，但独立机器检查明确返回 `unsupported`：`int.shr.checked` 不属于当前 Safe Core 检查域。该候选原 Core、object、ELF、错误原因和空 SMT query 集全部保存在 `candidate_1/`，没有被覆盖。

候选 2 首次沿用旧 context 时，因 120 秒 context 生命周期已过而被拒绝；原作业日志确认其终态为拒绝。随后为这个已经独立冻结的新候选建立 600 秒 context，保留原 60 秒单项 native 验证上限及同一 checker。另保留一次客户端取错 receipt 字段导致的 schema 拒绝；该错误没有创建编译作业。这些记录与有效结果分别存放。

## 可用范围和最小接线

消费者显式绑定新符号 `hmem_step_q12_u64`，使用四个 64 位 unsigned 参数和一个同宽返回值。已有 signed payload 的接线只保留其 64 位表示；本次回归直接将原 `<QQQq` 字节按 `<QQQQ` 读入。所有 JSON 大整数由 Python 精确整数序列化，不能经二进制浮点 JSON 往返。调用方仍负责会话、代际、事件序号及前驱状态身份；返回 `2^64−1` 表示拒绝，不能将其提交为合法后继状态。

证明覆盖的是这个精确内核在已声明模型内的所有入口位串。Python checker、Z3、Core/x86/ELF 模型的正确性、真实 loader/abort/stack、并发和硬件故障仍有明确边界。这里没有全硬件 ISA 的形式化证明，没有整个 HIA 编译器或 Hepta 系统的健全性结论，也没有学习 gate 正确、RSI 完成或生产采用的结论。自然任务的表示、错误写门和跨会话策略仍属于独立问题。

可在仓库根运行以下只读绑定检查。它校验冻结源码、实际二进制、五项查询、完整作用域和回归日志，不执行 ELF，也不再次调用 solver：

```bash
python3 tools/cells/native_memory_refinement_20261228/verify_bundle.py --check-manifest
```

`PUBLIC_FILES.json` 是精确公开清单，所有条目小于或等于 512000 字节；私有 runtime 端点、绝对主机路径和传输包装不在清单中。构建信息的公开投影保留原始回执摘要及所有与程序/工具链有关的身份，实际 science 输出、SMT 查询和调用字节不做语义删改。

## 交付核验器的优化模式修复

独立交付审阅发现，首版 `verify_bundle.py` 使用 `assert` 检查，Python `-O` 会移除这些语句。它现已将全部 32 项检查改为显式 `need` / `ValueError`，以便优化模式下仍拒绝不符证据。首版源码、首版回执和首版清单的身份完整保存在 `delivery_review_1/`，不作为当前有效核验器。隔离副本的一字节 SMT 篡改控制要求普通模式和 `-O` 都拒绝，原包要求两种模式都通过；此检查不执行 ELF、solver 或学习任务。
