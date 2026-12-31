# 快速参数提议与严格区间验收

本目录将已验证的七金融坐标局部反演与两个快速值提议步骤连接：用 R11 / SciPy 或 R11 / HIA Gaussian 生成候选，再由原严格区间观察验收。A、参数盒与存在性条件沿用前置证明；快速提议步骤不计算参数梯度。

## 已完成结果

固定科学源 `4174ad8c08018d41f873abb4448fe2b29d6d7a56` 的真实面板已完成，原始结果首发 `0f84437032619f44dec65d643a015510712e04cd`。科学资格 10/10、新增独立算术复核 15/15 通过；复核新增金融观察、ODE、native 调用均为 0。

- 三个入口在相同 1e-10 容限下均通过五个预先公开的正目标。
- 严格基线使用 11 次严格观察；每个快速入口使用 6 次严格观察加 6 次快速观察。
- 两个准入控制在所有入口保持原拒绝语义，没有额外点值查询。
- 固定偏置候选虽有小的表观残差，仍被严格门拒绝；已有严格参照解还证明其实际参数超差约 2.16 万倍。
- 实际环境为本地 CPU 回退，不是本次 Colab 执行。单次顺序总时间不支持统计加速或 Gaussian 后端因果性能结论。

完整数据、所有目标、调用账目、同输入/相邻输入比较和限制见 [results/README_ZH.md](results/README_ZH.md)。源码独审和失败留证回归见 [peer_review/README_ZH.md](peer_review/README_ZH.md)。

## 设计与复现入口

事前条件见 [PROTOCOL_ZH.md](PROTOCOL_ZH.md)，局部验收定理见 [THEOREM_ZH.md](THEOREM_ZH.md)，来源字节清单见 [FROZEN_INPUTS.json](FROZEN_INPUTS.json)。

~~~bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
HCSN_EXECUTION_PROVIDER="实际执行环境" \
python3 -m tools.hcsn.feature_fast_inverse_20261230_r2.qualify \
  --source-commit 4174ad8c08018d41f873abb4448fe2b29d6d7a56 \
  --output-dir /new/output/directory
~~~

输出目录必须尚不存在。完整科学入口需要冻结依赖及已核定的 Linux x86-64 原生文件；默认预算和科学门在源码中固定。仅复核保存数据可运行 results/review_result.py，它只依赖 Python 标准库。

对象是已证明小盒内的数值观察反演。前置 A 和域证明包含导数与预计算成本；目标噪声、语义编辑及整体任务收益不由这次面板自动保证。
