# HIA 有界 Q24 归并：越过原 i64 中间和限制

本轮实际闭合了一个小而具体的缺口：两个 256 项 Q24 分片的累加值各自可能达到 2^62；直接做 signed-i64 的 `left + right` 会在同号极值处溢出，即使最终除以 Q=2^24 后的结果仍很小。本程序在固定输入域内避免该宽中间值，并直接由 HIA Core 生成机器码执行。

## 合同与构造

输入满足 `|left|, |right| <= 2^62`、`|bias| <= 8Q`，输出为数学整数表达式

`trunc_toward_zero((left + right + bias*Q) / Q)`。

边界以外先 trap。本程序分别求两个部分和的带符号商、余数，再归并余数进位。最后根据总商和剩余余数是否异号做一步修正。因而不用形成可能超过 signed-i64 的完整分子，也没有把两个分片分别截断后的值直接作为最终结果。完整逐步公式及中间范围证明已在执行前的 [PROTOCOL.zh-CN.md](PROTOCOL.zh-CN.md) 冻结。

当两个 256 维分片均来自 `|feature|, |weight| <= 8Q` 的 Q24 整数乘积时，上述部分和界足够；最终数学结果绝对值不超过 549,890,031,616。本文件只实现这个三标量归并合同，未实现全部 512 维点积、内存 owner 接入、浮点 ridge 求解或整个训练器。

## 执行前冻结与原生映像

源程序、输入、两个验证脚本和协议共十个文件在 commit `e98767cb195175895ff37feba92b32aa43c9e26a` 推送冻结后，才申请生成本次 object/ELF 并运行。`native_binding.json` 在首次本地调用之前记录了映像身份。

| 原件 | 大小 | SHA256 |
|---|---:|---|
| 规范化 Core | 4,680 B | `8ad5fa17a6e35f9d7bcf784ac054f395f4ba43874affbcc927ea4071f472f34f` |
| 直接生成 object | 2,472 B | `8e1abd85c7208c8f259b979b6356f5ae444756f483fb90de2dbc436843bbc854` |
| 链接 ELF | 13,728 B | `cc63a4f5ce1bc1f3af5fe126d849c8387511c77b94971e323864b58d804644a1` |
| 本地全部正常执行记录 gzip | 48,485 B | `ece8c6860355e64add1878a3d1888885d8628e1eaeb47a438f1e32ab91481f10` |
| 原服务测量原件 | 43,546 B | `67c5330f6cbb1864f78f1d884632bb2cc3f2c0bb7a9926335660e786014cde50` |

构建未调用 LLVM/C/Rust codegen 或外部 assembler；GNU ld 2.42 仅链接直接生成的 object。唯一动态导入为 abort。服务仍由 Python 承载，self_hosted=false。`build.public.json` 是明确标注的摘录，仅去掉带主机路径的 linker/process argv，保留原文件的 SHA 与大小，不冒充逐字节原件。

## 实际运行与独立复核

| 固定组别 | 实际结果 |
|---|---:|
| 原两主机收集的 Q24 结果对应输入 | 300/300 |
| 15 × 15 × 9 边界笛卡尔网格 | 2,025/2,025 |
| seed=60912402 的有界整数输入 | 512/512 |
| 正常返回合计 | 2,837/2,837 与任意精度整数 oracle 完全一致 |
| 每坐标单独越界控制 | 12/12 按预期 SIGABRT，退出码 -6 |

本地为 Linux x86-64 / CPython 3.12.16，ctypes 调用实际 ELF。完整 campaign 墙钟 0.847783 秒，包含 13 个子进程、Python、FFI、oracle 和记录处理；子进程 CPU 合计 0.790803 秒。这些值不是单次内核性能，也不是相对其他语言或训练方法的加速比。正常子进程原始 stdout/stderr 与每个越界退出记录均保存；本轮各越界子进程 stdout/stderr 实际为空。

服务另对同一映像作为 baseline/candidate 执行固定 12 条边界输入，两个原生运行和两个 Core reference 运行均完成、正常退出，48 条角色 observations 全部一致。评价为 unchanged，adopted=false；同一映像的双角色测量不构成优化结果。

主审查器随后完整读回并核对服务原件 SHA，以 Python 任意精度整数重新算出上述 48 条服务结果及 2,837 条本地结果，复核 12 条 trap 回执。该复核仅读取已保存数据，没有新增 native 调用。代码见上级目录 `verify_hia_service_records.py`，结果见 `root_service_verification.json`。

## 已发现的验证器限制

执行后独立审查发现，冻结的 v1 验证脚本未捕获 `TimeoutExpired`，且只为 trap 子进程记录 stdout/stderr 长度和哈希。若未来发生超时或非空错误输出，它不能履行协议中对所有失败证据完整留存的承诺。本次执行没有超时，全部 trap 输出为空，已返回成功记录仍有效。v1 源码和 freeze 保持原样；这个收集器缺口由单独 v2 实现与故障子进程回归处理，不回写为 v1 从未存在问题。

Core admission 和 encoding-check 返回相应范围的 proved。encoding-check 主要验证同一实现重发机器码的一致性；独立 unsigned native proof profile 不覆盖本 signed-i64 程序。有限执行与上述数学算法证明，也不等价于全语言或整个机器码后端的精化证明。

这个归并部件消除了原版本在明确 CellHead 有界合同内的中间和溢出限制。参数场的可识别性、未见输入泛化、节点通信收益和全模型训练效率仍由各自实验判断。
