# 同目标联合保持：固定对偶候选搜索源

状态：源码审阅阶段，未编译、未运行。模块import不触发搜索，执行入口和监督器另行冻结。

沿用原 INPUT.json（64865B，SHA72f9c02af86a475055e34025f993fbc1145aac04396d433923d771f08cf50e6b）及42008B capsule（SHA77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8）。A为128×12，B为128×64，三行ID为0、2502、4797。目标是当前F32新旧行精确差的teacher位移；N为同一差的精确范数平方，epsilon=1/5000。

数值薄QR给A=Qa Ra；U=T Ra^{-1}，Lambda0=U Ra^{-T}，R=Ra^{-1}Qa^T B，D0=U Qa^T，Q=B-Qa Qa^T B，K=Q^T Q，C=D0B。循环坐标更新为Z_ij=soft(C_ij-sum(k!=j)Z_ik K_kj,epsilon)/K_jj。保存0、8、32、128、512、2048轮六组候选，Lambda=Lambda0+ZR^T。共393216个标量坐标更新、一次QR和三次线性solve；不宣称浮点收敛或全局最优。

每个乘子量化到2^-48格点，绝对值<=2^40，分子/分母<=89位。全部六组量化前F64字节及量化值保留。独立核验器从原位模式恢复A/B/Dc/T/N，只消费Lambda/Z，重新计算S=Lambda A^T-ZB^T及2q=2<Lambda,T>-2epsilon||Z||_1-||S||^2。只有2q>N才排除同目标原预算候选。其余状态保持下界或未验证；数值方向为零、非有限或容量失败不等于数学不可行。

执行前需独立源码复核及有限控制：正负联合反例、零更新、零保护方向拒绝、量化半格/幅值边界。拟单核，内层CPU25/30秒、AS512MiB、wall40秒；外层45秒/768MiB。实际host/Python/NumPy/线程、原件和源码SHA、create-only输出及唯一回收须先固定。当前尚未执行。

没有新增模型forward、native调用或权重写入。原Colab prior仍按原身份跟踪。未知终态只查原调用，不重复启动。
