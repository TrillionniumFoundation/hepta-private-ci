# ACT 机器误差桥独立静审

结论：条件数学与有理记账源码通过；实际 Pocket 后端与全域误差仍未资格，`actual_ACT_excluded` 保持 `null`。

有限 F32 格点引理有效，包括 normal 幂边界、次正规、异号和实数相等的 ±0 分支。未触发原 OOD 门时，两次独立 F64 除法的归一化 gap 误差受 `22·2^24·u` 控制。之后必须另有完整 softmax2 绝对概率误差界。`36/5` 的 logit 斜率界及严格 ACT 阈值方向正确；`1600 + 7.2` 是有前提的示例预算，未从保存样本或当前机器测得。

原 ACT 输入随 PRICE raw-softmax 摘要变化，主稿保留这一依赖；固定权重没有被当作固定输入。原嵌套 base+B(Ah) 的各层舍入项保留，capture baseline 的误差也没有被置零。新参考后端、有限保存点相容与原真实 backend 的全候选排除明确分开。

本次完整阅读主文、辅助函数与全部五个冻结叶，并原字核对三个原 consumer 源；未运行任何数学函数、F32/数组解码、模型、solver、H 或测试。官方 PyTorch 候选源索引只作为来源范围保留；本审不替代实际 Pocket binary/dispatch 资格。完整逐项结论与未闭前提见 INDEPENDENT_REVIEW.json。
