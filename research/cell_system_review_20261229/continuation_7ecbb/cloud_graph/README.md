# 七坐标异步增益实验：云端申请与 ROG 实际执行

本次先通过 HeptaRuntime 申请 Colab，再在申请明确拒绝后使用同一份冻结源码和执行
协议在 ROG 完成验证。**Colab 与 Kaggle 本次均未执行实验。** 云资源观察、申请结果、
实际进程终态、完整输出及源码身份分别保存，不能把可用性探测写成云端计算成果。

## 资源结果与实际任务

| 时间（UTC，2026-12-29） | 资源与操作 | 实际结果 |
|---|---|---|
| 13:13:58 | Colab qiqian，计划 `cell-graph-7ecbb-v1` | `NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY`，未分配 |
| 13:16:31 | Colab sunfo，计划 `cell-graph-7ecbb-sunfo-v1` | 同一明确拒绝，未分配 |
| 13:17:29–13:17:30 | ROG，durable job `1a2c1f2debf-49c7-16489` | 实际运行成功，退出码 0，日志完整且持久 |
| 13:17:36 | Kaggle qiqian / sunfo / tomas，只读 readiness | 三账号均 `HTTP_ERROR`，未启动实验 |

Colab 的 tomas 已存在需显式绑定的运行时，本次未接管它。两次计划均在执行分配前
明确拒绝，ROG 任务不是对未知云执行的重复提交；未轮转凭据，也未修改账号配置。

ROG 执行的 Python 为 3.14.4。原启动请求设定 600 秒超时、200% CPUQuota 与
2 GiB MemoryMax；[REQUEST_PARAMETERS.json](REQUEST_PARAMETERS.json) 保存从原 job
的 request.json 提取的参数和源文件摘要。这些是请求的配置，未另行观测实际 cgroup
约束或资源消耗。协议按顺序运行：

```text
python3 -B -m unittest discover -s . -p 'test_*.py' -v
python3 -B qualify.py --output graph_result
```

实际 **11 项测试通过**，测试命令耗时 0.064 秒；随后 qualification 命令耗时
1.421 秒，包装协议总耗时 1.487 秒。以上为命令实际耗时，不构成端到端性能比较。

## 结果及边界

实验完整检查 **32 条轨迹、13,440 次转移、53,760 次坐标更新**：4 个固定 seed、
4 个最大延迟（0、1、3、9）、同步与 round-robin 两种更新计划，且在两个满足共同
加权收缩条件的增益模式间切换。每条轨迹含 420 次转移。

本实验验证的是声明条件下的合成标量比较图：共同收缩系数为 3/4，归一化扰动界为 9，
稳态误差半径为 36。结果不能替代生产七类 Cell 的实测增益、调度与故障实验，
也不建立端到端学习收益或完整 RSI。四份输入中包含 `build_hia.py` 以冻结完整
工具身份，但本次协议没有运行它；本目录**不是 HIA 原生执行证据**。

## 完整收集与身份验证

- [SOURCE_FREEZE.json](SOURCE_FREEZE.json) 与 [submitted_source.py.gz](submitted_source.py.gz)
  保存四份输入及完整包装源码。远端实际 `task.py` 已逐字节核对原始提交，长度
  35,363 字节，SHA-256 为
  `fdfabf046bedc20623f40c57b9332f2028e34fc1604e0360ade889c2c179b5c0`。
- [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) 保存实际物化的四份输入身份，
  已与本地冻结源码和结果归档内的 manifest 全量比较。
- [graph_result.zip](graph_result.zip) 保留完整 34 个条目：32 份压缩轨迹、
  `RESULT.json` 与 `SOURCE_MANIFEST.json`。归档为 413,294 字节，
  SHA-256 为 `8f9ce84c8a815fbed943225ddab1471c6e615686b2ae677d750896366f058654`。
- [COLLECTION.json](COLLECTION.json) 记录按固定文件版本分 7 块收集、逐块 SHA、
  ZIP 完整性、全部轨迹的压缩 SHA 与解压 SHA 验证，以及重新统计的转移和更新数。
  全部 32 条轨迹均完成验证；没有仅取摘要或截取头尾。
- [RESULT.json](RESULT.json) 便于直接审阅；[EXECUTION.json](EXECUTION.json)
  保存实际解释器、平台、时间、两条命令及源码未变化检查。
- [ROG_PROCESS_RECEIPT.json](ROG_PROCESS_RECEIPT.json) 保存实际运行主机、唯一 job、
  请求摘要和成功终态；`runtime.*.txt`、`unit.*.txt` 与
  `qualification.*.txt` 保留各阶段完整输出。
- [COLAB_QIQIAN_PLAN.json](COLAB_QIQIAN_PLAN.json)、
  [COLAB_SUNFO_PLAN.json](COLAB_SUNFO_PLAN.json) 与
  [KAGGLE_READINESS.json](KAGGLE_READINESS.json) 保存实际云端申请拒绝和探测回执。

