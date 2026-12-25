# 原始 binary64 位 → RNE 定点：五尺度标量资格实际通过

本次唯一正式执行完成 **84,035 次调用，全部返回并核验**。其中 **43,250 次成功转换、40,785 次预声明拒绝**；拒绝必须返回正确的完整 u64 状态，且所有自有分配字节保持不变。两次构建、唯一 worker、driver、新 outer 与父 collector 均实际退出 0，最终 ECHILD、`observed=[]`、`live_polls=0`，没有 timeout 或重试。[RESULTS.json](RESULTS.json) 保存全部机器可读数值和原件身份；本目录只整理已保存结果，不调用案例生成器、参照、编译器或原生函数。

## 1. 固定来源与已闭合的真实退出证据

科学源与完整 freeze 的预先发布为 [`74ad6d11a87c9f0413030a9649e75d0a4af67aab`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/74ad6d11a87c9f0413030a9649e75d0a4af67aab/research/ndu_completion_20261219/low_cost_control_20261220/raw_f64_scalar_qualification_20261221)。SOURCE_FREEZE SHA256 为 `10ab8b28fceff5783f98ede10bd3dfd901023343f435cc3875dcdb51579215ac`，**89 项指定身份执行前后相同**。只 fetch 对象，没有 checkout/reset；原 scalar 四源、既有 v2 ABI 与 18 actor 资格未修改或重跑。

