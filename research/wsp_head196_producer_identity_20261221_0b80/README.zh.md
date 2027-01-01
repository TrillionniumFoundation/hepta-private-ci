# E6 首 368 状态：原 AST 与显式归约的实际逐字诊断

## 结论与边界

唯一一次冻结诊断证实：固定首个世界的原 NumPy `@` 头部执行，逐字复现历史缓存的全部 1,472 个 out4 字和 2,944 个 out8 字；另重建的 15,824 个 public43 字也完全一致。对同一保存 X85 应用旧 `checked_replay.MM` 后，362/368 行发生输出末位变化，但两个实现的 368 个动作全部与历史缓存相同。

这解释了 own-C 196-head v1 在父输出逐字门处停止的原因：v1 使用显式归约，而前 241 个世界的实际缓存保留原 `@`。原失败完整保留，没有改容差、重跑拟合或把动作相同改称数值实现相同。此诊断只覆盖首 368 行，不证明全部 305 个世界或所有数值内核的等价性，更不代表模型质量、NDU 接纳或训练比较已完成。

## 固定输入、实现和资格

事件目录为 `rog:/tmp/wsp0b80-ownc-head196-producer-diagnostic-v1`。协议 SHA-256 为 `deb2fff27c9126d8da2ccfe9a907ae2ef3c2cc1c4f9ce7d57c978631d5ca8cf5`，诊断源为 `0561ca35374363b36be7ebea781bfca465528522d0522e7d943a4ea42b835d7c`。根任务完整审阅后，按唯一 key `wsp0b80-head196-two-producer-first368-v1-reviewed-once` 执行，H job `1a29a6d0e61-d253-5db7` 终态 exit 0，日志完整持久化，无自动重试。

两臂共享原 E6 模型、首个世界 `development_000 / old33_00_old_00`、保存的 X85 与合法掩码。public43 重建只作比较，没有替换头输入。模型完整 Actor、mass/bank 重建、teacher、Gram、拟合、DP、参数修改均为零。每臂只执行原 `predict` 中唯一的 out 赋值及同源 sigmoid/Q 组合。插桩复制证据并返回原对象；去除插桩后的 AST 与对应固定原式严格相同。

Python、NumPy 核心、加载库、OpenBLAS Cooperlake/实际单线程、六项线程环境、FE_TONEAREST 和代表性渐进下溢的记录，前后均与原 profile 逐字一致，SHA 为 `184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8`。旧事件未记录完整 CPU dispatch 与浮点环境字段；因此结果继续保留 `full_kernel_equivalence_proven=false`。

## 实际差异

下面统计来自冻结事件的 `actual/RESULT.json`，比较方向为 checked 相对原 `@`。所有差异均按 binary64 原字；数值误差仅作描述，没有容差替代资格门。

| 阶段 | 比较字数 | 不同字数 | 出现差异的状态数 |
|---|---:|---:|---:|
| W1 dot | 17,664 | 13,848 | 368 |
| 加 b1 后 | 17,664 | 13,348 | 368 |
| tanh hidden | 17,664 | 12,866 | 368 |
| W2 dot | 1,472 | 1,017 | 362 |
| out4 | 1,472 | 988 | 362 |
| out8 | 2,944 | 1,309 | 362 |

首个差异已经出现在 row 0 的 W1 dot。该行 Q2 的小端原字为 checked `ae4545b13047dd3f`、原 `b04545b13047dd3f`。最终 out4/out8 的最大绝对差为 4.440892098500626e-16。完整 state、mask、X85、保存 forward50、public43 及两臂六阶段原字在 `actual/FIRST_DIFFERENCE.json`，所有 368 行阶段数组均保存；历史缓存没有 hidden，不能把本次 hidden 观察冒称历史 hidden。

原 `@` 的 368 个输出与保存缓存全部相同；checked 的输出资格为 false。两臂的动作字节均为 SHA `05ac8258596d6faa64867a83e7865b4474c7c4cd9b8b03520b33f6171b947e19`。仅此次动作相同不足以推断后 64 或新候选的动作相同。

## 成本与证据完整性

各臂 368 次头部重建，共 736。原臂完成 736 个 BLAS dot；checked 臂完成 736 个显式归约和相同数目的内部 BLAS 审核。每臂阶段计数与开始/结束行数全部闭合。原臂 CPU 0.006000145 秒、checked 臂 0.016997166 秒，含插桩、复制和原 checked 审核开销，不是部署延迟基准。

终末记录 CPU 0.170829273 秒、wall 0.222687822 秒、峰值 RSS 43,440 KiB；资源资格通过。原输出共 27 个文件、397,340 字节。终末文件自身为 110 字节，早先终末计数字段为 397,230 字节；外部字节归档另核全部 397,340 字节仍低于 16 MiB 上限。Python 文件访问审计不是 OS 沙箱，原审计快照原样保留。

`RESULT.json` 为 4,459 字节、SHA `91a0ef402ff182d6a2763ac724004186afc520c9559c4129db78ef7673059d47`；`TERMINAL_RESOURCE_CHECK.json` 为 110 字节、SHA `a71011a6c6ed1c0eb21ad773770b3dba18a8c132d5dc9221aec52cecf98765dd`。所有输出均已按原 manifest 全字核验，并在本地重新校验归档 CRC 和每个成员 SHA；没有再次执行数值头部。

原输出归档为 `Hepta_First368_Producer_Diagnostic_Raw_Outputs_20261221_0b80.private.zip`，385,049 字节，SHA `a053f0a85ce56e022d5cb14919a736ca202e53ecba25aa713adf5deef4f6ead2`。执行前完整输入/源码包为 271,423 字节，SHA `88dcc610bd99cb3b8835829fea8f2e513386b75c7c24fa9421d63cce7fc1d7d9`。原 196-head v1 FAILED 的协议、输出和 Library 记录保持独立。

## 后续已确定的原则

305 个缓存的来源分为前 241 个原 `@` 与后 64 个 checked。完整来源链见 `PRODUCER_PROVENANCE.zh.md`。后续统一研究以真实原始 NumpyPolicy AST 为准，先冻结确认 64 个世界、两父 Actor 的独立原 AST 重建资格事件。所有新 Actor 输出先封存，随后才比较旧 checked 输出和动作；只有完整动作及相同世界/转移/支付身份成立时，旧价值与 PMF 才可复用。动作若不同，需重新计算该基线完整价值。不会按 case 选择不同后端，也不会删除后 64 个世界回避结果。
