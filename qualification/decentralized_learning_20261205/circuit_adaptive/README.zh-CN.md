# 真实图学习结果与重现入口

本轮已执行并独立复核。对三个固定随机 HCSN 模板，57 次有界局部换边搜索
改善了任务知情 collector 起点，也优于相同预算的随机搜索；更简单的两条直连边
在 OOD 均值上更好。全部正负结果见
[独立后验报告](independent/INDEPENDENT_POSTRUN_REVIEW.zh-CN.md)。

![全部图条件的新样本结果](figures/circuit_results.png)

图中每种形状是一套固定模板，条形是三个模板的等权均值。没有将三个模板
解释成足够大的模型总体样本。所有图使用同一种查询门控读出；隐藏数值权重仍然
固定随机，搜索只修改图，读出通过闭式 SVD 拟合。

| 条件 | 跨 Cell 边 | ID MSE 均值 | OOD MSE 均值 |
|---|---:|---:|---:|
| 无跨 Cell 通信 | 0 | 0.329881 | 0.769910 |
| 完整图 | 56 | 0.115425 | 0.251922 |
| 固定环 | 16 | 0.178796 | 0.415737 |
| 两条直连边 | 2 | 0.106524 | **0.235659** |
| collector 起点 | 16 | 0.115500 | 0.257836 |
| 单个随机图 | 16 | 0.173868 | 0.415392 |
| 57 候选随机搜索 | 16 | 0.122154 | 0.280903 |
| 57 候选自适应换边 | 16 | **0.104782** | 0.241433 |

真实成本为拟合 24.8088 秒、fresh 评估 25.5760 秒、独立后验 8.347 秒。
均为单数值线程，未使用 GPU、外部模型 API 或长时间驻留实验。
拟合包含 399 次 forward、47,736 个 forward episode 和 537 次小型 head solve；
fresh 48 次 forward、49,152 episodes、0 fit。每个主进程还各有一次固定 4×4
warmup SVD，其成本包含在完整进程计时内。

## 已封存文件

- [PROTOCOL.md](PROTOCOL.md)：执行前协议。
- [INDEPENDENT_DESIGN_REVIEW.md](INDEPENDENT_DESIGN_REVIEW.md)：执行前独立审查。
- [fit_checkpoint.tar.gz](fit_checkpoint.tar.gz)：所有候选、normalizer、head、
  λ 网格、RNG proposal、全图训练特征及进程记录。
- [fresh_checkpoint.tar.gz](fresh_checkpoint.tar.gz)：所有新数据、预测、逐样本误差及进程记录。
- [FIT.json](FIT.json) 和 [EVALUATION.json](EVALUATION.json)：便于直接阅读的原始摘要副本。
- [independent_evidence.tar.gz](independent_evidence.tar.gz)：独立重算的脚本、完整结果与耗时。
- [figures/CIRCUIT_RESULTS.csv](figures/CIRCUIT_RESULTS.csv)：作图用完整描述均值和逐模板分数。

发布顺序严格为 source `c2ca6a2e` → fit `8c6f1865` → fresh `ec7844c3`。
fit archive SHA256 为
`d4a010414c0d6c854e4afab241050aa4e7faca21a7dda7248fee558af2c12438`；
fresh archive SHA256 为
`e8ca3e02a4c57d4ec6229d9c3b4e2e9e2ace23ded478109471315bcc8a64a619`。
独立脚本没有重新拟合任何 head；全部 MSE、选择和配对统计重算最大差为零。

## 重现

依赖同一研究目录内的 `query_decoder/` 及原 120 文件 upstream 输入。
先使用父目录的 `fetch_inputs.py` 恢复并校验输入。以下使用新的输出目录，
既有目录会被拒绝覆盖：

```bash
python circuit_adaptive/run_bounded.py fit \
  --base-study query_decoder \
  --input-root /tmp/hepta-hcsn-inputs \
  --output /tmp/hepta-adaptive-replay/fit
python circuit_adaptive/run_bounded.py evaluate \
  --base-study query_decoder \
  --input-root /tmp/hepta-hcsn-inputs \
  --fit-dir /tmp/hepta-adaptive-replay/fit \
  --output /tmp/hepta-adaptive-replay/fresh
```

对已经公开的种子复跑属于重现，不能再标作一次未见测试。独立审计脚本保留其
真实执行版本；更换路径时用它支持的参数，报告新的执行身份。

## 对原目标的约束

这个结果证明一个有限任务中的图优化正例。三张最终图都仍保留两个输入源到输出
Cell 的直连边，因此不支持“从无组织状态自发形成远程层级”的结论。
两条边的强基线也说明，图越复杂并不自动越好。这里的逻辑消息量尚未变成真实
异步网络延迟、失联容错或吞吐测量。

早期 A 输入的误差仍明显高于 B；当前三维摘要读不出，不等于全部 28 维内部状态
已经没有信息。下一轮将保持图、消息宽度和隐藏动力学不变，比较 sink 的完整
状态与维度受控的摘要读出。HIA/A14 原生数值资格仍需逐项桥接；训练分数改善
本身不能签发泛化、真实用户收益或链上有用工作奖励。
