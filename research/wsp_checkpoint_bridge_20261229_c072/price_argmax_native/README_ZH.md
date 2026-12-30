# HIA PRICE 分组 argmax：一次冻结资格的实际结果

## 结论与交付范围

冻结的 HIA 数值组件已在 Linux x86-64 上编译为原生 ELF 并执行一次，退出码为 0，结果为 `PASS_FROZEN_NUMERICAL_COMPONENT`。资格结果记录于 `qualification/qualification.json`，SHA-256 为 `d2f20276e53d2ea10a54a17c618d4dd516954a6f66a11ede3940249741ce93fe`。原始逐调用记录、对象文件、共享 ELF、Core、构建回执与实际执行回执均保留。本次没有修改冻结后源码、调整测试集或重试资格。

它补齐的是一个明确的数值能力：对每行 2..16 个连续有效的有限 FP32 logits 求首个最大值，对 1..64 行按标签计数，并判定候选正确数是否严格高于原模型正确数。已有单输出线性 MSE/action-value gate 不能替代这项七候选分类判定。这个组件仍未接入公开 Runtime MCP 的质量编辑接口，也没有建立模型、样本、标签序列、输出与执行来源的可信绑定；本包没有调用 artifact restore。

已知真实 fixture 来自此前完成的 `full_forward_cpu_v2/RESULT.public.json`（SHA-256 `ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86576511c8678bf`）中的原顺序 child 与预选 direct 候选的三行七候选 FP32 logits。提取器逐项核对 JSON 数值转 FP32 再转回的无损性，保留精确位模式与标签 `[3,3,1]`。本次 HIA 原生回放得到 **0/3 → 0/3，拒绝**，decision word 为 `0x0000000703000000`，低八位状态为 0。它验证既有结果的数值接线，没有产生新模型推理、拟合、观察或盲测收益证据。

## 实际数量及证据

| 项目 | 实际结果 |
| --- | --- |
| 冻结单行测试 | 2,210 行 |
| 其中 winner × label 穷举 | 1,495 行，即 n=2..16 的 n² 之和 |
| FP32 次序边界 | 512 行 |
| 首项并列 | 90 行 |
| 非有限值 / 非法 n / 非法标签 / 非规范 padding | 84 / 4 / 9 / 16 行 |
| 分组严格改善比较 | 48 对 |
| 状态、阶段、界限控制组 | 38 组 |
| 主机 u64 传输拒绝 | 4 项；不计作原生调用 |
| 语法有效但伪造历史的边界演示 | 1 次原生 decision 调用；可通过，明确不具备历史认证能力 |
| 实际外部原生 ABI 调用 | 9,489 次 |
| 独立 oracle 比较 | 全部匹配 |
| 真实 fixture 的原生调用 | 15 次，包含三行×两个模型的计数与最终比较 |
| 资格尝试 / 自动重试 | 1 / 0 |

实际 ABI 调用按函数为 `price_row_first` 4,660 次、`price_row_finish` 2,182 次、`price_group_begin` 110 次、`price_group_add` 2,472 次、`price_quality_decide` 65 次，总和为 9,489。它不等于单行 case 数，也不计 HIA 函数内部 helper 调用。

`qualification/observations.jsonl` 包含全部 9,489 次调用的函数、十六进制 u64 输入、返回值和期望值；其原始长度 2,564,516 字节，SHA-256 为 `ce5c4796b5962cc09efb1af4d26d0c96b5d2d64a2d33eba489cdd30a6fe773c0`。公开精简包可无损压缩该文件；压缩不会改变原始日志身份。

## 原生实现与接口合同

源码只公开五个标量 u64 ABI 入口。`price_row_first` 接受 n、label 与四个 packed words，每个 word 装两个 FP32 位模式；最多处理前八项。n>8 时生成 pending 状态，`price_row_finish` 处理后八项。n≤8 的已完成行、重复 finish、遗漏第二阶段、非规范未使用槽和非有限有效值会被拒绝。两个循环各最多执行八次。接口没有外部指针、借用缓冲区或动态堆分配。

有限 FP32 的次序由 IEEE-754 位模式实现：同号正值按无符号大小排序，同号负值反向排序，正负零相等；只有严格更大时才替换 winner。因此 ±0 并列和其它等值并列均保留最先出现的索引。有效槽可以包含 -0，未使用 packed 槽必须为精确 +0 位模式。这里 n 表示从索引 0 开始连续有效的候选，不能表达任意稀疏 candidate mask。

行状态与分组状态均有固定 tag、字段范围、保留位和阶段校验，完整布局见冻结 `PROTOCOL_ZH.md`。分组记录满足 `correct ≤ seen ≤ rows ≤ 64`。比较要求两侧 rows、n 一致且均已完成。返回 decision 的布局为：低八位 status，随后八位 before_correct、八位 after_correct、八位 rows、八位 n，最高 24 位为零；invalid 单独返回精确整数 2。调用者必须显式判断 **`(word & 255) == 1`**。不能用 `bool(word)`，也不能把整个 packed word 与 1 比较。

格式校验不能证明传入状态经过了真实历史。协议刻意保留一个语法合法的伪造完成状态，原生比较器会接受其中虚构的改善；这不是可信模型质量证据。不同标签序列、不同样本批次、非同一候选模型输出、回执伪造与状态重放仍须由外层来源和批次绑定解决。

## 编译与执行身份

