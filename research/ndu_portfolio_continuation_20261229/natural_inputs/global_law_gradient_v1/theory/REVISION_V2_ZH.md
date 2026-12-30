# V2：分块 surrogate 的运行图合同修订

本修订来自独立 SOURCE ONLY 审阅；V1 原件和发现保留。没有执行模型、标量求根、反传或优化器更新。

V1 的 chunk_surrogate 只检查继续值 Tensor 的 requires_grad 属性。该属性不能保证当前操作建立计算图：外层 no_grad 或 inference_mode 可以使乘法与 sum 不记录图，从而返回不可反传的 loss。V2 在任何 record 检查和 surrogate 运算前明确拒绝 torch.is_inference_mode_enabled() 或 not torch.is_grad_enabled()。

这一修订不修改 NDU 核、cotangent 公式、权重、分块划分、单调域、误差门和先前实际结果。普通启用 autograd 的调用行为保持原定义。返回 surrogate 的可反传性仍由具体模型及后继实际资格确认。

后继固定资格增加两项接口拒绝：在 no_grad 和 inference_mode 中，传入此前创建的 requires_grad 继续值必须立即 ValueError。这两项不增加模型前向、标量求根或实际反向预算。拒绝前后的原 Trace 和模型计数必须相同，不能将它们当作实测梯度成功。

V1 理论与 review protocol 在本目录按原字节保留；本文件为增补。V2 的源码尚待精确 diff 独审和实际冻结，不能沿用 V1 的 SOURCE ONLY 审阅当作执行结果。
