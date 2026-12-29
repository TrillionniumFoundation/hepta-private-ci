# 新增 19 个提交的内容核对和 HCSN 分配实验复算

从 [32528c1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5) 到 [26686f1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/26686f182825bc04f05d9030b76ac55ed90c1e3a)。对 [195 个变更路径](SOURCES.json) 的内容按 Git 对象逐一校验，共 3,605,070 字节。含源码、文档、图表和归档数据。实际复验范围如下。

| 上游方向 | 本次独立工作 | 对原目标的影响 |
|---|---|---|
| 动态 HCSN 资源分配 | CPU 复跑 72 组预算、截止概率和风险参数，以及 51 组优化、导数和边界校验 | 给定四个过程且可连续分配时，网格上相对等待策略的最小收益为 0.00000943。预算单位是逻辑服务量 |
| 有限事件 NDU | 复跑 256 个独立求根样例、7 档整数分配与 128 个基变换样例，32+7 个数组和原始 NumPy 保存值逐字节一致 | 在该参数下，份额为 2、3、4、6、8 的方案允许等待取得同样效用。12 和 24 份时提前分配收益分别为 0.000751 和 0.007976。不能假定增加动作细度总能提高收益 |
| 反馈坐标 | 复算非正交变换 | 忽略协方差时价值变化约 0.110685，按相应度量恢复后最大偏差 1.11e−16。比较不同 PFT 坐标系时必须同时保存度量 |
| 自然文本 | 审阅上游章节切分、前缀、探针和重新载入协议，未取得该私有模型 | 单本书的字节预测已提供真实输入和输出路径。该研究有训练步骤，未列入这里的知识直写结果 |
| 时间历史 | 核实三份 Rust 变更，主线提供保留低位的 typed history | 读取完整历史不推导出反馈正确或后继应采用 |
| HIA | 核实上游 Stage D 在语义证明处拒绝评估，512 个样例中服务执行 0 个 | 其行为等价证明只覆盖同一 Core。独立编译的另一程序和同组向量的比对须单列 |

[复算汇总](VERIFIED.json) 保留了无收益的细分组。原始数组在上游提交的 results_local_v1 和 results_basis_local_v1 目录可用。这里没有调用 Torch 流或训练器。求根对照最大绝对误差 7.99e−14。计算环境 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。

设 SNAPSHOT 是上游指定提交的源码根，OUT 是新的绝对路径。最后一行在本研究分支根执行。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir "$OUT"
(
  cd "$SNAPSHOT"
  python -B -m experiments.multimodal_output_portfolio.finite_ndu_hcsn_bridge_20261229.qualify --output-dir "$OUT/fin_a"
  python -B -m experiments.multimodal_output_portfolio.finite_ndu_hcsn_bridge_20261229.basis_change_check --output-dir "$OUT/basis_a"
  python -B experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_oracle.py --output "$OUT/dyn_a"
)
python -B -m tools.hcsn.main_delta12_20261229.check "$SNAPSHOT" "$OUT"
```

复核器拒绝来源或整数动作变化，浮点误差据实报告。它不将复现一份计算表升级为外部用户收益。
