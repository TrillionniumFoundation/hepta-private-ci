# Compact 与 smoke 的新重建比较

本目录保留 **2026-12-27 新执行的实验**。它没有找回或补造历史 checkpoint 与历史计时结果。

源码身份为 `c185339f0bdc1cfcd72ea3b63c2d217d32781984`。该提交的 `research/hcsn_foundation_20261227/COMPACT_CANDIDATE.md` 引用了 `compact_checkpoint/` 和 `results/compact_smoke_comparison.json`，实际 Git tree 中没有这两个路径的文件。本次明确使用另一组全新临时路径重建，再逐字节复制到本目录。原始历史路径未被填充；原始文档未被修改。缺失历史原件这一事实仍然保留。

[PLAN.json](PLAN.json) 记录重建前的命令、冻结协议、源码及物理求解器依赖哈希、历史缺失路径、依赖版本和环境。所有 15 份执行来源/协议/文档输入均逐字节匹配上述提交；运行前后哈希一致。当前工作树中其他任务的预先存在改动也单独记录，没有被当作本实验源代码。[RUN.json](RUN.json) 保存实际三个子进程的退出状态、完整 argv、日志摘要与外层计时；[COPY_RECEIPT.json](COPY_RECEIPT.json) 验证所有原始执行文件的复制字节相同。原始比较 JSON 保留执行时的绝对临时路径，未为展示而改写。

## 实际生成的参数文件

| Checkpoint | 实际 float32 参数 | 非零参数 | NPY 文件数 | NPY 字节数 |
|---|---:|---:|---:|---:|
| compact | 1,438 | 163 | 5 | 6,392 |
| smoke，网格 5 × 5 × 5 × 5 | 62,633 | 52,929 | 10 | 251,812 |

以上字节数不包括 JSON manifest。两者均无 buffer 参数。完整参数文件和布局分别位于 [compact manifest](checkpoints/compact/manifest.json) 与 [smoke manifest](checkpoints/smoke/manifest.json)。构造由原有 `compact` 和 `program --scale smoke` CLI 实际执行；没有构建 0.1B、0.5B 或 1B 模型。构造是已声明规则的直接数值赋值，不是训练；梯度与优化器步骤均为零。比较前后所有 checkpoint 文件的 SHA-256 一致。

## 冻结工作负载结果

原比较工具未修改，冻结容差未放宽。场容差为绝对 `0.002`、相对 `0.002`；轨迹容差为绝对 `0.01`、相对 `0.005`。每种实现接受 1,694 个场输入，各测量 3 遍，共 5,082 次计时调用。轨迹为 56 条、每条 48 步，共 2,688 次状态更新。每个实现传播自己的前一状态；轨迹门槛同时检查状态和观察量。

完整输出：[new_compact_smoke_comparison.json](results/new_compact_smoke_comparison.json)。这份原始报告保留全部三种实现，包含 smoke 的失败，没有只选择通过项。

| 实现 | 存储参数 | 场通过 | 轨迹通过 | 场最大绝对误差 | 状态最大绝对误差 | 场中位 μs | step 中位 μs |
|---|---:|---:|---:|---:|---:|---:|---:|
| analytic | 源码常量，不计 checkpoint 参数 | 1694/1694 | 56/56 | 4.4408921e-16 | 1.11022302e-16 | 54.024 | 686.530 |
| compact | 1438 | 1694/1694 | 56/56 | 5.36441804e-08 | 9.56767034e-08 | 39.548 | 759.948 |
| smoke | 62633 | 300/1694 | 8/56 | 0.0343671025 | 0.0219515616 | 2275.601 | 2876.137 |

三个实现的轨迹观察量最大误差依次为 `8.8817842e-16`、`9.48489709e-08`、`0.0323026384`。smoke 有 **1,394 个场输入和 48 条轨迹未通过**，不具备本协议的合格候选身份。

按照原工具预先使用的“通过数值门槛者中，中位耗时最低”规则，本次 **场计算赢家为 compact，step 赢家为 analytic**。compact 场中位耗时为解析实现的 `0.732045` 倍，step 中位耗时为其 `1.106941` 倍。因此，新结果没有重现旧文档中 compact 同时获得两个中位耗时优势的排序。原报告同时保留均值、p95、最小值、最大值、总调用耗时和每遍场计时；不能在看到结果后换成另一种统计量宣称全面胜出。

