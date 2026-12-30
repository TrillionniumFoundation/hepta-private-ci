# HIA 分组 argmax：实际原生资格结果独立复核

## 结论和证据身份

固定协议的一次原生资格实际 exit 0，完整观察流与冻结规则一致，没有发现需要阻止按本组件范围报告结果的问题。本审查没有重新编译、加载 ELF 或调用 HIA；仅静态读取源码、ELF、执行回执和全部日志，并使用独立 Python 数值解码重新计算日志中的预期结果。

| 证据 | SHA256 |
|---|---|
| qualification/qualification.json | d2f20276e53d2ea10a54a17c618d4dd516954a6f66a11ede3940249741ce93fe |
| EXECUTION_TERMINAL.json | d06ec4d67f45e9edbcc53cc85cd7e1dd093233f68eca2e80dd5345c5ee45c8fc |
| qualification/build_receipt.json | 507981dac5970452157aa67c27f1a4e2a5c2d59bafdcfec829bbbab2923a2348 |
| qualification/observations.jsonl | ce5c4796b5962cc09efb1af4d26d0c96b5d2d64a2d33eba489cdd30a6fe773c0 |
| qualification/price_group_quality.o | b2ecc1174b69822f73da6a4445b8bf87befa800942ae2ee4ac3e29facea1d1da |
| qualification/price_group_quality.so | 33729b7830501b2ca66a438543a2224ef48aa9328d481c47bd8e67ba047673bb |

source c8a51b31…8ea87、driver a1f47e47…6734、protocol 390bd369…1815 及协议列出的全部输入文件保持原 SHA。实际 backend implementation 为 b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98。

build receipt 自身仍标注 native_emitted_not_executed，这是构建阶段的范围；后续实际执行的证据是资格结果、9,489 条原始观测与 exit 0 终态，不能只拿构建回执宣称执行成功。

## 原生调用计数与独立重算

逐条解析完整日志的固定十六进制请求、返回与期望值，核查五入口 arity、u64 范围及每条 matches。另以 Python 解码 F32 位模式、首项数值 argmax、状态格式和重新打包计数，独立重算全部 9,489 条返回；与日志观察值逐项相同。没有通过运行被审 HIA 或调用原 driver 的 oracle 得到这个复核。

| 公开入口 | 实际外部 ABI 调用数 |
|---|---:|
| price_row_first | 4660 |
| price_row_finish | 2182 |
| price_group_begin | 110 |
| price_group_add | 2472 |
| price_quality_decide | 65 |
| 合计 | 9489 |

这些数字也与审源时按固定循环得到的调用数量一致。它们是外部 ABI 调用次数，不是内部 helper 次数、机器指令数或新模型样本数。

2210 个行用例分布为 winner×label 网格1495、有限边界512、tie90、非有限有效槽84、非法 n4、非法 label9、非法 padding16。n>8 需要两个 row 调用，因此行数与 ABI 次数不同。48 个分组比较包含 5828 次 ABI 调用；阶段/计数控制包含69次，合法伪历史控制1次，已知真实 fixture 重放15次。类别和函数两个方向的总和都与原资格结果一致。

## 拒绝分支与范围控制

38 个命名控制组覆盖短行/重复 finish、缺后半段、非规范 padding、非法 row/group tag 与保留位、非有限 best、标签和 winner 越界、计数超界、少行/多行以及 rows/n 不一致。日志中的无效状态返回全 1，无效最终 decision 返回整个 word=2，均与冻结协议一致。

四个 Python 传输类型拒绝发生在 native 调用前，未计入 9489。实际合法伪历史控制确实返回 status=1：仅给定格式正确的完成计数即可通过严格数值改善比较。这个结果按原协议保留为认证边界，不能算作模型质量改善或可信来源检查通过。

静态 readelf 确认最终 ELF 的五个已定义公开函数恰为上述入口，helper 没有意外公开。另有未定义的 abort@GLIBC_2.2.5 运行库引用，用于既有后端的 trap 路径；它不是第六个已定义业务入口，也不能称该 ELF 完全没有运行库依赖。

## 已知真实 PRICE fixture

输入仍绑定原 CPU RESULT ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86576511c8678bf，fixture SHA fbe4ec66850f0f4189626328ec0d36828b9daedea196874d65238a6f36d8ad95。实际15次 native 调用计算两组三行的 row/group 状态，最终返回：

- word：0x0000000703000000。
- rows=3，n=7，child correct=0，candidate correct=0。
- status=0，accepted=false。

完整返回 word 为非零，但低8位是0；这正说明准入必须检查 status==1，不能用整个整数的真值。该 fixture 基线是此前 child，候选是既定无保护 direct；没有把另一历史 parent adapter 混入比较。

这是已知结果的数值接线重放，新增模型调用、拟合和市场观测均为0。0/3→0/3的拒绝不是新的独立模型质量试验，更不支持金融收益或 NDU 改善结论。

## 资源与组件边界

资格主程序 wall 为1.885352109秒，本进程 CPU 为1.738100875秒，最大 RSS 为26336 KiB，CPU affinity为1。源固定的限制包括每进程512 MiB地址空间、CPU60/70秒、180秒alarm、单文件16 MiB与30秒链接超时；没有把每进程限制称为 cgroup 总内存界。终态记录 attempt=1、automatic_retries=0，实际 exit=0。

最终 ELF 为30608字节，object与ELF的完整摘要均与构建及资格回执相同。GNU ld只链接直接生成的object；结果没有声称独立机器精化证明。

本轮闭合的是独立 HIA 数值组件的这份有限 native 资格。MCP quality route、可信外部执行回执绑定、模型/标签身份认证、稀疏mask、artifact自动restore及生产恢复仍未由本轮实现或验证。后续如做条件恢复接线，必须用独立协议和执行记录，不能把本组件 PASS 直接改称完整 native gate/rollback 闭环。
