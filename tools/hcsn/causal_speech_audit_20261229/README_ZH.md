# 新主线的 19 次提交与语音重建

逐个核对 [c723cb5c 至 f8348ee4](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/c723cb5ca5a3332da5dcca52129198a59507875b...f8348ee430fcb6ec201c673b10bda82125c4d060) 的父提交关系。比较清单 113 个新增、2 个修改、共 103 个不同文件对象。逐一获取并核对 Git 标识，未执行新下载的程序。[清单](files.json) 给出最终对象，不包含中途被覆盖的版本。对结果表、协议和实现重点核查，不能理解成全部源码的逐行证明。

## 对基座的影响

1. [原 5 个条件控制依赖](../causal_memory_audit_20261229/README_ZH.md) 现已出现在公开主线的 residual_hcsn_replay_20261229。核实了实际对象，可解除当时的文件缺失判断。即使路径恢复，也仍需比较原控制器和候选。
2. 更新了 hepta-bellman-operator 的矩算子。读取 rust_moment_ndu 的 256 个基例和 192 个导数比较结果，重算极值。最大根偏差 1.196×10⁻¹⁴ 以内，最大导数差 1.633×10⁻¹¹ 以内。只核对发表的数值，未作新的训练、独立根求解或误差全域证明。19 次提交的 Rust 变更没有触碰 Neuron 消费接口。
3. [语音分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8348ee430fcb6ec201c673b10bda82125c4d060/research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction) 已有真正的编码、训练和跨进程载入。首轮缓存访问失败后换了状态提取方法。当前 100 步版本用单人测试，64 个录音，180,493 个有效采样点。我们从每个数字分组的 MSE 和样本数独立汇总八个指标，重新计算全局 SNR。原始数值及成本见 [RESULT.json](RESULT.json)。

|重建方式|有效位置 MSE|全局 SNR，dB|
|---|---:|---:|
|静音|0.000155625|0|
|训练波形均值|0.000182085|−0.682|
|HCSN|0.000222960|−1.561|
|HCSN 交换状态|0.000222957|−1.561|
|MLP|0.000259508|−2.221|

两个训练模型均落后于静音。HCSN 交换状态后总体均方误差减少约 2.14×10⁻⁹，证据不支持持出样本依赖于正确状态。HCSN 的稠密前向乘加为 925,696，MLP 为 279,684，且不含扫描和非线性开销。单独设计语音状态编码时，应明确限制传入多少状态、拔掉原输入旁路、交换状态、比较相同系数的直接传输。该研究的原训练开销和权重不得计入三档直接赋权。

## 复核

用 [files.json](files.json) 各路径在终点提交取原字节，按 Git blob 名存入本地目录。把文件清单和 [commits.json](commits.json) 原样放入同目录。在本目录运行 `python -B review.py "$ORIGINALS" | cmp - RESULT.json`。音频记录来自 FSDD 官方 [固定版本](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)，这里只核验 3,000 个条目的清单和公开汇总。未读取原研究者的非公开训练工件。
