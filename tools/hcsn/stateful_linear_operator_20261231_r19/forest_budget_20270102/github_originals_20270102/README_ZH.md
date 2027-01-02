# Forest V4/V5：GitHub CI 原始结果与逐字节读回

本目录回收 2027-01-02 已完成的两个原运行。回收与读回不启动科学计算。

| 原运行 | 冻结源码提交 | 原科学断言 | 原科学 wall / CPU 秒 | 结果 |
|---|---|---:|---:|---|
| [V4 / 53278052494](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53278052494) | `173981a582ac9990a39440c8823e7fa51cb74355` | 1977 | 2.898347206 / 2.898066584 | passed |
| [V5 / 53279528160](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53279528160) | `a543b6bc613d00a302ebdaf8d91d63e56b502595` | 2110 | 2.880428648 / 2.880296464 | passed |

`artifacts/` 中保存从 GitHub 下载的完整原 ZIP。每包包含 12 个文件，其中 `GIT_ORIGINALS.json` 给出另外 11 个载荷的原字节数、SHA256、Git blob 身份及原运行号。读回逐项验证这些原身份、压缩 CRC、9 个冻结源码的运行前后哈希、环境绑定、实际断言数、全部保存比较及原基准中位数。每包 52 项读回检查通过，新增科学执行为 0。

V5 的 32 个小例、3 个大例、16 个拒绝例、3 个根拟合和 5 次成对计时均来自该原运行。普通 scaled 门内最大误差为 `4.740999259844614e-15`。该次固定 4 节点例 candidate / old 中位耗时分别为 `0.0029548420000082842` 与 `0.02120210399999678` 秒；只对应此例、环境和原协议。

V4 通过的是其原冻结面板。后来发现的 V4 尾部下溢覆盖缺口以及 V5 对该缺口的修复继续保留，不能用本次旧 CI 回收把 V4 重新标成 V5。两者也不授予保持控制、owner 执行、NDU 或任务收益资格。

## 读回复现与方法修正

运行 `python verify_archives.py`，默认读取同目录 `artifacts/`，也可指定 `--input-dir` 与 `--output-dir`。它只读 JSON 中保存的数值，不导入或运行 HCSN 科学求解器。

首次读回脚本误把全部误差都当成 `abs(actual-expected)/(1+abs(expected))`。原 V4/V5 `qualify.py` 对 rare/tiny 项明确使用相对误差 `abs(actual-expected)/abs(expected)`，两版本的 check helper 完全相同。`history/v1/` 保留首次脚本和两个失败读回原件；失败分别涉及 14 / 17 个误差口径比对，属于读回方法错误。当前脚本按原 helper 及原 `relative=True` 调用位置分类，再按原 tolerance 逐项重算，1977 / 2110 项全部与原记录一致。原 ZIP、原数值和原门槛未改动。

`v4_READBACK.json` 与 `v5_READBACK.json` 保留完整读回结果。普通 scaled、relative、边界比较使用各自原容差；不能把不同类别误差的最大值冒充普通 scaled 最大误差。