构建使用固定 Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580`、干净固定 tree、GNU ld 2.44 与 primary CPython 3.12.16。`build_core` 的 object/shared 两次调用及真实 receipt 均保留；这是 hosted direct native codegen，不是自举编译。

本次同时保存了两种不同证据，工具回包未持久化的历史缺口没有延续到本次：

- `execution/OUTER_WAIT.json` 是父 collector 对新 outer 实际 `Popen.wait()` 的退出收据，返回 0。
- `execution/TOOL_WAIT_02.json` 是真实最终 `write_stdin` 工具返回的完整 JSON 对象，chunk `bc1e6a`、exit 0；原 `output` 字符串完整保留。它的 SHA256 为 `dd265da6be3a9e3ea49e7a354bd95e23505abf9697f725b05bd29238ee1900a3`。
- `execution/TOOL_RECEIPT_INDEX.json` 绑定初始 exec、两次 wait、collector 终态和实际父等待。没有把内层已写出的 `passed` 当作尚未退出进程的终态。

完整路径、schema 和证据关系见 [SCHEMA_INDEX.json](SCHEMA_INDEX.json)。绝对命令、进程标识和原始回执保留在完整私有原件；公开投影保留其身份和必要结论。

## 2. 全部预声明案例与状态

| 案例组 | 实际调用数 |
|---|---:|
| 指数分类网格 | 81,920 |
| 中点及相邻位 | 1,860 |
| r=54 | 20 |
| 命名端点 | 140 |
| 自有缓冲区 fixture | 95 |
| **合计** | **84,035** |

数学成功案例使用原始字段构造的 Fraction 精确参照；只有已经确认有效且有限的输入，才另外进入 Python `ldexp/round` 参照。NaN、包括 signaling NaN 的输入位模式，不会先转换成浮点数参与该参照。重复位模式保留不同案例身份，不被当作独立统计样本。

| 完整 u64 返回值 | 含义 | 实际数量 |
|---|---|---:|
| 0 | 成功 | 43,250 |
| 10 | Core input 长度 | 25 |
| 11 | Core output 长度 | 25 |
| 12 | 非有限 | 80 |
| 13 | 有限但超出标量数值域 | 40,620 |
| 1 << 32 | ABI extent | 10 |
| 2 << 32 | ABI nonempty null | 10 |
| 4 << 32 | ABI alias | 15 |

| 固定尺度 s | 实际调用数 | 实际成功数 |
|---:|---:|---:|
| 12 | 16,711 | 8,554 |
| 16 | 16,759 | 8,602 |
| 20 | 16,807 | 8,650 |
| 24 | 16,855 | 8,698 |
| 28 | 16,903 | 8,746 |

成功输出为 little-endian signed i64；原输入是 binary64 的原始 u64 位，数值域为有限的 `[-1024,1024]`，语义为 `RNE(2^s x)`。有号零规范化为整数零。所有成功只允许改变指定 8B output；全部拒绝要求整块自有分配不变。extent、null、相邻与重叠 fixture 均使用 worker 自己持有的有效分配，没有猜测地址或地址 wrap 伪造用例。

## 3. 原始记录、产物与体积

`cases.jsonl.gz` 保存 **168,070 行**：每个序号一条 before_call 和一条 returned。成功/拒绝、完整返回、高低位状态、参照、布局与所有分配前后字节均保存。封存后的只读回读验证了严格序号配对和 gzip CRC/EOF；这个完整性检查没有重算 oracle，也不冒称独立算术审核。

| 原件 | 体积或数量 | 范围 |
|---|---:|---|
| run manifest 成员 | 36 个，6,495,462 B | 不含 run MANIFEST 自身 |
| run MANIFEST | 5,439 B | 另计；嵌套 `files` schema |
| execution manifest 成员 | 21 个，26,263 B | 不含 execution MANIFEST 自身 |
| execution MANIFEST | 2,742 B | 另计；平铺成员表 |
| 完整压缩逐例记录 | 6,114,422 B | 已包含在 run 成员中，不重复相加 |
| Core JSON | 136,745 B | 已包含在 run 成员中 |
| object | 20,480 B | 已包含在 run 成员中 |
| shared ELF | 30,456 B | 已包含在 run 成员中 |

共享库 SHA256 为 `242fe0a60e5055f9f2883cd3c38d161298a0b8e9cf845fb7fc9419e02d18ac55`；两次构建的 object 身份一致。其余产物身份均在机器摘要和原始 manifest 中。

[RAW_RUN_MANIFEST.json](RAW_RUN_MANIFEST.json) 是原 manifest 的逐字节复制，SHA256 `fd5c5b2918b6fffab0d8f9378274bbd2192c3e26e4db99d6db5d0d4c5204e1c9`；[RAW_EXECUTION_MANIFEST.json](RAW_EXECUTION_MANIFEST.json) 同样逐字节复制，SHA256 `e2ae1181840ab9ada0636d90cf601683339a00c3d9d636341a0da1fbfebaa501`。本投影不向原 run 或 execution 添加文件，不改写它们的封存清单。

## 4. 时间窗口须分别理解

| 记录窗口 | 秒 |
|---|---:|
| collector 内部全程，包含 fetch | 60.264607122 |
| 父 collector 对 outer 的创建／等待窗口 | 53.950366071 |
| outer 内部窗口 | 53.830266125 |
| driver 内部两阶段窗口 | 8.610510078 |
| build 实际父进程等待窗口 | 0.631740657 |
| build 内部窗口 | 0.538559637 |
| worker 实际父进程等待窗口 | 7.884622784 |
| worker 内部窗口 | 7.797738232 |
| worker 截至记录点的累计进程 CPU | 7.836749971 |

这些窗口相互包含，不能相加。内部 `elapsed_seconds` 在各自 RESULT/manifest 最后写出之前记录；实际父等待包含相应进程真实退出。outer 包含启动前发布／身份核对，180 秒限制只适用于 owned driver 的 wait，并非全部文件 I/O 的绝对上限。worker 的峰值 RSS 记录为 26,752 KiB，是整个 worker 的进程指标。

84,035 次保存的 `native_call_ns` 相加为 **171,644,138 ns**。它只覆盖 ctypes 调用及返回整数转换，既不等于完整 pipeline 时间，也不是剥离 Python 边界后的机器码时间。缓冲区准备、Fraction/Python 参照、序列化和持久化不在该窄窗口内。这里没有公平基线、重复延迟实验或加速结论。

## 5. 完成范围与后继边界

本结果关闭五尺度标量的实际构建、调用、舍入、拒绝字节不变性及生命周期资格。有限案例不是完整 2^64 输入枚举；一般性理由仍依赖固定的数学推导与已审 Core 语义。

本轮没有读取权重或数据、执行生成器、运行 96 字段联合校验、处理 one-hot/used 关系、接入真实 actor、改变预算菜单或测量 NDU 质量。它不证明旧 F64 softmax 动作的全域等同，也不证明端到端加速。下一阶段需要独立冻结整向量域、拒绝优先级、输入 ABI、无部分写出和原 profile 绑定。

公开摘要明确 `independent_arithmetic_audit_included=false`：本目录的只读整理不代替独立结果审核。后继独立审核原件由总交付单独绑定，避免将日志整理与新科学证据混淆。
