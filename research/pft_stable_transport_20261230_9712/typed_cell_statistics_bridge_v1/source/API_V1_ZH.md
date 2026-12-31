# Typed Cell statistics bridge：API 与接入范围 V1

状态：准备待审，0 新资格 / 0 actual。所有公共算术入口要求最后一个 trace 为调用者提供的空普通 dict。返回不可变 tuple/Fraction records；异常不返回部分解，仅 trace 保留已发生的校验、算术、摘要和时间。

## 文件

| 模块 | 作用 |
|---|---|
| records.py | 两个 context、两个 statistic、两个 solution，以及局部参数恢复/装配的不同 exact Python 类型 |
| contexts.py | 16 项共同绑定（15 digest + version）、两种轴、完整分区、canonical bootstrap |
| exact_reference.py | 分数、Schur PSD/SPD、RREF、原始残差；不使用 NumPy、BLAS、autograd |
| data_axis.py | 数据 sufficient statistics、一次先验、共享 primal 解与原始来源复核 |
| parameter_axis.py | 参数块 Gramian、共享 dual、局部恢复和全局原始端点复核 |
| canonical_wire.py | 严格规范 JSON；分别绑定 context/stat/solution 的 family 与内容 |
| limits_work.py | 有限位数/工作量和失败 trace |
| test_boundary_contracts.py | 待执行的12组新边界资格；不是旧 suite |

## 正常调用

数据路径：

1. 在可访问的已冻结原始 A/r/Omega 上调用 data_source_digest，形成 DataPartition 的有序 sample_ids 与 raw_digest；构造 DataContext 和一次共同 prior。
2. make_data_stat 得到 DataNormalStat；接收准入前用 verify_data_stat_source 独立复算来源关系。
3. statistic_digest 保存该已验统计身份。encode_stat / decode_stat(context, bytes, expected_stat_digest, trace) 保留来源与类型。
4. solve_data(context, complete_contributions, trace) 产生 DataPrimalSolution。verify_data_solution 重算参考解；encode_solution / decode_solution 同样核验，不是仅签名转发。

参数路径：

1. parameter_source_digest 在原始 C_i/M_i 上产生 raw_digest；ParameterPartition 给出真正不重叠、有序、完整的参数坐标。ParameterContext 统一 b 与 residual_axis。
2. make_parameter_stat 接受 ParameterBlockInput，输出 ParameterGramianStat；verify_parameter_stat_source 独立复核该 G_i。
3. 按同一内容摘要接收所有统计，solve_parameter 只对完整 roster 返回 ParameterDualSolution。
4. recover_parameter 使用完整共同解和原始块算子恢复；assemble_parameter 同时接受完整原始 blocks 和恢复 records，重新核 raw G、共同 dual、参数轴、原始端点与能量。

context_bytes 提供 canonical bootstrap；decode_context(bytes, expected_context_digest, trace) 只接受已准入的完整身份。没有隐式从其他 family、list、float、sample 矩阵或局部 full-target 结果构造统计/解的入口。

## 需要由实际 host 完成

本实现不打开模型、远端文件或 owner。host 负责验证共享标识对应的原文字节/单位/模型端口，冻结真正的特征和保护规则，核布局无物理别名、metric 与实际目标相同、原始数据是合法取得的，并执行独立来源复算。这里的 cost_contract 是身份字段；实际执行还必须绑定本源码的硬上限与外层资源合同，不能用任意同名摘要宣称外部成本合同已生效。

发给现有 PFT publisher 时，variable_metric 与 residual_metric 分别来自正确的坐标空间，不能因矩阵同形而交换。线性等式、soft normal equation 和 QP/KKT 需不同 verifier；本 V1 实现前两类，不实现不等式 QP。DatasetDerived、generation、logical-owner coverage、worker receipt 仍按既有入口，不自动获得 publication/activation 权限。

参考核心允许1到16个逻辑分片，便于表达单块或退化问题；现有生产 PFT publication 的2到16 owner门仍独立存在。这里没有把一个逻辑分片变成两个物理worker。32维/512参数轴上限只界定该有理数参考实现，不宣称支持全 Pythia/Laya 张量、真实网络性能或完整训练。

## 验证成本与异常

trace.operation/status/counts 记录每次调用；status 只在正常返回后为 completed。缺省不接收非空 trace，以免继承未知计数；该入口拒绝不改调用者已有字典。Qualification 单独记此类调用，不能将没有新 trace 的拒绝当成一次有 trace 的完成。

Core 的新 Python dict / Fraction 分配或进程被杀时，系统级记录可能只能保留已见部分。wrapper 的 unknown CPU/RSS 必须为 null；没有输出不能当作零实际工作。外部字节只做本合同的语义校验，不是一般 Python 或原生库安全隔离。


## 唯一资格的封装

run_qualification.py 只允许一个全新输出目录和一个子进程，无重试。它核13项冻结来源前后身份，限制一个CPU、512 MiB地址空间、30/31秒CPU、60秒wall；finally 使用旧版已审 wire_process_cleanup_v2.py 原字节做5秒有界kill/reap。不重跑该helper旧资格。保留更严格的继承限制，不修改HOME。

子程序只运行本包12组新语义控制，Python audit hook 阻止其发起子进程和socket操作；这仍不是原生库/OS安全隔离证明。全部source/结果读取有cap+1上限；IO记实际返回给Python的字节，不声称测到物理或失败read的未知部分。输出包括完整trace、分组结果、系统wait4 CPU/RSS和wall。没有正常终态、来源变化、12组不全通过或receipt写入失败都不能报成功。
