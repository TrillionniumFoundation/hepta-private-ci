# Guard48：一次生成的 Core 独立静态审查

## 结论与身份

结论为 **PASS，仅限实际保存 Core 的原字与静态语义**。下一步可由 Root 将本审查、实际生成结果和外部成功终态绑定到 GENERATION_BINDING，再执行原协议中的 fresh metadata。SDK 资格、编译、VM、native、真实输入域与生产接受权均未由本审查授予。

实际 Core 为 331253 字节，SHA256：
`2991c75c0234b3c5d4e07e2784ffd680b61f834beac018225b8e893632aae26d`。
完整原字 Git blob 为 `207c29a14b60133e4b8ebe4814b87176d4dbdb7a`，已远端逐字读回。
固定源树为 `26f10da97a73a12a311f31cccf4238d9224659b2`，
SOURCE_FREEZE 为 5251 字节 / `8ceac202f5dc34451347c04bc6ab812cbd178b3fbeb746ac13be22f4eec94ddf`。
本审查将 31 份已保存冻结源码共 555357 字节再次核对了 SHA。

审查者以首块版本固定六次 H binary_read，范围连续覆盖 0..331253，六个 chunk SHA、最终长度及整件 SHA 全部相符。只读同一原件，没有重新运行 author。原始版本字符串及读取回执保存在私有 Library 包；公开文件只保留身份、范围和摘要。

## 19 个函数与原 9 个 helper

实际 module 为 `protected_guard48_dyadic_u512_v1`、schema 为 `hepta.hia.program.v9`，顶层恰为 schema/module/functions，无 exports。实际有 **19 函数、97 blocks、853 ops**，381 个数值元数据均是 JavaScript 安全整数；原字序列化与冻结生成器的两空格 JSON 加尾 LF 一致。

前九个函数依次为 zero_words、set_u64、copy512、get32、put32、add512、sub512、cmp512、mul_u64。逐个完整解析对象与冻结旧 Core 的前九项相等，比较包括全部参数、返回类型、effects、entry、blocks、ops、attrs 与终结指令。这里的“不变”指完整函数值相同；生成 JSON 重新排版不等于从旧文件截取相同空白字节。旧 Core 整件 292299 字节 SHA 另行固定，函数紧凑 JSON SHA 仅作为比对辅助。

新增十函数及完整指令已逐段实读：

| 顺序（从零计） | 函数 | blocks | ops |
|---:|---|---:|---:|
| 9 | normalise_dyadic | 5 | 32 |
| 10 | decode_f64_bounded | 3 | 59 |
| 11 | decode_f32_bounded | 3 | 26 |
| 12 | load_f32_word | 1 | 14 |
| 13 | shl512_bounded | 7 | 17 |
| 14 | centered_pair | 1 | 32 |
| 15 | accumulate_signed_product | 7 | 71 |
| 16 | guard48_row_dyadic_u512_v1 | 15 | 214 |
| 17 | accumulate_parent_cost | 12 | 98 |
| 18 | guard48_parent_budget_u512_v1 | 13 | 119 |

每项函数名、签名、effects、调用目标、紧凑对象 SHA 见 CORE_STRUCTURE_INVENTORY.json。原第十项 ndu_conditional_bound_v1 没有被夹带进新模块。所有调用目标都在这十九项中，没有外部调用或新 opcode 包装。JSON 静态检查还核了 98 条 branch/jump 边的目标及实参个数，27 个 store 的目标均为 mutbuf。这个检查没有调用 Hepta verifier，不能冒充其类型与机器码资格。

## 两条入口的静态含义

行入口是 readbuf,mutbuf → u32，长度为 816/1024，先核 header 与 sign，再初始化输出。固定 header 为 0x31475250,1,48,0；字段按原 2×48 F32 的 row0、row1 排列。循环恰有 48 列。F64 原特征上界保留 exponent1023/fraction9007 的字面条件；posterior 部分只对列24..47要求非负。原始负零字不回写，内部零的 sign/n/k 规范为零。NaN、无穷、幅度或结构超域返回 unsupported。

