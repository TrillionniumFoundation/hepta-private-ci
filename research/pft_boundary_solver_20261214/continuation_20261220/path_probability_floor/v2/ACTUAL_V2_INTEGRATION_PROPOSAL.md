# 原模型 V2 的独立 sibling 协议

新目录采用 `path_probability_actual_v2`，原 `path_probability_actual` 的源码、登记和所有结果保持原字节。V2 同一三个案例是失败后的开发复核，不是独立确认实验；缓存 Z 的 case03 数组实验与真实 runner 新计算 H@parent-F32-head 的 Z 保持各自数组身份。

若 V2 发布在 `path_probability_floor/v2`，实际 runner 的最小接入为先用原 `registration.load_bound_module` 加载完整模块名 `newton_cg_refinement`，来源 `../path_probability_floor/v2/newton_cg_refinement.py`，再加载同目录 V2 `path_probability_floor.py`。必须先安装同名 helper 到 `sys.modules`，因为 solver 使用明确的 `from newton_cg_refinement import refine_inner`。

新 registration 的 REQUIRED_SOURCES 将旧 floor/protocol 依赖替换为 V2，并增加 helper；新 protocol 使用独立 id 和对应 SHA256。原实际 runner 的 F16/F32 原始存储读取、精确提升 F32、全头 word readback、非 head 参数和 buffer 恢复、原模型前向、计数、保护与观测门保持原字节；不需为导入 V2 改这些函数。

rho=.95、原 rank/乘子/L-BFGS/最终门及实际 F32 门都不变。新增选项明确登记为 refinement_max_steps=8、refinement_max_cg_iterations=128、refinement_max_backtracks=24、refinement_armijo=1e-4。实际 runner 可维持 retain_candidate=false，缓存矩阵 runner 单独登记 true 仅用于失败候选独立数值审查。

wrapper、helpers 与已有 mock 测试可以原字节复制到 sibling；结果 wire schema 可保留其原版本，用独立 protocol id、source freeze 和数据 hash 区分运行。新的 source freeze 发布后，每例最多一次真实执行；保留所有失败、完整时间/调用账本与恢复结果，不因为驻点改善就略过真实模型保护或样本外观测。
