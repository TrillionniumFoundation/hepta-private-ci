# 修复版 Colab CPU 验证与格式配方执行

日期：2027-01-01（America/New_York）。本轮通过 HeptaRuntime 的云计算入口实际申请 CPU 运行时、执行冻结程序、取回结果并释放自己创建的资源。
公开数据为科学输出和不含账号／endpoint／私有工作路径的紧凑摘要；完整运维回执保留在私有审计记录中。

## 科学结果

| 项目 | 观察结果 |
| --- | --- |
| 最终状态 | COLLECTED，compute_succeeded=true |
| 实际 accelerator | NONE |
| v2 模型测试 | 13/13，0 failures、0 errors、0 skipped |
| 云端额外冷进程样例 | checkpoint 字节一致 |
| 独立 SciPy 概率差 | 1.1102230246251565e-16 |
| 独立 evidence 差 | 5.551115123125783e-17 |
| 科学程序时间 | 0.680395330 秒，不含分配／调度／收集 |
| 环境 | Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、Linux x86-64 |
| 收集校验 | 8 个产物＋2 条日志全部 SHA256 一致，无缺失 |
| 本任务资源 | 自有 runtime 与 kernel 均已释放；分配及释放各一次提交 |

该次运行使用已冻结的 v2 `model.py`、`test_model.py` 和独立 oracle，SHA 与本地一致。
它验证的是同版本源码在另一执行环境中的测试与云端冷恢复，未重跑完整 6,000 轨迹面板，没有新增任务样本数或云端 HIA 执行声明。
额外冷样例使用自己的两传感器参数 artifact；不把它描述为本地三传感器确认面板的逐位跨环境恢复。

原始科学结果：[cloud_result.json](evidence/colab_v2/cloud_result.json)、[测试日志](evidence/colab_v2/unit_tests.txt)、[冷权重](evidence/colab_v2/cold_model.json)、[冷状态](evidence/colab_v2/cold_state.json)、[冷结果](evidence/colab_v2/cold_result.json)、[源清单](evidence/colab_v2/source_manifest.json)。
紧凑生命周期摘要见 [summary.json](evidence/colab_v2/summary.json)。

两次预检拒绝分别要求完整输入声明、与已安装 CPU600 profile 相符的 600 秒资源上限；补齐实际声明后使用同一 request id 执行。
600 秒为上限，实际科学工作不足一秒，没有为了增加运行时间而空转。中途一次 busy 返回保留，最终完成与释放以收集终态为准。

## 最后的格式配方

全部科学测试和收集完成后，在独立选定源码目录执行固定 `7ef551bb` 的 `just fmt`，退出码为 0：

```text
No changed files need formatting. Use --all for a full repository check.
```

16 个模块文件前后 SHA256 全部不变。该仓配方的 Python 范围为 `sdk/python`、`scripts` 和 `.github`，不覆盖 `tools/hcsn`。
因此这是原配方的真实执行结果，并非这些模型文件获得 Ruff 格式化资格；不是全仓 checkout 的完整格式扫描。
没有修改旧共享工作树，也没有在格式配方之后重跑上述模型测试。详见 [format_summary.json](evidence/colab_v2/format_summary.json)。
