# 固定递归 QVI：首次人工资格结果

**首次资格通过。** 科学源码先冻结于 [aa524ed0ed04e438ff147f070914691bf546940c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/aa524ed0ed04e438ff147f070914691bf546940c/experiments/multimodal_output_portfolio/hepta_recursive_control_20261225)，源 manifest SHA 为 `3eaf81eb0c46eca795bfc8a6b0ec26412d09888760c9a7a6ff408ac4f73f9ed1`。唯一一次运行于 2026-12-25 11:36:26–11:36:30 UTC，科学部分 3.305318 秒，外层 3.580936 秒，exit 0、stderr 空。没有读取 benchmark，没有参数更新，没有新增真实训练。

| 检查 | 首次原始结果 |
|---|---:|
| 中心差分比较 | 36，步长 2e−5 与 1e−5 |
| 全 36 个最大 scaled error | 8.699386e−12 |
| uniform κ4 与旧 flat rootCE loss 差 | 2.220446e−16 |
| uniform 全参数最大差 | 3.642919e−17 |
| uniform 输入 cotangent 最大差 | 5.041540e−18 |
| uniform 终端风险权重最大差 | 6.245005e−17 |
| 完整物理反传 | 6 条真实 edge + 1 次 initial |
| 显式数值非法/下溢拒绝 | 5/5 |

删除 score 后，沿预定构造的误差见证方向，错误梯度最小绝对误差为 0.008270835；删除 actor-state 链为 0.003986979；将深度 1 score 错除以 4 为 0.001091522。完整梯度在相同方向仍通过差分。`head_w=0` 的例子里，encoder/body/adapter/driver 只经 actor 可见状态影响 loss，其完整梯度 norm 为 0.003852791；删 actor-state 后这些块为零，构成非零遗漏的明确证据。

人工有限反例的同温度 flat CE4 为 0.2831095848，同温度嵌套为 0.2831095848；κ1=2 的原分组为 0.3687366794，同一终端律改分组后为 0.3314975389。差异由 `THEORY_ZH.md` 中的解析正项证明，不依赖单次浮点数字。强制 Emit 时 κ 取 1、2、4 都不影响值与 score。

同一真实 QVI 人工 fixture 的递归值为 0.5014613590，普通物理 flat CE4 为 0.5014503446。**这是风险泛函改变的值差，不是模型训练改善。** 原始物理输出、策略参数和路径费用均相同。此 QVI 推进没有中间额外外生抽样，阶段 κ 主要作用于受限 actor 的动作彩票；不能将此差异解释为 Merton 风险交易优势。

改变离线 target/label 后，loss 改变 0.04381234589，但 stored/rebuilt forward 全字节摘要保持 `9ef11ef153d757a78c406f1db4f54fc4916446ce146887e656e137c8a63b95ca`。把原 objective 的 credit 交给另一份相同 profile、相同前向值但不同对象的 tree 会被拒绝，避免静默混用导数系数。

## 原件和复核边界

`results/qualification_v1/qualification.json` 是原始 receipt，SHA `cdec30a081cd20a641c4293e661fb5aaad7f8070ebc096e74a4249bfd6510f75`。同目录的 `recursive_control_qualification_v1.original.zip` 完整保留首次输入、两个 gradient NPZ、stdout/stderr、执行记录、全部精确科学依赖和原 teacher：141380 字节、48 个文件，SHA `2eec10a29f3cf40dce7ad42ac489c08f5023f4dd3a65456a8a19ff9fbb074974`。所有 ZIP entry 均与对应原字节核对；没有重复科学执行。

闭合的是指定固定情景、受限可见策略、离散真实算子上的递归目标和完整 VJP 资格。一般在线可见 filtration 下的未知 target 条件分布/信念、训练优势、自然四模态效果、自由策略全局最优和连续 FBSDE 仍未由本次资格解决。旧 16/32 模型研究及正在执行的连续 allocation 研究均未改变。