| 产物 | SHA-256 |
| --- | --- |
| HIA 源码 `price_group_quality.hepta` | `c8a51b3145184825f31fae2f42112eafd257d3e73d67a49f0df202b3b948ea87` |
| driver `qualify.py` | `a1f47e47e404a18df798f99a9e806436325706f532e965f657e23e61f7036734` |
| 冻结协议 `PROTOCOL.json` | `390bd3694943dd3eb5111b255d595490c48cf5027181ba166fc23b9cd3d71815` |
| 真实 fixture | `fbe4ec66850f0f4189626328ec0d36828b9daedea196874d65238a6f36d8ad95` |
| Core 文件原始字节 | `ca13ef8f6f997c3469c79b5db7af2f3f76671b33273bc7ab9889c3d92df4f9e4` |
| 构建回执中的 Core 规范 JSON 摘要 | `b127a77173ab5dc2f786c8c92fd10148f7f69a6136399f0a0b61eff1832f14e7` |
| 原生对象文件，18,760 字节 | `b2ecc1174b69822f73da6a4445b8bf87befa800942ae2ee4ac3e29facea1d1da` |
| 原生 ELF，30,608 字节 | `33729b7830501b2ca66a438543a2224ef48aa9328d481c47bd8e67ba047673bb` |
| 构建回执 | `507981dac5970452157aa67c27f1a4e2a5c2d59bafdcfec829bbbab2923a2348` |
| 实际执行终态回执 | `d06ec4d67f45e9edbcc53cc85cd7e1dd093233f68eca2e80dd5345c5ee45c8fc` |

使用已审 HIA frontend/backend，由 hosted Python 驱动直接生成 x86-64 指令与对象，GNU ld 仅完成链接。选定后端实现 SHA-256 为 `b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98`，GNU ld SHA-256 为 `d2766988b6a1b1d1518cdc09242e726d1f24e151e16410ada3092b11ffd9081b`。没有将算法替换成 Python、C 或 Rust，也没有使用 LLVM 或外部汇编器。构建回执确认为五个预定导出，machine text 为 16,891 字节。

`core.json` 的缩进、空白与末尾换行使其原始文件摘要与构建回执的规范 JSON 摘要不同；两者分别列出，不可混用。规范摘要按解析后的 Core JSON 排序键并以无空白 separators 编码计算。

构建回执保留其原始 `native_emitted_not_executed` 状态，它只记录构建时点，不能独自证明执行；后续 `qualification.json`、逐调用日志和退出码回执提供实际执行证据。这个有限执行资格没有证明整个 HIA 编译器的语义保持或机器级 refinement，也不是全语言内存安全证明。链接器、loader、libc、硬件和 host 仍属于运行信任基础。后端并非完整自举编译器。

## 资源与复现

单次资格约束为一颗 CPU 的 affinity、nice +10、每进程地址空间 512 MiB、CPU soft/hard 60/70 秒、wall alarm 180 秒、单文件 16 MiB、linker timeout 30 秒及最多 25,000 次外部 ABI 调用。地址空间限制是 **per-process**，不等同于 cgroup 对父子进程总内存的聚合上限。

实际记录的主过程 wall 为 1.885352109 秒、CPU 为 1.738100875 秒、最大 RSS 为 26,336 KiB。资格输出时间为 2026-12-30 04:54:34 UTC，即纽约时间 2026-12-29 23:54:34。保留的调用起始与终态观察时间分别为 04:54:31.526 UTC 和 04:54:36.050 UTC；它们与 driver 的内部计时口径不同。

需要复核时先检查 `MANIFEST.json`、协议 source pins、后端 SHA 与完整日志身份。原始执行命令见 `EXECUTION_INVOCATION.json`。对另一输出目录进行新执行会产生新的资格尝试，不能覆盖本次冻结目录或把新回执并入旧的 attempt 1。读取源码、解压日志、重新计算文件哈希与检查记录不算重新运行资格。

## 与 Runtime 和模型研究的关系

独立审查在执行前检查冻结源码、接口、fixture 与预声明 case 流（`INDEPENDENT_SOURCE_REVIEW_ZH.md`）；执行后逐条读完 9,489 条日志，用独立 FP32 数值解码与状态打包规则重算，并静态核查 ELF、构建及执行身份（`INDEPENDENT_RESULT_REVIEW_ZH.md`）。后者 SHA-256 为 `a5435a18748161efcea48b09f2f3d067f75a00fa8102fba447a0ee215ab683ca`，没有重编译或再次加载/调用 HIA。ELF 另有 `abort@GLIBC_2.2.5` 未定义引用用于后端 trap；它不是额外业务入口，也不能将该 ELF 说成没有运行库依赖。

本包没有改动正在独立 CI 的 Runtime commit `0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3`，也不继承该 commit 尚未完成的 CI 资格。旧 Linux Runtime 原生 artifact patch/restore 链与本 HIA 数值核各自已有独立证据，但本次没有把它们组合成正式 MCP quality gate 或自动恢复事务。

完整 PRICE 分类流程、可信执行回执/模型摘要绑定、批次标签绑定、稀疏 mask、完整 NDU 全局目标、收益及生产恢复仍超出此组件的范围。真实 fixture 的 0/3→0/3 仅确认应拒绝这个已知结果；它没有把旧训练样本转变成独立泛化评估，也没有证明直接权重编辑提升模型能力。
