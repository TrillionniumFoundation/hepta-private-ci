# 有限表示问题修订后的追加静态审阅

保留 CODE_REVIEW_ZH.md 的初始读集与 F1/F2，不覆盖先前源码快照。本次正常 Git 全文读取并在恢复后的本地 metadata 25aa05 exit0 核一致：

- neural_ndu_bridge.py：8,779 B，SHA256 d4afc85ea18350bbc712fe5e8224efa8369e6b99da2a29a084f77c4a9262e9e6，Git 9ec11c09d1b2016801296f6d8518a77df92aaa7b。
- test_neural_ndu_bridge.py：10,023 B，SHA256 8eebb408f0423399e48582d224abd9f19eca3e04e1f5d14d6cd2321e318342ad，Git 396b5fc4ca0fba43a0fbe9205c4a69dcd4b47529。
- run_functional.py：3,780 B，SHA256 9bb8d33d4162e30063cb795d24dc5b7b1bd34921ccc971f5c4c3d5ada24aab49，Git 31265d4459c62271b5794cb41c73f77c541b3bcb。
- 原 core 的8,999字节和 SHA25d681e…不变。
- README_ZH.md 3,065 B / SHA57ee6463dce60725a6452d35cefbb0aed9f020062ac137ada301e83a209846dd，PROCESS.json 1,451 B / SHA9f66f674f337da00885af7444fa9c5c3ec6a0820d7e5d7205ac77bfb1f004185 已只读。PROCESS 是待执行请求，不是运行证明。

## F1/F2 的静态闭合

F1 已加入目标 dtype 最大有限幅度的 coefficient 预检、tensor cast 后 finite 检查、backward 乘上游 seed 后 finite 检查；不可表示 VJP 明确拒绝。shape/dtype/device 合同和 once_differentiable 保留，未增加高阶导数承诺。

F2 已检查 output cotangents 有限、每个乘积有限、捕获 fsum 溢出，并检查最终收缩值。README 明确这不是任意范围的缩放点积；舍入与下溢也没有严格实数误差包围。因此修复符合受限二进制浮点参考接口的声明。

新增纯 Python overflow 测试的两个 weight Jacobian 均为1e308，配对 ±2^147 的真实数学总和会抵消为0。该测试正确验证“中间项不可表示时拒绝”的规则；不能据此说最终真梯度必非有限。源码/README 采用的正是中间项拒绝合同，无需更改这一测试才能履行当前合同。

## 菜单与执行范围

新菜单八项 unittest，其中两项依赖 Torch；当前冻结环境没有 Torch，因此应明确 skip。METRICS 保存三个固定 seed 的梯度误差、implicit residual、各共享参数块梯度和一步小梯度变化，以及 floor 错误链对照。记录指标没有把合成网络变成真实多模态 benchmark。

run_functional.py 校验四源的原字节、单线程 BLAS 环境和冻结 Torch 可用性，真实执行 unittest 后记录 pass/fail/skip 并复核原件。ROOT 仍需观察唯一进程真实终态和原始输出；本审阅没有执行它，没有独立验证任何实际梯度误差数值。

原 core 为 zero interior running reward，profiles 固定，[0,1] utility 域。README 已明确不能将一般 running reward 无证明地搬到终端，不把两类输出桥声称为 learned profile/r、高阶、动态拓扑或真实训练完成。固定 root 可达 DAG 及相同 θ 列排列的 caller 合同继续适用。

结论：本次报告的 F1/F2 已在所读新版本中静态修正，核心公式/排列/fixture 链未见新错误。这是源码审阅结论；NumPy 功能通过、Torch 通过和实际模型训练必须分别由各自真实运行证据支持。