符号拆分形成非负 P/Q/V。实际 finish 保留 D=9007199254740893，按 D·P 与 D·(Q+mu)+99·V+1 比较，缩放后的 **+1 原样存在**。各函数没有用 binary64 重新算 guard，也没有 float fallback。

预算入口长度为1184/1024，header 为0x31474250,1,48,0。candidate 与原 parent 分别解码并要求居中，RMS 原字为严格正数。每列累计 2·RMS·|candidate_row1−parent_row1|，与4·2^432比较；母锚没有重定义为当前候选。

共同固定 grid432；有界移位分成最多63 bit的步骤，复用原 mul_u64。十二个512 bit寄存器从64起；decoder记录在832..951。预算中的register8保持原初始化零，供绝对值的零比较使用。Scratch 可保留非零值，完整成功输出不能被简化为“只有几个结果字段、其余全零”。

return0表示算术完成，仍须读取 math_pass；return1在初始化前返回，保持输出不变；return2/3的部分输出必须丢弃。两条入口的独占/不可变借用缓冲区要求，仍须由后续官方 Byte ABI/SDK 实际落实，不由长度或 caller boolean 证明。

## 一次生成入口和实际运行前绑定

已全文实读 generate_core_once.mjs、author_guard48.js、协议、模板与后续 add_generation 门。生成器要求：

1. 实际 regular Node 的路径、长度、完整 SHA、版本都绑定，process.execPath 与 realpath 等于同一绝对路径；唯一 execArgv 为 --max-old-space-size=128，NODE_OPTIONS/NODE_PATH 不可注入。
2. Root 的 create-only admission 固定原 source freeze、原9975字节独审、实际 Node、expected_author_calls=1；generation=true，science=false。
3. 实际 cpu.max 为不超过一核的正配额；memory.max≤256MiB，nice≥15。内部10秒是成功截止、author vm最多8秒，H15秒覆盖启动及收尾；没有额外宣称进程 rusage CPU 硬限。
4. generated_once 必须不存在。先 fsync intent，再单次同步 author；VM 只收到 INPUT_CORE_TEXT，冻结 author只生成 JSON，不读取任务数组、文件或网络，不启动异步任务。
5. 单个输出≤1MiB；落盘读取比对、原源和 Node posthash，以及结果写后 deadline 仍需通过。失败/UNKNOWN 不自动再生成。
6. 完整 Core、GENERATION_RESULT 和权威外部 exit0/complete/durable/terminal-confirmed 必须合取；仅存在成功 JSON 不足以视为成功。

Root 报告实际 Node 元数据为 /usr/bin/node，124827920字节，v22.23.3，SHA fde6a4bf8d0562f7751d1a2d6cb9b417c4cfe107bbcb0aa3e9a24e125e348f48；生成 job1a2d44cd371-5600-3a89 的权威终态成功、author一次、stderr0。Root 保管并审读 INTENT/RESULT/外部控制；审查者为避免重复远端读取，只独立取回并核这份完整 Core。这一区分已写入主 review。

## 后续门与限制

CONFIG_TEMPLATES 所需 derived-core-review.v1 的六个通过字段都已填入真实 review；scientific_execution_admitted 仍为 false。fresh metadata 应核实际生成绑定的所有 descriptor、原492编译器/198资源/marker/92 runtime key/ld，且仍不构造 SDK、运行病例或编译 Core。之后96 VM/96 native的有限资格需 Root 再独立授权。

生成成功不能说明真实708行已覆盖、模型收益改善、参数 owner 已调用或生产接受权已成立。已知源码的 VM 隔离不是敌对代码的 OS 沙箱；前后原字核验不构成并发文件系统的全局原子快照。结果 elapsed 字段是 fsync前的前缀测量，不能冒充整次 H 墙时，也不可与重叠计时相加。

本审查新增 author/Node/fixture reference/SDK/HIA verifier/compiler/VM/native/model/H process 均为0。只有六次授权的远端文件读取及本地字节、JSON、归档操作。首次本地复制的五个过长 argv 在进程创建前被拒绝；短 argv 物化随后成功，原已成功末块未重写，也没有追加任何 H 读取或目标调用。
