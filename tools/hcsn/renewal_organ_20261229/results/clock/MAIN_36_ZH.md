# 主分支增量与参数场实测

上次记录 15d2709ca651c3932e32f9babf6ad813a4a62d33，本次固定 [3aad0fc3a06a4e0f0343222cd96aeb9a45036d21](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3aad0fc3a06a4e0f0343222cd96aeb9a45036d21)。[路径清单](main_36.json)列 364 个净变化，359 新增、5 替换，共 6,680,936 字节。逐件读取并以 Git blob 和 SHA256 校验。每项顺序是旧对象或空、新对象、字节数、摘要。NDU 295 个对象止于身份核验。60 个 HCSN 及 9 个参数场路径另读结果与方法。净变化不含期间又回退的提交。

|路径|新增证据|对干细胞的限制|
|---|---|---|
|[窗口逆](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3aad0fc3a06a4e0f0343222cd96aeb9a45036d21/tools/hcsn/feature_window_inverse_20261230_r2)和[中心化逆](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3aad0fc3a06a4e0f0343222cd96aeb9a45036d21/tools/hcsn/feature_centered_inverse_20261230_r2)|七个固定观察、同一尺度和预条件矩阵。二阶中心化后有证的缩放半径由 1e−10 到 1e−5，Jacobian 余项界约 0.28724，逆稳定常数小于 140000|原方程、局部给定坐标。不能由此断言一般任务权重可辨识|
|[HIA 高斯](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3aad0fc3a06a4e0f0343222cd96aeb9a45036d21/tools/hcsn/hia_gaussian_20261230_r2)|有界 CDF 和导数原语在固定域内有截断分析，原报告各 2,084 个点与宿主多项式位级相同。标量公共入口各耗时约为 SciPy、NumPy 对照的 12.99、12.15 倍|核正确性与整网速度分开。不能凭此推定 HIA 更快|
|[伴随](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3aad0fc3a06a4e0f0343222cd96aeb9a45036d21/tools/hcsn/phase_adjoint_20261230_r2)和[周期](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3aad0fc3a06a4e0f0343222cd96aeb9a45036d21/tools/hcsn/phase_orbit_20261230_r2)|单周期区间的伴随记录 acceptance 为 true。四态周期解使用相位截面和带边迭代|给定时间区间与周期分支导数不同。此次快照没看到两片完整的新周期响应资格|
|[周期响应编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3aad0fc3a06a4e0f0343222cd96aeb9a45036d21/tools/hcsn/phase_response_edit_20261230_r2)|固定下层参数，局部改上层四分之一周期处的状态。新增更严的前置资格条件|不能把预案或单点解计为已成功写入|
|[任务编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3aad0fc3a06a4e0f0343222cd96aeb9a45036d21/tools/hcsn/task_edit_20261230_r2)|HCSN 和 EWMA 共 8 个二次解都在校准时被拒绝。选 prior 后自然无退步|本分支另行[冻结并复验三系数解](direct24/DIRECT24_RESULT_ZH.md)，代表另一字段、另一次新抽样，仍有旧命中损失|
|[参数场](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3aad0fc3a06a4e0f0343222cd96aeb9a45036d21/tools/parameter_field)|硬分类边距、代数亲本度量与完整续写约束。独立在 CPU 导入六个增量源码和单一原依赖，三个 unittest 模块计 33 例，错误、失败、跳过均为零，详见[实测](pf36_tests.json)|冻结输入到头部的表征和消费者是前提。共享输入输出嵌入或控制回写改变下个输入时，必须实际重跑序列|

参数场复算用同一上游快照的 tools 目录作为模块查找路径。运行 python3 -B -m unittest parameter_field.test_completion_readout parameter_field.test_margin_readout parameter_field.test_metric_margin_readout。此次只隔离出被测模块及原 mergeable_readout.py，未改源码。以上除明确的复跑项外，数字来自固定仓库记录。此清单衔接[前批](main_35.json)。
