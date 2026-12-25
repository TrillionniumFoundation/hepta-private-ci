# 执行前精确相等检查修正

初稿manifest `efa722e046d2cdb813b904e1894499dd7a9b0511276f786399c8bafd7db534df` 的全部9文件已原字保留；该版本未运行资格、训练或validation。

runtime_hia的独立只读审阅确认原六参数、固定均值与原训练身份、Adam公式、成本、完整状态恢复及固定两候选评估接口，并指出：`np.array_equal` 和Python数值字典相等不能区分+0.0与−0.0，不能据此宣称bitwise相同。

因此数组改为dtype、shape和C-order原始字节比较，history改为sort_keys、有限JSON的规范字节比较；均值的原件/恢复核对也使用同一严格比较。首次资格新增signed-zero数组及history负对照。损失、梯度、Adam更新、全部超参数和固定候选没有改变；24方向与841次合成更新计数保持原计划，科学执行仍为零。
