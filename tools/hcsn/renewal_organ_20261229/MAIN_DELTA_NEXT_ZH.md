# 主线两次增量审计与验收影响

固定三个提交 [4c8fa72](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4c8fa723be90f21e03e30f4b4538df6048e3f9b4)、[b8c176b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b8c176b2e2f75cfa544f44a2737b80c6f6e78340) 和 [f3fcce7](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f3fcce7363a40f408711cab88a21170b9c1a1712)。这里的分母是两个区间各自端点间的变更，与固定历史分支清册分开。中途创建后又移除的对象不在端点差异中。

|区间|提交数|路径|不同对象|不同对象字节|Python 语法树|JSON|Markdown|
|---|---:|---:|---:|---:|---:|---:|---:|
|4c8fa72 至 b8c176b|21|128|127|892612|10|75|35|
|b8c176b 至 f3fcce7|52|924|852|17582056|144|648|40|

第二批第一次比较被截到 300 条，改为沿可达祖先拆分，七段分别得到 81、59、14、287、297、28、158 个变更。按最终路径去重，读取固定末端的原始字节，经 Git 对象身份和独立摘要复核。两批文件格式检查无异常，含第二批的 26 条非空 JSON 行。格式通过不表示每份实验可复现。此处未逐条重跑主线上七十余次提交的全部程序。

## 影响架构选择的证据

- [原架构审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b8c176b2e2f75cfa544f44a2737b80c6f6e78340/research/ndu_portfolio_continuation_20261229/natural_inputs/original_architecture_audit_v1/ARCHITECTURE_AUDIT_ZH.md) 列 B01 至 B12。隔离版本中的实际全尺寸加载和图执行见[六次运行](VERSION_MATRIX_ZH.md)。该补充没有改动主线装配或产品权限。
- [共同采集的条件选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_conditional_selector_v1/README_ZH.md) 有 4 个真实固定开发请求，全部选择同一计划，估计及事后净收益均低于最强已列对照。图像和视频的同源性不覆盖语音与文字。12 个功能资格门与正净收益是不同命题。
- [ALTER 原例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/alter_ridge_reproduction/README.md) 是小型矩阵上的四项判据。[适用性推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/alter_ridge_reproduction/PORTABILITY_THEOREMS_ZH.md) 需要明确输入、保护库、目标及预算。当前[满秩保护复核](results/drift/DRIFT_ZH.md)另用手填 HCSN 的量化接口，外部 USPS 有 190 张退化，不据矩阵复现推断通用任务改进。
- [固定缓存非线性诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_reconstruction_convex_domain/RESULTS_ZH.md) 与[原末层直接改写](NATURAL_EDIT_ZH.md) 的数据分组和输入身份不同。原始风险几何的[精度范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_marginal_geometry/NUMERIC_SCOPE_ZH.md) 说明有理参数下的实函数、实际存储系数和全部浮点执行误差须分开检查。
- [HIA 原机器证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2/RESULT_SCOPE_ZH.md) 的第 5 项因内存问题未知。原资格保持原结论，新检查需核验同一 Core、目标文件、最终字节和所有公式。未经此核对的数值测试不能替代机器证明。

[机器清册](main_delta_next.json) 保存两段路径、Git 对象 ID、分段端点、格式计数与按对象排序的摘要。由 GitHub 固定版本读回并在本地重算了字节及格式。另提供 [Git 离线复核](main_delta_next.py)，执行 `python3 -I -B main_delta_next.py FULL_GIT_CHECKOUT`。要求本地对象库具备三个端点和区间历史。这里的执行环境使用逐对象缓存，未用完整克隆执行 Git 差分入口。
