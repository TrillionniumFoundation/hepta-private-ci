# QR 实际系数的原生 226 CE 验证合同 V1

本事件只观察一次已固定新系数的真实 free-forward。f64 QR 和独立精确矩验证均已终态通过（ROG job 1a29ee110f9-d253-bed1），四个选中 184 B 向量与旧精确转 f64 向量均不同。因此旧 CE 不能作为新系数的 CE。

## 输入和模型

复用原已编译 ELF，不重新编译或修改算法：4,531,888 B，SHA256 71f50d7425c4f0d0ed8b9458acc12b5238d5b0ff1e58d27e097047e0f08f9352。六个实际 Rust 编译源及原保存结果 checker（3e7d2a28…）均原字复制；新增控制器只做资源、身份、调用及读回控制。

INPUT_MANIFEST_V1.json SHA256 ed1ba85185de63d165112f268ff49cc172cbd9ab95c859df6e8fdc497c356f7f 固定完整 24 文件。fit_inputs.bin（5999行）的 SHA256 为 02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b；只使用同一32个已曝光样本，索引 (37j+17)%1000、j=0..31，标签和80步输入由原解码器检查。samples.u32le SHA256 d7c55f725d5fb3abbf4869654a74b88e9d249df77b6890555b5894b5401af491。

选面固定为 cell4/5/6/7 的3/3/2/3，来自已完成16面结果的实际选择，不按 CE 重选。四个新系数 SHA256：

- cell4：0de646f7aea7a220f9648346c6bc3b9d2f27f2874bd4b973b1df75cc2dd5e90e。
- cell5：0d84e1b79ec80c2b36fb055aab1319ccf1ef8f7899118e4491f537bd9d2e193b。
- cell6：9f85fcd1cb0e300db45eaf91faff7bd2b3182d4d802728f1f258af4ca5312c47。
- cell7：8ece9ab4fafc837da2ac34995ff475216887e74a9475f52a1ce4241b6c899985。

完整模型在执行前仅用字节替换形成 EXPECTED_EDITED226.f64le：1808 B，SHA256 83827eb6735e8557986bd5089bfe25ef4586f04583bdc225057a4749c8fb3701。原166维中仅原32个指定位置变化，新增60维共92个坐标；其余134个原参数逐字保留。有效 upper gains 直接使用原系数，不经过 inverse-softplus；lower 原 gain 语义不改。原生程序仍自行实际构造模型，输出必须与这份预固定完整模型字节相同；预构造不执行模型或目标。

## 单次实际调用与资格

原 CLI 内含32次原166前向、32次零扩展226前向、32次新226前向，共96次前向，每个80步；同时保留额外32次原初始状态构造的真实计数。原程序先完成全部零扩展的逐步状态/控制/特征位一致，再开始新模型。复用旧原字 checker 核2592条 parity、134参数、全部状态/控制/特征文件、64份末端预测、lower状态/控制位一致和真实工作计数。读取失败前缀不能填入计划中的成功数。

原 driver 内嵌 experiment_id 是历史固定代码标签；新事件身份是新的 H key、独立输出路径、完整实际输入/ELF绑定和此次原始回执，不把它当旧事件重放。

运行成功与质量提升分开。原生数值拒绝及其样本前缀照实保留；没有仅按幸存样本报告完整均值。原 positive 条件维持 meanCE < baselineCE - 1e-10 且正确数不降。另预先固定“达到原 direct 质量”的工程口径为全部32完成、meanCE <= 原 direct 保存均值 + 1e-10、正确数至少原 direct 的21；这是固定面板的浮点观测门槛，不是严格实数等价或泛化证明。无论该质量条件真假，均保留同一次事件，不重试/选面/调容差。

## 资源、成本和取消

1 CPU，affinity CPU0，nice19；总CPU60秒/墙钟90秒，外层 H105秒；AS512MiB、实际 MemoryMax512MiB。沿用原 CE 全轨迹合同32MiB总保存输出、4MiB单文件，不把 QR16MiB输出合同无声改写。所有输入/runtime前后哈希、native、读回与完整输出枚举计入本次控制成本。native阶段用 wait4 分别记录user/system CPU、墙钟和RSS；父进程读回CPU/墙钟另记，cgroup总CPU与memory.peak不冒称进程RSS。编译次数为0。

create-only 输出 native-ce-execution-v1；仅本次成功创建后才可写异常回执。所有原始文件和失败前缀必须保留。不得恢复任何退役 target。SIGTERM/资源超限时只控制本次子进程组；不会自动重启。Python/ELF/runtime/source由执行前实际读取的清单绑定。

## 结论边界

此处0训练、0VJP/JVP、0目标构造、0新确认集；P15既有目标来自标签驱动输出梯度/读出逆问题/内部collocation，不是外部agent轨迹或全链gradient-free。新SSE质量、这次真实CE与既有24步BP是不同目标的有界已曝光训练诊断。此前精确目标/因子/验证成本保留，不能将这次0.021478秒QR核心单独称端到端训练时间。后续更便宜区间验证是单独未执行候选，不替换此次已通过的精确证明记录。
