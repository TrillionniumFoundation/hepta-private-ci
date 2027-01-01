# WeightLoop 官方数值组件：单次资格核对

固定上游：`limengran98/WeightLoop@cbd76b57e6ecfc0be0fda3c797146cb06e82f7be`。本次只执行官方 `tests/test_static_reference.py` 的两个测试，各一次，没有添加样本、任务或拟合。

## 实际结果

外部工具 chunk `06c8ba` 返回 exit 0；两个测试都通过，0 skip、0 errors、0 failures。执行目录为 `weightloop_reference_component_v1/run_once`，已存在即拒绝再运行。

| 分支 | 原生精度舍入后的坐标 1 | 原始目标 | 舍入后目标 | 原报告计数 |
|---|---:|---:|---:|---|
| MSE 解析分支，调用参数 optimizer=lbfgs | 0.3951740264892578 | 0.1912186093145886 | 0.0018456309313993483 | 1 次线性求解；optimizer_steps=1；objective_evaluations=3 |
| 固定 Adam | 0.39529457688331604 | 0.1912186093145886 | 0.0018456421547249904 | 80 步；objective_evaluations=84；linear_solves=0 |

两次测试都由官方源码生成 seed=11 的 12×1×3 合成 Jacobian，只允许更新参数下标 1。原始 w0 和下标 0、2 均通过官方原断言保持不变。返回容器是 float64 数组，授权坐标经原源码 float32 舍入再转回 float64。

**计数解释：** 解析分支实际走线性方程求解，官方把它记为 optimizer_steps=1；这不是一次迭代 BP 更新。但原目标函数每次同时计算梯度向量，所以不能写“所有梯度计算为 0”。完整的原返回 report 和参数字节已保存在 FIT_00_RETURN.json、FIT_01_RETURN.json，未改动其计数。

## 执行与资源

实际 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。CPU affinity=[0]，六个线程环境值均为 1，AS 硬限 1 GiB，CPU 软/硬限 15/16 秒。GNU timeout 包住唯一 child，剩余成功期限由整个 supervisor 的 20 秒预算扣除准备时间，之后最多 2 秒清理；未超时、无需紧急 kill，child 已 reap。

worker 在写结果前测得 1.2911757440015208 秒；外层进程与日志 fsync 区间 1.5813265340002545 秒；supervisor 写终态前 1.652819045000797 秒；外部工具 wall 1.897638221 秒。RSS 峰值 60088 KiB。上述测量覆盖范围分别列示，不将单个 fit 的 0.0038/0.0044 秒冒作完整运行成本。

## 保全和限制

官方实现、官方测试和 MIT LICENSE 均按固定 Git blob 取回并逐字保存；执行前后源码哈希一致。观察包装只在官方 setUpClass 完成后包住原 fit 一次，原方法调用与返回值不变；两个原测试方法仍直接运行。source 和 metadata 四个 Python 文件只做过一次 AST parse；数值组件仅由后续唯一执行导入。

本包证明这两个合成接口测试在当前环境通过。它不证明 WeightLoop 的四个实际科学 checkpoint 已复现、不证明 HeptaTrader 收益改善，也不包含新的泛化测试或 LLM 提案。ACTUAL_COMPONENT_REVIEW 是执行观察者的产物核验，供 Root 再独立审阅，未冒称独立重现实验。
