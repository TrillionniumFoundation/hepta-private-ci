# HCSN flow gain 的有限独立校验

对应公开推导：[HCSN_FLOW_GAIN_DERIVATION.md](../HCSN_FLOW_GAIN_DERIVATION.md)。源版本固定为 `2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b`。

`validate_flow_gain.py` 是 Python 标准库的独立标量参考程序。它读取并核对 `source_reference/model.py.txt` 和 `config.py.txt` 的 SHA-256 与 Git blob，然后以独立 80 位 Decimal 闭式、RK4、Jacobian 差分、半群组合和时变输入例子核对推导。原源码快照不导入、不执行。快照来自同一固定提交的原始 GitHub 文件；它们与最初只读 Git 对象的身份一致。

正式通过结果是 `run_02/RESULT.json`；其中的实际模型 forward、Torch import、native、backward、optimizer、Cell owner/journal 调用均为 0。`CASES.jsonl.gz` 保存 256 个通道点、840 个流参考点与 18 个 Jacobian 点，其他诊断保存在 RESULT。有限数值检查不是全域证明，也没有测量完整模型、更新器或 Agent 反馈增益。

`run_01/FAILURE.json` 保留首次差分校验失败及原脚本摘要，`run_01/STDERR.log` 保留实际异常输出。零点的 P 只有 C1 光滑性，中心差分误差为约 9h/4；把通道差分步长由 1e-6 降为 1e-7 后，保持原阈值 1e-6 通过。该修改仅在本轮校验脚本中，没有改生产源码，也没有调整已有资格规则。

复现，输出目录必须不存在：

```sh
python3 -B research/cell_system_review_20261230/flow_gain_validation/validate_flow_gain.py \
  --output /tmp/hepta-hcsn-flow-gain-recheck
```

两份固定源码全文仅约 18 KB；为了在 `.git` 对象缓存丢失或远端暂不可用时仍能重跑校验而一并保留。数学导数使用理想实数表达式；生产 dtype、舍入、量化和总序列导数需由原有消费者/执行路径另行资格化。

## 整个固定参数开放输入堆栈的独立代数检查

`check_cascade_fraction.py` 与 `cascade_fraction/` 是独立新增的 Fraction 检查，保留 run_02 原字节。150 个非负下三角比较矩阵全部通过递归 v 的恒等式、共同加权范数与各自 32 次幂的普通 ∞ 上界；其中 50 个另行按层递推消元验证，111 个普通单步范数大于 1。它不读取实际模型权重，不能将有理网格当成真实模型的增益测量。完整连续域证明、固定参数及无 head/环境输入反馈的条件、普通范数瞬态系数 C 均在主报告第 9.1 节。

```sh
python3 -B research/cell_system_review_20261230/flow_gain_validation/check_cascade_fraction.py \
  --output /tmp/hepta-hcsn-cascade-fraction-recheck
```
