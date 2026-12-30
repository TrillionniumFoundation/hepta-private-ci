# R370：共享 latent 联合分布与严格 NDU 改进的实际结果

本轮在明确的 local_provisional_fallback 环境执行；正常 HeptaRuntime direct owner 尚无恢复证据，normal provider 资格保持开放。两个原菜单及全部源码保持原字，未复用旧 launch_unknown 身份，未发出本轮 Colab/Kaggle 请求。

## 已完成的有限资格

- v1：8 个固定 case，284 个 joint atoms，564 个 component atoms，50 个归一化 factor vectors、99 个概率条目，17,090 检查零失败；16 个负例均被识别。
- 独立 v1 保存算术核验：20,827 检查零失败，覆盖联合/后验的完整 3 维梯度和 9 个有序 Hessian 项、score、全协方差、条件 NDU 与输入混合。normal 执行来源、guard exceptions、derivative-cut 构造和计数另有 receipt-only 范围。
- v1.1：6 个概率界输入、C04 两端点的 8 atoms/16 components，419 检查零失败，一次预先规定的 controlled-law 参数更新。
- Root：完整原始输出 ZIP、32 个源成员、三个完整检查 ledger 均核同；99 项来源/保存接合通过。重数候选 ledger 不是新增独立科学实验。

wrapper 33.508859426990966 秒，原 v1 科学进程 22.960986612000852 秒，保存核验 9.848758681997424 秒，v1.1 科学进程 0.3536762559961062 秒。三个进程均退出 0，无 timeout，源码前后逐字不变。不同宿主结果不作速度比较。

## 正 NDU 更新的具体结果

C04 的 t 从 1/4 到 33/128，步长 1/128；同一固定 payoff、delta=1、beta=1/8、费用 0。两输出采用共享 latent 的完整联合分布，(1/2,1/2) 在该段每个固定 law 下都是最优 simplex portfolio，beta>0 时唯一。

直接单调性给 NDU 增益至少 1982/1117281>0。保留非零梯度区间误差 e=31/35937、估计 ghat=8215/35937 和全段曲率 L=611/128，S23 下界为 7461085/4567597056>0。该误差来自精确 radical 区间，不是 trained critic residual。固定参数步数 1，optimizer/training/native 调用均 0；不是完整递归 STOP/预算或大模型训练资格。

新 log-ratio 界不除以 probability floor，全部固定 pair 输入的值域/导数界不劣于旧版；同时保留 posterior covariance。固定 feature 的整个 90 维 readout Hessian 算子界是条件定理，当前菜单仅核常数算术，没有 native head 更新。

## 完整性与下一接合

完整原始输出 6,440,692 字节保存在目录及 ZIP；压缩 ZIP 651,692 字节 / SHA256 ea98a9ab23e461b2ecf68699b0bdd427ab265e62cc5c8da07a2c34e64c0be71e，固定 16 槽中后 15 槽为空。C04_STEP_SUMMARY 仅为全文 58,914 字节原件的索引和主要标量；全部端点/梯度/Hessian 未丢弃。

原 v1 SOURCE_ONLY 及 v1.1 SOURCE_ONLY 文档保留冻结含义，实际状态以本目录报告为准。v1.1 的另外独立 saved-only 审核正在进行，真实 native 固定 feature 更新、同一实例消费、自然多模态质量、完整费用和递归控制仍须接合。
