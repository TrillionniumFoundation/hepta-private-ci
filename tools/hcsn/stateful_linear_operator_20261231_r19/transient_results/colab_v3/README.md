# R19 transient v3：Colab 固定面板原始验收

## 已确认结果

本目录保留请求 `hcsn-f7fe-r19-transient-colab-v3` 的一次实际 Colab CPU 执行。HeptaRuntime 在已连接主机上编排，科学代码在 Colab runtime 内运行。执行 manifest 中的 `process_local_cpu` 表示该云端进程使用 CPU，不表示在本地编排主机执行。

实际环境为 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0，Linux x86_64；提供方实际规格为 accelerator=NONE、STANDARD、DEFAULT。冻结协议的 **724 项检查通过**，科学 wall time 为 1.1396427500000073 秒。5 份输入文件的执行前后 SHA-256 均与冻结 manifest 一致，协议和门限未改变，没有额外科学重跑。各组最大误差与保留的本地 v3 结果一致。

路由状态为 COLLECTED，provider terminal state 为 succeeded。原分配、绑定、运行和释放 effect 均 confirmed；release receipt 的 phase 为 released，且已核对同一原 provision key。仅本请求的自有 Colab runtime 被释放，其他会话未改变。

## 结果范围与后续发现

这是常时钟模型的固定面板数值验收，覆盖高精度密度比较、独立 renewal convolution、完整活动与 refractory 质量、年龄原子、semigroup、resolvent、边界通量、输入拒绝以及三个负控。它不建立全参数数值误差界，也不验收非恒定时钟、受控切换、网格投影、HIA、学习表示或实际应用收益。

本请求开始后，独立审查另报告两个面板外问题：接近 refractory 退出时，age+t 的舍入可能得到非法的 h 原子；subnormal diffusion 下，m*d/nu 的运算顺序可能先产生乘积下溢。这两个案例不在本次固定 724 面板中。原始科学结果保持不变，修复版本必须使用新的源码身份和独立资格证据。不得据本目录宣称 v3 的全部数值域通过。

本请求也不替代仍处于 RECONCILIATION_REQUIRED 的任意先验 v3 请求。

## 文件与复核

- `results.json`：完整原始科学检查、协议、误差、源哈希及科学耗时。
- `stdout.log`、`stderr.log`：冻结 qualifier 的原始输出；stderr 为空。
- `provider_stdout.log`、`provider_stderr.log`：提供方执行 capsule 的原始输出；stderr 为空。
- `execution_manifest.json`：云端环境、5 份输入身份、执行前后哈希、产物哈希与退出状态。
- `RECEIPT.json`：脱敏后的计划、执行、收集、释放归属证据。
- `INPUT_MANIFEST.json`、`TRANSFER_VERIFICATION.json`：冻结输入及从编排主机取回文件的分块、整文件验证。
- `VERIFICATION.json`：本次复核摘要及有限面板范围。
- `frozen_source/`：从本次冻结 capsule 提取的 5 份原文件，保持相对目录结构；其字节与执行时 manifest 一致。

需要复核时，从本目录运行下面命令，并使用新的输出文件名：

```sh
python3 -B frozen_source/tools/hcsn/stateful_linear_operator_20261231_r19/qualify_transient.py --output replay-v3.json
```

此命令要求 SciPy、NumPy 和 mpmath。目录内原始结果不可被复核输出覆盖。账户、runtime endpoint、凭据及私有主机路径不在公开回执中；完整连接器原始回执单独保留。

