# NDU 有理盒域门：实际原生日志与结果独立审查

## 结论与实际范围

只读结果审查通过。原唯一资格实际完成 **9,380 次 ABI 调用**，每次都有连续配对的 dispatch/return 原记录，全部与运行时保存的精确参考状态一致；另外 **32 次 host 输入拒绝**未增加原生调用。没有发现日志、参数流、具名临界状态、工件摘要或公开终态的矛盾。

本审查没有重新生成 corpus、重新运行 Fraction oracle、编译 HIA、加载 ELF 或调用 native；只读原公开文件，重算其散列、日志计数与源中预声明的字面值身份。新科学运行、模型、solver、权重编辑均为 0。原源、协议、结果和日志未修改。

## 1. 原件身份

| 原件 | 字节 | SHA256 |
|---|---:|---|
| `PROTOCOL.json` | 6,434 | `09f0bb6614034f83e9a00c1be4c02f1a9725d86f5463a043fa36cc3536bc61b7` |
| `qualification/qualification.json` | 6,661 | `37f5a185a57d2c53c4652e58a33173ca17d040844c6dc21d321d13302e5cc6f0` |
| `qualification/observations.jsonl` | 2,833,251 | `9dfd29492342ab0a6bdf68a50da0aaad326a67bc7500712ef275fc86fc73347e` |
| `qualification/ndu_box_monotonicity.o` | 2,344 | `7980636ffc14726efc0be157e217e121ca1c497aa1facd3945c6d77ffaa345ce` |
| `qualification/ndu_box_monotonicity.so` | 13,728 | `8e1e89768c968ba059f74ba1a28a82ddb440da7820cc6673c07376d5aeb6929f` |
| `qualification/build_receipt.json` | 4,901 | `f8c5a6ad88fcb7fb115ddb745e01f4f34cedba0391eb2082f02aac689bca9ba5` |
| `EXECUTION_TERMINAL.json` | 338 | `672994bfce674d4e0b4f6b29392d1576e7309df076e44bb8b1403a30c1a869b3` |

当前 HIA、cases、driver 和最终数学来源均逐字匹配协议。core 文件规范化 JSON 的 SHA 为 `a15cd2d2fe1d4b1fa14ba081d813b76e1d987eff89ac3ed725e0d10381c6dbb9`，与 build receipt 的 core/input 身份相等。后端 implementation、profile、linker 路径及摘要也在协议、build receipt 与 qualification 之间相符。

另用 `readelf` 只读实际 ELF 头和符号表：它为 Linux 所需的 x86-64 ELF64 little-endian shared object；唯一已定义动态函数导出是 `ndu_box_monotonicity`，未解析函数导入是 `abort`。这项静态读取没有执行 ELF，也不是完整机器精化证明。

build receipt 的 `native_emitted_not_executed` 描述生成阶段，保持原字节是正确的。后续 qualification 与完整调用日志绑定同一 ELF，提供实际执行证据；不能仅凭 build receipt 宣称已经调用，也不应事后覆盖它的阶段状态。

## 2. 全部日志配对与输入承诺

实际日志有 **18,760 行**，逐两行组成编号 1…9380 的 dispatch/return，没有缺号、重复号、额外尾记录或未完成调用。每个参数组都是恰好五个 16 位十六进制 u64；返回记录的 expected、observed、matches 与 `accepted == (status == 1)` 全部一致。

从这些实际 dispatch 参数重建冻结格式的流摘要，得到

`1c88920faabcbda41218a7feedde626dccc6abbcf34399e23870883aa9c2e8f2`，

与原协议和 qualification 完全相同。这是对**实际原日志**的重聚合，不是重新调用 corpus 生成器。所有分类计数也相同：1200 小笛卡尔积、6048 边界组合、2048 固定 seed 点、51 等号缩放、18 具名对照及 15 原生非法域。

| 实际返回 | 调用数 | 准确含义 |
|---|---:|---|
| 1 | 6,022 | 该有理 profile 的盒域条件通过 |
| 0 | 3,343 | 合法输入，但盒域条件未通过 |
| 2 | 15 | 原生输入域非法 |

