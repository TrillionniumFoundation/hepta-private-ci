# WeightLoop 官方重载断言的对象

这是对已保存官方运行的解释澄清，不是新实验，也不改作者源码、原日志或原冻结 PUBLIC_MANIFEST。

固定作者源码 `cbd76b57e6ecfc0be0fda3c797146cb06e82f7be` 的 `examples/feedback_demo.py` 写出并重载 128 个输出权重后，`np.array_equal(after, replay)` 比较的是 150 个 query 的前向预测。原 report 的 `native_reload_max_error=0` 也是预测差。由此可以说实际参数写入/重载路径完成，重载后预测逐元素相等；不能把这条断言写成对 128 个权重字逐位相等的直接检查。

原示例的 75 个反馈、3-fold 选择、150 个 query、18/18 测试与 MSE 0.00464080644959493→0.001958806046622593 均不变。本澄清由独立读取作者固定源码和已保存 report 得到，没有重新运行示例或任何模型。
