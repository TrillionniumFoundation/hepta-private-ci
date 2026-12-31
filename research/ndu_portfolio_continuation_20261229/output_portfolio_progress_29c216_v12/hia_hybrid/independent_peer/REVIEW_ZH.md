# HIA next64 接入 C/libm G+：实际原件独立读回

## 结论与范围

**ACTUAL_SAVED_METADATA_CHAIN_VERIFIED。** 本次外部 root local exec 终态 exit0，与三阶段 PROCESS、完整日志、固定源码、双 trace 及四份 saved reader 输出闭合。没有剩余确定的原件缺失或来源连接失败。root 最终实际准入仍由 root 创建，本报告不代签。

这是固定严格 full-support 域内的 C/libm 区间 G+ 实验：所有 next-neighbor 选择改由已冻结的 HIA `next64` 原生函数返回。加减乘除、sqrt 和其它 C/libm 操作仍是 host 实现；本结果不证明全 G+ 或完整模型已在 HIA 执行，也不构成一般端到端加速结论。

## 唯一来源与真实执行

- 数学/对象源码 MF：4,784 B / `8e6e7c60302e4e269a0dd636e03d34207214d0e32c7fa2b0ceff287d623d240d`，完整30件（29 payload + MF）。
- 实际 owner：15,013 B / `e885abc170c6f4a0f982cf76012555af4e23e12faf9c23c292488fe51b483fb9`。
- 实际计划：4,908 B / `55c7348af0e71d642ce75db1a978d1bd6aebe5d923d0e425837c9e6fce2fadd0`。
- root review：723 B / `40f3c4d6c0075a6cd378d79b8f11ddd998cd885de0e0d9ea99e7d945a1065530`，固定四项 flags/approved 均为 JSON true，计划/源码原字 pin 相连。
- ROOT_EXEC_ORIGINALS：1,012 B / `87dc0a3c4224c4a8afc8b0282790b57c98cf93f73cf8b8a1c09fd08e2a49bf63`。原请求为 Python -E -s -S -B -u 调唯一 owner；start chunk86b27d/session16429，terminal chunkd37381/exit0。保存的外部 stdout 完整指向当前 ROOT_RESULT。
- ROOT_RESULT：3,539 B / `0952e6f821e6ade4523f09da970741624687cbaf89cce5d9084bf31eb1924d81`，三个阶段及 errors=[] 全部一致。

| 阶段 | 实际 elapsed_ns | 退出与流 |
|---|---:|---|
| compile | 735,547,729 | exit0；stdout/stderr均完整空流 |
| native | 54,269,327 | exit0；完整数学stdout和独立HIA_CALLS；stderr空 |
| saved | 1,335,858,936 | exit0；两行完整summary、四份JSON；stderr空 |

这三项时间来自原 PROCESS，不是独立 benchmark；没有进行额外计时运行。三个 child PID 分别3/8/9，来源是本次受限执行命名空间，不能跨主机解释为全局身份。

## 完整读回核对

独立元数据程序没有导入任何项目模块。它读取、哈希并核稳定 token，验证全部21实际原件的精确目录集合；30源码无额外 pyc/文件，三阶段 source_before/source_after 与当前完整源码 pin/token 一致。上一阶段完整 PROCESS 与每一输出进入下一阶段；各 NORMAL 的 argv/limits 与 root plan 逐字段同型相等。gcc/as/ld/Python 当前全字及保存 token 相符，root 来源观察为 Linux/x86_64/little-endian。

编译产物26,216 B / `03b2cf90cee0cb7c40c62b42339a4a2e0223fb4e0381eb914db23c468fd0df3e`，native argv直接使用它。只读 ELF64 符号表确认原对象与当前可执行文件均定义 next64，未出现未解析 host nextafter/nextafterf/nextafterl 路由；不把符号表检查冒称重新编译或机器语义证明。

两份完整 trace 的范围如下。

| 原件 | 完整字节 | SHA256 | 结构 |
|---|---:|---|---|
| native/STDOUT.original | 478,388 | `dfe71ea981b9e99d35d3f007e3b21f47dd0033e1586ecc58b4a416278e75265d` | 4,028 JSONL行，44注册cases，3,851算术node，完整EOF |
| native/HIA_CALLS.jsonl | 584,238 | `d52e04e0e7b4a70f857d071a8d646f801acae5ac4def2eb52addd2fe58f2c61c` | 4,288 JSONL行：header + 4,286连续call + footer |

HIA完整流与原对象 fc1b9c5c…、父C26fd922f…对应。1次环境检查、44案例的逐案调用计数和2,113个实际有邻数调用的算术node对齐；footer的1,097,984 B预留额与完整调用数一致。2,113是有邻数调用的算术节点数，不是全部3,851节点。没有漏掉拒绝案例的守卫调用。

新数学 trace 与恢复的旧 `native_donor/source_and_actual/native_actual_v1/STDOUT.original` **完整逐字相等**，不是只比较最终数值。旧原件恢复后的 inode/时间不冒称旧运行 token。本次 HIA trace 是新增加的真实证据；旧 C 成功不能单独替代它。

## saved reader 实际范围

四份原件 RESULT、MUTATIONS、HIA_CALLS_REVIEW、HYBRID_RESULT 全字都接回 saved PROCESS 及最终结果。实际 reader报告29正例、15精确拒绝、8注册变异拒绝；3851原节点，0 reader native calls，0新根。R14是实数条件合法但 outward 守卫未证明的保守拒绝，不能把它改写为错误输入。

独立读回另核了全部原mutation的完整base/patch/whole-mutant SHA：按保存的精确patch机械重建序列化字节，8份全hash/size命中；没有再次运行拒绝checker或计算数学。各实际拒绝理由与注册完整对应。所有端点和数学正确性依赖本次实际运行且原字固定的独立数学reader及此前源码审查；本peer只重查完整来源、存储关系、计数和无损输入构造，不重复数值实验。

VERIFICATION.json：37,365 B / `a6c00281b983ba616a996ec1559c8fc1015e79ed065289236ef23eff8a40c1ad`；61个已完整读取路径。大量字段/JSON/序列检查数只是元数据覆盖计数，不能替代以上语义范围。

## 保存与边界

本目录的 VERIFY_SAVED_METADATA.py 是此次实际执行的独立元数据程序；完整工具返回与原request另存 TOOL_ORIGINALS.json。完整证据ZIP用已存在的 `build_complete_evidence.py`（7,083 B / a67f544890bb94770d2f8e801ccc9032302ff8019c67a6e07cf4fe4e9a4f2461）创建，仅打包/CRC/SHA/EOF/全字复核，所有输入不改。source、owner、actual、peer、完整历史C参考和原HIA历史包均通过清楚的logical路径保留。

本审阅没有新的科学/模型/native/根计算，没有H/Git调用。外部身份来自已保存的root exec原封套，不被描述为独立远端调度attestation；关闭合同不声称OS不可中断阻塞或主机丢失下普遍硬实时/任意崩溃持久性。
