# 实际 CPU/F64 工程验收：一阶 cotangent 与 CE 近似

GitHub Actions run [49978591303](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49978591303)，job `154053945331`，source commit `60efd4850bdb38a7ab9d00c960d0235157fd5954`。2026-12-17 05:19 UTC 实际完成；runner Ubuntu 24.04，Python 3.12.16、NumPy 2.4.6、Torch 2.14.1+cpu，单线程 CPU。

9 组 cotangent 检查全部通过，程序用时 2.173388930 秒；30 组 controlled-CE 检查全部通过，程序用时 0.392682887 秒。两者均无训练更新、无随机抽样、无 GPU 请求。该结果关闭这些固定源码的一阶工程验收，不表示真实 encoder–Core–decoder 训练或多模态质量已通过。

| 实际检查 | 结果 |
| --- | --- |
| 与显式 3 参数参考的 cotangent 收缩 | 最大差 `4.1633363423e-17` |
| 核函数 pathwise 有限差分 | 最大差 `1.3606643590e-11` |
| 自身样本不影响自身 law 权重 | 4 案例通过，非零 baseline 通过 |
| 常数/仿射边界与 core 域拒绝 | 10 个非法输入拒绝 |
| Torch reward-only gradcheck | 通过；law log-density 明确采用 score VJP |
| 两个 Bernoulli law 的完整 16 世界期望 | 最大梯度误差 `1.2088108292e-16` |
| fixed-gap reset bridge 五个物理坐标 | 最大梯度差 `4.4408920985e-16`，包含 `dV/db=1` |
| 非连续张量和负 batch axis | 最大 VJP 差 `6.9388939039e-18` |
| 二阶梯度及非法 Torch 输入拒绝 | 二阶拒绝与 9 输入拒绝通过 |

完整输出已从原 Actions ZIP 实际下载并核验；未用日志摘要重造完整数据。Artifact `17082614191` 为 91,177 字节，SHA256 `956e96732c112688ce7561cb91b99a5114880e1b4acb2394e0cef1223f478dd6`。读取全部 20 个成员，并对 manifest 中 10 个源码逐个验证 Git blob；`test.stdout` 与 `result.json` 字节相同，两份 stderr 均为空。

- [完整 cotangent 结果](engineering_20261217/engineering_result.json)
- [完整 controlled-CE 结果](../controlled_ce_approximation/ci_result_20261217.json)
- [归档、20 成员和 10 源码身份核验](engineering_20261217/artifact_verification.json)
- [实际执行身份](engineering_20261217/execution_identity.json)
- [运行依赖清单](engineering_20261217/pip_freeze.txt)

`RUN_20261216.json` 及其绑定的 README/源码均保持原始冻结字节；本页单独记录之后取得的实际结果。CE 的总体误差证明与一次随机实现的非扩张反例均按原协议保留。完整 Actions ZIP 原保留期截至 2027-01-16；本仓保存完整两份结果 JSON 和所有成员哈希，源码由已固定 Git blob 提供。
