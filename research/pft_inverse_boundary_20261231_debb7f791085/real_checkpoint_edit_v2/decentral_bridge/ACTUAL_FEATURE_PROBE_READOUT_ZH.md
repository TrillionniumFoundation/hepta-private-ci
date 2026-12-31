# 实际特征降维与 Typed 原始数据接口探测

## 实际结论

受限 V2 探测已真实退出，终态为 **COMPLETED_WITH_TYPED_INTERFACE_BLOCKER**，退出码 0。两父的保护数值秩均为 112，完整保护零空间维数均为 656，现有降维返回的实际宽度均为 **q=224**。

两个真实阻塞均保留：

- 降维解与独立完整零空间解的实际相对 L2 差异分别约 **1.0548%**、**0.8176%**，原空间投影梯度也明显高于独立解。不能凭约 10^-12 的目标差宣称数值资格已闭合。
- 两个 28×32 的原始投影块均可构造和序列化统计量，但原 verify_data_stat_source 均在 **4096-bit** 限制拒绝。构造完成不等于原始来源验证完成。

没有重新加载模型、没有新增 forward、没有 Torch、训练或生产变更；没有执行全部分块，没有物理分布式 worker，没有接受权重编辑。旧 q40 代码和结果未修改。

## 固定输入与本次目标

原 v3 terminal 的 61,947 字节及 SHA-256 重新核验，且确认原 2 loads / 98 forwards 与 211 个完成 stage。三份 NPZ 从已核验原字节解码；原 input_contract 核验两父绑定、4/6 tensor mask、各分区 schema、训练标签与原输入一致，以及保护／开发分区没有标签。这里没有独立评价集。

| 原件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| configured_parent.features.private.npz | 2,209,173 | `71a79fd8f8c56c5127c59f29964d8c4275e49453319a107669e860e32fc859a2` |
| latest_retained.features.private.npz | 2,209,187 | `a0a8155f6782415d4b25e9e5ebb84b360d63600be843330af080897a46c17080` |
| head_weights.private.npz | 506,815 | `b953dcddc847f4d3e8ac6f8e78e02ce6b9cd91c46a3b7498324a83369c808a73` |

32 个训练输入、每个 7 个选择，转置为 H=768×224；16 个保护输入转置为 K=768×112。原 F32 特征转换为存储 F64，没有重跑 encoder。

目标沿用冻结 runner 的生成规则：复制实际完整前向保存的 F32 logits 为 F64，仅把正确类别提高到“原正确值”和“最大竞争类别值 + 0.01”两者的较大值。这里使用保存的实际完整前向 logits，没有重做 Torch head replay，不声称与未来 replay 逐位一致。理想父 logits 由 F64 的 base+B@A、原 bias 和固定特征计算；r=目标−理想父 logits。理想与实际 logits 最大差约 1.99e-6，已记录。

本次只解诊断性 soft L2：

```
min_delta  1/2 sum_i w_i (H.T delta - r)_i^2 + 1/2 ||delta||_2^2
subject to K.T delta = 0
```

lambda=1.0，p0=0；224 个 w_i 各自存储为 F64 的 1/224，十六进制为 `0x1.2492492492492p-8`，浮点全局和为 0.9999999999999997。首 28 行局部和为 0.12499999999999999，没有局部重归一化。本次不是严格 margin 可行性任务；没有 F32 因子合并、action／margin／norm 模型接受门，也没有质量评价。

## 原降维与独立完整零空间对照

原 protected_reduction 使用 rank_atol=rank_rtol=1e-12，然后解 reduced normal 方程。独立路径对 K.T 做完整 SVD 得 N，再直接解 `lstsq([sqrt(w) H.T N; N], [sqrt(w) r; 0])`，没有使用 reduced Gram、reduced 坐标或 Typed 统计量。两路径保护秩一致，增广最小二乘秩均为 656。

| 实际量 | configured_parent | latest_retained |
| --- | ---: | ---: |
| q | 224 | 224 |
| basis 的 max abs(K.T B) | 4.203861e-6 | 3.007466e-6 |
| reduced delta 保护残差 | 2.863653e-11 | 1.730867e-11 |
| 完整零空间 delta 保护残差 | 2.019327e-18 | 1.680513e-18 |
| 两解最大坐标差 | 3.610963e-7 | 2.513994e-7 |
| 两解 L2 差 | 2.179228e-6 | 1.683318e-6 |
| 完整解 L2 范数 | 2.065922e-4 | 2.058784e-4 |
| 对实际完整解的相对 L2 差 | **1.054845%** | **0.817627%** |
| reduced 原空间投影梯度 | 3.610834e-7 | 2.500859e-7 |
| 对照原空间投影梯度 | 7.177418e-16 | 6.626644e-16 |
| reduced normal 残差 | 6.776264e-20 | 5.421011e-20 |
| 完整物理目标值绝对差 | 2.420009e-12 | 1.468603e-12 |

reduced normal 残差很小只说明求解了所构造的有限精度坐标问题，不能替代原空间保护与驻点检查。当前没有保存足够信息把偏差唯一归因于一个数值步骤；不补写未经测量的条件数。

相对零 delta 的目标值改善仅约 2.134263e-8 和 2.119446e-8；加权等式残差 RMS 仍约 0.53505 和 0.53308，不能报告为严格编辑成功。

