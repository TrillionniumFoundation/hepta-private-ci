# HIA 固定 Q147 行构造器：36 项实际功能资格与完整失败记录

## 结论与范围

V2 的唯一子进程正常退出 0，36 次目标调用全部通过：18 个有效语义案例和 18 个输入拒绝案例，完整返回值、三个映射页、只读输入、canary 和每次完整 MXCSR 均符合冻结合同。有效案例覆盖 336 个合成状态、1008 个三头行；其中一个案例使用原 ABI 的 319 状态上限。

本次复用 V1 已真实编译的 38,432 字节 ELF，SHA-256 为 `02ef2d7c2bb244361ff5d1ca060723ac2fe43a78d6cdd960c19e8c8dbea28739`。V2 没有重新生成 HIA、汇编、校验、发射或链接。p00 使用 V1 已保存的完整参考页，其余 35 个案例各计算一次独立整数/有理参考。计入 V1 后，累计为 36 次参考计算、37 次目标调用、两次 fixture 构造和一次实际编译；没有隐藏首例重复调用。

所资格化的目标是机器行构造器：由固定 Q147 与 H48 生成顺序 RN64 products、prefixes、三项 Q 分数，并结合完整六分数和 legal mask 产生固定首合法规则下的 competitor threshold。它补上规划数据链中的一个组件。它不是完整 planner、完整 Actor、真实数据全域资格或模型收益证明，也不表示当前 live MCP profile 已支持该研究 F64 ABI。`full_planner_qualified`、`quality_admission`、`production_admission` 和 `live_MCP_supported` 均保持 false。

## 三段实际历史分别保留

| 阶段 | 实际结果 | 新参考 / 目标 | 编译 | 说明 |
|---|---|---:|---:|---|
| V1 原资格 | FAILED，正常退出 1 | 1 / 1 | 1 | p00 全页及返回正确，但观测到 MXCSR `0x1f80 → 0x1fa0` |
| V2 首次父进程预检 | FAILED，尚未创建 claim 或 child | 0 / 0 | 0 | Library 派生回执缺少父进程要求的顶层 `status` 字段 |
| V2 元数据修正后唯一 child | PASSED，正常退出 0 | 35 / 36 | 0 | 同一冻结科学身份、同一 ELF；完整 36 项通过 |

V1 p00 的实际页与参考页完全相同，均为 12,352 字节，SHA-256 `383bba85417d1e3af08a397ce6eb1b34f1e4b9ff8794676078098be61ee9deb1`，完整 u64 返回为零。原 before/after 之间还夹有 durable event、文件元数据、计时和宿主操作，因此只凭保存证据不能确定哪一个操作设置了 `0x20` precision sticky flag。V1 原结果保持失败，不能写成已经通过，也不能据此断言 HIA 算法错误或确定某个宿主函数是根因。

V2 将所有文件/stat/log、时钟调用和参数预构造移出 before/target/after 窗口。窗口内保留整数记账、预先构造的同一 FFI 目标调用和环境读取；随后恢复原调用者状态。每次仍比较完整 MXCSR，没有屏蔽 `0x20` 或降低验收标准。四种合法调用者舍入模式各覆盖 9 次。完整 32 字节 fenv 原文保存，资格谓词明确为 MXCSR 相等与恢复，不把它扩成整个 fenv 的通用机器证明。

V2 的元数据问题来自回执适配，而非 Library 上传失败：真实 `LIBRARY_SAVE_ORIGINAL.json` 已返回 `status=succeeded`、`current_version_number=0`，原包 SHA 和实际 xattrs 相符。根节点独立核实这些原件后规范化顶层字段。原缺字段回执另存；该后写回执不在 123 项冻结输入内，科学源码、协议、请求和资源限额没有变更。原预检工具 `7d8a2c` 退出 1、child_created=false 的事实与后来的 `2e5340/session91375 → 2f1234` 成功终态分别保存。

## 保存字节的独立核对

完成后只读取已有输出，没有导入/调用参考、目标或编译器。独立检查覆盖：

- 131 个 execution 原件、父清单的 128 个条目，以及 121 个 worker 文件；所有长度和 SHA 相符。
- 36 份 input、36 份 expected、36 份 actual，共 108 个完整 frame、4,233,984 字节。actual 与 expected 全字相同，输入和 canary 不变；18 个拒绝案例的完整输出保持原 sentinel。
- 151 个有序事件、36 条调用记录、完整 u64 返回和 high32=0；没有 pending、cleanup 或 unknown 前缀。
- 146 次 fegetenv、72 次 fesetenv，108 个 mmap 全部关闭，72 次只读保护正常返回。
- 123 项输入的 before/after 身份及磁盘原字全部相同；实际导入闭包与冻结文件对应，未导入编译器模块。ELF 前后 SHA 未变。

