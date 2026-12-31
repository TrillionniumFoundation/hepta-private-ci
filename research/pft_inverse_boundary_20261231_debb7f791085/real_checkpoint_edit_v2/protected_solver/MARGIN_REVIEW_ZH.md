# 同批分类 margin 模块独立审查

审查对象为同一工作区 margin_edit.py 与 test_margin_edit.py；没有修改其源文件。原始六个检查覆盖解析解、预算、冲突不等式、满保护空间、谱截断保护失败与标签映射。

## 已复现并闭合的错误接受路径

1. 有限输入的矩阵乘法仍可溢出。用 δ=[2,2]、D=[[1e308,−1e308]]、b=[1]、K 为空、预算 3 调用原 verify_candidate，返回 accepted_numeric_constraints=true、minimum_margin_slack=Infinity、violation=0。精确实数 Dδ=0，小于要求的 1。修复后显式检查计算后的 slack、leak 和 norm，非有限结果拒绝。
2. 用 δ=[1e−200]、D=[[1]]、b=[0]、K 为空、预算 0，原 np.linalg.norm 因平方下溢给出 0，错误通过零预算。修复后使用缩放稳定的 math.hypot。此风险也在 protected_row 实现中修复，并加入对应回归例。
3. 原 dual gap 和 stationarity 针对截断后的 reduced basis。修订版新增 dual_scope 和 basis 正交误差，明确其数值子空间范围。源码已有原 D/K 验收，不升级为原精确完整空间的最小范数证明。

根代理修复后，本代理独立重新执行前两项反例，两项都被正确拒绝。核验源的 SHA-256 为 `115ab678cf59d3d7f65acb5a63f762355e22c9e24b9807fd88311f922123db36`，执行前后源码字节未改变。完整结果在 MARGIN_REVIEW_RESULTS.json；不把六个原例未覆盖的风险归作原先已经通过。

本审查仅关闭这些具体数值错误和范围表述问题。它没有加载真实模型、证明实际观测下 margin 可达，或验证独立任务效果。
