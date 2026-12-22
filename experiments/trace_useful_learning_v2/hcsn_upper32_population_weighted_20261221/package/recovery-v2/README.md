# 全 32 样本保存人口分析：独立恢复 attempt 2

本目录只是已审阅 v1 分析的环境失败恢复稿。准备冻结时尚未运行；须在独立复核后仅执行一次 `python3 run_once_v2.py --run-frozen-once`。

v1 目录 `/workspace/scratch/d01ae8c518bc/upper32-population-weighted-analysis-round0-v1/` 保持原字节。v1 的真实终态是 exit 1 / ENOSPC，包含 0–5 完整 NPZ、部分 candidate 06 和截断 JSONL；没有保存完整 CHECKS/REPORT。不能把这些部分输出称为完整资格。

本次用 `/tmp` 的独立文件系统、至少 512 MiB 的运行前可用空间和 create-only `execution-v2`。输入仍从原 workspace 的固定原件只读读取。算法、候选、样本、常数、容差、资源上限、原生调用数均不变。为恢复所有检查，完整重算全部 8 候选；这笔新增及重复计算单列，不把 v1 的成本写成零。

文件索引：

- `PROTOCOL.md`：恢复范围和失败账本。
- `ORIGINAL_PROTOCOL_V1.md`：原协议原字节副本，科学规则继承此文件。
- `algorithm-only-path-and-attempt.diff`：核心脚本的全部差异。
- `analyze_population_v2.py`：只改变输入定位、attempt/output 身份及磁盘预检记录。
- `run_once_v2.py`：唯一启动、独立 stdout/stderr 和子进程成本收据。
- `ATTEMPT1_ENOSPC_RECEIPT.json`：此前真实终态、原始 traceback、文件与数组完整性。
- `FREEZE.json`：本稿、原输入及 v1 输出的固定 pins。

此分析仍将实际控制量的后验重构与 reference-only 的理想域 majorant 分开。root 的 sample 0 精确有理数结果只限定所定义的 `e-s`；不能覆盖所有 native 轨迹的严格数值资格。
