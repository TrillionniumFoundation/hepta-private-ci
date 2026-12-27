# Q13 首次实际资格：独立完整只读验收

## 结论

固定正常作业 `1a2b958b133-49c7-13ea` 的原件与完整保存返回通过本次独立只读验收。新验收进程只运行一次，exit 0，外层观测 2.285230529 s，stdout 97 B、stderr 0；30,433 项关系/身份检查通过。没有重跑量化器、Core、参考函数或任何模型/codec/目标/H/Git 调用。

接受范围是：**原两行已曝光 development 输入、每行四个固定文本位置的保存算术桥**。八组保存目标各自对全部 93 个 competitor 保持严格 margin，Q13 signed argmax 与原保存 F64 argmax 一致。它不是新的自然任务质量实验、未见数据泛化、整个文本生成器的等价证明、或实际 HIA/硬件执行通过。

## 原实际来源

| 项目 | 独立回读的原身份或状态 |
|---|---|
| normal | `1a2b958b133-49c7-13ea`；succeeded / exit 0；完整持久 stdout 537 B / stderr 0；无 retry、timeout、cancel |
| 唯一原 key | `ndu-text-q13-hia-first-29c21622-v1` |
| source MF | 20,020 B / `b039e4988c779493c317dec59a6b41eb959e3f369c22141c0e13ead0a17b6871` |
| Core | `50a12b39046c9e5ff4fd4b7b84991bf19e7c6d5317e75c6194f55729537be2ad` |
| 完整原 ZIP | 4,244,045 B / `580776193c4545467cf309dc246f74c6b45dd965056d5d70223fb995be1ede65` |
| 完整原 receipt | 354,874 B / `fb513246115df717e3f4600b5ceccc8f50bc9abe36c1cef7fa89a82ccff7e586` |
| 实际 child | exit 0，3.210533787 s，stdout 243 B / stderr 0，无 timeout/stream overflow |
| 原 science RESULT | 18,482 B / `1b0f7cc765b78991d62929fdac615f78d16422cd5af8df4e5b879cbf16886691` |

四份 normal 原始外层 wrapper 已完整保留；其中 START 含大于 JavaScript 安全整数范围的 request fingerprint。本审计由 Python 原字解析和保存，没有经 JavaScript Number 重编码。START 的 request/key/args/host 与原请求相符，终态与两流均绑定同一 job，原流 bytes_hex、text、offset、size、EOF、seen/stored、durable 标志相符。

原完整 ZIP 的所有 2408 个唯一成员均经过完整读取、SHA/CRC/EOF 检查，展开总量 21,276,552 B。审计拒绝绝对路径、越界相对路径、重复成员、目录、加密成员、symlink 和超界文件。receipt、OUTER_FILE_MANIFEST、每个成员 pin 与实际字节完全一致。原 archive 在读前后又核 whole SHA；原 normal 和 receipt 在结束前也重核身份。

## 源、输入与完整返回顺序

97 个 MF payload 加 MF 自身共 98 个冻结源/合同/输入成员完整相符；其中 49 个固定输入均按 INPUT_LOCK 及原 reference manifest 的真实字节身份核对。另做 9 份 Python AST，只读取源，不导入。外层原 source-before/after、执行复制源和 child before/after 的身份一致。

原参数 `T_weight (4,94,16)` 与 `T_bias (4,94)` 共 6392 个词。每一个 class 请求都逐词绑定对应的原 RAW_before/after、完整原 reference request/return/checks、16 个 feature、16 个 weight、head/bias/beta、原 F64 output，以及保存的 exact affine/residual。八个原 reference 的 `products` 和 `partial_sums` 形状、F64 类型和完整词也读取；**没有重新乘加这些数组**。

本次核对 manifest 的完整顺序，确认每个原 REQUEST 后有完整 RETURN，再有回指该 RETURN SHA 的 CHECKS。原 writer 的同步实现已经源审；静态文件不能单独重新证明历史每个 fsync 的物理时刻，因此本报告将“保存顺序/来源代码/最终正常完整持久”三层事实分开，不把只读检查当作额外现场 fsync 观测。

source-run `SCIENCE_READBACK` 的真实 ABI 是读取其 manifest 列出的 **2300** 个成员；该 manifest 文件自身由完整 outer ZIP/本审计额外核验。故完整 science namespace 为 **2301** 个文件。没有给 producer readback 添造第 2301 条返回。

## 实际计数及证书检查

