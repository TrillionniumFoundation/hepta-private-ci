# TRAIN 求解可执行性扩展

1B 已完成 6,612 个输入缓存；原 CPU fitter 在第一个 TRAIN fold 的 alpha=1e-6 分类候选失败，尚未生成该模型的 selection 或开发指标。真实 544 维正定 Newton 系统达到 500 次 PCG 上限：残差 1.0994623896e-9，原接受上限 1e-9，递推与真实残差一致；Hessian 条件数约 7.80e7。直接线性解仅用于诊断，残差约 2.27e-18，没有写入训练。

原四源、alpha 网格、IRLS/PCG 算法、迭代上限和容差保留。只捕获精确的原 PCG 未收敛错误；每个 alpha 在所有 TRAIN folds 都尝试并记录，任一折失败就整项分类候选退出排名，对应 cost 保留。其他错误继续抛出；已选 full-TRAIN 重拟合失败仍 fatal，不回退重选，不按开发表现换候选。这是现有算法下的数值拒绝，不是统计不可行性证明。

适用三臂为 1b_transfer、0p5b_initial、1b_initial；已完成的 100M 两臂和 500M transfer 不改变。selection 同时绑定新 helper/fitter、旧 decoder gate 与扩展协议 SHA，再由原 artifact.lineage.selection_sha256 绑定权重。源及证据见 SOLVER_ADMISSIBILITY_EXTENSION_V1.json。

实际合成 CPU fixture 已验证正定系统、独立标量 Newton 对照、新旧有效候选系数逐位一致和统计完全相同、各折全部尝试、分类失败保留成本、失败候选不能借完整计数入选、其他异常传播和 full-TRAIN 无回退。环境为 Python 3.12.16 / NumPy 2.3.5 / Torch 2.10.0+cpu；不替代真实模型在 Pocket 固定 GPU profile 上的完整开发数值资格。

缓存全量后调用 fit_solver_admissible.py（原 output/arm/cpu-threads 参数）；续采集调用 run_segment_solver_admissible.py，仍使用冻结 phase.collect，释放 GPU 后才 CPU 拟合。材料化仍是冻结 phase.py materialize。扩展不读取 worker TEST 或未来 replay 指标，不拟合新归一化。
