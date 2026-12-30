# 固定 NDU 门：记录公式的有限规则精化

本包补齐固定 NDU 单调性门的第五项精化义务。在原 Core/x86/ELF 模型和 caller 合同下，精确绑定的最终 ELF 与 Core 对全部五个原始 u64 参数的返回、abort 以及调用方字节观察一致。原第一至第四项求解结果继续复用；第五项改用预先审查的有限规则与 ROBDD 消费原已保存公式。唯一新执行成功，新增求解器查询、被检 ELF 调用和模型调用均为零。

## 三个阶段分别保存

| 阶段 | 实际结果 | 原件目录 |
|---|---|---|
| v1 加载 | 资源读取接口失败，exit 1，query 0 | `../ndu_box_machine_proof/` |
| v2 SMT | 原四项达到期望，第五项 UNKNOWN / out of memory，exit 1 | `../ndu_box_machine_proof_resource_v2/` |
| 本包有限规则 | 完整第五差异公式 BDD 0，全部六项控制与终态核对通过，exit 0 | 本目录 |

旧失败和 UNKNOWN 永久保留。新包没有将旧 UNKNOWN 改成求解器 UNSAT，也没有扩大旧 256 分区门、增加内存或再次位展开乘法。`../NDU_ORIGINAL_PROOF_PACKAGES.public.json` 提供两份原封包的固定身份与复制范围。

## 精确目标与可证明范围

最终 ELF 为 13,728 字节，SHA `8e1e89768c968ba059f74ba1a28a82ddb440da7820cc6673c07376d5aeb6929f`；object 为 2,344 字节，SHA `7980636ffc14726efc0be157e217e121ca1c497aa1facd3945c6d77ffaa345ce`。Core 文件 SHA 为 `fea99d354f9c46a94c1dbb68c55ec58dcf86e65c82fe1801dee147d656f971ea`。这些文件只作为精确身份输入，本包不复制或加载目标二进制。

门接受五个原始 u64：`n, b, d, m, delta`。先验证 `1≤n≤256`、`0≤b≤256`、`1≤d≤65535`、`0≤m≤256`、`1≤delta≤256`；域外返回状态 2。域内按整数比较：

\[
b^2(n-1)^2m^2\delta
\le d^2n^2\delta+d^2(n-1)m^2.
\]

成立返回 1，不成立返回 0。接入者只能将状态 1 当作准入；状态 2 不是 truthy 准入。门比较固定有理参数，不能自动替代实际 binary64 参数或生成参数的数学假设。

本次新证明消费第五 SMT 的精确字节：27,766 字节，SHA `c94e24bbe4dfe5f17bebb93be6a4a4b930a88451caf14210b7d022a2cb02243a`。原三个 caller 前提保持原样；第五差异在更宽的布尔过近似上已经恒假，不额外假设参数落在数值域内。原四项仍承担 caller 非空、内存访问、ABI/栈以及全部输入终态覆盖的义务。

## 方法与独立审查

`DESIGN_AND_RULES_ZH.md` 给出每条有限规则、完整覆盖条件、负控制和失败语义。解析器执行 SMT 同时 let 绑定，严格类型化；只接收声明的操作。重写使用恒真无符号高低位顺序、端点和布尔恒等式。乘法及其余算术项保留为共享不透明项，不进行数值求值或位展开。

每对同宽无符号项用 equality/less 两个布尔变量表示三分顺序。不同项对之间不添加传递性或一致性假设，因此得到实际赋值的过近似。整个原差异式的 BDD 为 0 足以推出原差异不可发生；某个控制的 BDD 非零只表示该抽象未证明它，不自动称为真实输入反例。

数学和运行接线在执行前分别经过 `INDEPENDENT_MATHEMATICAL_SOURCE_REVIEW_ZH.md`、`INDEPENDENT_RUNTIME_SOURCE_REVIEW_ZH.md` 及 root 审读。执行后原数据的只读核查另存；没有为了结果审查再次运行消费者。

## 唯一执行及原始证据

协议 SHA：`f69debce8358dfc53f33983b777f326154a8b7a8a388d2d164d292e6d7e7db40`。原工具会话 14150，exit 0。RESULT SHA：`f1489ae8948d62daa061d37482de08f334cb383b862242f21ebf1fbacc3c8cae`。

| 检查 | 原始结果 |
|---|---|
| 整个第五差异式 | BDD 0 |
| let 同时绑定 / 错误顺序绑定控制 | BDD 0 / 1 |
| 错误状态 2 改为 0 | BDD 65，未证明 |
| 最终无符号比较反向 | BDD 3478，未证明 |
| 不支持的有符号顺序 | 拒绝 |
| 完整终态 | 每侧 17 个；每侧覆盖 BDD 1、136 个互斥配对；17 对完整对应 |

原计算为 577 个 typed DAG 节点、3,479 个 BDD 节点、44 个布尔变量、98 步有限重写。42 项输入前后身份相同，全部源仍等于执行前冻结版本。wall 0.466046 秒、CPU 0.352374 秒、最大 RSS 19,264 KiB；单 CPU、nice 10、512 MiB 地址空间门。没有读取 cgroup OOM 计数。

`qualification/RESULT.json` 保存计数、终态、身份和资源；`DERIVATION.json` 保存完整有类型 DAG、BDD、映射及规则记录；`PROGRESS.jsonl` 保存进度；`OUTPUT_MANIFEST.json` 是运行原始三件输出清单。`EXECUTION_TOOL_RECEIPT.public.json` 是 root 的实际工具初始/终态。`SOURCE_MANIFEST.json` 保持原执行前身份，最终交付清单另用 `MANIFEST_PUBLIC.json`。

## 限定

本包信任既有 Python Core/x86/ELF 语义、规范 Core 验证器、原四项的固定 Z3 实现，以及本次经审读的解析/重写/BDD 程序和执行环境。它没有机械证明这些实现对完整硬件 ISA 的精化。loader 映射、有效栈、立即绑定的非返回 abort 和顺序调用假设继续成立；并发、信号、硬件故障、侧信道等不在本观察范围。

这是一个具体数学门的固定字节精化结果。它不授予执行或模型晋级权限，不证明所有 HIA 程序，不验证 NDU 概率律的真实性，也不产生 checkpoint 修改、泛化、交易许可或收益改进。原 9,380 次 native 有限输入资格、原数学充要条件与本包全输入模型精化是互补证据，三者范围分别保留。

包内只保存小型公开源码和证据；不复制 22 MiB 的 Z3 依赖、私有模型或目标二进制。没有自动重试或 fallback。
