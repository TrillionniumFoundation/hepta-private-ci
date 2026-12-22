# 冻结恢复协议 v2：原环境 ENOSPC 后的同源完整检查

新 attempt ID：`upper32-population-weighted-readback-round0-d01ae8c518bc-v2`。

唯一目的：在实际可用的 `/tmp` 独立文件系统上，用原科学算法重新取得全范围结果、检查和成本。不是新模型实验，不补造第一次丢失的记录，不在原目录继续写。

## 1. 不可覆盖的第一次执行

原唯一调用为 `python3 analyze_population_v1.py --run-frozen-once`，exec session 4837，真实 exit 1。stdout 有 candidate 0–5 六个完成标记，终端 traceback 为写 `PAIRED_EXAMPLES.jsonl` 时的 `OSError: [Errno 28] No space left on device`。第一次只读磁盘检查可用 4,075,520 B；后续空间可能变化，不倒推失败瞬间精确余量或其他任务行为。

原 `FREEZE.json` SHA 是 `9ff88ce4d280e65806d8de3026f090881af12d1c14bb5a8f6484a44d2b7d9cb7`；脚本 SHA 是 `61ec7996bfb7fef4019b3d427e4b1857fb03b816e96e472956198a4b597415cc`。失败后的全部源和输入检查一致。

实际保存情况：

- candidate 00–05：各 13 个预期数组都可读、形状完整；这只证明保存完整性，不重建未落盘的运行 checks。
- candidate 06：只有 6 成员；其中 `signed_reconstruction.npy` 读取失败，缺少另 7 个预期成员。不能算完整候选。
- JSONL：175 条完整 JSON（候选 0–4 各 32，候选 5 有 15），第 176 行截断。
- SUMMARY、CANDIDATES、CHECKS、ERRORS、REPORT、OUTPUT_MANIFEST 均未保存。第一次捕获到内存中的原始异常和统计未持久化，不能事后声称其具体内容。
- 第一次完整 CPU/wall 成本未写出。工具轮询的 `wall_time_seconds` 不是计算耗时。已有源、部分输出、完成标记和 terminal 全部保留；后续不会将它的计算成本记作零。

原目录只读不变。上述证据已存 main 的 `ALL32_ANALYSIS_ATTEMPT1_ENOSPC_RECEIPT.json`，44,780 B，SHA `940cf4243ff398c0f6ecd892074421f5b4d4f9e7c511ecc800eda40fec4124d5`；本目录保留同字节副本。原部分 NPZ/JSONL 的 pins 也进入本次 freeze，但不复制这些数组。

## 2. 原科学范围完整继承

`ORIGINAL_PROTOCOL_V1.md` 与原协议逐字相同，SHA `6d07b2cc056b7c3d2ff4ca23f5469c12d37f5114f85be1f348f69f4596485033`。本次仍为原 round 0 全 8 候选 × 32 固定样本 × 4 upper × 80 转移，无结果筛选。

全部原输入、installed 参数、saved residual、人口记录、数学常数、atol/rtol、三个 majorant、固定头预算和输出数组保持不变。仍新增 419,840 个 48 维分析转移作用、245,760 个 majorant cell 更新、10,240 个 reference 与 81,920 个 candidate B3 系数组、32 个固定头/softmax 行。没有原生 forward/law、训练、target/回归、VJP/JVP、CE 或云实验请求。

旧 checks 未完整保存，不能只拼接已有 0–5 和新 6–7 后声称同一次全范围检查。v2 因此从头重算 8 候选，明确重复至少已保存 0–5 的全部分析和 candidate 06 的一部分已发生工作。v1 的精确内存计数不可恢复；新执行从零单独计账，不扣去重复部分，不冒称总成本等于 v2 成本。

## 3. 唯一允许的代码差异

核心脚本只允许：

1. 输入根显式固定为原 `/workspace/scratch/d01ae8c518bc`，因为新的脚本位于 `/tmp`，不能错误地推导 `/tmp` 下的数据位置。
2. attempt ID 为 v2，输出为独立 `execution-v2`。
3. 创建输出目录之前检查其文件系统可用空间至少 512 MiB；将该实际可用字节数写入环境记录。

没有数值表达式、循环次序、筛选、常数、容差、资源预算或计算函数的改动。完整 unified diff 随稿冻结；除 `main` 的磁盘预检/环境记录外，其余函数 AST 与 v1 相同。新 freeze 仍固定全部原输入，并追加 v1 源/失败输出作为不可覆盖证据。

`run_once_v2.py` 是外部启动收据，不参与科学计算：检查全部 pins、空间和输出不存在，create-only 写启动标记；通过同一 Python 运行核心脚本一次；独立保存原始 stdout/stderr、真实 exit、子进程 CPU 和 wall。外层 145 s 是故障收集期限，核心原 120 s 主体 alarm、120 CPU s、2 GiB 地址空间和 128 MiB 单文件上限保持不变；不通过外层预算延长核心限制。启动器不自动重试。

## 4. 失败和解释边界

新 attempt 的任何失败全部原样保留，不覆盖 v1，不在同目录自动再试，不因结果不利调参。仍区分三种对象：

- 用实际保存控制量的带符号、有序后验重构；
- 仅 reference 系数与旧 residual 的理想单位人口域 majorant；
- root 对固定 sample 0 所定义 `e-s` 的精确有理数误差界。

原生质量接近 1、零质量缺陷很小或满足 leq 容差，都不能转写成 native 严格充分条件。此恢复也不是新的确认集或 BP 比较。

先冻结本稿、全部源和输入，再独立审阅，获准后仅执行一次。本协议冻结时没有 `execution-v2` 或 `LAUNCH_STARTED.json`。
