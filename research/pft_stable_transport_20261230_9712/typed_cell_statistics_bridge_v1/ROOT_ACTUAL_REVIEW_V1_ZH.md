# Cell 两类统计接口：源码与唯一有限验证 V1

## 实际结果

13 个冻结源码/说明文件保持原字节。本轮根协调者完整审阅全部新增代码、理论、API、资格协议及 wrapper；cleanup helper 按此前已审 SHA 68fb08…复用。随后仅执行一次声明的12组新功能验证，exit 0，12/12组通过。120次有 trace 的 API 调用中，57次预期 ContractError 拒绝正确；另有1次非空 trace 入口拒绝，未改调用者字典。所有来源与冻结前后身份一致。原 prepared_not_executed 源冻结作为执行前记录原样保留。

完整 child CPU 0.437281 秒、wall 0.467711718 秒、峰值 RSS 17,792 KiB，正常 wait/reap，无 kill、重试或未知终态。wrapper wall 0.489441628 秒覆盖预检至输出身份，不含最终 receipt 序列化；它与 child wall 不相加。Python返回读取字节412,942 B，33次完成；这是逻辑读取量，不是物理I/O或通信量。详细每调用trace与资源上限见 qualification/。

## 数学与实现

数据分片在共同 primal 坐标计算 H_i=A_i^T Omega_i A_i、h_i=A_i^T Omega_i r_i、c_i=r_i^T Omega_i r_i；全局只加入一次 tau M、tau M z0 和先验常数。手算样例得到 z=4/3、完整软目标5/3。Hz=h的成立不保证每条原始观测残差为零。

参数分块在共同残差轴计算 G_i=C_i M_i^-1 C_i^T；对完整 roster 求共同 lambda，再恢复 v_i=M_i^-1 C_i^T lambda。验收重算局部原始C/M、完整参数分区、全局端点和metric能量。加权双块样例给出 lambda=2/3、v=(1/3,4/3)、端点3、未乘1/2的能量2。另一个例子拒绝独立 full-target 更新造成的端点翻倍。

不同 context/stat/solution 使用不同 Python exact type 与 wire schema。数据统计到参数 Gramian 没有隐式转换；相同 H/h/c 可以来自不同 endpoint-space Gramian。奇异相容系统的RREF选择明确为非主元坐标置零，不称Moore-Penrose对偶。PSD/SPD、原始残差与实际Fraction位数增长受到独立约束。

接收统计仍须先绑定原始数据并独立复算。SHA内容身份不证明 worker 已从指定来源算出所声明结果。共同摘要还不能证明物理参数无别名、全局metric块对角或保护语义正确；这些需host接线落实。

## 覆盖与接线范围

验证包括闭式软解、共同对偶恢复、错误family、全部16项共享字段分别不匹配、顺序/覆盖错误、贡献重复缺失、奇异不相容、非PSD/SPD、伪造原始统计、规范JSON、位数增长及预算拒绝。完整分组和来源见原协议与结果，不把调用数量当成一般正确性证明。

本V1是标准库精确有理数参考实现，每个矩阵维数最大32、最多16分片、全参数轴最大512。Pythia当前未压缩的32保护+12目标共44行，因此不能直接装入这个V1；不能删除保护行来满足上限。更大维数或秩压缩需要新版本合同和实际成本验证。

生产PFT的owner、generation、publication、采用与下一次消费仍是后续接口工作。本次未调用生产Cell、HIA、模型、云或网络，也未运行旧套件。代码实现的是软正规方程与硬等式端点两类，不含不等式QP。计算和原始来源复核在中央参考host进行，不能据此宣称多节点通信或运行速度优势。

## 可复用的正结果

本交付为后续模型和Cell接线提供可执行的分型统计、共同求解、原始约束复核及失败工作记账。source/THEORY_V1_ZH.md 给出精确数学前提；source/API_V1_ZH.md 给出正常调用顺序。实际端点、保护、序列生成、真实代价与owner采用结果应分别报告。
