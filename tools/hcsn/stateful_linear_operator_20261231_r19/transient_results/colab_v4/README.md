# R19 transient v4：Colab 固定面板验收与拒绝回归

## 实际执行与结果

本目录保存请求 `hcsn-f7fe-r19-transient-colab-v4` 的一次实际 Colab CPU 执行。新计划重新读取提供方容量，观察到所选账户没有现存 runtime、CPU ready；该观察不等于分配保证。之后的分配回执确认本请求自有 runtime，actual spec 为 accelerator=NONE、STANDARD、DEFAULT。

HeptaRuntime 在已连接主机上编排，科学代码在 Colab runtime 内运行。manifest 的 `process_local_cpu` 是云端进程的设备标签，并不表示科学代码在本地编排主机执行。

实际环境：Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0，Linux x86_64。**726 项检查全部通过**；科学 wall time 为 1.4890332300001319 秒，CPU time 为 1.4690877320000002 秒。5 份输入的执行前后 SHA-256 与冻结 manifest 一致，运行期间没有改变源码、协议或门限，没有额外科学重跑。

原 724 项检查的完整记录与此前 Colab v3 逐项相等，原数值门限保持不变；新增两个 input_rejection 回归通过。18 个检查组的最大误差与本地 v4 结果一致。qualifier 与 provider 两层 stderr 均为空。

## v4 的明确数值准入范围

两个回归对应独立审查发现的面板外缺陷。v4 在 binary64 参考实现中采取明确拒绝策略：

- 物理扩散系数 D/s 必须有限且不小于 `sys.float_info.min`；subnormal D/s 在模型准入时拒绝。
- 在确定性 refractory 退出之前，如果更新后的浮点年龄舍入到 h，则拒绝返回这个不可表示的年龄状态，避免发布非法原子。

这些策略不改变实数算术下的解析模型。此次验收覆盖固定常时钟面板及这两个拒绝回归，不建立全部参数域的数值误差界，也不验收非恒定时钟、受控切换、网格投影、HIA、学习表示或实际应用收益。另行保存的独立 20 项本地针对性复验不计入本次云端的 726 项检查。

## 回收与资源归属

路由状态为 COLLECTED，provider terminal state 为 succeeded。分配、绑定、运行与释放 effect 均 confirmed；release receipt 的 phase 为 released，且已核对同一原 provision key。仅本请求的自有 runtime 被释放，没有改动其他会话。

v3 的原始科学结果与冻结源码另行原样保留。本请求不替代仍需 reconciliation 的任意先验 v3 云请求。

## 文件与复核

- `results.json`：全部原始检查、协议、误差、源哈希与科学耗时。
- `stdout.log`、`stderr.log`：冻结 qualifier 的原始输出。
- `provider_stdout.log`、`provider_stderr.log`：云端 capsule 的原始输出。
- `execution_manifest.json`：云端环境、输入身份、执行前后哈希、产物哈希与退出状态。
- `RECEIPT.json`：脱敏后的新计划容量、执行、回收和释放归属证据。
- `INPUT_MANIFEST.json`、`TRANSFER_VERIFICATION.json`：冻结输入和下载时的版本固定、分块及整文件哈希校验。
- `VERIFICATION.json`：本次复核摘要、原面板对照以及两个新增回归记录。
- `frozen_source/`：从实际冻结 capsule 提取的 5 份原文件，保持相对目录结构和原字节。

从本目录复核时使用新的输出文件名：

```sh
python3 -B frozen_source/tools/hcsn/stateful_linear_operator_20261231_r19/qualify_transient.py --output replay-v4.json
```

依赖为 SciPy、NumPy、mpmath。复核输出不可覆盖本目录原始结果。账户、runtime endpoint、凭据和私有主机路径仅存在于另行保留的私有连接器回执，不在公开证据中。

