# 已有可执行学习入口与本轮验证器的接线范围

**仓库有实际可执行的学习/更新入口，不能写成没有训练能力。当前本增量
交付的是四格实验的记录接口和条件性采用验证器；没有把这些入口接成已经
完成的独立未来任务 RSI 实验。** 源码原件及精确身份列在
`ENTRYPOINT_REFERENCES.json`，本次未重新执行这些上游训练入口。

## 1. REG125 的固定规则改进器

固定 ref `f564ad396e3142fa306b6a40305c6c24b33f539d`：

- [reg125_update.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg125_update.py)，Git blob `e70f2733ebb114433e8ad23d13d1b35690ee822f`，存在
  `learn(fn, prior, kind, g, stream)`。它读取八个专家和三个速度的历史错误，
  在合法反馈流上更新，返回新 counts、weights、loss 与 trace。
- [reg125_train.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg125_train.py)，Git blob `11e67c3d50f7f229ca155d152d20fe0466454862`，有实际 `main(g,folder,second,times)` 和 CLI。
  `evolve()` 对预声明 carry/reset 等策略调用上述 `learn()`，检查可见 A 前缀。
- [reg125_batch.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/reg125_batch.py)，Git blob `e3ffa022f228b314f3441adb5edb35175827c035`，在隔离目录和子进程中执行各代，
  传递声明的资料前缀并保存候选和成本。

这些是真代码和已有历史结果，但外层更新方程固定；参数/计数继承不是
学习器自动改写自身算法的证明。该入口绑定旧八代数据协议，不能把已有
B/C 标签重新传入并称为新的最终任务。本轮没有重训这些分类器。

## 2. 新主线的 HCSN 全参数训练函数

已读 ref `9ed6cf56449264ed3963865538c68460e9115033` 的
[initial_state_hcsn_sampling_20261228/model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9ed6cf56449264ed3963865538c68460e9115033/experiments/multimodal_output_portfolio/initial_state_hcsn_sampling_20261228/model.py)，
Git blob `0196cb57c8f46f033a6e87dc339d05cae52c8eac`，实际存在：

```python
train_step(model, features, observed, optimizer, *, eta, step_price,
           generator, objective_mode='partition', fixed_shift=0.0)
```

函数检查 optimizer 恰好绑定全部可训练参数，执行实际路径采样、标签成本、
一阶 surrogate、反向传播和 `optimizer.step()`，返回根成本估计、梯度范数
及缺梯度参数名称。`partition` 与 `root_ratio` 是显式可选估计器；后者
有限批量比值有偏。该函数可以作为未来四格实验的一个受控改进步骤。

训练日志中的 surrogate 或 `sample_root_cost` 不能直接代替独立未来评价。
特别是有限批量的 plug-in root cost 不等于总体 root cost；对两种模型的
估计偏差通常也不会相消。相关精确有限例见 `METRIC_BIAS.md`，不改动原训练实现。

[qualify.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9ed6cf56449264ed3963865538c68460e9115033/experiments/multimodal_output_portfolio/initial_state_hcsn_sampling_20261228/qualify.py)，
Git blob `a3840a51ec2ed20acf3917812ce313f6e9a4ea5f`，有从仓库根运行的模块入口：

```bash
python -m experiments.multimodal_output_portfolio.initial_state_hcsn_sampling_20261228.qualify
```

所读源码确实构造 H=4 的 trainer，在 128 个合成 context 输入上调用一次
全参数 SGD，并检查实际位移、有限参数和全部参数梯度；报告保留 CPU/Colab
资格。这是既有功能验证，不是本次新增训练。输入仍是冻结媒体 encoder
空间中的特征；自然 encoder/decoder 不在该计算图，也没有由此建立自然
任务的未来收益。分别切换这两个固定估计器本身也不证明系统自主产生 A1。

同一主线还存在 [sampled_root_training_20261228/experiment.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9ed6cf56449264ed3963865538c68460e9115033/experiments/multimodal_output_portfolio/sampled_root_training_20261228/experiment.py)
中的 `training_experiment()`：对固定 BernoulliSequence 目标执行 60 次参数
更新。这是另一个固定优化算法及合成总体，不能与自然改进器效应混报。

## 3. 本轮新增的实际可运行接口

`admission.py INPUT.json OUTPUT.json` 已通过实际 CLI 调用：普通 Python 与
`python -O` 的合法格式输出逐字相同；成本 unknown 的输入在两种模式下
都返回失败，不创建结果文件。完整四次进程回执与原始 stdout/stderr 在
`cli_checks/`。格式样例明确标为 synthetic，不含真实身份或测量声明。

它消费四格实际结果，检查声明的 parent/improver/run/child、训练资料、
预算、独立块数、评价批次和成本范围，再计算预定 contrast 的有界下界。
它不替调用方执行训练，也不使输入字符串自动成为真实运行证据。

尚未绑定的实际实验部分包括：两个固定改进器 artifact、两个兼容父代、
符合声明目标 law 的未使用未来任务、对四格运行的完整成本记录、以及既有
owner/评价端/全局错误预算 ledger 的实际接线。没有这些绑定，就只能说明
验证器可运行，不能宣称四格因果实验已经执行或一般 RSI 已建立。