9,380 次**参考一致性检查**全部通过，不代表 9,380 个 profile 都获得准入。返回 0 也不是数值实现错误或实际模型质量损失。记录中返回 2 当且仅当五个值之一违反声明域，非法大 u64 组均完整返回；没有将状态 2 按一般真值接受。

输入类别可以包含同一参数组，因此调用数不应称为独立统计样本数。本轮不产生新的市场观察、训练或质量数据。

## 3. 临界与 host 拒绝

没有重新求 oracle。只用 AST 读取原 `named_cases` 的字面值表，并与实际日志及 qualification 中的 18 条具名结果逐项对应。关键结果如下：

| 固定数学 profile | 实际状态 |
|---|---|
| `n=128, β=1/10, δ=1, M=10/20/21` | 均为 1 |
| 同 profile，`M=22/32` | 均为 0 |
| `n=128, β=101/1000, δ=1, M=20` | 1 |
| 同保守 β，`M=21` | 0 |
| 两边精确为 900 的 `(2,5,6,3,4)` | 1 |
| 51 个 `(2,5k,6k,3,4)` 同比缩放 | 全部 1 |
| 单原子、零 β、零盒宽、最大分母具名对照 | 全部 1 |

β、盒宽和 δ 的等号邻域与预声明状态全部相符。这里的 `1/10` 是精确有理数，不能直接当作实际 driver 中 binary64 `0.1` 的身份。

32 个 host 拒绝由冻结 driver 的完成断言、原 qualification 与原 stdout 支持；代码在 ctypes 前拒绝非法类型、负数、超宽整数及错误 arity，并核 native 计数不变。实际 native 流正好是上述冻结 9380 次，没有 `host_invalid` 类别或额外派发。**日志没有逐个 host 尝试的事件，本审查不虚构 32 条独立 host 回执。**

## 4. 终态与资源

原 invocation 记录 attempt=1、automatic_retry=false，并绑定最终协议 SHA。原初始工具回执给出本地 session 94375，随后原终态 exit code 为 0，stdout 中的 qualification SHA 与原文件相同。这里只读核对保存的本地工具回收链；不是新的远端 durable-job 或生产事务恢复证明。

实际 qualification 记录：单 CPU affinity、nice 10、主进程 CPU **2.119642597 秒**、wall **2.2207473189992015 秒**、最大 RSS **25,068 KiB**，Python 3.12.16。原源成功设置每进程 512 MiB 地址空间、CPU soft/hard 60/70 秒、wall alarm 180 秒、文件 16 MiB 和 CORE 0 等限制，报告值与协议一致。

主 CPU 不包含外部 linker 子进程 CPU；wall 包含本次 driver 阶段，不能用终态读取工具的微小耗时替代。没有 cgroup `memory.events` 记录，因此不填造“独立 cgroup OOM 计数为 0”或外部内存强制证明。这是小整数组件资格成本，不是模型前向或整体 WSP 加速测量。

## 5. 可发布结论与未覆盖范围

新增的是：**固定有界均匀概率、有理 β、整数盒宽和 δ 的单调性判据，已有真实 HIA→object/ELF→五 u64 ABI 的有限资格。** 这可以替代对此研究组件仍写“尚未 native 执行”的旧状态。

它没有计算实际 NDU 值或逆函数，不输入任何模型输出、概率数组或 checkpoint；不认证真实继续值范围、均匀律、浮点 β 覆盖、`h` 参数条件、Reset 或共同初始律，也不证明 NDU 收益。实际 Laya 接线、完整浮点后端、正式 MCP 路由和生产恢复均未由此补齐。现有 PRICE、HCSN 或旧 Runtime CI 的资格不互相继承。

有限输入一致性不等于全部 u64 的机器精化证明；原结果也明确将该项置为 false。本次没有生产/Runtime CI 改动、求解器调用、模型调用或参数提案。

独立只读重聚合记录为 `INDEPENDENT_LOG_READBACK.public.json`，11,080 字节，SHA `4f51236b215ce7d9b22e067881d900c44ff849729b8d9b82597785a2decfb96b`。它保存原件身份、全部事件核对的汇总、具名结果及 15 个非法域原记录；新增 oracle/native/模型/科学运行计数均为 0。
