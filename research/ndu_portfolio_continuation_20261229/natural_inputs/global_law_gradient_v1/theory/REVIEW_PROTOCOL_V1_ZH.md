# 整体有限 law 分块梯度：源审协议

状态：SOURCE ONLY；候选导入、根/模型/反传/训练执行均为0。源审不等于实际资格。

检查数学与原合同：

1. beta*M域、alpha公式与质量、固定概率/rate/profile；小批均值与整体NDU反例。
2. 同一参数点的固定cotangent分块恒等式，不能对alpha再次反传或声称二阶。
3. 相同forward值不足以证明相同Jacobian；真正模型/buffer/mode/source/input/RNG绑定由外层承担。
4. 原core唯一导入的Profile/Trace名义类型、CPUFP64、1–64原子及原80迭代门。
5. build的实际一forward/一backward、无模型图持有、固定输入拷贝和所有异常后的原Trace保留。
6. 精确值字节/有序ID/generation标记与可变Tensor内容检测；不把字符串或摘要当owner权限。
7. chunk只返回真实连接当前模型图的加权标量；partition只验证覆盖，不伪装反向完成。
8. 一阶误差界、内存条件和两遍forward/反传/host完整费用。
9. 最小后继真实资格仅8模型forward+2标量forward/backward+4模型backward，复用已有四样本law和保存的原完整batch梯度；原始/新布局区分，保持旧负结果。

请记录任何阻断并保持候选原件。此协议不授予执行；真实入口、输入/旧Tensor绑定、完整源freeze、前置数值门和外层资源/失败回执需另行完成。
