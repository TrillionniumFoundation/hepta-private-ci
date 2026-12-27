# HCSN v3 保存二次型的共享系数残差下界

冻结日期2026-12-20。输入仅为已曝光v3 run3的四候选、四upper cell所保存的Gram、rhs、y_square和系数；源归档固定1769490字节，SHA256 f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73，对应主线4b6c03b80ab767a9fcb6e31372df0736a8d61284。算法在计算结果前固定。

目的：分开量化原standardized ridge的收缩与既定forced rows上的无ridge残差底线。不是修改λ后重跑模型，不构造或写入新checkpoint，不读新样本或official test，不宣称自由运行CE改善。

对每个8维系数c，使用保存量定义q(c)=(cᵀGc−2hᵀc+y²)/n。每个JSON浮点按实际binary64解析后转精确有理数。首先要求G精确对称并以精确LDL分解确认正定；失败就记录，禁止补ridge、截断特征值或换输入。分别解无约束最小值，以及保持c6,c7≥binary64(1e−8)的最小值。后者穷尽两个下界的4个active sets，检查精确原始可行性、自由坐标驻点及active坐标梯度非负。

每组同时保存原anchor、原ridge候选在同一保存二次型中的值；给出最小值、系数、LDL正对角、KKT残差、约束活跃集合的有理数原件。按原scale顺序报告四cell等权合并MSE，并分解anchor→ridge、ridge→无ridge正增益约束最优的差。使用全部16系统，不能事后只挑好看的cell。

这些是保存binary64二次型的精确结论。G、h、y²本来由浮点累加产生，没有逐行原值与累加误差界时，不能把该下界升级为精确forced数据矩阵、更不能升级为全部网络或自主轨迹不可实现性。若保存二次型出现负最小值，原样报告其不一致性，不裁成0。

资源：16个8维系统、每个4个约束active sets，加无约束解；纯Python标准库Fraction，不导入模型、NumPy或Torch。单进程CPU上限20/22秒、wall60秒、AS256MiB、单文件4MiB；合作检查及SIGXCPU/SIGALRM可捕获时保存失败前缀，不能保证硬终止或环境故障后仍写完结果。任何上限导致停止，不换法重算。数值范围和有理数位宽均有上限。线性求解与LDL工作单独计数，该代数分析不产生forward、反向传播或神经optimizer step。
