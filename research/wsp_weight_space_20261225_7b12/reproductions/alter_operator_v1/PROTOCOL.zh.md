# ALTER 官方算子最小复现：固定协议

封存时间以 SOURCE_FREEZE.json 为准。固定官方提交 770e482888011db216801645a3971f4627831254，八个文件逐字 Git blob 校验，保留 MIT 许可证。执行官方 examples/minimal_ridge.py 一次，seed=0、维度24、输出16、rank4，不修改官方代码。运行前未计算本例任何结果。

范围：验证作者提供的闭式二次目标、保持 B、一般特征值路径、零空间投影和 RegMean 等价关系。它不是策略模型实验、不是 Pocket4 前向，不度量任务质量，也不是梯度训练的性能对照。官方脚本计算一次解析梯度作为最优性残差，未用它更新权重。

资源：单线程 NumPy/SciPy，单次子进程 CPU软10/硬12秒、墙15秒、地址空间512MiB。父进程先核验全部八个源码摘要、scratch至少64MiB，随后排他创建 RUN_INTENT；已有 intent 不重复启动。保存 stdout、stderr、exit code、wall、RUSAGE_CHILDREN 和环境版本。依赖不安装，使用现存版本。超时/失败完整保留，不自动扩大预算。

额外固定边界检查仅两例，均2×2矩阵，使用同一官方 ridge_map：

1. C_new=diag(1,0), C_guard=I, mu=1, s=1, A=B=I。检查输出只有第一方向，rank1<=原rank2。这区分“不增加rank”与无条件“rank不变”。
2. C_new=diag(1,0), C_guard=0，官方默认 mu_rel=1e-3、mu_ref=guard，故mu=0。记录求解是否因奇异而拒绝，不能把此默认配置声称为总有唯一解。

两例不访问 checkpoint/样本，不做候选选择。所有输出保留；不扩展随机搜索。数学结论：C_new,C_guard半正定、s>=0、mu>0时 M正定，唯一稠密二次最优解为 DeltaW*C_new*M^-1，rank最多原rank；任务精度、NDU和全模型保留均需另外验证。
