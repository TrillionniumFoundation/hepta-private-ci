# 147 参数预算动作模型：原始工程验证结果

## 已观察结果

唯一执行为 GitHub Actions run 50015443036、job 154175302096、attempt 1，
源码提交为 `61c6aace119cd6445f52b48c1e4e962ef515f0af`。
原 artifact 17100351376 的完整 ZIP 保存在 [original.zip](original.zip)。
此次归档与中断后的重新下载均没有重新运行模型。

| 项目 | 原始结果 |
| --- | --- |
| 验证阶段 | 8 组通过 |
| 完整轨迹预算、状态、费用和联合密度账本 | 8 条 |
| 完整参数梯度 | 12 组 × 147 个坐标 |
| LR 中心有限差分 | 72 对 |
| 输入域拒绝 / 高阶梯度拒绝 | 44 / 2 |
| VJP 最大绝对差 | 1.1102230246251565e-16 |
| LR 有限差分最大绝对差 | 1.7130574736512472e-11 |
| 子进程墙钟 / 验证器内部墙钟 | 2.052615099 / 1.742030688 秒 |
| 实际最大 RSS | 352739328 字节 |
| 退出、超时、进程组 | exit 0；未超时；所属进程组已消失 |

这些差值来自冻结的有限工程实例，不能外推为统一数值误差界。
本次没有训练更新、随机抽样、GPU 工作或总体期望估计。

## 梯度所验证的具体问题

零事件直接偏导与完整参数梯度不同：原数据中的 barrier 直接偏导为 0，
而初始间隙依赖带来的完整偏导和独立链式计算均为
`-0.007721081936584198`。因此只检查一个局部解析算子的偏导，
不足以确认 encoder、状态、策略和终端输出之间的完整参数链。

完整路径概率包括已执行的策略动作和 reset 密度；预算或 horizon
强制终止不补造一次 STOP 策略采样。八条原始轨迹保留了每一步费用、
预留 decoder 成本、剩余预算和终端原因，见 ZIP 内 result.json。

## 原件完整性与复核

ZIP 大小为 217238 字节，SHA-256 为
`11e3790c8efae4cf465a9ce8b2c67bc06db31b5154519bd95341a32123acf408`。
58 个非目录成员、1216200 字节解压内容已经独立检查 CRC、重复成员、
精确清单、逐文件大小和 SHA-256；21 个固定源码文件进一步核过 Git blob，
包含隐藏的 .github/workflows 文件。

ZIP 内 result.json 为 818993 字节，SHA-256 为
`dbcf64f2d6e1396534e4d14bf9874cafd2b5c2ee345dd88664400e9f246355e2`。
[zip_integrity.json](zip_integrity.json) 记录原件检查，
[independent_actual_review.json](independent_actual_review.json) 记录对原结果
进行的独立 stdlib 数值与账本复核。[inspect_actual_actor.py](inspect_actual_actor.py)
是该复核实际使用的源文件；其中临时目录保留原执行路径。
root 已阅读完整复核源码、结果、原始执行及格式收据；没有再次运行 actor。

实际仓库格式命令为 just 1.51.0 的
`just fmt --base b99de85284d9418af4c71a46c7bc0e14bdbfc6f1`，
随后 git diff --exit-code 成功。格式器输出为“没有需要格式化的 changed files”；
这不表示 experiments Python 已进入 Ruff 的负责目录。

## 与自然模型目标的关系

本结果闭合了该 147 参数参考模型的一阶完整梯度与预算账本工程项。
四个命名标量 neuron 仍是小型参考模型。
它没有证明自然多模态质量优势，没有训练 encoder、MUNI 或 decoder，
也没有证明任意非线性 NDU 的全局最优控制。

已有 DEFAULT_OBJECTIVE_DOMINANCE_ZH.md 的目标退化分析继续有效：
冻结默认质量函数下，refine 的收益不足以抵消费用；
不能把本次梯度通过当作 refine 更优或训练目标合理的证据。
自然模型的 FINISH/CONTINUE 控制器使用独立源码、独立协议与独立验证。
