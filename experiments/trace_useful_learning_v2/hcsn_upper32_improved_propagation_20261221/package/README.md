# Upper32 保存残差改良界 follow-up V1

**实际完成：唯一 local 离线运行 exit 0，24 rounds / 192 候选 / 6144 配对样例，6332 一致性检查通过。**使用预先冻结的 gap-aware Risk 常数和零质量差 oscillation/2，未调用模型、law、训练、solver、FD、VJP/JVP 或新云请求。

新的 L_P 为 4.0442659278（原 38.7230169147），概率差 G 减半。未截断线性和式/max 界的配对新旧 ∞ 比率中位数分别为 2.9854e−5、9.5739e−5；仍然 **0/192 batch CE 充分条件、0/6144 individual 条件**。截断界的 5952/6144 行 ∞ 值仍为 2；全部 24576 个 cell-example 的最终 population 界仍饱和。它是界的局限，不能反推实际网络发散。

这次结果是精确实数模型域上的 binary64 诊断，没有 native interval/质量舍入保证；旧科学结果、首版负结果和原候选均保持不变。

## 证据入口

- [完整中文结果与成本](RESULTS_20261221_ZH.md)
- [执行前冻结协议](PROTOCOL.md)、[脚本](audit_improved_propagation_v1.py)、[冻结清单](FREEZE.json)
- [改良界证明与适用域](SHARPER_BOUNDS_AND_DATA_SCOPE_20261221_ZH.md)
- [唯一运行请求](RUN_REQUEST.json)、[退出与日志身份](EXECUTION_RECEIPT.json)、[原 stdout/stderr](execution-v1.log)
- [机器报告](execution-v1/REPORT.json)、[全部候选](execution-v1/PAIRED_CANDIDATES.json)、[全部配对行](execution-v1/PAIRED_EXAMPLES.jsonl.gz)
- [常数](execution-v1/CONSTANTS.json)、[新旧矩阵](execution-v1/MATRICES.json)、[输入引用](execution-v1/INPUT_USAGE.json)、[输出清单](execution-v1/OUTPUT_MANIFEST.json)
- [逐文件与24新NPZ读回](READBACK_RECEIPT.json)、[下一步最小人口记录需求](MINIMUM_POPULATION_RECORDS_20261221_ZH.md)

完整新轨迹位于 `execution-v1/trajectories/round_00.npz` 至 `round_23.npz`；只保存新增 bounds/feature_bounds/cap flags 和原 NPZ SHA，不复制旧 residual 或旧轨迹。运行需提供原 `upper32-residual-propagation-v1` 包，其清单 SHA 为 `c6ba92446cda7670d4255326f0d6d25b2a5208f713f3fbde69c4d9421d344a1e`。完整交付身份见 `PACKAGE_MANIFEST.json`。