| 原层级 | 数量 | 本次验收 |
|---|---:|---|
| admission 调用 | 1 | 49 输入与原八 reference 来源 |
| class 调用 | 752 | 全部请求/返回/checks、保存词和证书 |
| margin 调用 | 8 | 每组 93 个完整 competitor |
| workload 调用 | 2 | 每份 376 个整数 case |
| 总请求 / 总返回 | 763 / 763 | 连续 serial、完整固定标签和逐项 pin |
| rounding 返回 | 26,320 | 每类 35 份保存舍入证书 |
| 保存 local Core opcode 条目 | 130,848 | 每类 174 条固定展开轨迹和五次调用接线 |
| 原内部 passed predicates | 16,754 | 与全部 CHECKS 逐项求和一致 |
| 本次只读检查 | 30,433 | 身份、关系与完整性谓词，不是 30,433 次实验 |

舍入检查验证原已返回整数的 value/input/error、floor/remainder、最近距离与 half-way 偶数条件。没有选取新的量化结果。原 Q26 整数、signed i64、u64 模关系及 quantized real 表示相符；packed 字段与保存的 feature/alpha/base 词相符。保存 N 的保守范围是有符号 64 位安全且绝对值小于 `2^32`，没有误写为 signed i32。

Core 轨迹检查依 frozen Core JSON 验证函数/指令索引顺序、每项 u64/bool 类型、literal、保存 SSA 参数与返回、四个 helper 调用及主调用的衔接。**没有执行 add/mul/shift/select 等 opcode，也没有重算独立整数参考公式。** 因而此项接受的是完整保存轨迹与端点关系，不新增官方 Core VM 资格。

对保存的 A、L、Q、epsilon 与 bound，用 exact Fraction 四则核对 `L-A`、`Q-A`、误差界、原保存 reference 值相等；各组所有 competitor 的 margin、两类误差和、allowance 和正 slack 均吻合。没有把原 F64 与实数 affine 的 epsilon 丢弃。

## 八组最小严格 slack

精确分子/分母完整保留于 `first_readonly_v1/SAVED_MARGIN_SUMMARIES.json`。下表小数仅是这些已保存有理数的显示近似。

| row | slot | 保存 target ASCII | 最小严格 slack，显示近似 |
|---:|---:|---:|---:|
| 0 | 0 | 97 | 0.006703772194634883 |
| 0 | 1 | 101 | 0.023986078938080878 |
| 0 | 2 | 111 | 0.026553110046334450 |
| 0 | 3 | 102 | 0.041268385681526430 |
| 1 | 0 | 105 | 0.006703262978736003 |
| 1 | 1 | 107 | 0.023985569722181667 |
| 1 | 2 | 117 | 0.026552600830436060 |
| 1 | 3 | 117 | 0.041267876465627774 |

这里的严格正值证明固定八组原算术输出的赢家保存条件，不能推出未列入的 token、其它 owner 或新输入也保持赢家。

## Workload 的整数和服务边界

两份原 workload 分别 74,815 B 和 74,821 B。其 JSON、base64、MAP 和对应完整 RETURN 逐字吻合。752 个 expected u64 中有 736 个大于 `2^53`；最大保存参数为 `9228297468812492565`。本审计以 Python int 保留这些值，核 decimal-string alias，没有浮点转换。

原资格中 `HIA_candidate_imports=0`、`HIA_proofs=0`，receipt 也明确 `HIA_calls=0`；本报告不准入 hardware/loaded execution。原完整 workload 的服务端文本大小门、root 后续的 4×188 拆分、正式 HIA 结构/效应/预算及加载执行资格，均是后续独立接口，不因本次通过而自动满足。

## 交付与复核入口

`source/audit_once.py` 是唯一独立只读入口，另两模块只提供原件 I/O 和保存关系检查。三源 MF 为 `28825174206d355f409f2f4602f3ba9dd41a68f392d2f72da68eb58f8b466e88`；实际前后身份一致。执行资源为 CPU 45/50 s、AS 512 MiB、外层 55 s，原过程及两流均保留。

`first_readonly_v1/READBACK_RESULT.json` 为机器结果；完整 `CHECKS.jsonl`、archive inventory、CALL_INDEX、752 类关系表、八组 margin 摘要、workload 身份、四 normal 原件、完整 normal/child 两流、receipt 与前后源身份均在本交付。原 4.24 MB 科学 ZIP 保持在根的 canonical 目录，本 compact 包不另造一份“科学结果”。根可用 HANDOFF 中的精确 locator 和整 SHA 独立复核；既有原档没有改动或重跑。
