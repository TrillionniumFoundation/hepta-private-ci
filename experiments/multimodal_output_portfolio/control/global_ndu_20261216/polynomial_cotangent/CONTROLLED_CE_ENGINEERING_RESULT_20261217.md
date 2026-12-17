# Controlled CE 神经图：实际 CPU 工程结果

## 执行和源码身份

[Actions run 49987788237](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49987788237)
在冻结 workflow 提交 `b99de85284d9418af4c71a46c7bc0e14bdbfc6f1` 上实际 success，
job `154083895806`、attempt 1。被验收 API/测试源码来自
`a38c8d6c6539b9d28fb473da4feed95aa1b23eb4`，13 个输入 blob 在原 manifest 固定。
原五组协议 [CONTROLLED_CE_TORCH.md](CONTROLLED_CE_TORCH.md) 保持不变。

实际环境是 CPython 3.12.16、NumPy 2.4.6、Torch 2.14.1+cpu、
一个 CPU 线程。五组总墙时 0.389827384 秒，训练更新和随机数抽样均为零。
GitHub 中实际 `just fmt --base 08daaeb...` 与随后工作树无差异检查通过；
依赖来自哈希锁定的官方 CPU wheel。没有申请 GPU 或运行科学质量试验。

## 原始结果

| 组 | 实际检查 | 结果 |
| --- | --- | --- |
| finite_law | 12 个参数/degree 配置，每个枚举 16 个世界；独立 Decimal 总体值与两参数梯度 | 最大差 2.220446049250313e-16，真实 CE 截断差另列 |
| zero_eta_and_payoff | eta=0 精确均值接口；eta=1e-12、0.7、3 的 payoff gradcheck | 全通过 |
| neural_graph | 18 参数 encoder→五物理参数 reset→四头→联合 CE；四个固定 base 副本 | 18/18 梯度非零，最小绝对梯度 0.0041944646929464565 |
| batch_axis | 两条件分支、非连续张量、负 sample axis | 对照差 0 |
| rejections | 17 个非法输入与高阶导数请求 | 均按合同拒绝 |

神经图 sampled counts 为 `[0,0,1,1]`。独立拆分的 payoff 路径梯度与解析
joint-law score 重组后，和完整图梯度的观测差为 0；值对照差也为 0。
这里的“0”是本次 F64 程序的实际比较值，不是对任意输入的机器误差证明。

共享随机因子只有一个 score owner。该次 joint-law 梯度范数为
0.04457612193184087；误将它复制到四头会改变梯度，差范数为
0.1337283657955226。四个固定 base 样本验证接线，不能被解释成总体期望的
统计估计精度或生成质量。所有 18 参数均有梯度，也不表示已优化或训练收敛。

## 完整制品与独立核对

已实际下载 artifact `17087746740`，完整 ZIP 为 72,775 字节，SHA256：

`dc3852b0d45aa68356cf78857d4b4c5d6a197d91ad4ac8e021f38b58ed87d083`

独立只读核对了全部 20 个成员、13 个源文件 Git blob 和结果中另外记录的
6 个 SHA256；stdout 与 result.json 逐字节相同，stderr 为空。该核对没有重跑
测试。完整 ZIP 内包含原 manifest、源码快照、安装报告、pip freeze、结果和日志。

- [完整 ZIP](neural_ce_results_20261217/raw_artifact.zip)
- [原始数值结果](neural_ce_results_20261217/result.json)
- [独立成员与身份核验](neural_ce_results_20261217/artifact_verification.json)
- [原执行身份](neural_ce_results_20261217/execution_identity.json)
- [实际依赖版本](neural_ce_results_20261217/pip_freeze.txt)

## 数值域仍需单独管理

另行纯 Python/Decimal 审查确认 `eta=1e-200, bounds=(-1,1), degree=2`
会在当前常数计算中先下溢，丢失本来可表示的 `-5e-201` 量级项。
[独立数值域记录](CE_NUMERICAL_DOMAIN_NOTE_ZH.md) 明确保存此例。
该检查没有运行 Torch，亦不更改上面冻结的五组结果。

因此本页完成的是声明的一阶神经接线验收。浮点误差仍归独立 `e_num`；
还需匹配预算的真实训练、语义质量、完整递归状态和 OOD 验证。
