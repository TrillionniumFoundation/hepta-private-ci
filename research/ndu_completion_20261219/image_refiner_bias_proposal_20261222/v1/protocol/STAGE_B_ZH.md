# Stage B：真实拟合返回与新旧完整端点
只用已冻结的model/row_ops/forward_ledger/compile_positive_midpoint和独立Fraction reference；不读取目标来执行actor。
fit_physical每行实际draft一次、image_refiner十次，严格24层顺序与55072 MAC；训练logits属于离线拟合费用，不冒充合法单路径费用。
每seed512行拟合，三seed共36864 Dense、84590592 MAC；logit求和/转换/精确求解/IO/CPU另外按实际记录。
两端都完整重做physical和actor，不把新图片放进旧概率表，也不把旧baseline审计当本轮免费前向。
每端点264 generator Linear/611872 MAC +120 actor/34560 MAC =384 Dense/646432 MAC，完整141 q+节点和320历史叶。
新旧两端每seed512行，共3072端点、1179648 Dense、1985839104 MAC；这是完整反事实审计成本。
每端点有111张实际返回图像；所有共享前缀的位字逐次比较。完整零概率/零质量叶保留，不筛选有利路线。
只有I/TI图片以及经image_i影响的post-I actor、IT文本概率可以变化；源本身没有推理target/label接口。
endpoint_law仅为旧纯数学history_law的明确适配：两个旧actor角色名引用同一实际端点节点，只请求baseline数学律，不声称第二次actor执行。
这个别名适配不变更q+算法、原physical概率或整数计数，不计算另一个模型端点；第二实际权重端点由另一次完整attempt返回。
每一次attempt从前置检查开始计时；失败保留原异常/部分Dense与节点，finally完整还原模型baseline和linear绑定，恢复失败仍使科学失败。
原frozen Ledger保持原字节；新子类只缩小每阶段MAC/call上限，不扩大预算。
后继30条定向见证复用原5路线与i=0/j=1，比较各自实际端点返回；不伪称自然采样或随机平均性能。
当前没有模型/拟合/q+枚举执行，只允许AST/字节核查。运行总计划和完整输入/输出/出版门由后续入口冻结。