原 RESULT 的 physical_delta_relative_l2_difference 实际公式为 `norm(diff)/max(1,norm(full_delta))`。由于解范数远小于 1，该命名不等于真实相对误差。原件未覆盖；ACTUAL_FEATURE_PROBE_DERIVED_READOUT_V1.json 只对保存数值进行后处理，明确修正语义并给出上表真实百分比，没有重跑求解器。

## Typed 原始数据块与精确失败位置

每父只选首 28 行、首 min(32,q)=32 列。冻结的 raw_reference 将存储 F64 原始投影值解释为精确 Fraction，按完整 shared bindings、观测身份和全局 measure 绑定 context；随后调用 attach_data_stat 和原 verify_data_stat_source。没有把浮点统计量伪装成 exact 原始来源。每个 context 不加 prior，全局 lambda=1 已在数值诊断应用一次。

| 每父的一个真实块 | configured_parent | latest_retained |
| --- | ---: | ---: |
| F64 A、r、w payload | 7,616 B | 7,616 B |
| canonical context | 14,275 B | 14,275 B |
| canonical statistic | 105,493 B | 105,842 B |
| context + statistic | 119,768 B | 120,117 B |
| 相对 F64 payload | **15.72584 倍** | **15.77166 倍** |
| 构造完成统计量 | 1 | 1 |
| 来源验证完成统计量 | **0** | **0** |
| 最大尝试分子位数 | 4,053 bits | 4,067 bits |
| 最大尝试分母位数 | **4,122 bits** | **4,136 bits** |
| 最大尝试分母十进制位数 | 1,241 | 1,245 |

实际调用栈为：

```
verify_data_stat_source -> check_stat -> psd(normal_matrix)
-> Schur-update multiplication -> Work.rational
-> ContractError: canonical rational bit cap
```

失败发生在 PSD 预检查，尚未进入后面的原始来源重建比较。它不证明来源错误，也没有通过来源验证。完整栈位于 actual_feature_probe_v2/TRACE.private.json 的 typed_parent_traces 内。

MAX_BITS=4096 没有修改。探测只观察 Work.rational 的操作数／结果位数，每次调用仍交给原验证器；计数包括最后被拒绝的过限结果。每父跨操作累计 150,302 次算术尝试、1,101,941 次验证检查；最大单操作为 123,466 次算术、878,778 次检查和 57,254／57,198 B 哈希输入。它们低于原单操作 1,000,000 次算术、2,000,000 次检查、32 MiB 哈希输入预算，canonical 消息也低于 2 MiB；实际命中的是有理数位数限制。

只测一个块，字节比不是全体 840 块总通信量或网络测量，不含原始来源、调度及运行时封装，没有据此宣称物理分布式收益。

## 成本、版本隔离与失败保存

| 执行范围 | 实际结果 |
| --- | --- |
| V2 entry 到结果构造 wall | 4.772145 s |
| V2 进程 CPU 至采样 | 4.911846 s |
| 峰值 RSS | 79,183,872 B |
| 数值库 | NumPy 2.3.5 / OpenBLAS 0.3.30 |
| 线程与 CPU affinity | 1 / 1 |
| CPU 约束 | 30 s soft / 31 s hard |
| AS / FSIZE | 2 GiB / 8 MiB |
| 设置的 wall 期限 | 60 s |
| Torch / 模型调用 / 物理 worker | 0 / 0 / 0 |

V1 首次预检在旧协议源码身份处失败：工作区 runner 已更新为 5ce905…，冻结协议仍绑定 e51a…。失败发生在 NPZ 解码和降维之前，其原源码、manifest、RESULT、traceback 均保留。

V2 从 SHA=d165f1… 的原冻结 cloud_source.py 解析 AST 字面模块，提取 e51a… runner 作为语义引用，2b36… input_contract 作为实际准入模块，隔离于工作区更新。没有执行 bootstrap 或旧 runner，没有修改旧协议、数值算法、Typed 限制。两次进程合计 CPU 至采样为 **5.16664 s**，entry-wall 相加为 4.898195 s；不是云计费，不含全部控制器和最终写入开销。

V2 RESULT 为 17,035 B，SHA `c5ecd29c3142af4c8fb5c4ddad1007bcfe1356a446f51bcd6eb83c8e4705c439`。
V2 源码为 30,394 B，SHA `6bc02803fb7dd40aed7e222428f708ee74557a212ce62bb3cd02662469be4443`。

## 后续需要核验的条件

数值降维需要控制原空间保护与投影梯度，以及相对实际解尺度的误差，不能只测 reduced normal 方程残差。后续可以在保持原秩门和 q 的条件下审查重投影／重正交实现；本报告不包含该修复结果，不通过放宽阈值或减少 q 宣称通过。

对提供并绑定实际 A、r、Omega 的调用，若精确核验 S=A.T Omega A、g=A.T Omega r、c=r.T Omega r，则 Omega 的 PSD 与这些恒等式可推出增广 Gram 的 PSD。这提示一条需要独立版本和证明的来源验证路线，避免对高度相关 Gram 再做巨大有理消元。原 context、来源、类型、工作预算和精确相等检查必须保持；没有原始数据的统计量解码不能使用这种替代证明。当前未修改原 Typed API，原 4096-bit 拒绝仍是本次终态的一部分。

本次没有闭合严格权重编辑、独立效果、端到端模型接受或物理去中心化效率。

