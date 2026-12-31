# HCSN 保存 Newton 编码：两点实际联合资格

## 结果

同一个预先冻结的 rate/Fano 目标现已取得 F64 与 F32 两份真实参数文件。新请求执行 **2 次原严格点求解**，18 项运行资格检查全部通过；随后用另一条只读路径复核保存原件，**31/31 项通过**。科学段耗时 22.107343319 秒，完整所属 worker 包装耗时 23.070394865 秒。两份 qualified 参数均完成实际写入、fsync 和逐字节读回。

这闭合了原固定目标的实际参数生成缺口。原 R12 二分请求的超时失败保留；当前成功是独立的新请求。生产采用仍为 false。适用结论是这个 HCSN 结构、固定输入、小域及目标的局部资格。

| 项目 | F64 | F32 |
|---|---:|---:|
| drift c | −0.4317997145901804 | −0.4317997097969055 |
| clock s | 1.2116379889405353 | 1.2116379737854004 |
| rate 误差上界 | 7.558725562054165e−13 | 7.476104563803157e−10 |
| Fano 误差上界 | 1.957189927213646e−11 | 1.619262866392822e−8 |
| 冻结的 rate/Fano 各自误差门 | 1e−9 | 1e−7 |
| 额外归一化 C 误差上界 | 2.389686298440240e−11 | 1.986315686965759e−8 |
| 额外 C 门 | 1e−10，通过 | 未新增此门 |

目标 rate=21/50，C 的显示近似值为 1.7292076132925007，Fano 的显示近似值为 1.4509020231787524。所有准入以完整 Fraction 区间进行，表中十进制只用于阅读。

F64 参数对的 little-endian hex 是 `bc9025459ba2dbbff4731184de62f33f`，SHA256 为 `5cbc7fade869b8c0fcf81d82f4ce41422ff4b2b1138c591acd2fe8f8b6a7b97f`。F32 为 `da14ddbef4169b3f`，SHA256 为 `fe67cce0e4d6433e7f2a183c46861b55c4e38fd933081d39a75cfcbec70b34c0`。

## 方法与成本

从原已保存 Newton 算术结果提取预先指定的两种 drift 编码，各自进入原 `point → core.solve → core.query(reset)` 路径。随后由每个新解的严格 mean 区间计算 clock，按实际 F64/F32 编码写回，再重新计算联合 rate/Fano 区间。未更换目标、放宽精度、扩大原小域、追加搜索点或重写原 solver。

最终计数为 2 solves、314 steps、36,267 field-transform terms、40,192 coefficient rounds、911,856 recurrence products、1,554,300 residual products、2 queries、2 observations、0 bisection、4 次参数写入尝试及 4 次完成、10 项非 oracle 控制。保存日志有 516 个连续事件，314 个 step 的实际成本由独立验收逐条核对。

本次没有 BP 或梯度下降；原四状态严格求解仍计算导数状态 `r,z,w,t`。历史 R11 的 FIELD、矩、导数、初始化资格以及原 R12 失败的成本没有消失，也不包含在这次 22.11 秒中。由此不能推出完整训练成本优势或通用 BP 替代。

## 固定来源与发布布局

原输入和原代码基线为 `e06730e5416b708598fc3e6968afcb005a75b6a5`。此目录的新模块作为明确 overlay 加入；没有把它们描述成该基线原有内容。

- `EXECUTION_MANIFEST.json`：执行前冻结的 22 份源/输入；SHA256 `7921b047773af268dc5f3be3c9036cd2484dd9cd3e3db213da152fbe9410c9b2`。
- `run_v1/science/`：原运行全部 9 份结果、日志及参数文件，逐字节保留。
- `run_v1/ownership/`：原所属进程全部 8 份资源握手、启动与终态文件。
- `run_v1/independent_acceptance/`：实际只读复核脚本、argv、stdout/stderr、31 项结果及完整说明。
- `run_v1/ROOT_COMPACT_RESULT.json`：实际参数、误差及成本的紧凑显示；不替代严格原结果。
- `run_v1/PUBLICATION_MANIFEST.json`：发布文件的字节长度、SHA256 与 Git blob 对象身份。

`PROTOCOL_ZH.md`、`SOURCE_REQUIREMENTS.json` 和 `STATIC_PREPARATION.json` 是运行前冻结原件，保留其当时“待执行/待冻结”的文字。最新终态以本 README、原 RESULTS、WRAPPER_STATUS 和独立验收共同说明；不事后改写协议。

实际 execution ID 是 `acdb1ef4-a362-43ea-aefa-0dfe4ad4aef3`，记录时间 `2026-12-31T16:26:03.882696+00:00`。`RESULTS.json` 为 602,796 字节，SHA256 `00b0fec50ead5a2893e64253624091b10e27567921aa8883718cf19a1b12b2b6`。全部 17 份运行/控制原件共 6,182,451 字节，包括最终 WRAPPER_STATUS 本身。

## 复核与原输入恢复

本分支保留基线的原 R11/R12 路径。`inputs/FIELD.json` 可从该基线的 `tools/hcsn/rate_variability_20261231_r11/run_v1/RATE_VARIABILITY_R11_V1.zip` 中提取成员 `snapshot/inputs/FIELD.json`；原归档 SHA256 `15750192e8026bb689d11daf117eae1371a3aff8ee8fa14195bcefe87408713a`，成员 6,858,811 字节、SHA256 `46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6`。`inputs/FINITE_INVERSE_RESULTS.json` 是原 `finite_inverse/run_v1/RESULTS.json` 的逐字节副本，SHA256 `bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8`。

完整执行快照及原件另存于 [Hepta_Newton_Two_Point_Completion_20261231_Evidence.zip](https://chatgpt.com/api/library/files/libfile_fde3_f-f5fe41c1e34c81918b4a1c400fee384a_8da960a3c0b48191a74898256d846263/download)，7,247,568 字节、SHA256 `29819ec37ea55fc61b64b49c6eb237fdcdb68a62586b2a4b395cabec1b7da25d`。该原始归档先于独立验收产生，因此后续验收另列在 Git 的 `run_v1/independent_acceptance/` 中。

原独立验收脚本保留其实际运行的 workspace 与 `/tmp` 路径，原封不动归档以核对当时执行。复核者可使用新建的隔离目录恢复该布局，或在明确另列修改摘要后调整输入路径；不得把路径调整后的执行冒称为已保存的原执行。读取长 Fraction JSON 需要与原运行一致的 30,000 位十进制整数转换上限。首次显示结果时的 Python 默认 4,300 位限制错误另存于 `POST_RUN_READBACK_INITIAL_ERROR.txt`，它没有触发科学重跑。

## 资源与后继边界

运行场所为本次 ChatGPT Linux CPU executor。真实一核 affinity、worker address-space 双限额 768 MiB、CPU soft/hard 200/210 秒、rounding=0、PDEATHSIG=SIGTERM 均在 worker 中重新读取，并与父进程握手绑定。父进程后续双 address-space 限额 256 MiB；子进程 exit0 后由所属父进程回收。科学 180 秒、worker 240 秒、包装 360 秒以及 32 MiB 原件限额全部通过。

下一步的生产参数生产端、ledger/model/cost 身份接线、固定任务收益、回滚和实际消费需要各自验收。本次两个参数文件没有自动取得生产权限、模型奖励或共识地位。