p14 的 fixture 修订专门区分 bias-last：保存的 `prefix48` 为 `0x0000000000000000`，最后分数为 `0x3ca0000000000000`，即预先声明的 `2^-53`。这两个字均直接从保存实际页核对，没有再计算 head。

本 after-only 字节审查自身的首版漏加输出 body 前 32 字节 canary 偏移，因而在不变性检查处失败。依据冻结 `host_buffers.py` 的 `OFFSET=32` 修正独立解析后，全部原页通过；失败版脚本和记录一并保留。该元数据审查没有数值调用，也没有改动任何科学原件。

## 成本与计数

| 实际范围 | CPU 秒 | wall 秒 | 解释 |
|---|---:|---:|---|
| V1 wait4 child | 2.800591 | 3.219738688 | 包含实际编译、首例参考与首例目标 |
| V1 parent | 0.307035669 | — | 与 child 的 CPU 相加为 3.107626669 |
| V2 wait4 child | 3.430526 | 3.462779448 | 最大 RSS 40,996 KiB |
| V2 parent | 0.979189392 | 终态前 4.354085954 | 与 child 的 CPU 相加为 4.409715392 |
| 两次 child 运行及其父进程累计 | 7.517342061 | 不合并为同一 wall | 不含单独元数据失败和准备/保全费用 |

V2 回执预检失败的原工具 wall 为 0.327286837 秒；没有独立 CPU 测量，不能写零成本。V1 原 HIA 文本生成还另有已保存 0.011172523 CPU 秒，不能遗漏或冒充本次重新生成。

V2 的参考计时为 2.236788470 CPU 秒、2.254941100 wall 秒，包含在 worker 和 wait4 中。35 次新参考累计 48,240 次 RN64 mul、49,245 次 RN64 add，实际参考 API 计数 390,532；p00 原参考的 144 mul、147 add 和 1,170 API 计数仍单独计入历史。归一化有理数观察到的最大分子/分母位长为 506/1076，仅描述这些有限案例。

V2 `target_observation_envelope` 为 0.009607357 CPU 秒、0.010051871 wall 秒，包含 fenv 设置/读取/恢复和宿主调用封套，不能当作孤立 kernel 基准。V1 局部 target CPU 读数为零属于计时分辨率限制，不能据此写零成本或计算加速比。本次不新增 benchmark。

## 完整保全与身份

实际完整包 `Hepta_HIA_Fixed_Q147_Rows36_V2_Complete_Actual_20261221.private.zip` 为 971,995 字节，SHA-256 `40b2684e6a1757206c1ca642f10a93584e1abe63ac82a50fbe2698639c0ed4bd`，含 280 个顶层成员、6,539,068 字节 payload。包括完整 actual/claim、根准入与工具原件、旧/新 retention、124 成员冻结准备内容、V1 完整失败包和 V2 零 child 元数据失败包。全部 ZIP CRC 和原字已核，Library 文件 ID 为 `libfile_fde3_f-035d935cb6bc81918cfd8d35edd790f0_8da960a3c0b48191a74898256d846263`，版本 0，实际 xattrs 已核。

关键原件：`RESULT.json` 20,912 字节 / `59b228b7d3acbb924fc88fbfdf1c690ca164516ddfa24b49c368fea7eae2f5c6`；`LAUNCH_RESULT.json` 2,020 字节 / `e4148f4d877d2432965abd91a19db7d5ec234b77321b3cd6496b68d13b2bf8bb`；`COMPLETION.json` 403 字节 / `be379bab249084442e3a97f29d4ba5c203436c37395fa77688fec9cfa442d88b`；after-only 全字审阅 19,143 字节 / `888a8a31faeb2f4929bba9de3225836ebb90c85b466ca3eaf496e250261365a8`。

冻结准备源码已在 runtime commit `014851b65a47cd2210f1cdda920ce3c71a0b66d5`，V1 失败实际在 `da9d379817a41ac68d8f940b1544cc6ebbb26ca3`。本报告的实际 publication 以相邻 `PUBLIC_WHITELIST.json` 和后续完整远端读回回执为准。

## 剩余最短接缝

下一步应先做真实保存输入的独立绑定：固定原 563a Q147、同批 H48、完整六分数和 mask，把此构造器的实际 products/prefixes/threshold 输出与旧 producer 保存页按原字核对，再以这些实际返回值接入已资格 inverse-add 和 H26。需要为组合数据流冻结新的来源、调用次数和完整中间页合同；不能把本次合成 36 项或既有 18117/9093 的分立资格当作全 147 族原生 planner 已完成。本文没有启动该后续任务，也没有新增模型、DP、梯度、候选选择或生产部署。
