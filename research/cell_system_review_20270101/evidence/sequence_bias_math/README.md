# Sequence head bias：精确舍入界与复核

见 SEQUENCE_BIAS_SCORE_PROOF.md 的完整推导。最终序列均值采用最近偶数舍入：无逐行裁剪时，若总和 T=nq+r 且 2r=n，bias raw Q24 增量 δ 的输出变化为 δ+parity(q+δ)−parity(q)；非平局时为 δ。逐行裁剪可能使简单平移公式失效。单调性始终成立；δ 为偶数或 n 为奇数时变化绝对值不超过 |δ|，其他情况至多 |δ|+1。

原脚本实际检查了 10 个 score 反例／边界与 8 个 norm／表示条件。Q32 delta 精确落到 Q24 当且仅当 raw 值被 256 整除。完整 head 的参数平方和 N 必须来自真实四组投影和 bias；单层 global 2500 ppm 界化为 160000·δ²≤N，零分母仍拒绝。

originals.tar.gz 保留原脚本、原结果、设计、证明及五份冻结源的原字节。原脚本当时读取本地 git 与工作树；可移植程序 verify_bias_score_bounds.py 改为读取归档中的 frozen_source，并移除无用的 future import。数学运算和 fixtures 未变，重放的逐项结果完全相同。PORTABLE_REPLAY_REVIEW.json 明确记录脚本身份／读取方式差异，不能把重放当作新增独立样本。

```bash
mkdir retained
tar -xzf originals.tar.gz -C retained
python verify_bias_score_bounds.py --repo retained/frozen_source --design retained/B3_PARAMETER_MATERIALIZATION_DESIGN.md --output replay.json
```

此处是精确有理数推导及固定边界重放。Rust 编译、真实 provider、原 owner、参数提案发布与后继采用分别需要自己的执行证据。当前新 bias 模块仅增加模块声明与公开类型，冻结 score 数值主体逐字未变，差异记录在 PORTABLE_REPLAY_REVIEW.json。
