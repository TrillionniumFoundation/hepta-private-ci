# STOP 等式的精确秩判定
日期：2026-12-20（America/New_York）。状态：源码准备，尚未执行。

原 joint worker 的 build_system 对 label=STOP 且终端4、5均合法的状态施加 h_i δb=−h_i b_0，其中 h_i=(current_H_i,1)。等价于 H_S b=0，b=b_0+δb∈R^49。若 H_S 有理数秩49，则 b=0。原 worker 对目标和竞争动作均属{0,4,5}且竞争动作索引较小的终端目标施加 sign(h_j b)≥μ+br_j，其中 μ=2^-30>0，br_j≥0。因此 full rank 加一个原严格终端比较便证明冻结内域无解，独立于 Q147、半径和 solver。

这仅针对原内域的精确 STOP 等式。实际 F64 sigmoid 零输出可能有平台；本检查不证明整个原权重空间、修改表示层或共同终端偏移的问题无解。不会重跑原状态未确认的云端 science。

输入：完整2288×48原始current H binary64、masks、labels、row identities；原joint worker/protocol仅作不执行的源参考。所有输入完整SHA冻结，不选择新标签/状态。

固定唯一素数65537，确定性试除至sqrt(p)验证。binary64均为分母2的幂的有理数，分母在F_p可逆；直接从IEEE位模式映射，禁止浮点近似rank。完整扫描得到全部STOP双合法行和全部严格终端比较。按原位置递增确定性消元，每行取最早非零pivot，达到49秩即停止消元。若不足49，仅报告有理秩下界，不能推出有理秩不足。

full rank时保存49原位置/身份/H行SHA、完整49×49矩阵M及逆V，逐项核验MV=I共2401项。det(M) mod p非零推出原有理子矩阵非奇异。严格终端比较取原位置和竞争动作索引字典序首个，不挑最有利目标。

预算：single core,nice15，CPU10/11秒、wall30秒、AS256MiB、FSIZE4MiB、NOFILE64；内部CPU8/wall25。禁网络、SDK、额外子进程、NumPy/SciPy/模型/LP/DP/训练。独占输出目录、create-only INTENT/RESULT、失败保存不重试。唯一数学执行为固定prime的整数消元、最多49阶求逆及乘积验证。

若证明冻结内域无解，同一内域下再调Q或重复solver无法修复；需要另行研究结构或内域条件。结果不自动创建权重，不声称NDU收益。