这些结果只验证原有明确数值函数及状态组合。没有测量语言、图像、音频、开放任务、用户独立性、Cell 网络组织能力或语义泛化，也不构成生产资格。

## 计时口径与环境

本次报告时间为 `2026-12-27T12:20:34.528778-05:00`（America/New_York）；原始 UTC 时间为 `2026-12-27T17:20:34.528778+00:00`。Python `3.12.16`，NumPy `2.3.5`，SciPy `1.17.0`，架构 `x86_64`。具体 CPU 可用性、负载和相关环境变量见 PLAN/RUN。没有声明独占或保留 CPU。

- 原工具在同一进程中按 analytic、compact、smoke 的固定顺序运行。这不是随机交错或平衡顺序的性能实验，也没有给出跨机器普遍优势或统计置信区间。
- checkpoint 加载会完整验证文件字节，已影响操作系统缓存。场计算每实现先执行 28 次不计时预热，然后使用同一 reader。compact 的 mmap cache 上限为 4 块，smoke 为 16 块。没有清空 OS/device cache，不能称为冷盘或冷缓存延迟。
- 场计时包含 Python/模型调用和输出转换；输入复制、结果误差判定位于单次计时之外。step 计时包含函数调用与实际状态更新；之后的数值向量提取及误差判定不在单次计时内。轨迹没有另外设置预热；场测量先执行，每条轨迹从自身初态开始。
- 原工具 `total_seconds=34.603575` 包含参考结果准备、模型加载、计时循环及校验等比较函数工作。它不包含该 CLI 进程启动/导入之前的工作。
- 外层逐子进程计时包含启动与导入。CPU/RSS 由 Linux `wait4` 取得对应自有子进程的真实统计，不是整台机器或完整系统能耗。RSS 是 KiB 峰值；进程 CPU 时间可能由于线程执行超过墙钟时间。
- driver 的 `outer_total_wall_seconds=38.004296` 从第一个重建命令之前开始，到末尾源码哈希检查结束；它不包含初始导入/源盘点以及最终文件复制、摘要和本文生成。
- 原 harness 的输出粒度为汇总统计和每遍场总时间，未输出每次调用的全部原始 latency 样本。此处完整保留其实际输出，没有将汇总数据称为逐调用原始样本。

| 实际命令阶段 | 退出码 | 墙钟秒 | 子进程 user CPU 秒 | 子进程 system CPU 秒 | 子进程峰值 RSS KiB |
|---|---:|---:|---:|---:|---:|
| 01_construct_compact | 0 | 1.687822 | 2.558492 | 0.330517 | 65384 |
| 02_construct_smoke | 0 | 0.327706 | 0.678552 | 0.121403 | 65384 |
| 03_compare_frozen_workload | 0 | 35.970395 | 35.316548 | 1.725953 | 68652 |

全部 stdout/stderr 保存在 [logs](logs/)，包括空 stderr。计时有明显尾部和负载波动，尤其 smoke 三遍场总耗时不同；所有值原样保留。

## 用新路径重跑

在包含上述固定源码和依赖的仓库根目录执行，目标必须是新的目录/文件：

```bash
compact_recheck_root=$(mktemp -d /tmp/hcsn-compact-recheck.XXXXXXXX)
python3 -B -m tools.hcsn.foundation_20261227.compact \
  --output "$compact_recheck_root/compact"
python3 -B -m tools.hcsn.foundation_20261227.program \
  --scale smoke --output "$compact_recheck_root/smoke"
python3 -B -m tools.hcsn.foundation_20261227.compare_implementations \
  --compact "$compact_recheck_root/compact" \
  --model "$compact_recheck_root/smoke" --field-repeats 3 \
  --output "$compact_recheck_root/new_compact_smoke_comparison.json"
```

本次实际解释器绝对路径和执行参数保存在 PLAN/RUN；外层记录器的完整文本保存在 [orchestration_source.txt](orchestration_source.txt)。[SUMMARY.json](SUMMARY.json) 提供简短机器可读结论。这里的文件是新实验交付，不能用来声称已经找回旧报告所指的历史结果。
